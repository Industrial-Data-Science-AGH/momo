"""Exercise the public Jazzy interfaces and measure the actual MuJoCo pose."""

from collections import deque
import math
import os
from pathlib import Path
import struct
import time
import unittest
import zlib

from action_msgs.msg import GoalStatus
from ament_index_python.packages import get_package_share_path
from builtin_interfaces.msg import Duration
from control_msgs.action import FollowJointTrajectory
from geometry_msgs.msg import TwistStamped
from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
import launch_testing.actions
from nav_msgs.msg import Odometry
import rclpy
from rclpy.action import ActionClient
from rclpy.parameter import Parameter
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import Image, JointState
from trajectory_msgs.msg import JointTrajectoryPoint


GROUND_TRUTH = '/simulator/floating_base_state'
ARM_JOINTS = [f'arm_joint{number}' for number in range(1, 7)]


def generate_test_description():
    bringup = get_package_share_path('momo_bringup') / 'launch/bringup.launch.py'
    return LaunchDescription([
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(str(bringup)),
            launch_arguments={'hw': 'sim', 'arm': 'true', 'rviz': 'false',
                              'headless': 'true'}.items(),
        ),
        launch_testing.actions.ReadyToTest(),
    ])


def planar_pose(odometry):
    p = odometry.pose.pose.position
    q = odometry.pose.pose.orientation
    yaw = math.atan2(2 * (q.w * q.z + q.x * q.y), 1 - 2 * (q.y**2 + q.z**2))
    stamp = odometry.header.stamp
    return p.x, p.y, yaw, stamp.sec + stamp.nanosec * 1e-9


def planar_speed(start, end):
    x0, y0, yaw0, time0 = start
    x1, y1, yaw1, time1 = end
    dx, dy = x1 - x0, y1 - y0
    angle = math.remainder(yaw1 - yaw0, math.tau)
    heading = yaw0 + angle / 2
    elapsed = time1 - time0
    if elapsed <= 0:
        raise AssertionError(f'Odometry timestamps did not advance: {time0} to {time1}')
    return (
        (math.cos(heading) * dx + math.sin(heading) * dy) / elapsed,
        (-math.sin(heading) * dx + math.cos(heading) * dy) / elapsed,
        angle / elapsed,
    )


def save_rgb_png(image, path):
    # ROS RGB8 is already in PNG channel order. Drop optional end-of-row padding.
    if image.encoding != 'rgb8':
        raise AssertionError(f'Expected rgb8 from the MuJoCo camera, got {image.encoding}')
    stride = image.width * 3
    rows = b''.join(
        b'\x00' + bytes(image.data[offset:offset + stride])
        for offset in range(0, image.step * image.height, image.step)
    )

    def chunk(tag, data):
        return (struct.pack('>I', len(data)) + tag + data
                + struct.pack('>I', zlib.crc32(tag + data)))

    header = struct.pack('>IIBBBBB', image.width, image.height, 8, 2, 0, 0, 0)
    path.write_bytes(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', header)
                     + chunk(b'IDAT', zlib.compress(rows)) + chunk(b'IEND', b''))


