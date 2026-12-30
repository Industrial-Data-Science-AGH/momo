"""Start the bringup with hw:=mock, drive the base and move the arm."""

import math
import time
import unittest

from control_msgs.action import FollowJointTrajectory
from geometry_msgs.msg import TwistStamped
from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription
from launch.substitutions import PathJoinSubstitution
from launch_ros.substitutions import FindPackageShare
import launch_testing.actions
import launch_testing.asserts
from nav_msgs.msg import Odometry
import rclpy
from rclpy.action import ActionClient
from rclpy.time import Time
from sensor_msgs.msg import JointState
from tf2_ros import Buffer, TransformListener
from trajectory_msgs.msg import JointTrajectory, JointTrajectoryPoint

ARM = [f'arm_joint{i}' for i in range(1, 7)]
WHEELS = [f'{a}_{b}_wheel_joint' for a in ('front', 'rear') for b in ('left', 'right')]
START = [0.0, 1.2, -1.5, 0.0, -0.8, 0.0]


def generate_test_description():
    """Run the same launch file that people use."""
    bringup = PathJoinSubstitution([FindPackageShare('momo_bringup'), 'launch',
                                    'bringup.launch.py'])
    return LaunchDescription([
        IncludeLaunchDescription(bringup, launch_arguments={
            'hw': 'mock', 'arm': 'true', 'rviz': 'false'}.items()),
        launch_testing.actions.ReadyToTest(),
    ])


def yaw_of(q):
    """Return yaw of a planar quaternion."""
    return 2 * math.atan2(q.z, q.w)


