"""pose_to_tf node: convert the turtle pose into a TF transform and a Path."""

import math
import signal

from geometry_msgs.msg import PoseStamped, TransformStamped
from nav_msgs.msg import Path
import rclpy
from rclpy.node import Node
from rclpy.signals import SignalHandlerOptions
from tf2_ros import TransformBroadcaster
from turtlesim.msg import Pose

# Add a new path point only after the turtle has moved more than 1 cm
MIN_DISTANCE = 0.01  # [m]
# Path point limit, so the message does not grow forever
MAX_POINTS = 2000


class PoseToTf(Node):
    """Subscribe to /turtle1/pose, publish TF world -> turtle1 and /turtle1/path."""

    def __init__(self):
        super().__init__('pose_to_tf')

        # Frame names as parameters (defaults: world and turtle1)
        self.declare_parameter('world_frame', 'world')
        self.declare_parameter('child_frame', 'turtle1')
        self.world_frame = self.get_parameter('world_frame').value
        self.child_frame = self.get_parameter('child_frame').value

        # The broadcaster sends transforms on the /tf topic
        self.tf_broadcaster = TransformBroadcaster(self)

        # Path (pose history) publisher for RViz
        self.path_pub = self.create_publisher(Path, '/turtle1/path', 10)
        self.path = Path()
        self.path.header.frame_id = self.world_frame

        # The path is published ONLY from a 2 Hz timer, not in the pose callback.
        # Path holds the whole history (up to 2000 points), so sending it
        # ~60 times per second flooded the topic and the bags (120 MB per 30 s).
        # 2 Hz is enough for a smooth RViz preview, and because the timer
        # also runs while the turtle stands still, a later-started RViz sees it too.
        self.create_timer(0.5, self.publish_path)

        # Turtle pose subscription - turtlesim publishes it about 60 times per second
        self.create_subscription(Pose, '/turtle1/pose', self.pose_callback, 10)

        self.get_logger().info(
            f'Publishing TF {self.world_frame} -> {self.child_frame} '
            f'and Path on /turtle1/path')

    def pose_callback(self, pose):
        """Handle a new pose: send TF and maybe append a path point (no publishing)."""
        # Shared timestamp for TF and the path = current node time
        now = self.get_clock().now().to_msg()

        # Rotation about the Z axis by angle theta, as a quaternion:
        #   q = (x, y, z, w) = (0, 0, sin(theta/2), cos(theta/2))
        # Turtlesim is planar (2D), so we only rotate about Z.
        qz = math.sin(pose.theta / 2.0)
        qw = math.cos(pose.theta / 2.0)

        # --- 1) Transform world -> turtle1 ---
        t = TransformStamped()
        t.header.stamp = now
        t.header.frame_id = self.world_frame   # parent frame
        t.child_frame_id = self.child_frame    # child frame (the turtle)
        t.transform.translation.x = pose.x
        t.transform.translation.y = pose.y
        t.transform.translation.z = 0.0
        t.transform.rotation.x = 0.0
        t.transform.rotation.y = 0.0
        t.transform.rotation.z = qz
        t.transform.rotation.w = qw
        self.tf_broadcaster.sendTransform(t)

        # --- 2) Path: append a point only after moving > 1 cm ---
        if self.path.poses:
            last = self.path.poses[-1].pose.position
            # math.hypot(dx, dy) = straight-line distance
            if math.hypot(pose.x - last.x, pose.y - last.y) <= MIN_DISTANCE:
                return  # the turtle is standing still - append nothing

        point = PoseStamped()
        point.header.stamp = now
        point.header.frame_id = self.world_frame
        point.pose.position.x = pose.x
        point.pose.position.y = pose.y
        point.pose.orientation.z = qz
        point.pose.orientation.w = qw
        self.path.poses.append(point)

        # Drop the oldest points if there are too many
        if len(self.path.poses) > MAX_POINTS:
            self.path.poses = self.path.poses[-MAX_POINTS:]
        # No publishing here - the 2 Hz timer does it (publish_path)

    def publish_path(self):
        """Send the whole path so far (if it has any points yet)."""
        if not self.path.poses:
            return
        self.path.header.stamp = self.get_clock().now().to_msg()
        self.path_pub.publish(self.path)


def main(args=None):
    """Start the pose_to_tf node."""
    # Ctrl+C is handled by Python (KeyboardInterrupt), not by rclpy - same
    # as in keyboard_teleop, which makes shutdown predictable
    rclpy.init(args=args, signal_handler_options=SignalHandlerOptions.NO)
    node = PoseToTf()
    try:
        rclpy.spin(node)  # wait for messages and run callbacks
    except KeyboardInterrupt:
        pass  # Ctrl+C - normal exit
    finally:
        # On Ctrl+C under `ros2 launch` the node receives SIGINT twice
        # (from the terminal and from launch). The second one would interrupt
        # the cleanup, so from now on further Ctrl+C is ignored.
        signal.signal(signal.SIGINT, signal.SIG_IGN)
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
