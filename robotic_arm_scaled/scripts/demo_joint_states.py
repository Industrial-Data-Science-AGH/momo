#!/usr/bin/env python3
"""Publish demo joint states, so that TF of the scaled arm can be viewed without hardware."""

import math

import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from sensor_msgs.msg import JointState

JOINTS = [f'arm_joint{i}' for i in range(1, 7)] + ['gripper_joint']
WHEELS = [f'{a}_{b}_wheel_joint' for a in ('front', 'rear') for b in ('left', 'right')]
# Degrees, same convention as in the STM32 firmware.
POSES = {
    'zero': [0, 10, 0, 0, 0, 0, 0],
    'home': [-90, 135, -168, 0, 90, 0, 0],
    'work': [-10, 62, -100, 0, -40, 0, 20],
}


class DemoJointStates(Node):
    """Publish a fixed pose, or sweep smoothly between home and work."""

    def __init__(self):
        """Read the pose parameter and start the timer."""
        super().__init__('demo_joint_states')
        self.pose = self.declare_parameter('pose', 'sweep').value
        if self.pose != 'sweep' and self.pose not in POSES:
            raise ValueError(f'pose must be sweep or one of {sorted(POSES)}')
        self.pub = self.create_publisher(JointState, 'joint_states', 10)
        self.start = self.get_clock().now()
        self.create_timer(1 / 30, self.tick)

    def tick(self):
        """Publish one joint state."""
        now = self.get_clock().now()
        if self.pose == 'sweep':
            k = 0.5 - 0.5 * math.cos((now - self.start).nanoseconds * 1e-9 * 0.6)
            degrees = [a + (b - a) * k for a, b in zip(POSES['home'], POSES['work'])]
        else:
            degrees = POSES[self.pose]
        msg = JointState()
        msg.header.stamp = now.to_msg()
        msg.name = JOINTS + WHEELS
        msg.position = [math.radians(d) for d in degrees] + [0.0] * len(WHEELS)
        self.pub.publish(msg)


def main():
    """Run the node until Ctrl+C."""
    rclpy.init()
    try:
        rclpy.spin(DemoJointStates())
    except (KeyboardInterrupt, ExternalShutdownException):
        pass


if __name__ == '__main__':
    main()
