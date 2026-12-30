cmake_minimum_required(VERSION 3.8)
project(momo_bringup)

find_package(ament_cmake REQUIRED)

install(DIRECTORY config launch rviz DESTINATION share/${PROJECT_NAME})

if(BUILD_TESTING)
  find_package(ament_lint_auto REQUIRED)
  ament_lint_auto_find_test_dependencies()

  find_package(ament_cmake_pytest REQUIRED)
  find_package(launch_testing_ament_cmake REQUIRED)
  ament_add_pytest_test(test_config test/test_config.py)
  # Own domain, localhost only: the tests must not talk to a robot or to another simulation.
  add_launch_test(test/test_bringup_mock.py TARGET test_bringup_mock TIMEOUT 120
    ENV ROS_DOMAIN_ID=77 ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST)
endif()

ament_package()
