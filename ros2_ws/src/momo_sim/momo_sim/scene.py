"""Generate the Momo MJCF from the same xacro used by the ROS bringup."""

import argparse
from math import cos, sin, sqrt, tau
from pathlib import Path
import xml.etree.ElementTree as ET

from ament_index_python.packages import get_package_share_path
import xacro


ROLLER_COUNT = 12
ROLLER_MASS = 0.005
WHEEL_HAND = {
    "front_left_wheel": -1, "front_right_wheel": 1,
    "rear_left_wheel": 1, "rear_right_wheel": -1,
}
# Position gains adapted from sim/build_scene.py. Torque limits come from the URDF.
ARM_GAINS = {
    "arm_joint1": (60, 6), "arm_joint2": (200, 16), "arm_joint3": (80, 8),
    "arm_joint4": (12, 1.2), "arm_joint5": (30, 3), "arm_joint6": (20, 2),
    "gripper_joint": (30, 2.5),
}


def numbers(*values):
    return " ".join(f"{value:.12g}" for value in values)


def origin(element):
    tag = element.find("origin")
    if tag is None:
        return {}
    return {"pos": tag.get("xyz", "0 0 0"), "euler": tag.get("rpy", "0 0 0")}


def add_roller_mesh(asset, wheel_radius, wheel_width, orbit):
    # Approximate the wheel's cylindrical envelope with a convex barrel.
    # The local Z axis is the roller axle and local X points away from the hub.
    vertices = []
    for section in (-1, -0.75, -0.375, 0, 0.375, 0.75, 1):
        z = section * wheel_width * (0.016 / 0.037)
        radius = sqrt(wheel_radius**2 - z**2 / 2) - orbit
        if abs(section) == 1:
            radius *= 0.72
        for side in range(16):
            angle = tau * side / 16
            vertices.extend((radius * cos(angle), radius * sin(angle), z))
    ET.SubElement(asset, "mesh", name="roller", vertex=numbers(*vertices))


def add_wheel(base, actuators, joint, link, radius, orbit):
    name = link.attrib["name"]
    hand = WHEEL_HAND[name]
    wheel = ET.SubElement(base, "body", name=name, **origin(joint))
    joint_name = joint.attrib["name"]
    limits = joint.find("limit").attrib
    wheel_mass = float(link.find("inertial/mass").attrib["value"])
    wheel_width = float(link.find("visual/geometry/cylinder").attrib["length"])
    ET.SubElement(wheel, "joint", name=joint_name, type="hinge",
                  axis=joint.find("axis").attrib["xyz"], damping="0.001", armature="0.00005")
    ET.SubElement(wheel, "geom", type="cylinder", size=numbers(radius * (0.026 / 0.0385),
                                                              wheel_width / 2),
                  xyaxes="1 0 0 0 0 -1", mass=str(wheel_mass - ROLLER_COUNT * ROLLER_MASS),
                  rgba="0.91 0.65 0.09 1", contype="0", conaffinity="0")
    ET.SubElement(actuators, "velocity", name=joint_name, joint=joint_name, kv="1",
                  ctrlrange=f"-{limits['velocity']} {limits['velocity']}",
                  forcerange=f"-{limits['effort']} {limits['effort']}")
    for index in range(ROLLER_COUNT):
        phase = tau * index / ROLLER_COUNT
        c, s = cos(phase), sin(phase)
        radial = (s, 0, -c)
        # At phase zero the roller can roll across its axle and transfers
        # traction along (1, hand, 0). The four traction lines make an X.
        roller = ET.SubElement(
            wheel, "body", name=f"{name}_roller_{index:02}",
            pos=numbers(*(orbit * value for value in radial)),
            xyaxes=numbers(*radial, -hand * c, 1, -hand * s),
        )
        ET.SubElement(roller, "joint", type="hinge",
                      name=f"{name}_roller_{index:02}_joint", axis="0 0 1",
                      damping="0.000001", armature="0.00000005")
        ET.SubElement(roller, "geom", type="mesh", mesh="roller", mass=str(ROLLER_MASS),
                      rgba="0.11 0.12 0.14 1", contype="2", conaffinity="1",
                      friction="1.25 0.001 0.0001", condim="3", priority="1")


