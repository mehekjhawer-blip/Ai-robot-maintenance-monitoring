cmake_minimum_required(VERSION 3.8)

project(maintenance_data_logger)


if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID MATCHES "Clang")

  add_compile_options(
    -Wall
    -Wextra
    -Wpedantic
  )

endif()


# C++17 needed for std::filesystem

set(CMAKE_CXX_STANDARD 17)

set(CMAKE_CXX_STANDARD_REQUIRED ON)


find_package(
  ament_cmake
  REQUIRED
)

find_package(
  rclcpp
  REQUIRED
)

find_package(
  std_msgs
  REQUIRED
)

find_package(
  nav_msgs
  REQUIRED
)


add_executable(
  maintenance_data_logger_node

  src/maintenance_data_logger.cpp
)


ament_target_dependencies(
  maintenance_data_logger_node

  rclcpp
  std_msgs
  nav_msgs
)


install(
  TARGETS

  maintenance_data_logger_node

  DESTINATION
  lib/${PROJECT_NAME}
)


ament_package()