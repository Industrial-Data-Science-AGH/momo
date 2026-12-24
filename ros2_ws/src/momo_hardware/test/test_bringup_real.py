"""Start the bringup with hw:=real on the fake MCU: drive, stop, E-STOP, lost link, recovery."""

import math
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
import unittest

from controller_manager_msgs.srv import (ListControllers, ListHardwareComponents,
                                         SetHardwareComponentState, SwitchController)
from geometry_msgs.msg import TwistStamped
from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription
from launch.substitutions import PathJoinSubstitution
from launch_ros.substitutions import FindPackageShare
import launch_testing.actions
import launch_testing.asserts
from lifecycle_msgs.msg import State
from nav_msgs.msg import Odometry
import rclpy
from sensor_msgs.msg import JointState

FAKE_MCU = Path(__file__).parents[1] / 'scripts/fake_mcu.py'
TMP = Path(tempfile.mkdtemp(prefix='momo_real_'))
PORT, ESTOP, LOG = TMP / 'port', TMP / 'estop', TMP / 'log'
CMD_TIMEOUT = 0.2
SPEED = 0.2
WHEEL_SPEED = SPEED / 0.0385
CONTROLLERS = ['joint_state_broadcaster', 'base_controller']


def start_fake_mcu():
    """Start the fake MCU and wait for its port."""
    PORT.unlink(missing_ok=True)
    process = subprocess.Popen(
        [sys.executable, FAKE_MCU, '--link', PORT, '--estop-file', ESTOP], stdout=LOG.open('w'))
    end = time.monotonic() + 10
    while not PORT.exists():
        assert time.monotonic() < end, 'the fake MCU did not start'
        time.sleep(0.02)
    return process


def generate_test_description():
    """Run the same launch file that people use."""
    fake = start_fake_mcu()
    bringup = PathJoinSubstitution([FindPackageShare('momo_bringup'), 'launch',
                                    'bringup.launch.py'])
    return LaunchDescription([
        IncludeLaunchDescription(bringup, launch_arguments={
            'hw': 'real', 'arm': 'false', 'port': str(PORT),
            'cmd_timeout': str(CMD_TIMEOUT)}.items()),
        launch_testing.actions.ReadyToTest(),
    ]), {'fake': fake}


def control_node_pid():
    """Find our ros2_control_node (another test may run its own in another domain)."""
    for proc in Path('/proc').glob('[0-9]*'):
        try:
            if (b'ros2_control_node' in (proc / 'cmdline').read_bytes().split(b'\0')[0]
                    and b'ROS_DOMAIN_ID=' + os.environ['ROS_DOMAIN_ID'].encode()
                    in (proc / 'environ').read_bytes().split(b'\0')):
                return int(proc.name)
        except OSError:
            pass
    raise AssertionError('ros2_control_node is not running')


