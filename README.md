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
