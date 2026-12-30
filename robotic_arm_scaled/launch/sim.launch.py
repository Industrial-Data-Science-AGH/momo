"""
Give a simulator the robot description and TF.

The simulator publishes /clock and /joint_states, everything else comes from here:
/robot_description, /tf and /tf_static. See SIM.md.
"""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution

from launch_ros.substitutions import FindPackageShare


def generate_launch_description():
    """Start tf.launch.py with settings for a simulator."""
    tf_launch = PathJoinSubstitution(
        [FindPackageShare('robotic_arm_scaled'), 'launch', 'tf.launch.py'])
    return LaunchDescription([
        DeclareLaunchArgument('with_base', default_value='true',
                              description='false = only the arm, fixed to world'),
        DeclareLaunchArgument('rviz', default_value='false', description='Start RViz'),
        IncludeLaunchDescription(tf_launch, launch_arguments={
            'with_base': LaunchConfiguration('with_base'),
            'planar_base': LaunchConfiguration('with_base'),
            'rviz': LaunchConfiguration('rviz'),
            'use_sim_time': 'true',
            'demo': 'false',
        }.items()),
    ])
