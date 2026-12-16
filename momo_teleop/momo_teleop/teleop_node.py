import select
import termios
import tty

import rclpy
from geometry_msgs.msg import Twist

SPEED = 1.5
TURN = 1.5

# key: (linear.x, angular.z)
KEYS = {
    b'w': (SPEED, 0.0),
    b's': (-SPEED, 0.0),
    b'a': (0.0, TURN),
    b'd': (0.0, -TURN),
    b'x': (0.0, 0.0),
}

HELP = 'W/S: forward/backward  A/D: rotate left/right  X: stop  Q: quit'


def read_key(terminal):
    ready, _, _ = select.select([terminal], [], [], 0.1)
    return terminal.read(1).lower() if ready else b''


def main():
    rclpy.init()
    node = rclpy.create_node('momo_teleop')
    publisher = node.create_publisher(Twist, '/cmd_vel', 10)
    twist = Twist()

    # /dev/tty instead of stdin, because ros2 launch does not forward stdin.
    with open('/dev/tty', 'rb', buffering=0) as terminal:
        settings = termios.tcgetattr(terminal)
        tty.setcbreak(terminal)
        print(HELP, flush=True)
        try:
            while rclpy.ok():
                key = read_key(terminal)
                if key == b'q':
                    twist = Twist()
                elif key in KEYS:
                    twist.linear.x, twist.angular.z = KEYS[key]
                publisher.publish(twist)
                if key == b'q':
                    break
        except KeyboardInterrupt:
            pass
        finally:
            termios.tcsetattr(terminal, termios.TCSADRAIN, settings)

    rclpy.try_shutdown()


if __name__ == '__main__':
    main()
