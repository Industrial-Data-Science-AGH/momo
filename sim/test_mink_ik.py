import argparse
import time

import mink
import mujoco
import mujoco.viewer
import numpy as np
from build_scene import build_model

ARM_JOINTS = [f"arm_joint{i}" for i in range(1, 7)]
# Lokalne +X arm_tcp skierowane pionowo w dół (-Z świata), +Y wzdłuż +Y świata
R_DOWN = np.array(
    [
        [0.0, 0.0, 1.0],
        [0.0, 1.0, 0.0],
        [-1.0, 0.0, 0.0],
    ]
)


def make_arm_ctrl_map(model: mujoco.MjModel) -> list[tuple[int, int]]:
    return [(model.joint(j).qposadr[0], model.actuator(j).id) for j in ARM_JOINTS]


def run_phase(
    model: mujoco.MjModel,
    data: mujoco.MjData,
    configuration: mink.Configuration,
    tasks: list,
    limits: list,
    arm_map: list[tuple[int, int]],
    gripper_id: int,
    gripper_target: float,
    start_pos: np.ndarray,
    target_pos: np.ndarray,
    ee_task: mink.FrameTask,
    move_s: float,
    hold_s: float,
    viewer=None,
) -> dict[str, float]:
    dt = model.opt.timestep
    move_steps = int(move_s / dt)
    hold_steps = int(hold_s / dt)
    total_steps = max(move_steps + hold_steps, 1)
    data.ctrl[gripper_id] = gripper_target
    rot = mink.SO3.from_matrix(R_DOWN)
    max_sat = {j: 0.0 for j in ARM_JOINTS}

    for step in range(total_steps):
        if move_steps > 0 and step < move_steps:
            alpha = (step + 1) / move_steps
            s = 0.5 * (1.0 - np.cos(np.pi * alpha))
            cur_target = start_pos + s * (target_pos - start_pos)
        else:
            cur_target = target_pos

        ee_task.set_target(mink.SE3.from_rotation_and_translation(rot, cur_target))
        vel = mink.solve_ik(
            configuration, tasks, dt, solver="daqp", damping=1e-2, limits=limits
        )
        configuration.integrate_inplace(vel, dt)
        for qadr, aid in arm_map:
            data.ctrl[aid] = configuration.q[qadr]
        mujoco.mj_step(model, data)

        for jname, (_, aid) in zip(ARM_JOINTS, arm_map, strict=False):
            lim = max(abs(model.actuator_forcerange[aid, 1]), 1e-6)
            max_sat[jname] = max(max_sat[jname], abs(data.actuator_force[aid]) / lim)

        if viewer is not None and step % 8 == 0:
            if not viewer.is_running():
                break
            viewer.sync()
            time.sleep(dt * 8)

    return max_sat


def execute_demo(view: bool = False) -> None:
    model, data = build_model()
    arm_map = make_arm_ctrl_map(model)
    gripper_id = model.actuator("gripper_joint").id

    configuration = mink.Configuration(model)
    configuration.update(data.qpos)

    ee_task = mink.FrameTask(
        frame_name="arm_tcp",
        frame_type="body",
        position_cost=1.0,
        orientation_cost=0.3,
        lm_damping=1.0,
    )
    base_task = mink.FrameTask(
        frame_name="base_link",
        frame_type="body",
        position_cost=100.0,
        orientation_cost=100.0,
        lm_damping=1.0,
    )
    base_task.set_target(
        configuration.get_transform_frame_to_world("base_link", "body")
    )
    posture_task = mink.PostureTask(model, cost=1e-2)
    posture_task.set_target_from_configuration(configuration)

    tasks = [ee_task, base_task, posture_task]
    limits = [mink.ConfigurationLimit(model)]

    cube_start = data.body("cube").xpos.copy()
    goal_xy = cube_start[:2] + np.array([0.0, -0.14])
    print(
        f"Start cube: {cube_start.round(3)} | arm_tcp: {data.body('arm_tcp').xpos.round(3)}"
    )

    # (nazwa, docelowy punkt, gripper, czas_ruchu_s, czas_postoju_s)
    phases = [
        ("hover", cube_start + np.array([0.0, 0.0, 0.06]), 0.50, 1.2, 0.3),
        ("lower", cube_start + np.array([0.0, 0.0, 0.008]), 0.50, 1.0, 0.3),
        ("grasp", cube_start + np.array([0.0, 0.0, 0.008]), -0.12, 0.0, 1.0),
        ("lift", cube_start + np.array([0.0, 0.0, 0.08]), -0.12, 1.2, 0.4),
        ("move", cube_start + np.array([0.0, -0.14, 0.08]), -0.12, 2.0, 0.4),
        ("place", cube_start + np.array([0.0, -0.14, 0.012]), -0.12, 1.2, 0.3),
        ("open", cube_start + np.array([0.0, -0.14, 0.012]), 0.50, 0.0, 0.6),
    ]

    def _run(viewer=None) -> None:
        prev_pos = data.body("arm_tcp").xpos.copy()
        for name, pos, grip, move_s, hold_s in phases:
            sat = run_phase(
                model,
                data,
                configuration,
                tasks,
                limits,
                arm_map,
                gripper_id,
                grip,
                prev_pos,
                pos,
                ee_task,
                move_s,
                hold_s,
                viewer=viewer,
            )
            prev_pos = pos.copy()
            tcp_pos = data.body("arm_tcp").xpos
            cube_pos = data.body("cube").xpos
            err = np.linalg.norm(tcp_pos - pos)
            worst_j, worst_v = max(sat.items(), key=lambda kv: kv[1])
            print(
                f"[{name:5s}] tcp={tcp_pos.round(3)} err={err:.3f}m "
                f"| cube={cube_pos.round(3)} | max_tau={worst_j}:{worst_v * 100:.0f}%"
            )
        xy_err = np.linalg.norm(data.body("cube").xpos[:2] - goal_xy)
        print(
            f"Final cube XY error vs goal: {xy_err:.3f}m | z={data.body('cube').xpos[2]:.3f}m"
        )

    if view:
        with mujoco.viewer.launch_passive(model, data) as viewer:
            _run(viewer=viewer)
            while viewer.is_running():
                viewer.sync()
                time.sleep(0.05)
    else:
        _run(viewer=None)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--view", action="store_true", help="Otwórz okno MuJoCo Viewera"
    )
    args = parser.parse_args()
    execute_demo(view=args.view)
