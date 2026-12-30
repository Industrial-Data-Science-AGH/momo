ARG MARCEL_IMAGE=momo-marcel:jazzy
FROM ${MARCEL_IMAGE}

USER root
RUN apt-get update && apt-get install -y --no-install-recommends \
    libegl1 \
    libegl-mesa0 \
    libgl1-mesa-dri \
    python3-colcon-common-extensions \
    ros-jazzy-launch-testing-ament-cmake \
    ros-jazzy-mujoco-ros2-control \
    ros-jazzy-robot-state-publisher \
    ros-jazzy-rviz2 \
    ros-jazzy-teleop-twist-keyboard \
    && rm -rf /var/lib/apt/lists/*

COPY --chmod=755 workspace.sh /usr/local/bin/momo
USER ubuntu
WORKDIR /ws
ENTRYPOINT ["/usr/local/bin/momo"]
CMD ["bash"]
