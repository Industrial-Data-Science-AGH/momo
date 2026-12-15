"""keyboard_teleop node: drive the robot from the keyboard via the /cmd_vel topic."""

import select
import signal
import sys
import termios
import tty

from geometry_msgs.msg import Twist
import rclpy
from rclpy.node import Node
from rclpy.signals import SignalHandlerOptions

INSTRUCTIONS = """
Keyboard teleop (publishing Twist on /cmd_vel at 10 Hz)
-------------------------------------------------------------
  W / S   : drive forward / backward     (linear.x  = +/- linear_speed)
  A / D   : turn left / right            (angular.z = +/- angular_speed)
  Q / E   : strafe left / right          (linear.y  = +/- linear_speed)
  space   : STOP (everything to 0)
  Ctrl+C  : quit (sends a zero Twist)
"""


class KeyboardTeleop(Node):
    """Node that publishes the current velocity command every 100 ms."""

    def __init__(self):
        super().__init__('keyboard_teleop')

        # ROS parameters - can be overridden at startup:
        #   ros2 run momo_teleop keyboard_teleop --ros-args -p linear_speed:=1.0
        self.declare_parameter('linear_speed', 2.0)
        self.declare_parameter('angular_speed', 2.0)

        # Twist publisher on the /cmd_vel topic (queue depth 10)
        self.publisher = self.create_publisher(Twist, '/cmd_vel', 10)

        # Current command - an empty Twist has all fields set to 0
        self.twist = Twist()

        # 10 Hz timer: every 0.1 s send the current command, even if
        # no key was pressed (the robot gets a steady stream of commands)
        self.timer = self.create_timer(0.1, self.publish_twist)

    def publish_twist(self):
        """Send the current command on /cmd_vel (called by the timer)."""
        self.publisher.publish(self.twist)

    def handle_key(self, key):
        """
        Update the command based on the pressed key.

        Each key press SETS one velocity component (it does not add to it);
        the other components stay unchanged.
        """
        # Parameters are read on every key press, so changing them at
        # runtime also works: ros2 param set /keyboard_teleop linear_speed 1.0
        lin = self.get_parameter('linear_speed').value
        ang = self.get_parameter('angular_speed').value

        key = key.lower()  # so it also works with Caps Lock on
        if key == 'w':
            self.twist.linear.x = lin
        elif key == 's':
            self.twist.linear.x = -lin
        elif key == 'a':
            self.twist.angular.z = ang
        elif key == 'd':
            self.twist.angular.z = -ang
        elif key == 'q':
            self.twist.linear.y = lin
        elif key == 'e':
            self.twist.linear.y = -lin
        elif key == ' ':
            self.twist = Twist()  # new, zero Twist = STOP
        else:
            return  # ignore other keys

        self.get_logger().info(
            f'linear.x={self.twist.linear.x:.1f} '
            f'linear.y={self.twist.linear.y:.1f} '
            f'angular.z={self.twist.angular.z:.1f}')


def read_key(timeout):
    """
    Return a single character from the keyboard, or None if nothing was pressed.

    select() waits at most `timeout` seconds, so the main loop does not
    block and ROS keeps servicing the timer.
    """
    ready, _, _ = select.select([sys.stdin], [], [], timeout)
    if ready:
        return sys.stdin.read(1)
    return None


def main(args=None):
    """Start the node and the keyboard reading loop."""
    # Disable rclpy's Ctrl+C handling. If rclpy took it over, it would
    # shut ROS down immediately and we could no longer send a zero Twist.
    # This way Ctrl+C raises a plain Python KeyboardInterrupt.
    rclpy.init(args=args, signal_handler_options=SignalHandlerOptions.NO)
    node = KeyboardTeleop()

    if not sys.stdin.isatty():
        node.get_logger().error('Run this node in a regular terminal (keyboard required).')
        node.destroy_node()
        rclpy.shutdown()
        return

    # Save the terminal settings so they can be restored at the end
    old_settings = termios.tcgetattr(sys.stdin)
    print(INSTRUCTIONS)

    try:
        # cbreak mode: characters arrive immediately (no Enter needed) and
        # are not echoed to the screen, while Ctrl+C still works
        tty.setcbreak(sys.stdin.fileno())

        while rclpy.ok():
            key = read_key(timeout=0.05)
            if key is not None:
                node.handle_key(key)
            # Give ROS a moment to service callbacks (here: the 10 Hz timer)
            rclpy.spin_once(node, timeout_sec=0.05)
    except KeyboardInterrupt:
        pass  # Ctrl+C - normal exit
    finally:
        # This block ALWAYS runs, also after an error.
        # 0) ignore further Ctrl+C so it cannot interrupt the cleanup
        signal.signal(signal.SIGINT, signal.SIG_IGN)
        # 1) stop the robot with a zero Twist
        node.publisher.publish(Twist())
        # 2) restore the normal terminal mode
        termios.tcsetattr(sys.stdin, termios.TCSADRAIN, old_settings)
        # 3) clean up ROS
        node.destroy_node()
        rclpy.shutdown()
        print('Robot stopped, exiting.')


if __name__ == '__main__':
    main()
