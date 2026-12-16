from launch import LaunchDescription
from launch.actions import Shutdown
from launch_ros.actions import Node


def generate_launch_description():
    return LaunchDescription([
        Node(
            package='turtlesim',
            executable='turtlesim_node',
            remappings=[('/turtle1/cmd_vel', '/cmd_vel')],
        ),
        Node(
            package='momo_teleop',
            executable='teleop_node',
            output='screen',
            on_exit=Shutdown(),
        ),
    ])
