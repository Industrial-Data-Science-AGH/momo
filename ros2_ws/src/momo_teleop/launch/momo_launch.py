"""
Launch: turtlesim + pose_to_tf + RViz2 (turtlesim demo).

NOTE: keyboard_teleop is NOT started by this launch file.
It reads keys directly from the terminal (stdin), and processes started
by `ros2 launch` have no access to the keyboard. Run it separately,
in a second terminal:
    ros2 run momo_teleop keyboard_teleop
"""

import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.conditions import IfCondition
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    """Build the launch description: arguments and nodes to start."""
    # Path to the installed RViz config:
    # install/momo_teleop/share/momo_teleop/rviz/momo.rviz
    rviz_config = os.path.join(
        get_package_share_directory('momo_teleop'), 'rviz', 'momo.rviz')

    # use_rviz argument: `ros2 launch momo_teleop momo_launch.py use_rviz:=false`
    # starts everything without the RViz window
    use_rviz = LaunchConfiguration('use_rviz')
    use_rviz_arg = DeclareLaunchArgument(
        'use_rviz',
        default_value='true',
        description='Whether to start RViz2 (true/false)')

    # Turtle simulator. By default it listens on /turtle1/cmd_vel, while our
    # teleop publishes on /cmd_vel - the remap routes that topic to /cmd_vel.
    turtlesim = Node(
        package='turtlesim',
        executable='turtlesim_node',
        name='turtlesim',
        remappings=[('/turtle1/cmd_vel', '/cmd_vel')],
    )

    # Our node: turtle pose -> TF world->turtle1 + path /turtle1/path
    pose_to_tf = Node(
        package='momo_teleop',
        executable='pose_to_tf',
        name='pose_to_tf',
        output='screen',
    )

    # RViz2 with our config; starts only when use_rviz == true
    rviz = Node(
        package='rviz2',
        executable='rviz2',
        name='rviz2',
        arguments=['-d', rviz_config],
        condition=IfCondition(use_rviz),
    )

    return LaunchDescription([
        use_rviz_arg,
        turtlesim,
        pose_to_tf,
        rviz,
    ])