class TestMock(unittest.TestCase):
    """Use only the public topics and actions, like high level code does."""

    @classmethod
    def setUpClass(cls):
        """Wait until all controllers are up."""
        rclpy.init()
        cls.node = rclpy.create_node('test_bringup_mock')
        cls.odom = None
        cls.joints = None
        cls.node.create_subscription(Odometry, '/odom', cls.on_odom, 10)
        cls.node.create_subscription(JointState, '/joint_states', cls.on_joints, 10)
        cls.tf = Buffer()
        cls.tf_listener = TransformListener(cls.tf, cls.node)
        cls.cmd = cls.node.create_publisher(TwistStamped, '/cmd_vel', 10)
        cls.arm_topic = cls.node.create_publisher(
            JointTrajectory, '/arm_controller/joint_trajectory', 10)
        cls.actions = {name: ActionClient(cls.node, FollowJointTrajectory,
                                          f'/{name}/follow_joint_trajectory')
                       for name in ('arm_controller', 'gripper_controller')}

    @classmethod
    def tearDownClass(cls):
        """Stop the test node."""
        cls.node.destroy_node()
        rclpy.shutdown()

    @classmethod
    def on_odom(cls, msg):
        cls.odom = msg

    @classmethod
    def on_joints(cls, msg):
        cls.joints = dict(zip(msg.name, zip(msg.position, msg.velocity)))

    def wait(self, condition, timeout, what):
        """Spin until the condition holds."""
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            rclpy.spin_once(self.node, timeout_sec=0.02)
            if condition():
                return
        self.fail(f'timeout after {timeout} s: {what}')

    def drive(self, duration, vx=0.0, vy=0.0, wz=0.0):
        """Publish a constant command at 50 Hz."""
        end = time.monotonic() + duration
        while time.monotonic() < end:
            msg = TwistStamped()
            msg.header.stamp = self.node.get_clock().now().to_msg()
            msg.header.frame_id = 'base_footprint'
            msg.twist.linear.x, msg.twist.linear.y, msg.twist.angular.z = vx, vy, wz
            self.cmd.publish(msg)
            until = time.monotonic() + 0.02
            while time.monotonic() < until:
                rclpy.spin_once(self.node, timeout_sec=0.002)

    def measure(self, **command):
        """Drive at steady speed, return the mean velocity from odometry and the last twist."""
        self.wait(lambda: self.odom and self.joints and self.cmd.get_subscription_count(),
                  40, 'no /odom, /joint_states or /cmd_vel subscriber')
        self.drive(0.7, **command)  # let the acceleration limiter finish
        a = self.odom
        self.drive(1.5, **command)
        b = self.odom
        dt = (Time.from_msg(b.header.stamp) - Time.from_msg(a.header.stamp)).nanoseconds * 1e-9
        self.assertGreater(dt, 1.0)
        pa, pb = a.pose.pose, b.pose.pose
        yaw = yaw_of(pa.orientation)
        dyaw = math.remainder(yaw_of(pb.orientation) - yaw, math.tau)
        dx, dy = pb.position.x - pa.position.x, pb.position.y - pa.position.y
        velocity = ((math.cos(yaw) * dx + math.sin(yaw) * dy) / dt,
                    (-math.sin(yaw) * dx + math.cos(yaw) * dy) / dt,
                    dyaw / dt)
        t = b.twist.twist
        return velocity, (t.linear.x, t.linear.y, t.angular.z)

    def check_motion(self, vx=0.0, vy=0.0, wz=0.0):
        """Both the pose change and the reported twist follow the command."""
        for source, values in zip(('pose', 'twist'), self.measure(vx=vx, vy=vy, wz=wz)):
            for axis, value, expected in zip('xyw', values, (vx, vy, wz)):
                self.assertAlmostEqual(value, expected, delta=0.02 + 0.05 * abs(expected),
                                       msg=f'{source}, axis {axis}')

    def wheel_signs(self):
        return [round(math.copysign(1, self.joints[w][1])) for w in WHEELS]

    def test_drive_x(self):
        self.check_motion(vx=0.2)
        self.assertEqual(self.wheel_signs(), [1, 1, 1, 1])
        self.assertAlmostEqual(self.joints[WHEELS[0]][1], 0.2 / 0.0385, delta=0.3)

    def test_drive_y(self):
        self.check_motion(vy=0.15)
        self.assertEqual(self.wheel_signs(), [-1, 1, 1, -1])

    def test_rotate(self):
        self.check_motion(wz=0.8)
        self.assertEqual(self.wheel_signs(), [-1, 1, -1, 1])
        self.assertAlmostEqual(self.joints[WHEELS[1]][1], 0.8 * 0.286 / 0.0385, delta=0.3)

    def test_stops_without_commands(self):
        """The base stops when /cmd_vel goes silent."""
        self.measure(vx=0.2)
        self.assertGreater(self.odom.twist.twist.linear.x, 0.15)
        self.wait(lambda: abs(self.odom.twist.twist.linear.x) < 1e-3, 1.5, 'base did not stop')

    def test_tf_odom_to_tcp(self):
        """TF is connected from odometry to the tool."""
        self.wait(lambda: self.tf.can_transform('odom', 'base_footprint', Time())
                  and self.tf.can_transform('odom', 'arm_tcp', Time()),
                  40, 'no TF odom -> arm_tcp')
        self.wait(lambda: self.odom, 5, 'no /odom')
        self.assertEqual(self.odom.header.frame_id, 'odom')
        self.assertEqual(self.odom.child_frame_id, 'base_footprint')

    def send(self, controller, joints, target):
        """Execute a one second trajectory through the action."""
        client = self.actions[controller]
        self.assertTrue(client.wait_for_server(timeout_sec=40), f'no {controller} action')
        goal = FollowJointTrajectory.Goal()
        goal.trajectory.joint_names = joints
        goal.trajectory.points = [JointTrajectoryPoint(positions=target)]
        goal.trajectory.points[0].time_from_start.sec = 1
        sent = client.send_goal_async(goal)
        self.wait(sent.done, 5, 'goal response')
        self.assertTrue(sent.result().accepted)
        result = sent.result().get_result_async()
        self.wait(result.done, 10, 'goal result')
        self.assertEqual(result.result().result.error_code,
                         FollowJointTrajectory.Result.SUCCESSFUL)

    def reached(self, joints, target):
        return self.joints and all(abs(self.joints[j][0] - t) < 0.01
                                   for j, t in zip(joints, target))

    def test_arm_action(self):
        """The arm starts in the start pose and reaches the goal of an action."""
        target = [0.3, 1.0, -1.2, 0.2, -0.5, 0.4]
        self.wait(lambda: self.reached(ARM, START), 40, 'arm is not in the start pose')
        self.send('arm_controller', ARM, target)
        self.wait(lambda: self.reached(ARM, target), 2, 'arm did not reach the goal')

    def test_arm_topic(self):
        """A trajectory sent on the topic works too (this is how policies stream)."""
        target = [-0.2, 1.4, -1.6, -0.1, -0.6, -0.3]
        self.wait(self.arm_topic.get_subscription_count, 40, 'no trajectory subscriber')
        msg = JointTrajectory(joint_names=ARM, points=[JointTrajectoryPoint(positions=target)])
        msg.points[0].time_from_start.nanosec = 500_000_000
        self.arm_topic.publish(msg)
        self.wait(lambda: self.reached(ARM, target), 5, 'arm did not reach the target')

    def test_joint_limits_are_enforced(self):
        """A command below the lower limit of arm_joint2 (10 degrees) stops at the limit."""
        limit = math.radians(10)
        self.wait(self.arm_topic.get_subscription_count, 40, 'no trajectory subscriber')
        msg = JointTrajectory(joint_names=ARM, points=[
            JointTrajectoryPoint(positions=[0.0, -0.3, -1.5, 0.0, -0.8, 0.0])])
        msg.points[0].time_from_start.sec = 1
        self.arm_topic.publish(msg)
        self.wait(lambda: abs(self.joints['arm_joint2'][0] - limit) < 0.01, 8, 'limit not reached')
        self.drive(1.0)
        self.assertGreater(self.joints['arm_joint2'][0], limit - 0.001)

    def test_gripper(self):
        self.send('gripper_controller', ['gripper_joint'], [0.1])
        self.wait(lambda: self.reached(['gripper_joint'], [0.1]), 2, 'gripper did not move')


@launch_testing.post_shutdown_test()
class TestShutdown(unittest.TestCase):
    """Processes finish cleanly."""

    def test_exit_codes(self, proc_info):
        launch_testing.asserts.assertExitCodes(proc_info)