class TestReal(unittest.TestCase):
    """The tests run in the order of their numbers and share one bringup."""

    @classmethod
    def setUpClass(cls):
        rclpy.init()
        cls.node = rclpy.create_node('test_bringup_real')
        cls.odom = cls.joints = None
        cls.node.create_subscription(Odometry, '/odom', cls.on_odom, 10)
        cls.node.create_subscription(JointState, '/joint_states', cls.on_joints, 10)
        cls.cmd = cls.node.create_publisher(TwistStamped, '/cmd_vel', 10)

    @classmethod
    def tearDownClass(cls):
        cls.node.destroy_node()
        rclpy.shutdown()

    @classmethod
    def on_odom(cls, msg):
        cls.odom = msg

    @classmethod
    def on_joints(cls, msg):
        cls.joints = msg

    def spin(self, seconds):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            rclpy.spin_once(self.node, timeout_sec=0.005)

    def wait(self, condition, timeout, what):
        """Spin until the condition holds, return how long it took."""
        begin = time.monotonic()
        while time.monotonic() < begin + timeout:
            rclpy.spin_once(self.node, timeout_sec=0.005)
            if condition():
                return time.monotonic() - begin
        self.fail(f'timeout after {timeout} s: {what}')

    def drive(self, seconds, vx=SPEED):
        """Publish a forward command at 50 Hz."""
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            msg = TwistStamped()
            msg.header.stamp = self.node.get_clock().now().to_msg()
            msg.twist.linear.x = vx
            self.cmd.publish(msg)
            self.spin(0.02)

    def wait_until_ready(self):
        self.wait(lambda: self.odom and self.joints and self.cmd.get_subscription_count(),
                  40, 'no /odom or /joint_states')

    def wheel_speed(self):
        return max(map(abs, self.joints.velocity))

    def call(self, kind, service, /, **fields):
        """Call a controller manager service."""
        client = self.node.create_client(kind, f'/controller_manager/{service}')
        self.assertTrue(client.wait_for_service(5), f'no service {service}')
        request = kind.Request()
        for key, value in fields.items():
            setattr(request, key, value)
        future = client.call_async(request)
        self.wait(future.done, 10, f'no answer from {service}')
        self.node.destroy_client(client)
        return future.result()

    def hardware_state(self):
        component, = self.call(ListHardwareComponents, 'list_hardware_components').component
        return component.state.label

    def test_1_cmd_vel_moves_odom(self):
        self.wait_until_ready()
        self.drive(1.0)
        begin = self.odom
        self.drive(1.5)
        end = self.odom
        dt = (end.header.stamp.sec - begin.header.stamp.sec
              + (end.header.stamp.nanosec - begin.header.stamp.nanosec) * 1e-9)
        a, b = begin.pose.pose.position, end.pose.pose.position
        self.assertAlmostEqual(math.hypot(b.x - a.x, b.y - a.y) / dt, SPEED, delta=0.02)
        self.assertAlmostEqual(end.twist.twist.linear.x, SPEED, delta=0.02)

    def test_2_silence_on_cmd_vel_stops_the_wheels(self):
        """Braking starts after cmd_timeout; the rest is the deceleration limit and inertia."""
        self.drive(1.0)
        self.assertAlmostEqual(self.wheel_speed(), WHEEL_SPEED, delta=0.5)
        braking = self.wait(lambda: self.wheel_speed() < 0.9 * WHEEL_SPEED, 2, 'no braking')
        stopped = braking + self.wait(lambda: self.wheel_speed() < 0.05, 2, 'wheels still turn')
        print(f'braking after {braking:.3f} s, stopped after {stopped:.3f} s')
        self.assertGreater(braking, 0.1)
        self.assertLess(braking, CMD_TIMEOUT + 0.1)
        self.assertLess(stopped, CMD_TIMEOUT + 0.6)

    def test_3_frozen_ros_is_stopped_by_the_mcu(self):
        """The watchdog in the MCU works when nobody in ROS can send a stop."""
        self.drive(1.0)
        before = self.joints.position[0]
        pid = control_node_pid()
        os.kill(pid, signal.SIGSTOP)
        try:
            time.sleep(1.5)
            log = LOG.read_text()
        finally:
            os.kill(pid, signal.SIGCONT)
        self.assertTrue(log.splitlines()[-1].endswith('ENABLED TIMEOUT'), log)
        self.spin(1.0)
        travelled = self.joints.position[0] - before
        print(f'the wheel turned {travelled:.2f} rad, without the watchdog at least 7.8 rad')
        self.assertLess(travelled, WHEEL_SPEED * (CMD_TIMEOUT + 0.4))
        self.drive(1.0)
        self.assertAlmostEqual(self.wheel_speed(), WHEEL_SPEED, delta=0.5)

    def test_4_estop(self):
        """E-STOP stops the wheels, odometry stays alive, release does not start the robot."""
        self.drive(1.0)
        ESTOP.touch()
        self.drive(1.0)
        self.assertLess(self.wheel_speed(), 0.05)
        stamp = self.odom.header.stamp
        self.drive(0.2)
        self.assertNotEqual(self.odom.header.stamp, stamp)
        ESTOP.unlink()
        self.drive(1.0)  # the same command is still being sent
        self.assertLess(self.wheel_speed(), 0.05)
        self.spin(1.2)
        self.drive(1.0)
        self.assertAlmostEqual(self.wheel_speed(), WHEEL_SPEED, delta=0.5)

    def test_5_lost_mcu_is_reported_and_recoverable(self, fake):
        """The plugin reports the fault, the controller manager lives on and can start again."""
        self.drive(0.5)
        fake.kill()
        fake.wait()
        self.wait(lambda: self.hardware_state() == 'unconfigured', 3, 'the fault is not reported')
        states = {c.name: c.state for c in
                  self.call(ListControllers, 'list_controllers').controller}
        self.assertEqual(states['base_controller'], 'inactive')

        again = start_fake_mcu()
        self.addCleanup(again.wait)
        self.addCleanup(again.terminate)
        self.assertTrue(self.call(SetHardwareComponentState, 'set_hardware_component_state',
                                  name='momo_real', target_state=State(label='active')).ok)
        inactive = [c.name for c in self.call(ListControllers, 'list_controllers').controller
                    if c.state == 'inactive']
        print('controllers to activate again:', inactive)
        self.assertTrue(self.call(SwitchController, 'switch_controller',
                                  activate_controllers=inactive,
                                  strictness=SwitchController.Request.STRICT).ok)
        self.drive(1.0)
        self.assertAlmostEqual(self.wheel_speed(), WHEEL_SPEED, delta=0.5)


@launch_testing.post_shutdown_test()
class TestShutdown(unittest.TestCase):
    """Processes finish cleanly."""

    def test_exit_codes(self, proc_info):
        launch_testing.asserts.assertExitCodes(proc_info)
