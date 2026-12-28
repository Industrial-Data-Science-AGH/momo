# ADR 0003: Lint ROS 2 packages with ruff

- **Status:** Superseded by [ADR 0004](0004-lint-ros2-packages-with-ament.md)
- **Date:** 2026-12-23
- **Deciders:** TODO (team members and supervisor)

## Context

The repo is linted and formatted with ruff in pre-commit and CI. ROS 2 packages are arriving in `ros2_ws/` and `robotic_arm_scaled/` (see [ADR 0002](0002-use-docker-and-uv.md)), and we had to decide whether ruff also covers them or excludes them.

Points that matter for this decision:

- **Template lint tests.** `ros2 pkg create` adds `test/test_flake8.py`, `test_pep257.py` and `test_copyright.py` to ament_python packages. They run in `colcon test` and use the ROS flavour of flake8: single quotes, Google import order, 99-character lines.
- **Conflict with ruff.** On `momo_teleop` (`feat/momo-teleop`), `ruff format` rewrites 7 of its 9 Python files to double quotes, after which `test_flake8.py` fails. ruff also reports 7 lint issues there (6× I001, 1× UP031). The two linters cannot both own the same code.
- **Coverage.** Only `momo_teleop` has ament lint tests. The ament_cmake packages (`robotic_arm_scaled`, the `momo_*` packages on `wip/momo-stack`) also contain Python (launch files, scripts, tools), over 20 files in total, and their `CMakeLists.txt` runs no ament linters. Excluding the ROS directories from ruff would leave that code unchecked.
- **Where checks run.** ruff runs in pre-commit and CI without ROS. ament linters need ROS 2 and run only in `colcon test` inside the container, which is not in CI yet.

## Decision

**ruff lints and formats all Python in the repo, including the ROS 2 packages.**

- No ruff `exclude` for `ros2_ws/` or `robotic_arm_scaled/`.
- `test_flake8.py` is deleted from ament_python packages, including new ones created with `ros2 pkg create`, and `ament_flake8` is removed from their test dependencies.
- `test_pep257.py` and `test_copyright.py` may stay: they do not conflict with ruff.
- Existing ROS code is fixed when its branch is merged (`ruff check --fix`, `ruff format`, and a manual fix for UP031 in `momo_teleop`).

## Consequences

**Positive**

- One code style across the repo.
- All ROS Python is checked, including launch files and scripts in ament_cmake packages.
- Problems show up at commit time and in CI, without building the ROS workspace.

**Negative**

- We deviate from the standard ROS 2 package template, so `test_flake8.py` must be removed from every new ament_python package.
- Code copied from ROS tutorials or other ROS repos needs reformatting.
- Branches with ROS code need a one-time cleanup before merging.

## Revisit when

- we publish packages to the ROS community and want them to follow ROS style,
- `colcon test` with ament linters runs in CI and covers all packages,
- ruff's rules start to conflict with other ROS tooling.
