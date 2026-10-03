from launch import LaunchDescription
from launch.actions import ExecuteProcess, TimerAction
from launch_ros.actions import Node
from launch.substitutions import Command
from launch_ros.parameter_descriptions import ParameterValue
from ament_index_python.packages import get_package_share_directory

import os


def generate_launch_description():

    package_share = get_package_share_directory('maintenance_robot')

    world_file = os.path.join(
        package_share,
        'worlds',
        'maintenance_world.sdf'
    )

    xacro_file = os.path.join(
        package_share,
        'urdf',
        'robot.urdf.xacro'
    )

    robot_description = ParameterValue(
        Command([
            'xacro ',
            xacro_file
        ]),
        value_type=str
    )

    # ---------------------------------------------------------
    # Gazebo
    # ---------------------------------------------------------

    gazebo = ExecuteProcess(
        cmd=[
            'ign',
            'gazebo',
            world_file
        ],
        output='screen',
        additional_env={
            'LIBGL_ALWAYS_SOFTWARE': '1',
            'QT_QPA_PLATFORM': 'xcb'
        }
    )

    # ---------------------------------------------------------
    # Robot State Publisher
    # ---------------------------------------------------------

    robot_state_publisher = Node(
        package='robot_state_publisher',
        executable='robot_state_publisher',
        parameters=[
            {
                'robot_description': robot_description
            }
        ],
        output='screen'
    )

    # ---------------------------------------------------------
    # ROS 2 <-> Gazebo Bridge
    # ---------------------------------------------------------

    bridge = Node(
        package='ros_gz_bridge',
        executable='parameter_bridge',
        arguments=[
            '/cmd_vel@geometry_msgs/msg/Twist]ignition.msgs.Twist',
            '/odom@nav_msgs/msg/Odometry[ignition.msgs.Odometry'
        ],
        output='screen'
    )

    # ---------------------------------------------------------
    # Spawn Robot
    # ---------------------------------------------------------

    spawn_robot = TimerAction(
        period=3.0,
        actions=[
            ExecuteProcess(
                cmd=[
                    'bash',
                    '-c',
                    (
                        f'xacro "{xacro_file}" '
                        '> /tmp/maintenance_robot.urdf && '
                        'ros2 run ros_gz_sim create '
                        '-world maintenance_world '
                        '-file /tmp/maintenance_robot.urdf '
                        '-name maintenance_robot '
                        '-x 0 '
                        '-y 0 '
                        '-z 0.20'
                    )
                ],
                output='screen'
            )
        ]
    )

    # ---------------------------------------------------------
    # Launch Everything
    # ---------------------------------------------------------

    return LaunchDescription([
        gazebo,
        robot_state_publisher,
        bridge,
        spawn_robot
    ])