def add_link_geometry(body, link, asset, colors):
    name = link.attrib["name"]
    inertial = link.find("inertial")
    if inertial is not None:
        inertia = inertial.find("inertia").attrib
        frame = origin(inertial)
        # The source tensors are already in the link frame. MJCF diagonalizes
        # fullinertia and does not take a separate orientation.
        if any(map(float, frame.get("euler", "0 0 0").split())):
            raise ValueError(f"{name}: rotated inertia is unsupported")
        ET.SubElement(body, "inertial", pos=frame.get("pos", "0 0 0"),
                      mass=inertial.find("mass").attrib["value"],
                      fullinertia=" ".join(inertia[i] for i in (
                          "ixx", "iyy", "izz", "ixy", "ixz", "iyz"
                      )))
    for kind in ("visual", "collision"):
        for index, shape in enumerate(link.findall(kind)):
            geometry, = shape.find("geometry")
            geom_name = f"{name}_{kind}_{index}"
            if geometry.tag == "mesh":
                ET.SubElement(asset, "mesh", name=geom_name, file=geometry.attrib["filename"],
                              scale=geometry.get("scale", "1 1 1"))
                geometry_attrs = {"mesh": geom_name}
            elif geometry.tag == "box":
                geometry_attrs = {"size": numbers(*(float(v) / 2 for v in
                                                    geometry.attrib["size"].split()))}
            elif geometry.tag == "cylinder":
                geometry_attrs = {"size": numbers(float(geometry.attrib["radius"]),
                                                   float(geometry.attrib["length"]) / 2)}
            else:
                raise ValueError(f"{name}: unsupported geometry {geometry.tag}")
            properties = (
                {"rgba": colors[shape.find("material").attrib["name"]],
                 "contype": "0", "conaffinity": "0", "group": "2"}
                if kind == "visual" else
                {"contype": "4", "conaffinity": "1", "group": "3",
                 "rgba": "0 0 0 0", "condim": "4", "friction": "1.5 0.02 0.005"}
            )
            ET.SubElement(body, "geom", name=geom_name, type=geometry.tag,
                          **geometry_attrs, **origin(shape), **properties)


def add_arm_joint(body, joint, actuators, equality, home):
    name = joint.attrib["name"]
    limits = joint.find("limit").attrib
    dynamics = joint.find("dynamics")
    limit_range = f"{limits['lower']} {limits['upper']}"
    hinge = ET.SubElement(body, "joint", type="hinge", name=name, range=limit_range,
                          axis=joint.find("axis").attrib["xyz"])
    if dynamics is not None:
        hinge.set("damping", dynamics.attrib["damping"])
        hinge.set("frictionloss", dynamics.attrib["friction"])
    mimic = joint.find("mimic")
    if mimic is None:
        kp, kv = ARM_GAINS[name]
        ET.SubElement(actuators, "position", joint=name, name=name,
                      kp=str(kp), kv=str(kv), ctrlrange=limit_range,
                      forcerange=f"-{limits['effort']} {limits['effort']}")
    else:
        source = mimic.attrib["joint"]
        offset = float(mimic.get("offset", "0"))
        multiplier = float(mimic.get("multiplier", "1"))
        ET.SubElement(equality, "joint", joint1=name, joint2=source,
                      polycoef=numbers(offset, multiplier, 0, 0, 0), solref="0.005 1")
        home[name] = offset + multiplier * home[source]


def add_robot(root, urdf):
    links = {link.attrib["name"]: link for link in urdf.findall("link")}
    colors = {mat.attrib["name"]: mat.find("color").attrib["rgba"]
              for mat in urdf.findall("material")}
    children = {}
    for joint in urdf.findall("joint"):
        children.setdefault(joint.find("parent").attrib["link"], []).append(joint)
    home = {
        joint.attrib["name"]: float(joint.findtext(
            "state_interface[@name='position']/param[@name='initial_value']", default="0"
        ))
        for joint in urdf.findall("ros2_control/joint")
    }

    base_joint, = children["base_footprint"]
    radius = float(base_joint.find("origin").attrib["xyz"].split()[2])
    wheel_width = float(links["front_left_wheel"].find("visual/geometry/cylinder").attrib["length"])
    orbit = radius * (0.031 / 0.0385)
    asset = root.find("asset")
    add_roller_mesh(asset, radius, wheel_width, orbit)
    actuators = root.find("actuator")
    equality = ET.SubElement(root, "equality")
    start_height = radius + 0.002
    base = ET.SubElement(root.find("worldbody"), "body", name="base_link",
                         pos=numbers(0, 0, start_height))
    ET.SubElement(base, "freejoint", name="floating_base_joint")
    add_link_geometry(base, links["base_link"], asset, colors)
    ET.SubElement(base, "geom", name="battery_bay", type="box",
                  pos=numbers(-0.100, 0, 0.175 - radius - 0.018),
                  size="0.071 0.055 0.018", mass="0", rgba="0.35 0.36 0.38 1",
                  contype="0", conaffinity="0")
    ET.SubElement(base, "geom", name="front_marker", type="box",
                  pos=numbers(0.270, 0, 0.150 - radius + 0.0015),
                  size="0.012 0.084 0.0015", mass="0", rgba="0.96 0.76 0.23 1",
                  contype="0", conaffinity="0")

    def add_children(parent):
        for joint in children.get(parent.attrib["name"], ()):
            name = joint.find("child").attrib["link"]
            if name in WHEEL_HAND:
                add_wheel(parent, actuators, joint, links[name], radius, orbit)
                continue
            body = ET.SubElement(parent, "body", name=name, **origin(joint))
            add_link_geometry(body, links[name], asset, colors)
            if joint.attrib["type"] == "revolute":
                add_arm_joint(body, joint, actuators, equality, home)
            if name == "arm_link6":
                ET.SubElement(body, "camera", name="wrist_cam", pos="-0.04 0 0.07",
                              xyaxes="0 -1 0 0.405 0 0.914", fovy="60", resolution="640 480")
            add_children(body)

    add_children(base)
    qpos = [0, 0, start_height, 1, 0, 0, 0]
    qpos.extend(home.get(joint.attrib["name"], 0) for joint in base.iter("joint"))
    ctrl = [home.get(actuator.attrib["name"], 0) for actuator in actuators]
    return qpos, ctrl


