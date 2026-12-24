import argparse
import time
from pathlib import Path

import mujoco
import numpy as np
import torch
from build_scene import HOME_POSE, build_model
from lerobot.policies.act.modeling_act import ACTPolicy
from lerobot.policies.factory import make_pre_post_processors

ARM_JOINTS = [f"arm_joint{i}" for i in range(1, 7)]
BASE_JOINTS = ["base_x_joint", "base_y_joint", "base_yaw_joint"]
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
    for _ in range(50):
        mujoco.mj_step(model, data)


def capture_obs(
    data: mujoco.MjData,
    renderer: mujoco.Renderer,
    state_qadr: list[int],
) -> tuple[dict[str, torch.Tensor], np.ndarray]:
    renderer.update_scene(data, camera="overview_cam")
    img_overview = renderer.render().copy()
    renderer.update_scene(data, camera="wrist_cam")
    img_wrist = renderer.render().copy()

    obs = {
        "observation.state": torch.tensor(
            [data.qpos[i] for i in state_qadr], dtype=torch.float32
        ),
        "observation.images.overview": (
            torch.from_numpy(img_overview).permute(2, 0, 1).contiguous().float() / 255.0
        ),
        "observation.images.wrist": (
            torch.from_numpy(img_wrist).permute(2, 0, 1).contiguous().float() / 255.0
        ),
    }
    side_by_side = np.concatenate([img_overview, img_wrist], axis=1)
    return obs, side_by_side


def save_mp4(frames: list[np.ndarray], out_path: Path, fps: int) -> None:
    import av

    out_path.parent.mkdir(parents=True, exist_ok=True)
    h, w = frames[0].shape[:2]
    last_err: Exception | None = None
    for codec in ("libx264", "mpeg4"):
        try:
            with av.open(str(out_path), mode="w") as container:
                stream = container.add_stream(codec, rate=fps)
                stream.width = w
                stream.height = h
                stream.pix_fmt = "yuv420p"
                for img in frames:
                    vf = av.VideoFrame.from_ndarray(img, format="rgb24")
                    for pkt in stream.encode(vf):
                        container.mux(pkt)
                for pkt in stream.encode():
                    container.mux(pkt)
            return
        except Exception as exc:
            last_err = exc
            if out_path.exists():
                out_path.unlink()
    raise RuntimeError(f"Nie udało się zapisać MP4 ({out_path}): {last_err}")


