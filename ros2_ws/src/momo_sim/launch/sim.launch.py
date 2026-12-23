"""MuJoCo backend included by momo_bringup for hw:=sim."""

import atexit
from pathlib import Path
from tempfile import TemporaryDirectory

from ament_index_python.packages import get_package_share_path
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, OpaqueFunction
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue

from momo_sim.scene import write_scene


def start_simulation(context):
    cameras = get_package_share_path("momo_sim") / "config/cameras.yaml"
    temporary_scene = TemporaryDirectory(prefix="momo-sim-")
    atexit.register(temporary_scene.cleanup)
    scene_file = Path(temporary_scene.name) / "scene.xml"
    write_scene(scene_file, with_arm=LaunchConfiguration("arm").perform(context) == "true")

    return [Node(
        package="mujoco_ros2_control",
        executable="ros2_control_node",
        output="screen",
        additional_env={"MUJOCO_GL": "egl"},
        parameters=[
            LaunchConfiguration("controllers_file").perform(context),
            str(cameras),
            {
                "use_sim_time": True,
                "headless": ParameterValue(LaunchConfiguration("headless"), value_type=bool),
                "mujoco_model": str(scene_file),
                "initial_keyframe": "home",
                "odom_free_joint_name": "floating_base_joint",
                "odom_topic": "/simulator/floating_base_state",
            },
        ],
    )]


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument("controllers_file", description="Path to controller parameters"),
        DeclareLaunchArgument("arm", default_value="true", description="Include the arm in MJCF"),
        DeclareLaunchArgument("headless", default_value="true",
                              description="Run without the MuJoCo viewer"),
        OpaqueFunction(function=start_simulation),
    ])