class TestMomoSimulation(unittest.TestCase):
    def setUp(self):
        rclpy.init()
        self.addCleanup(rclpy.shutdown)
        self.node = rclpy.create_node(
            'momo_sim_test', parameter_overrides=[Parameter('use_sim_time', value=True)]
        )
        self.addCleanup(self.node.destroy_node)

    @property
    def sim_time(self):
        return self.node.get_clock().now().nanoseconds * 1e-9

    def wait(self, predicate, timeout, description):
        deadline = time.monotonic() + timeout
        while not predicate() and time.monotonic() < deadline:
            rclpy.spin_once(self.node, timeout_sec=0.02)
        self.assertTrue(predicate(), f'Timed out waiting for {description}')

    def test_base_command(self):
        topics = (GROUND_TRUTH, '/odom')
        poses = {}
        frames = deque(maxlen=1)
        frames_directory = os.environ.get('MOMO_SIM_FRAMES')
        if frames_directory:
            frames_directory = Path(frames_directory)
            frames_directory.mkdir(parents=True, exist_ok=True)
            self.node.create_subscription(Image, '/simulator/overview_cam/color',
                                          lambda image: frames.append(image),
                                          qos_profile_sensor_data)
        for topic in topics:
            self.node.create_subscription(Odometry, topic, lambda msg, t=topic: poses.update(
                {t: planar_pose(msg)}
            ), qos_profile_sensor_data)
        commands = self.node.create_publisher(TwistStamped, '/cmd_vel', 10)
        self.wait(lambda: len(poses) == 2 and self.sim_time > 0
                  and commands.get_subscription_count() > 0, 40,
                  'advancing /clock, /odom, MuJoCo ground truth and the /cmd_vel subscriber')

        def capture(name):
            if frames_directory:
                self.wait(lambda: frames, 8, '/simulator/overview_cam/color')
                save_rgb_png(frames[-1], frames_directory / f'{name}.png')

        def publish(velocity):
            command = TwistStamped()
            command.header.stamp = self.node.get_clock().now().to_msg()
            command.header.frame_id = 'base_footprint'
            command.twist.linear.x, command.twist.linear.y, command.twist.angular.z = velocity
            commands.publish(command)

        def drive(velocity, duration):
            end = self.sim_time + duration
            next_command = self.sim_time

            def reached():
                nonlocal next_command
                now = self.sim_time
                if now >= next_command:
                    publish(velocity)
                    next_command = now + 0.04
                return now >= end

            self.wait(reached, 20, f'{duration:.1f} s of simulation')

        zero = (0.0, 0.0, 0.0)
        drive(zero, 0.5)
        capture('00_start')
        try:
            for axis, (label, speed) in enumerate((('x', 0.14), ('y', 0.14), ('yaw', 0.5))):
                velocity = tuple(speed if index == axis else 0.0 for index in range(3))
                drive(velocity, 0.55)
                start = poses.copy()
                drive(velocity, 1.5)
                end = poses.copy()
                capture(f'0{axis + 1}_{label}')
                for topic in topics:
                    with self.subTest(axis=label, topic=topic):
                        measured = planar_speed(start[topic], end[topic])
                        error = (measured[axis] / speed - 1) * 100
                        print(f'{label} {topic}: target={speed:.4f}, vx={measured[0]:.4f}, '
                              f'vy={measured[1]:.4f}, yaw={measured[2]:.4f}, '
                              f'error={error:+.2f}%', flush=True)
                        self.assertLessEqual(abs(error), 15)
                        for index in set(range(3)) - {axis}:
                            self.assertLess(abs(measured[index]), (0.025, 0.025, 0.10)[index])
                drive(zero, 0.5)
        finally:
            publish(zero)

    def test_joint_trajectory(self):
        positions = {}
        self.node.create_subscription(JointState, '/joint_states', lambda msg: positions.update(
            zip(msg.name, msg.position)
        ), qos_profile_sensor_data)
        client = ActionClient(self.node, FollowJointTrajectory,
                              '/arm_controller/follow_joint_trajectory')
        self.addCleanup(client.destroy)
        self.assertTrue(client.wait_for_server(timeout_sec=40))
        self.wait(lambda: all(joint in positions for joint in ARM_JOINTS), 12, 'arm joint states')
        initial = [positions[joint] for joint in ARM_JOINTS]
        goal = FollowJointTrajectory.Goal()
        goal.trajectory.joint_names = ARM_JOINTS
        target = [0.20, 1.30, -1.62, 0.12, -0.65, 0.18]
        goal.trajectory.points = [JointTrajectoryPoint(
            positions=target, velocities=[0.0] * len(target), time_from_start=Duration(sec=3)
        )]
        goal.goal_time_tolerance = Duration(sec=2)
        self.assertGreater(max(abs(start - finish) for start, finish in zip(initial, target)), 0.1)
        future = client.send_goal_async(goal)
        self.wait(future.done, 10, 'trajectory goal acceptance')
        handle = future.result()
        self.assertTrue(handle.accepted)
        future = handle.get_result_async()
        self.wait(future.done, 25, 'trajectory result')
        result = future.result()
        self.assertEqual(result.status, GoalStatus.STATUS_SUCCEEDED, result.result.error_string)
        self.assertEqual(result.result.error_code, FollowJointTrajectory.Result.SUCCESSFUL)
        self.wait(lambda: all(abs(positions[j] - t) <= 0.02 for j, t in zip(ARM_JOINTS, target)),
                  6, 'six measured joints within 0.02 rad of the target')
        measured = [positions[joint] for joint in ARM_JOINTS]
        print(f'Arm [rad]: target={target}, measured={[round(p, 4) for p in measured]}, '
              f'max error={max(abs(p - t) for p, t in zip(measured, target)):.4f}', flush=True)
