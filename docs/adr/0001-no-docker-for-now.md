# ADR 0001: Do not use Docker for now

- **Status:** Superseded by [ADR 0002](0002-use-docker-and-uv.md)
- **Date:** 2026-12-12
- **Deciders:** TODO (team members and supervisor)

## Context

The project combines Python code (LeRobot, PyTorch, Pydantic) with a ROS 2 Jazzy stack for the Mecanum base and Nav2.

We asked whether to containerize the development environment with Docker so that everyone works in an identical setup.

Points that matter for this decision:

- **Hardware access.** The SO-101 arm (USB serial) and the cameras must be reachable by the code that controls the robot. This works in containers only with extra configuration (device passthrough, GPU toolkit), and on macOS, where Docker runs inside a virtual machine, USB and GPU passthrough is practically unavailable.
- **Python environment.** Every team member already configured `uv`. With a committed `uv.lock`, Python dependencies are the same for everyone.
- **ROS 2.** Ubuntu 24.04 is the main supported platform for Jazzy; other systems are supported less well or not at all, so this is the one part where a container could really help on other systems.
- **WSL2.** On Windows with WSL2, USB devices are not visible inside WSL2 by default and must be attached with extra tooling (e.g. usbipd-win), with or without Docker.
- **CI.** Linting and tests (ruff, pytest) run on standard GitHub Actions runners and do not need a custom image.

## Decision

We **do not use Docker for now**.

- Python dependencies are managed with `uv` and a committed `uv.lock` (`uv sync --locked` in CI).
- ROS 2 Jazzy is installed natively on Ubuntu 24.04.

## Consequences

**Positive**

- Simple setup, no container configuration.
- No problems with cameras, USB devices or the GPU when working with the real robot.
- Fewer tools to maintain at the start.

**Negative**

- System packages (e.g. ffmpeg) and ROS 2 are not covered by `uv`, so setups may differ between machines.
- People on systems other than Ubuntu 24.04 cannot run ROS 2 natively.

## Revisit when

We will reconsider this decision, probably only for the ROS 2 part (for example as an optional dev container), if:

- team members cannot run ROS 2 Jazzy natively,
- environment differences start causing hard-to-reproduce bugs,
- we need a reproducible image for deployment on the robot or for the CI of the ROS part.
