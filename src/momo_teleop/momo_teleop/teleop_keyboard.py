import rclpy
from geometry_msgs.msg import Twist


import sys, select, termios, tty   #using for keyboard input


KEY_BINDINGS = {'w': (1.0, 0.0), 's': (-1.0, 0.0), 'a': (0.0, 1.0), 'd': (0.0, -1.0)}
LINEAR_SPEED = 0.8  
ANGULAR_SPEED = 0.8  

def get_key(settings, timeout):
    tty.setraw(sys.stdin.fileno())
    rlist, _, _ = select.select([sys.stdin], [], [], timeout)
    key = sys.stdin.read(1) if rlist else ''
    termios.tcsetattr(sys.stdin, termios.TCSADRAIN, settings)
    return key

def main():
    settings = termios.tcgetattr(sys.stdin)
    rclpy.init()
    node = rclpy.create_node('teleop_keyboard')
    publisher = node.create_publisher(Twist, 'cmd_vel', 10)
    print("Use WASD keys to move the robot. Press 'q' or Ctrl+C to quit.")

    try:
        while rclpy.ok():
            key = get_key(settings, 0.1)
            if key in ('q', '\x03'): 
                break
            linear, angular = KEY_BINDINGS.get(key, (0.0, 0.0))
            msg = Twist()
            msg.linear.x = linear * LINEAR_SPEED
            msg.angular.z = angular * ANGULAR_SPEED
            publisher.publish(msg)
    finally:
        publisher.publish(Twist())  
        termios.tcsetattr(sys.stdin, termios.TCSADRAIN, settings)
        node.destroy_node()
        rclpy.shutdown()

if __name__ == '__main__':
    main()