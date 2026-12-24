"""Publish TF of the scaled arm, optionally with demo joint states and RViz."""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.conditions import IfCondition
from launch.substitutions import Command, LaunchConfiguration, PathJoinSubstitution

from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue
from launch_ros.substitutions import FindPackageShare

XACRO_ARGS = {
    'arm_scale': ('0.84375', 'Arm scale, 1.0 = original'),
    'arm_drives': ('small', 'small or original'),
    'with_base': ('false', 'Put the arm on the simplified Mecanum base with LiDAR'),
    'planar_base': ('false', 'Add odom and x, y, yaw joints of the base (simulation only)'),
}
OTHER_ARGS = {
    'use_sim_time': ('false', 'Take time from /clock'),
    'demo': ('true', 'Publish demo joint states; set to false on the real robot'),
    'pose': ('sweep', 'Demo pose: sweep, zero, home or work'),
    'rviz': ('false', 'Start RViz'),
}


def generate_launch_description():
    """Start robot_state_publisher and optional helpers."""
    share = FindPackageShare('robotic_arm_scaled')
    command = ['xacro ', PathJoinSubstitution([share, 'urdf', 'robotic_arm_scaled.urdf.xacro'])]
    for name in XACRO_ARGS:
        command += [f' {name}:=', LaunchConfiguration(name)]
    description = ParameterValue(Command(command), value_type=str)
    sim_time = {'use_sim_time': ParameterValue(LaunchConfiguration('use_sim_time'),
                                               value_type=bool)}

    return LaunchDescription([
        *[DeclareLaunchArgument(k, default_value=v, description=d)
          for k, (v, d) in {**XACRO_ARGS, **OTHER_ARGS}.items()],
        Node(package='robot_state_publisher', executable='robot_state_publisher',
             parameters=[{'robot_description': description}, sim_time]),
        Node(package='robotic_arm_scaled', executable='demo_joint_states.py',
             parameters=[{'pose': LaunchConfiguration('pose')}],
             condition=IfCondition(LaunchConfiguration('demo'))),
        Node(package='rviz2', executable='rviz2',
             arguments=['-d', PathJoinSubstitution([share, 'rviz', 'arm.rviz'])],
             parameters=[sim_time],
             condition=IfCondition(LaunchConfiguration('rviz'))),
    ])