def resolve_checkpoint_dir(raw_path: str) -> Path:
    ckpt = Path(raw_path)
    if (ckpt / "pretrained_model").is_dir():
        return ckpt / "pretrained_model"
    return ckpt


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--checkpoint", type=str, required=True)
    parser.add_argument("--num-episodes", type=int, default=20)
    parser.add_argument("--max-steps", type=int, default=300)
    parser.add_argument("--fps", type=int, default=25)
    parser.add_argument("--seed", type=int, default=1000)
    parser.add_argument("--device", type=str, default="cuda")
    parser.add_argument("--include-base", action="store_true")
    parser.add_argument("--save-video-dir", type=str, default="")
    parser.add_argument("--max-videos", type=int, default=4)
    parser.add_argument("--temporal-ensemble-coeff", type=float, default=None)
    args = parser.parse_args()

    ckpt_dir = resolve_checkpoint_dir(args.checkpoint)
    if not (ckpt_dir / "config.json").exists():
        raise FileNotFoundError(f"Brak config.json w: {ckpt_dir}")

    print(f"Ładowanie modelu z: {ckpt_dir}")
    policy = ACTPolicy.from_pretrained(str(ckpt_dir))
    policy.to(args.device)
    policy.eval()

    if args.temporal_ensemble_coeff is not None:
        from lerobot.policies.act.modeling_act import ACTTemporalEnsembler

        policy.config.temporal_ensemble_coeff = args.temporal_ensemble_coeff
        policy.config.n_action_steps = 1
        policy.temporal_ensembler = ACTTemporalEnsembler(
            args.temporal_ensemble_coeff,
            policy.config.chunk_size,
        )
        print(
            f"Temporal ensembling ON | coeff={args.temporal_ensemble_coeff} "
            f"| chunk_size={policy.config.chunk_size}"
        )

    preprocessor, postprocessor = make_pre_post_processors(
        policy.config,
        pretrained_path=str(ckpt_dir),
    )

    joint_names = (
        (BASE_JOINTS if args.include_base else []) + ARM_JOINTS + ["gripper_joint"]
    )
    model, data = build_model()
    state_qadr = [model.joint(j).qposadr[0] for j in joint_names]
    action_aid = [model.actuator(j).id for j in joint_names]
    steps_per_frame = max(1, round(1.0 / (args.fps * model.opt.timestep)))

    renderer = mujoco.Renderer(model, height=480, width=640)
    rng = np.random.default_rng(args.seed)
    video_dir = Path(args.save_video_dir) if args.save_video_dir else None

    successes = 0
    lifts = 0
    xy_errors: list[float] = []
    infer_times_ms: list[float] = []

    try:
        for ep in range(args.num_episodes):
            cube_xy = np.array(
                [
                    rng.uniform(0.41, 0.48),
                    rng.uniform(0.03, 0.10),
                ]
            )
            reset_episode(model, data, cube_xy)
            policy.reset()

            max_z = float(data.body("cube").xpos[2])
            rec_frames: list[np.ndarray] = []
            record_this = video_dir is not None and ep < args.max_videos

            for step in range(args.max_steps):
                obs, side_by_side = capture_obs(data, renderer, state_qadr)
                if record_this:
                    rec_frames.append(side_by_side)

                t0 = time.perf_counter()
                with torch.inference_mode():
                    batch = preprocessor(obs)
                    action = policy.select_action(batch)
                    action = postprocessor(action)
                infer_times_ms.append((time.perf_counter() - t0) * 1000.0)

                cmd = action.detach().cpu().numpy().reshape(-1).astype(np.float64)
                if cmd.shape[0] != len(action_aid):
                    raise ValueError(
                        f"Oczekiwano {len(action_aid)} akcji, otrzymano {cmd.shape[0]}"
                    )
                if ep == 0 and step == 0:
                    print(f"Step 0 OK | first action: {np.round(cmd, 3)}")

                for aid, val in zip(action_aid, cmd, strict=False):
                    data.ctrl[aid] = float(val)

                for _ in range(steps_per_frame):
                    mujoco.mj_step(model, data)
                    max_z = max(max_z, float(data.body("cube").xpos[2]))

            final_cube = data.body("cube").xpos.copy()
            xy_err = float(np.linalg.norm(final_cube[:2] - GOAL_XY))
            lifted = max_z > 0.350
            ok = (xy_err < 0.03) and (0.305 <= final_cube[2] <= 0.350)

            successes += int(ok)
            lifts += int(lifted)
            xy_errors.append(xy_err)

            tag = "OK  " if ok else "FAIL"
            print(
                f"[{tag}] ep={ep:02d}/{args.num_episodes} | start=({cube_xy[0]:.3f}, {cube_xy[1]:.3f}) "
                f"| lifted={int(lifted)} max_z={max_z:.3f}m | err={xy_err:.3f}m z={final_cube[2]:.3f}m"
            )

            if record_this and rec_frames:
                out_mp4 = video_dir / f"ep_{ep:02d}_{'ok' if ok else 'fail'}.mp4"
                save_mp4(rec_frames, out_mp4, args.fps)
    finally:
        renderer.close()

    n = args.num_episodes
    print("-" * 60)
    print(f"Success: {successes}/{n} ({100.0 * successes / n:.1f}%)")
    print(f"Lifted:  {lifts}/{n} ({100.0 * lifts / n:.1f}%)")
    print(
        f"XY err:  mean={np.mean(xy_errors):.3f}m | median={np.median(xy_errors):.3f}m "
        f"| infer_avg={np.mean(infer_times_ms):.1f}ms"
    )


if __name__ == "__main__":
    main()
