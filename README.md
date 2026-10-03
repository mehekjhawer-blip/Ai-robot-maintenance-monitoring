# AI-Based Robotic Maintenance Monitoring System

This project uses ROS 2 and Gazebo to simulate a robot and generate
maintenance telemetry for AI-based condition monitoring.

## Current Features

- ROS 2 Humble
- Gazebo Fortress / Ignition Gazebo
- Robot keyboard control
- ROS 2 `/cmd_vel`
- Gazebo `/odom`
- Motor current simulation
- Motor temperature simulation
- Battery voltage simulation
- Battery SOC simulation
- CSV dataset generation
- Live telemetry pipeline

## ROS 2 Packages

- `maintenance_robot`
- `maintenance_monitor`
- `maintenance_data_logger`

## Dataset

The generated dataset is stored at:

`data/maintenance_data.csv`

Columns:

- timestamp
- linear_speed
- angular_speed
- motor_current
- motor_temperature
- battery_voltage
- battery_soc

## Planned Integration

- AI classification
- anomaly detection
- live dashboard
- NORMAL / WARNING / CRITICAL robot health status

