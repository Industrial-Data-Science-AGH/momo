"""
Start Momo: robot description, hardware (mock, sim or real) and controllers.

ros2 launch momo_bringup bringup.launch.py hw:=mock|sim|real arm:=true|false rviz:=true|false
"""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription, OpaqueFunction
from launch.conditions import IfCondition
from launch.substitutions import Command, LaunchConfiguration, PathJoinSubstitution

from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue
from launch_ros.substitutions import FindPackageShare

# Passed on to the xacro, used only by hw:=real.
REAL_ARGS = {
    'port': ('/dev/ttyUSB0', 'Serial port of the base MCU (hw:=real)'),
    'baud': ('115200', 'Baud rate of the base MCU (hw:=real)'),
    'cmd_timeout': ('0.2', 'Stop after this many seconds without commands (hw:=real)'),
    'wheel_directions': ('1 1 1 1', 'Wheel signs, order FL FR RL RR (hw:=real)'),
}

# Remapped here and not on the controller manager, because in hw:=sim another package starts it.
BASE_REMAPPINGS = {
    '~/reference': '/cmd_vel',
    '~/odometry': '/odom',
    '~/tf_odometry': '/tf',
}


def spawner(controllers, extra=()):
    """Load, configure and activate controllers."""
    return Node(package='controller_manager', executable='spawner', output='screen',
                arguments=[*controllers, '--controller-manager-timeout', '60', *extra])


def launch_setup(context):
    """Build the actions once the arguments are known."""
    hw = LaunchConfiguration('hw').perform(context)
    with_arm = LaunchConfiguration('arm').perform(context) == 'true'
    share = FindPackageShare('momo_bringup')
    controllers_file = PathJoinSubstitution([share, 'config', 'controllers.yaml'])
    sim_time = {'use_sim_time': hw == 'sim'}

    command = ['xacro ', PathJoinSubstitution(
        [FindPackageShare('momo_description'), 'urdf', 'momo.urdf.xacro'])]
    for name in ('hw', 'arm', *REAL_ARGS):
        command += [f' {name}:="', LaunchConfiguration(name), '"']
    description = ParameterValue(Command(command), value_type=str)

    if hw == 'sim':
        hardware = IncludeLaunchDescription(
            PathJoinSubstitution([FindPackageShare('momo_sim'), 'launch', 'sim.launch.py']),
            launch_arguments={'controllers_file': controllers_file,
                              'headless': LaunchConfiguration('headless')}.items())
    else:
        # Takes the URDF from /robot_description.
        hardware = Node(package='controller_manager', executable='ros2_control_node',
                        output='screen', parameters=[controllers_file])

    base_ros_args = []
    for source, target in BASE_REMAPPINGS.items():
        base_ros_args += ['--controller-ros-args', f'-r {source}:={target}']
    if hw == 'real':
        # One number for the whole chain: also silence on /cmd_vel stops the base after cmd_timeout.
        timeout = float(LaunchConfiguration('cmd_timeout').perform(context))
        # With '=', otherwise the spawner takes -p for its own option.
        base_ros_args += [f'--controller-ros-args=-p reference_timeout:={timeout}']

    return [
        Node(package='robot_state_publisher', executable='robot_state_publisher',
             parameters=[{'robot_description': description}, sim_time]),
        hardware,
        spawner(['joint_state_broadcaster']
                + (['arm_controller', 'gripper_controller'] if with_arm else [])),
        spawner(['base_controller'], base_ros_args),
        Node(package='rviz2', executable='rviz2',
             arguments=['-d', PathJoinSubstitution([share, 'rviz', 'momo.rviz'])],
             parameters=[sim_time],
             condition=IfCondition(LaunchConfiguration('rviz'))),
    ]


def generate_launch_description():
    """Declare the arguments and defer the rest until they are known."""
    return LaunchDescription([
        DeclareLaunchArgument('hw', default_value='mock', choices=['mock', 'sim', 'real'],
                              description='What runs under ros2_control'),
        DeclareLaunchArgument('arm', default_value='true', choices=['true', 'false'],
                              description='Robot with the arm; hw:=real needs false for now'),
        DeclareLaunchArgument('rviz', default_value='false', choices=['true', 'false'],
                              description='Start RViz'),
        DeclareLaunchArgument('headless', default_value='false', choices=['true', 'false'],
                              description='No simulator window (hw:=sim)'),
        *[DeclareLaunchArgument(k, default_value=v, description=d)
          for k, (v, d) in REAL_ARGS.items()],
        OpaqueFunction(function=launch_setup),
    ])
