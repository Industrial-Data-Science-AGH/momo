cmake_minimum_required(VERSION 3.8)
project(momo_hardware)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID MATCHES "Clang")
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

find_package(ament_cmake REQUIRED)
find_package(hardware_interface REQUIRED)
find_package(pluginlib REQUIRED)
find_package(rclcpp REQUIRED)
find_package(rclcpp_lifecycle REQUIRED)

add_library(momo_hardware SHARED
  src/momo_base_system.cpp
  src/protocol.cpp
  src/serial_port.cpp)
target_include_directories(momo_hardware PUBLIC
  $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>)
target_link_libraries(momo_hardware PUBLIC
  hardware_interface::hardware_interface
  pluginlib::pluginlib
  rclcpp::rclcpp
  rclcpp_lifecycle::rclcpp_lifecycle)
pluginlib_export_plugin_description_file(hardware_interface momo_hardware.xml)

install(TARGETS momo_hardware LIBRARY DESTINATION lib)
install(PROGRAMS scripts/fake_mcu.py DESTINATION lib/${PROJECT_NAME})

if(BUILD_TESTING)
  find_package(ament_lint_auto REQUIRED)
  ament_lint_auto_find_test_dependencies()

  find_package(ament_cmake_gtest REQUIRED)
  find_package(ament_cmake_pytest REQUIRED)
  find_package(launch_testing_ament_cmake REQUIRED)

  ament_add_gtest(test_protocol test/test_protocol.cpp)
  target_link_libraries(test_protocol momo_hardware)
  target_compile_definitions(test_protocol PRIVATE
    VECTORS_FILE="${CMAKE_CURRENT_SOURCE_DIR}/test/protocol_vectors.txt")

  ament_add_gtest(test_base_system test/test_base_system.cpp)
  target_link_libraries(test_base_system momo_hardware util)

  ament_add_pytest_test(test_fake_mcu test/test_fake_mcu.py)

  # Own domain, localhost only: the test must not talk to a robot or to another simulation.
  add_launch_test(test/test_bringup_real.py TARGET test_bringup_real TIMEOUT 120
    ENV ROS_DOMAIN_ID=78 ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST)
endif()

ament_package()
