# so101-mecanum
VLA na kółkach: ACT, SmolVLA i π0.5 na ramieniu SO-101 i bazie Mecanum (IDS AGH 2026/27)

## Docker

The development container has ROS 2 Jazzy and uv. The repository is mounted at `/workspace`,
so changes made on the host are visible in the container right away.

```bash
docker compose build                       # after changing Dockerfile or uv.lock
docker compose run --rm dev                # shell in the container
docker compose run --rm dev uv run pytest  # a single command
```

Use `run`, not `exec`: `exec` skips the entrypoint that loads ROS 2.
USB devices, cameras and the GPU are not passed through yet.

## License

The code is licensed under MIT (see `LICENSE`), with one exception: the arm's CAD files and meshes in
`robotic_arm_scaled/cad/` and `robotic_arm_scaled/meshes/` are not. They are derived from
[pasadrian/6-axis-robot-arm](https://github.com/pasadrian/6-axis-robot-arm), which has no license,
so they cannot be redistributed under MIT until the original author agrees.
