# Development image: ROS 2 Jazzy + uv. The repository is mounted at runtime (see
# compose.yaml), so the image holds only the tools and the Python dependencies.
FROM ros:jazzy-ros-base-noble

# Same uv minor version as [build-system] in pyproject.toml.
COPY --from=ghcr.io/astral-sh/uv:0.13.9 /uv /uvx /usr/local/bin/

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        ros-jazzy-ros2-control \
        ros-jazzy-ros2-controllers \
        ros-jazzy-xacro \
    && rm -rf /var/lib/apt/lists/*

# Keep the environment outside the mounted repository, so that it does not clash
# with the .venv on the host. rclpy works only with the system Python.
ENV UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_PYTHON_PREFERENCE=only-system \
    UV_PYTHON_DOWNLOADS=never

RUN install -d -o ubuntu -g ubuntu /opt/venv /workspace
USER ubuntu
WORKDIR /workspace

COPY pyproject.toml uv.lock .python-version ./
# rclpy needs apt packages such as python3-yaml, hence --system-site-packages.
RUN uv venv --system-site-packages /opt/venv \
    && uv sync --locked --no-install-project

CMD ["bash"]