def write_scene(output, with_arm=True):
    description = get_package_share_path("momo_description")
    arm = get_package_share_path("robotic_arm_scaled")
    urdf = ET.fromstring(xacro.process_file(
        str(description / "urdf/momo.urdf.xacro"),
        mappings={"hw": "sim", "arm": "true" if with_arm else "false", "mesh_root": str(arm)},
    ).toxml())
    root = ET.Element("mujoco", model="Momo")
    ET.SubElement(root, "compiler", angle="radian", eulerseq="xyz")
    ET.SubElement(root, "option", timestep="0.002", integrator="implicitfast",
                  cone="elliptic", impratio="10", iterations="40")
    asset = ET.SubElement(root, "asset")
    ET.SubElement(asset, "texture", name="grid", type="2d", builtin="checker",
                  rgb1="0.32 0.36 0.40", rgb2="0.47 0.51 0.54", width="256", height="256")
    ET.SubElement(asset, "material", name="floor_grid", texture="grid", texrepeat="8 8",
                  reflectance="0.06")
    world = ET.SubElement(root, "worldbody")
    ET.SubElement(root, "actuator")
    ET.SubElement(world, "light", pos="0.5 -0.3 2.5", dir="0 0 -1", directional="true")
    ET.SubElement(world, "light", pos="-0.6 0.8 1.6", dir="0 0 -1", diffuse="0.4 0.4 0.4")
    ET.SubElement(world, "geom", name="floor", type="plane", size="2 2 0.05",
                  material="floor_grid", contype="1", conaffinity="6")
    # Workcell from sim/build_scene.py, offset in +X to leave a drive lane.
    ET.SubElement(world, "geom", name="table", type="box", pos="0.82 0 0.15",
                  size="0.17 0.30 0.15", rgba="0.66 0.47 0.30 1", contype="1", conaffinity="4")
    ET.SubElement(world, "camera", name="overview_cam", pos="1.08 -1.12 0.92",
                  xyaxes="0.815 0.580 0 -0.306 0.430 0.849", fovy="48", resolution="640 480")
    qpos, ctrl = add_robot(root, urdf)

    cube = ET.SubElement(world, "body", name="cube", pos="0.74 0.06 0.32")
    ET.SubElement(cube, "freejoint", name="cube_freejoint")
    ET.SubElement(cube, "geom", name="cube_geom", type="box", size="0.02 0.02 0.02",
                  mass="0.03", rgba="0.90 0.20 0.15 1", contype="4", conaffinity="5",
                  condim="4", friction="1.5 0.02 0.005")
    qpos.extend((0.74, 0.06, 0.32, 1, 0, 0, 0))
    ET.SubElement(ET.SubElement(root, "keyframe"), "key", name="home",
                  qpos=numbers(*qpos), ctrl=numbers(*ctrl))
    ET.indent(root)
    ET.ElementTree(root).write(output, encoding="utf-8", xml_declaration=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--without-arm", action="store_true")
    args = parser.parse_args()
    write_scene(args.output, with_arm=not args.without_arm)


if __name__ == "__main__":
    main()
