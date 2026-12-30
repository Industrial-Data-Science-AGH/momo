import argparse
import shutil
from pathlib import Path

import mink
import mujoco
import numpy as np
from build_scene import HOME_POSE, build_model
from lerobot.datasets.lerobot_dataset import LeRobotDataset

ARM_JOINTS = [f"arm_joint{i}" for i in range(1, 7)]
BASE_JOINTS = ["base_x_joint", "base_y_joint", "base_yaw_joint"]
R_DOWN = np.array(
    [
        [0.0, 0.0, 1.0],
        [0.0, 1.0, 0.0],
        [-1.0, 0.0, 0.0],
    ]
)
TASK_TEXT = "pick up the red cube and place it at the target position"
GOAL_XY = np.array([0.44, -0.08], dtype=np.float64)


def reset_episode(
    model: mujoco.MjModel, data: mujoco.MjData, cube_xy: np.ndarray
) -> None:
    mujoco.mj_resetData(model, data)
    for jname, val in HOME_POSE.items():
        data.qpos[model.joint(jname).qposadr[0]] = val
        data.ctrl[model.actuator(jname).id] = val
    data.qpos[model.joint("gripper_mimic_joint").qposadr[0]] = HOME_POSE[
        "gripper_joint"
    ]

    cq = model.joint("cube_freejoint").qposadr[0]
    cv = model.joint("cube_freejoint").dofadr[0]
    data.qpos[cq : cq + 7] = [cube_xy[0], cube_xy[1], 0.32, 1.0, 0.0, 0.0, 0.0]
    data.qvel[cv : cv + 6] = 0.0

    mujoco.mj_forward(model, data)
    for _ in range(50):  # 0.1 s stabilizacji kostki na blacie
        mujoco.mj_step(model, data)


def capture_frame(
    data: mujoco.MjData,
    renderer: mujoco.Renderer,
    state_qadr: list[int],
    action_aid: list[int],
) -> dict:
    # .copy() chroni obraz przed nadpisaniem przy kolejnym renderer.render()
    renderer.update_scene(data, camera="overview_cam")
    img_overview = renderer.render().copy()
    renderer.update_scene(data, camera="wrist_cam")
    img_wrist = renderer.render().copy()

    return {
        "observation.state": np.array(
            [data.qpos[i] for i in state_qadr], dtype=np.float32
        ),
        "action": np.array([data.ctrl[i] for i in action_aid], dtype=np.float32),
        "observation.images.overview": img_overview,
        "observation.images.wrist": img_wrist,
        "task": TASK_TEXT,
    }


