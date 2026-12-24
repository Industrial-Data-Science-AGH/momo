#!/usr/bin/env python3
"""Check forward motion and stopping through the public ROS topics."""

import argparse
import time

import rclpy
from geometry_msgs.msg import TwistStamped
from nav_msgs.msg import Odometry
from rclpy.parameter import Parameter


def check_drive(node):
    odom = None

    def receive_odom(message):
        nonlocal odom
        odom = message

    node.create_subscription(Odometry, "/odom", receive_odom, 10)
    publisher = node.create_publisher(TwistStamped, "/cmd_vel", 10)
    clock = node.get_clock()

    deadline = time.monotonic() + 30.0
    while (
        odom is None
        or not publisher.get_subscription_count()
        or not clock.now().nanoseconds
    ):
        if time.monotonic() >= deadline:
            raise RuntimeError(
                "Timed out waiting for /odom, /cmd_vel and the ROS clock"
            )
        rclpy.spin_once(node, timeout_sec=0.1)

    start_x = odom.pose.pose.position.x
    command = TwistStamped()
    command.header.frame_id = "base_footprint"
    command.twist.linear.x = 0.14
    start_time = clock.now()
    deadline = time.monotonic() + 20.0
    while (clock.now() - start_time).nanoseconds < 2_000_000_000:
        if time.monotonic() >= deadline:
            raise RuntimeError("Timed out during the drive")
        command.header.stamp = clock.now().to_msg()
        publisher.publish(command)
        rclpy.spin_once(node, timeout_sec=0.04)
        time.sleep(0.04)

    speed = odom.twist.twist.linear.x
    distance = odom.pose.pose.position.x - start_x
    deadline = time.monotonic() + 10.0
    while abs(odom.twist.twist.linear.x) > 0.01:
        if time.monotonic() >= deadline:
            raise RuntimeError(
                "Odometry did not report a stop after /cmd_vel went silent"
            )
        rclpy.spin_once(node, timeout_sec=0.1)

    print(
        f"/odom: dx={distance:.3f} m, vx={speed:.3f} m/s, "
        f"vx_after_timeout={odom.twist.twist.linear.x:.3f} m/s"
    )
    if distance < 0.10 or abs(speed - command.twist.linear.x) > 0.04:
        raise RuntimeError("Odometry did not match the forward command")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--sim-time", action="store_true", help="Stamp commands with /clock"
    )
    args = parser.parse_args()

    rclpy.init()
    node = rclpy.create_node(
        "momo_drive_check",
        parameter_overrides=[Parameter("use_sim_time", value=args.sim_time)],
    )
    try:
        check_drive(node)
    finally:
        node.destroy_node()
        rclpy.try_shutdown()
