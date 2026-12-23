# AGENTS.md

Instructions for AI agents (Claude Code, Codex, etc.) working in this repository.
Humans can also read it as a short introduction to the project.

## Project

**SO-101 Mecanum ("VLA on wheels")**, a project of the Industrial Data Science research group at AGH.
We study vision-language-action (VLA) models on a low-cost 6-axis arm and a mobile base with Mecanum wheels.
The project started with the SO-101 arm (hence the name). The proposed arm is now the faculty's 6-axis arm scaled to 27/32
(`robotic_arm_scaled/`, on the `feat/robotic-arm-scaled` branch).
We compare the ACT, SmolVLA and π0.5 policies and try to measure their performance reliably.

Three workstreams:

- **B:** statistical analysis of results (ArmnetBench) and the number of trials needed,
- **D:** simulation of the arm and the base in MuJoCo,
- **A:** policies on the real arm and on the mobile base.

Files such as `trials.parquet` describe the trials performed on the robot.

## Tech stack

- Python managed with **uv** (`pyproject.toml` + `uv.lock`; the lockfile is committed).
- **LeRobot** and **PyTorch** (not added as dependencies yet; once added, exact versions come from `uv.lock` and must not be changed without agreement).
- **ROS 2 Jazzy** (Ubuntu 24.04) for the Mecanum base, the arm and Nav2. It comes from the Docker image, not from `uv`.
- Data validation: **Pydantic**.
- Code quality: **ruff** (lint and format), **pytest**, **pre-commit**.
- **Docker**: development happens in a container with ROS 2 Jazzy and uv (see [ADR 0002](docs/adr/0002-use-docker-and-uv.md)).
  The uv environment uses the system Python 3.12, because `rclpy` works only with it.

## Commands

```bash
uv sync                             # install dependencies from uv.lock
uv run ruff check .                 # lint
uv run ruff format .                # format
uv run pytest                       # tests
uv run pre-commit run --all-files   # all checks, same as CI
```

In the container, prefix a command with `docker compose run --rm dev`, e.g. `docker compose run --rm dev uv run pytest`.
See `README.md` for building the image.

Run lint and tests before finishing your work. Do not leave code that fails the checks.

## Repository layout

- `src/so101_project/`: the Python package.
- `tests/`: pytest tests.
- `ros2_ws/`, `robotic_arm_scaled/`: ROS 2 packages. They are built with **colcon**, not uv.
  Keep `setup.py` and `setup.cfg` in ament_python packages: colcon needs them.
  ruff lints and formats them like the rest of the repo; delete the `test_flake8.py` that `ros2 pkg create`
  adds, because it conflicts with ruff (see [ADR 0003](docs/adr/0003-lint-ros2-packages-with-ruff.md)).
- `Dockerfile`, `compose.yaml`: the development container.
- `docs/adr/`: Architecture Decision Records.
- `.github/workflows/`: CI (pre-commit checks and pytest).

## Working rules

- Every change goes through a **pull request with review**. Do not push directly to `main`.
- Branch names: no spaces or colons, with a prefix, e.g. `feat/ci-cd`, `fix/validator-columns`, `docs/onboarding/<initials>`.
- Commit messages follow Conventional Commits, e.g. `feat: add CI with ruff and pytest`.
- One PR covers one topic. Do not mix refactoring with a new feature.
- Architectural decisions are recorded as **ADRs** in `docs/adr/` (short: context, decision, consequences).
- Code and knowledge belong in the repository, not only in someone's head.
- Fix the root cause, not the symptom. If a workaround is unavoidable, explain why in a comment.

## Code conventions

- Python 3.12, type annotations in new code.
- Formatting and linting are handled by ruff. Do not debate style that ruff already settles.
- Code, comments, documentation and commit messages are written in English.
- A new feature or bug fix should come with a test in `tests/`.

## `trials.parquet` validator

Trial data is validated by a Pydantic schema. The required columns describe:

- the **robot** (which robot or arm ran the trial),
- the **station** (where the trial was run).

The full list of columns and types lives in the validator code, which is the source of truth. When you change the schema, update the tests too.

## What not to do

- Do not commit secrets (tokens, keys), robot data, model checkpoints or large files. Use `.gitignore` or external storage.
- Do not change dependency versions or `uv.lock` unless explicitly asked.
- Do not run commands that **move real hardware** (arm, base, servos) without explicit approval from a human. When working with the robot, the E-stop and the marked work zone apply.
- Do not use `git push --force` on `main` or on other people's branches.
- Do not invent facts about the project. If you do not know something, ask or leave a TODO.
- Do not overengineer: solve the current problem, without speculative abstractions or options nobody asked for.
- Do not overtest: keep tests focused on behaviour and do not write tests for trivial code.