def run_episode(
    model: mujoco.MjModel,
    data: mujoco.MjData,
    renderer: mujoco.Renderer,
    arm_map: list[tuple[int, int]],
    gripper_id: int,
    state_qadr: list[int],
    action_aid: list[int],
    cube_xy: np.ndarray,
    fps: int,
) -> tuple[list[dict], bool, float, float]:
    reset_episode(model, data, cube_xy)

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
    goal_pos = np.array([GOAL_XY[0], GOAL_XY[1], cube_start[2]], dtype=np.float64)
    rot = mink.SO3.from_matrix(R_DOWN)

    phases = [
        ("hover", cube_start + np.array([0.0, 0.0, 0.06]), 0.50, 1.2, 0.3),
        ("lower", cube_start + np.array([0.0, 0.0, 0.008]), 0.50, 1.0, 0.3),
        ("grasp", cube_start + np.array([0.0, 0.0, 0.008]), -0.12, 0.0, 1.0),
        ("lift", cube_start + np.array([0.0, 0.0, 0.08]), -0.12, 1.2, 0.4),
        ("move", goal_pos + np.array([0.0, 0.0, 0.08]), -0.12, 2.0, 0.4),
        ("place", goal_pos + np.array([0.0, 0.0, 0.012]), -0.12, 1.2, 0.3),
        ("open", goal_pos + np.array([0.0, 0.0, 0.012]), 0.50, 0.0, 0.6),
    ]

    dt = model.opt.timestep
    steps_per_frame = max(1, round(1.0 / (fps * dt)))
    prev_pos = data.body("arm_tcp").xpos.copy()
    frames: list[dict] = []
    global_step = 0

    for _, target_pos, grip_cmd, move_s, hold_s in phases:
        move_steps = int(move_s / dt)
        hold_steps = int(hold_s / dt)
        total_steps = max(move_steps + hold_steps, 1)
        data.ctrl[gripper_id] = grip_cmd

        for step in range(total_steps):
            if move_steps > 0 and step < move_steps:
                alpha = (step + 1) / move_steps
                s = 0.5 * (1.0 - np.cos(np.pi * alpha))
                cur_target = prev_pos + s * (target_pos - prev_pos)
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

            if global_step % steps_per_frame == 0:
                frames.append(capture_frame(data, renderer, state_qadr, action_aid))
            global_step += 1

        prev_pos = target_pos.copy()

    final_cube = data.body("cube").xpos.copy()
    xy_err = float(np.linalg.norm(final_cube[:2] - GOAL_XY))
    ok = (xy_err < 0.03) and (0.305 <= final_cube[2] <= 0.350)
    return frames, ok, xy_err, float(final_cube[2])


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--num-episodes", type=int, default=40)
    parser.add_argument("--fps", type=int, default=25)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--root", type=str, default="data/so101_pick_cube_v1")
    parser.add_argument("--repo-id", type=str, default="local/so101_pick_cube_v1")
    parser.add_argument("--include-base", action="store_true")
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()

    out_dir = Path(args.root)
    if out_dir.exists():
        if not args.overwrite:
            raise FileExistsError(
                f"{out_dir} już istnieje. Użyj --overwrite albo innej ścieżki --root."
            )
        shutil.rmtree(out_dir)

    joint_names = (
        (BASE_JOINTS if args.include_base else []) + ARM_JOINTS + ["gripper_joint"]
    )
    features = {
        "observation.state": {
            "dtype": "float32",
            "shape": (len(joint_names),),
            "names": joint_names,
        },
        "action": {
            "dtype": "float32",
            "shape": (len(joint_names),),
            "names": joint_names,
        },
        "observation.images.overview": {
            "dtype": "video",
            "shape": (480, 640, 3),
            "names": ["height", "width", "channels"],
        },
        "observation.images.wrist": {
            "dtype": "video",
            "shape": (480, 640, 3),
            "names": ["height", "width", "channels"],
        },
    }

    model, data = build_model()
    arm_map = [(model.joint(j).qposadr[0], model.actuator(j).id) for j in ARM_JOINTS]
    gripper_id = model.actuator("gripper_joint").id
    state_qadr = [model.joint(j).qposadr[0] for j in joint_names]
    action_aid = [model.actuator(j).id for j in joint_names]

    dataset = LeRobotDataset.create(
        repo_id=args.repo_id,
        fps=args.fps,
        features=features,
        root=out_dir,
        robot_type="so101_mecanum_sim",
        use_videos=True,
        video_backend="pyav",
        image_writer_processes=0,
        image_writer_threads=2,
    )

    renderer = mujoco.Renderer(model, height=480, width=640)
    rng = np.random.default_rng(args.seed)

    saved = 0
    attempts = 0
    max_attempts = args.num_episodes * 3

    try:
        while saved < args.num_episodes and attempts < max_attempts:
            attempts += 1
            cube_xy = np.array(
                [
                    rng.uniform(0.41, 0.48),
                    rng.uniform(0.03, 0.10),
                ]
            )
            frames, ok, xy_err, z_end = run_episode(
                model,
                data,
                renderer,
                arm_map,
                gripper_id,
                state_qadr,
                action_aid,
                cube_xy,
                args.fps,
            )
            status = "SAVED" if ok else "SKIP "
            print(
                f"[{status}] attempt={attempts:02d} saved={saved + (1 if ok else 0):02d}/{args.num_episodes} "
                f"| cube_start=({cube_xy[0]:.3f}, {cube_xy[1]:.3f}) | err={xy_err:.3f}m z={z_end:.3f}m "
                f"| frames={len(frames)}"
            )
            if ok:
                for f in frames:
                    dataset.add_frame(f)
                dataset.save_episode(parallel_encoding=False)
                saved += 1
            frames.clear()
    finally:
        renderer.close()
        if saved > 0:
            dataset.finalize()

    print(f"Gotowe: zapisano {saved}/{attempts} prób w {out_dir}")


if __name__ == "__main__":
    main()
