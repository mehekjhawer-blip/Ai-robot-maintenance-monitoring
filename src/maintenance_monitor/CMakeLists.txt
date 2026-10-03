cmake_minimum_required(VERSION 3.8)

project(maintenance_monitor)

if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID MATCHES "Clang")
  add_compile_options(
    -Wall
    -Wextra
    -Wpedantic
  )
endif()

find_package(ament_cmake REQUIRED)
find_package(rclcpp REQUIRED)
find_package(std_msgs REQUIRED)
find_package(nav_msgs REQUIRED)

add_executable(
  maintenance_sensor_sim
  src/maintenance_sensor_sim.cpp
)

ament_target_dependencies(
  maintenance_sensor_sim
  rclcpp
  std_msgs
  nav_msgs
)

install(
  TARGETS
  maintenance_sensor_sim
  DESTINATION lib/${PROJECT_NAME}
)

ament_package()