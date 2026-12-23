# ADR 0002: Use Docker and uv from the start

- **Status:** Proposed
- **Date:** 2026-12-23
- **Deciders:** Patryk, Adam, Kacper, Konrad, Oskar, Marcel B., Marcel D., Kuba (team meeting on 2026-12-16)

## Context

[ADR 0001](0001-no-docker-for-now.md) proposed working without Docker. At the meeting on 2026-12-16 the team rejected it.

Points that matter for this decision:

- **Cross-team work.** Anyone should be able to run another team's arm, simulation or policy without fighting with packages. ROS 2 Jazzy runs natively only on Ubuntu 24.04, and team members use other systems too (WSL2, macOS).
- **ROS 2 packages.** The repo now holds ament_python packages (`ros2_ws/`, `robotic_arm_scaled/`). They are built with colcon against the system ROS 2 install, not with uv.
- **Python.** ROS 2 Jazzy on Ubuntu 24.04 is built for the system Python 3.12, so `rclpy` imports only on 3.12.
- **Hardware access.** The arm's controller (USB serial), the cameras and the GPU must be reachable from inside the container. On WSL2, USB devices must first be attached to WSL with usbipd-win. On macOS, Docker runs in a virtual machine, so USB and GPU passthrough is practically unavailable.
- **Existing work.** The root `Dockerfile` and `compose.yaml` already build a development image from `ros:jazzy-ros-base-noble` with uv and ros2_control. On `wip/momo-stack`, a `docker/` setup extends that image with simulation tools and builds and tests the ROS 2 workspace with colcon.

## Decision

We **use Docker and uv from the start**.

- **One base image**, the root `Dockerfile`: `ros:jazzy-ros-base-noble` (Ubuntu 24.04, ROS 2 Jazzy) with uv and ros2_control. The repository is mounted at runtime, so the image holds only the tools and dependencies. Team-specific images build on it.
- **uv** manages the Python dependencies inside the image from the committed `uv.lock`. The environment lives in `/opt/venv`, uses only the system Python 3.12 and sees the system site packages, so `rclpy` and the uv-managed packages work in one interpreter.
- **colcon** builds the ROS 2 packages. They keep their `setup.py` and `setup.cfg`.
- **What each team needs in the image:**
  - Arm and base: `ros2_control`, `ros2_controllers` and `xacro` (in the base image). The `wip/momo-stack` layer adds `robot_state_publisher` and `teleop_twist_keyboard`. TODO: confirm with the arm and base teams.
  - Simulation: `mujoco_ros2_control`, RViz2, Mesa EGL for headless rendering and colcon, as in the `wip/momo-stack` layer.
  - Policy: LeRobot and PyTorch through uv. TODO: CPU vs CUDA builds and versions, to be agreed with the policy team.
- **Hardware passthrough:**
  - USB serial (arm, servos): pass only the needed device, e.g. `devices: ["/dev/ttyACM0"]` in compose, never `privileged: true`. The user in the container must be in the `dialout` group.
  - Cameras: pass `/dev/video*` the same way, with the `video` group.
  - GPU: NVIDIA Container Toolkit with `gpus: all` in an optional compose override, so CPU-only machines and CI keep working.
  - GUI (RViz2): X11/Wayland socket mounted in an optional override. The default services run headless.
  - On WSL2, attach USB devices with usbipd-win before starting the container.

## Consequences

**Positive**

- The same environment for every team and every machine, including ROS 2 on non-Ubuntu hosts.
- System packages (ROS 2, ffmpeg, Mesa) are pinned in the image, not only Python packages.
- The same image can later run the ROS 2 build and tests in CI.

**Negative**

- More to maintain: the Dockerfile, compose files and image rebuilds when dependencies change.
- Hardware passthrough needs extra configuration and differs between Linux, WSL2 and macOS. On macOS the real robot cannot be driven from the container.
- The image with ROS 2, simulation and PyTorch is large, and the first build is slow.
- Two build tools (uv and colcon) remain in one repo.

## Revisit when

- the image becomes too large or slow, and we need to split it per team,
- we deploy to the robot's onboard computer (e.g. a Jetson, ARM64) and need a separate runtime image,
- hardware passthrough turns out to be unreliable for work with the real robot.
