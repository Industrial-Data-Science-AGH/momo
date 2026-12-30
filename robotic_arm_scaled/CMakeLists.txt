cmake_minimum_required(VERSION 3.8)
project(robotic_arm_scaled)

find_package(ament_cmake REQUIRED)

install(PROGRAMS scripts/demo_joint_states.py DESTINATION lib/${PROJECT_NAME})

install(DIRECTORY launch meshes rviz urdf DESTINATION share/${PROJECT_NAME})

if(BUILD_TESTING)
  find_package(ament_lint_auto REQUIRED)
  ament_lint_auto_find_test_dependencies()
endif()

ament_package()
