"""Check the generated URDF against the interface agreed for the whole stack."""

from pathlib import Path
import xml.etree.ElementTree as ET

import pytest
import xacro
import yaml

ROOT = Path(__file__).parents[1]
WHEELS = [f'{a}_{b}_wheel_joint' for a in ('front', 'rear') for b in ('left', 'right')]
ARM = [f'arm_joint{i}' for i in range(1, 7)] + ['gripper_joint']
BASE = yaml.safe_load((ROOT / 'config/base.yaml').read_text())
VALID = [('mock', True), ('mock', False), ('sim', True), ('sim', False), ('real', False)]


def urdf(**args):
    """Expand the xacro and return its root element."""
    mappings = {k: str(v).lower() if isinstance(v, bool) else v for k, v in args.items()}
    doc = xacro.process_file(str(ROOT / 'urdf/momo.urdf.xacro'), mappings=mappings)
    return ET.fromstring(doc.toxml())


@pytest.mark.parametrize('hw,arm', VALID)
def test_joints_and_interfaces(hw, arm):
    """Every hw mode exposes the same joints with the same interfaces."""
    control = urdf(hw=hw, arm=arm).findall('ros2_control')
    assert len(control) == 1
    joints = {j.get('name'): j for j in control[0].findall('joint')}
    assert list(joints) == WHEELS + (ARM if arm else [])
    for name, joint in joints.items():
        command = 'velocity' if name in WHEELS else 'position'
        assert [c.get('name') for c in joint.findall('command_interface')] == [command]
        assert [s.get('name') for s in joint.findall('state_interface')] == ['position', 'velocity']


@pytest.mark.parametrize('hw,plugin', [
    ('mock', 'mock_components/GenericSystem'),
    ('sim', 'mujoco_ros2_control/MujocoSystemInterface'),
    ('real', 'momo_hardware/MomoBaseSystem'),
])
def test_plugin(hw, plugin):
    """The hw argument selects the hardware plugin."""
    assert urdf(hw=hw, arm=False).findtext('ros2_control/hardware/plugin') == plugin


def test_real_parameters():
    """Serial port settings and wheel directions reach the real plugin."""
    control = urdf(hw='real', arm=False, port='/dev/ttyTEST', baud='57600',
                   cmd_timeout='0.3', wheel_directions='1 -1 1 -1').find('ros2_control')
    params = {p.get('name'): p.text for p in control.findall('hardware/param')}
    assert params == {'port': '/dev/ttyTEST', 'baud': '57600', 'cmd_timeout': '0.3'}
    assert [j.findtext('param') for j in control.findall('joint')] == ['1', '-1', '1', '-1']


@pytest.mark.parametrize('args', [{'hw': 'real', 'arm': True}, {'hw': 'typo'}])
def test_unsupported_combinations_fail(args):
    """A wrong mode stops with an error instead of starting something else."""
    with pytest.raises(xacro.XacroException):
        urdf(**args)


@pytest.mark.parametrize('hw,arm', VALID)
def test_link_tree(hw, arm):
    """All links form one tree rooted at base_footprint."""
    robot = urdf(hw=hw, arm=arm)
    links = {link.get('name') for link in robot.findall('link')}
    parent = {j.find('child').get('link'): j.find('parent').get('link')
              for j in robot.findall('joint')}
    assert links - set(parent) == {'base_footprint'}
    assert set(parent.values()) <= links
    assert ('arm_tcp' in links) == arm


def test_base_matches_measurements():
    """Wheel positions, radius, length and mass come out as measured."""
    robot = urdf(hw='mock', arm=False)
    joints = {j.get('name'): j for j in robot.findall('joint')}
    for name in WHEELS:
        x, y, z = map(float, joints[name].find('origin').get('xyz').split())
        assert x == pytest.approx(0.1745 if 'front' in name else -0.1745)
        assert y == pytest.approx(0.223 / 2 if 'left' in name else -0.223 / 2)
        assert z == 0
    links = {link.get('name'): link for link in robot.findall('link')}
    cylinder = links['front_left_wheel'].find('collision/geometry/cylinder')
    assert float(cylinder.get('radius')) == pytest.approx(0.077 / 2)
    lower_box = links['base_link'].find('collision/geometry/box')
    assert float(lower_box.get('size').split()[0]) == pytest.approx(0.349 + 0.103 + 0.108)
    names = ['base_link'] + [w.removesuffix('_joint') for w in WHEELS]
    mass = sum(float(links[n].find('inertial/mass').get('value')) for n in names)
    assert mass == pytest.approx(BASE['total_mass'])


def test_initial_pose_within_limits():
    """The start pose does not violate joint limits."""
    robot = urdf(hw='mock', arm=True)
    limits = {j.get('name'): j.find('limit') for j in robot.findall('joint')}
    joints = {j.get('name'): j for j in robot.findall('ros2_control/joint')}
    for name in ARM:
        initial = float(joints[name].findtext('state_interface/param'))
        assert float(limits[name].get('lower')) <= initial <= float(limits[name].get('upper'))


def test_broken_on_purpose():
    assert False
