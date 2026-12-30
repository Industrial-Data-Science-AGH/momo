"""Check that controllers.yaml agrees with the URDF, without starting ROS."""

from pathlib import Path
import xml.etree.ElementTree as ET

from ament_index_python.packages import get_package_share_directory
import pytest
import xacro
import yaml

CONFIG = yaml.safe_load((Path(__file__).parents[1] / 'config/controllers.yaml').read_text())
BASE = CONFIG['base_controller']['ros__parameters']


@pytest.fixture(scope='module')
def robot():
    """Return the URDF root."""
    path = Path(get_package_share_directory('momo_description')) / 'urdf/momo.urdf.xacro'
    return ET.fromstring(xacro.process_file(str(path)).toxml())


def test_wheel_geometry(robot):
    """The controller uses the radius and wheel positions from the URDF."""
    wheel = robot.find("link[@name='front_left_wheel']/collision/geometry/cylinder")
    kinematics = BASE['kinematics']
    assert kinematics['wheels_radius'] == pytest.approx(float(wheel.get('radius')))
    for corner in ('front_left', 'front_right', 'rear_left', 'rear_right'):
        name = BASE[f'{corner}_wheel_command_joint_name']
        assert name == f'{corner}_wheel_joint'
        x, y, _ = map(float, robot.find(f"joint[@name='{name}']/origin").get('xyz').split())
        assert kinematics['sum_of_robot_center_projection_on_X_Y_axis'] == pytest.approx(
            abs(x) + abs(y))


def test_single_axis_limits_fit_wheel_speed(robot):
    """Full speed on any single axis does not exceed the wheel velocity limit."""
    limit = float(robot.find("joint[@name='front_left_wheel_joint']/limit").get('velocity'))
    radius = BASE['kinematics']['wheels_radius']
    lever = BASE['kinematics']['sum_of_robot_center_projection_on_X_Y_axis']
    assert BASE['linear']['x']['max_velocity'] / radius <= limit
    assert BASE['linear']['y']['max_velocity'] / radius <= limit
    assert BASE['angular']['z']['max_velocity'] * lever / radius <= limit


def test_every_position_joint_has_a_controller(robot):
    """Arm and gripper controllers cover all position joints exactly once."""
    controlled = [j for c in ('arm_controller', 'gripper_controller')
                  for j in CONFIG[c]['ros__parameters']['joints']]
    in_urdf = [j.get('name') for j in robot.findall('ros2_control/joint')
               if j.find("command_interface[@name='position']") is not None]
    assert controlled == in_urdf
