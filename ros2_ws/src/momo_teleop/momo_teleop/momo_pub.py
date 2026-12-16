import select
import signal
import sys
import termios
import tty

import rclpy
from rclpy.node import Node
from rclpy.signals import SignalHandlerOptions
from geometry_msgs.msg import Twist

HELP_MSG = """
Sterowanie momo_teleop:

   Q    W    E
   A    S    D

W / S  : przód / tył (linear.x)
A / D  : obrót lewo / prawo (angular.z)
Q / E  : bokiem lewo / prawo (linear.y - mecanum)
Spacja : STOP (zeruje wszystkie osie)
Ctrl+C : wyjście
"""


class MomoTeleopNode(Node):
    def __init__(self):
        super().__init__('momo_teleop')
        self.declare_parameter('linear_speed', 2.0)
        self.declare_parameter('angular_speed', 2.0)

        self.publisher_ = self.create_publisher(Twist, '/cmd_vel', 10)
        self.twist = Twist()
        self.timer = self.create_timer(0.1, self.publish_twist)

    def publish_twist(self):
        self.publisher_.publish(self.twist)

    def update_from_key(self, key: str):
        lin = float(self.get_parameter('linear_speed').value)
        ang = float(self.get_parameter('angular_speed').value)
        key = key.lower()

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
            self.twist = Twist()
        else:
            return

        self.get_logger().info(
            f'x={self.twist.linear.x:.1f}, y={self.twist.linear.y:.1f}, z={self.twist.angular.z:.1f}'
        )


def read_key(timeout: float = 0.05):
    rlist, _, _ = select.select([sys.stdin], [], [], timeout)
    if rlist:
        return sys.stdin.read(1)
    return None


def main(args=None):
    rclpy.init(args=args, signal_handler_options=SignalHandlerOptions.NO)
    node = MomoTeleopNode()

    if not sys.stdin.isatty():
        node.get_logger().error('Uruchom ten node w zwykłym terminalu (wymagana klawiatura).')
        node.destroy_node()
        rclpy.shutdown()
        return

    old_settings = termios.tcgetattr(sys.stdin)
    print(HELP_MSG)

    try:
        tty.setcbreak(sys.stdin.fileno())
        while rclpy.ok():
            key = read_key(timeout=0.05)
            if key is not None:
                node.update_from_key(key)
            rclpy.spin_once(node, timeout_sec=0.05)
    except KeyboardInterrupt:
        pass
    finally:
        signal.signal(signal.SIGINT, signal.SIG_IGN)
        node.publisher_.publish(Twist())
        termios.tcsetattr(sys.stdin, termios.TCSADRAIN, old_settings)
        node.destroy_node()
        rclpy.shutdown()
        print('\nZatrzymano robota, zamykanie.')


if __name__ == '__main__':
    main()