# ADR 0004: Lint ROS 2 packages with ament linters, the rest with ruff

- **Status:** Accepted
- **Date:** 2026-12-27
- **Deciders:** Marcel D. and Partyk (23.12.2026)

## Context

[ADR 0003](0003-lint-ros2-packages-with-ruff.md) proposed that ruff lints all Python in the repo, including the ROS 2 packages. The team then agreed on the opposite: ML code and ROS code are checked separately (issue #10).

Points that matter for this decision:

- **Two styles.** `ament_flake8` uses the ROS style (single quotes, Google import order, 99-character lines), which conflicts with `ruff format`. One file cannot follow both, so each directory needs one owner.
- **C++.** The ROS 2 packages on `wip/momo-stack` also contain C++, which ruff does not check.
- **No ament linters yet.** The packages on `wip/momo-stack` are all ament_cmake, and none of them runs ament linters. Excluding them from ruff alone would leave their code unchecked.
- **Where checks run.** ruff needs no ROS and runs in pre-commit and CI. ament linters need ROS 2 and run in `colcon test` in the container. CI has no `colcon test` job yet (issue #9).

## Decision

**ruff checks the ML code, ament linters check the ROS 2 packages.**

| Code | Directories | Tool | When |
|---|---|---|---|
| ML: training, policies, simulation without ROS | `src/`, `sim/`, `tests/` | ruff | pre-commit and CI |
| ROS 2: Python and C++ | `ros2_ws/`, `robotic_arm_scaled/` | ament linters | `colcon test` in Docker and in CI |

- ruff excludes both ROS directories with `extend-exclude`. It also needs `force-exclude = true`, because pre-commit passes file names explicitly and ruff would otherwise check them anyway.
- Every ROS 2 package runs ament linters. ament_cmake packages use `ament_lint_auto`. We start with `ament_flake8` for Python and `ament_cpplint` for C++.
- ament_python packages keep the `test_flake8.py` that `ros2 pkg create` adds.
- Existing ROS code is fixed to pass the linters.

## Consequences

**Positive**

- ROS 2 packages follow the standard ROS style, and the package template works without changes.
- C++ is linted too.
- Each file has one linter, so the tools do not conflict.

**Negative**

- Two Python styles in one repo. Code moved between the ML and ROS parts needs reformatting.
- Style errors in ROS code show up only in `colcon test`, not at commit time, and checking them needs the container.
- `ament_flake8` and `ament_cpplint` only report problems. Unlike ruff, they do not fix them.
- Each new ament_cmake package must add the linters to its `package.xml` and `CMakeLists.txt`. A package that skips this is not linted at all.
- Until issue #9 adds the CI job, nothing enforces the ROS style automatically.

## Revisit when

- keeping two styles costs more than it gives, e.g. code often moves between the ML and ROS parts,
- waiting for `colcon test` to report style errors slows the team down,
- we need more linters than `ament_flake8` and `ament_cpplint`.
