#!/usr/bin/env bash
set -eo pipefail

source /opt/ros/jazzy/setup.bash
cd /ws

arch=$(dpkg --print-architecture)
build_base="build/docker-${arch}"
install_base="install/docker-${arch}"
log_base="log/docker-${arch}"

if [[ ${1:-} == build-test ]]; then
    sources=(--base-paths ros2_ws/src robotic_arm_scaled)
    colcon --log-base "$log_base" build "${sources[@]}" \
        --build-base "$build_base" --install-base "$install_base"
    source "$install_base/setup.bash"

    test_status=0
    colcon --log-base "$log_base" test "${sources[@]}" \
        --build-base "$build_base" --install-base "$install_base" \
        --return-code-on-test-failure || test_status=$?
    colcon --log-base "$log_base" test-result --test-result-base "$build_base" --verbose
    exit "$test_status"
fi

if [[ -f "$install_base/setup.bash" ]]; then
    source "$install_base/setup.bash"
fi
exec "$@"
