import math
import signal

import rclpy
from rclpy.node import Node
from rclpy.signals import SignalHandlerOptions
from geometry_msgs.msg import PoseStamped, TransformStamped
from nav_msgs.msg import Path
from tf2_ros import TransformBroadcaster
from turtlesim.msg import Pose

MIN_DISTANCE = 0.01  # [m]
MAX_POINTS = 2000


class PoseToTfNode(Node):
    def __init__(self):
        super().__init__('pose_to_tf')
        self.declare_parameter('world_frame', 'world')
        self.declare_parameter('child_frame', 'turtle1')

        self.world_frame = str(self.get_parameter('world_frame').value)
        self.child_frame = str(self.get_parameter('child_frame').value)

        self.tf_broadcaster = TransformBroadcaster(self)
        self.path_pub = self.create_publisher(Path, '/turtle1/path', 10)

        self.path = Path()
        self.path.header.frame_id = self.world_frame

        self.create_timer(0.5, self.publish_path)
        self.create_subscription(Pose, '/turtle1/pose', self.pose_callback, 10)
        self.get_logger().info(f'Publikowanie TF {self.world_frame} -> {self.child_frame} oraz /turtle1/path')

    def pose_callback(self, pose: Pose):
        now = self.get_clock().now().to_msg()
        qz = math.sin(pose.theta / 2.0)
        qw = math.cos(pose.theta / 2.0)

        tf_msg = TransformStamped()
        tf_msg.header.stamp = now
        tf_msg.header.frame_id = self.world_frame
        tf_msg.child_frame_id = self.child_frame
        tf_msg.transform.translation.x = pose.x
        tf_msg.transform.translation.y = pose.y
        tf_msg.transform.translation.z = 0.0
        tf_msg.transform.rotation.z = qz
        tf_msg.transform.rotation.w = qw
        self.tf_broadcaster.sendTransform(tf_msg)

        if self.path.poses:
            last = self.path.poses[-1].pose.position
            if math.hypot(pose.x - last.x, pose.y - last.y) <= MIN_DISTANCE:
                return

        point = PoseStamped()
        point.header.stamp = now
        point.header.frame_id = self.world_frame
        point.pose.position.x = pose.x
        point.pose.position.y = pose.y
        point.pose.orientation.z = qz
        point.pose.orientation.w = qw
        self.path.poses.append(point)

        if len(self.path.poses) > MAX_POINTS:
            self.path.poses = self.path.poses[-MAX_POINTS:]

    def publish_path(self):
        if not self.path.poses:
            return
        self.path.header.stamp = self.get_clock().now().to_msg()
        self.path_pub.publish(self.path)


def main(args=None):
    rclpy.init(args=args, signal_handler_options=SignalHandlerOptions.NO)
    node = PoseToTfNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        signal.signal(signal.SIGINT, signal.SIG_IGN)
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()