#!/usr/bin/env python3

import sys
import select
import termios
import tty
import time

import rclpy
from rclpy.node import Node
from geometry_msgs.msg import Twist


HELP = """
========================================
      Maintenance Robot Controller
========================================

        Q     W     E
         \\    |    /
          \\   |   /
       A ---- X ---- D
          /   |   \\
         /    |    \\
        Z     S     C

W : Forward
S : Backward

A : Rotate Left
D : Rotate Right

Q : Forward + Left
E : Forward + Right

Z : Backward + Left
C : Backward + Right

X / SPACE : Stop

+ : Increase linear speed
- : Decrease linear speed

] : Increase angular speed
[ : Decrease angular speed

ESC : Quit

AUTO STOP:
Robot stops automatically when movement
keys are released.

========================================
"""


class KeyboardController(Node):

    def __init__(self):

        super().__init__('keyboard_controller')

        self.publisher = self.create_publisher(
            Twist,
            '/cmd_vel',
            10
        )

        self.linear_speed = 0.5
        self.angular_speed = 0.8

        self.linear_step = 0.1
        self.angular_step = 0.1

        self.max_linear_speed = 2.0
        self.max_angular_speed = 2.5

        self.min_linear_speed = 0.1
        self.min_angular_speed = 0.1

        # If no movement key is received for this long,
        # automatically stop the robot.
        self.command_timeout = 0.25

        self.last_motion_command = 0.0
        self.robot_moving = False

        print(HELP)
        self.show_speed()

    def publish_velocity(self, linear, angular):

        msg = Twist()

        msg.linear.x = float(linear)
        msg.linear.y = 0.0
        msg.linear.z = 0.0

        msg.angular.x = 0.0
        msg.angular.y = 0.0
        msg.angular.z = float(angular)

        self.publisher.publish(msg)

    def move(self, linear, angular, text):

        self.publish_velocity(
            linear,
            angular
        )

        self.last_motion_command = time.monotonic()
        self.robot_moving = True

        print(text)

    def stop_robot(self, show_message=True):

        self.publish_velocity(
            0.0,
            0.0
        )

        if self.robot_moving and show_message:
            print("STOP")

        self.robot_moving = False

    def show_speed(self):

        print(
            f"Linear speed: {self.linear_speed:.1f} m/s | "
            f"Angular speed: {self.angular_speed:.1f} rad/s"
        )


def read_key():

    readable, _, _ = select.select(
        [sys.stdin],
        [],
        [],
        0.05
    )

    if readable:
        return sys.stdin.read(1)

    return None


def main(args=None):

    settings = termios.tcgetattr(sys.stdin)

    rclpy.init(args=args)

    controller = KeyboardController()

    tty.setcbreak(sys.stdin.fileno())

    try:

        while rclpy.ok():

            key = read_key()

            # -------------------------------------------------
            # No key received
            # -------------------------------------------------

            if key is None:

                if controller.robot_moving:

                    elapsed = (
                        time.monotonic()
                        - controller.last_motion_command
                    )

                    if elapsed >= controller.command_timeout:
                        controller.stop_robot()

                rclpy.spin_once(
                    controller,
                    timeout_sec=0.0
                )

                continue

            lower_key = key.lower()

            # -------------------------------------------------
            # Forward / backward
            # -------------------------------------------------

            if lower_key == 'w':

                controller.move(
                    controller.linear_speed,
                    0.0,
                    "FORWARD"
                )

            elif lower_key == 's':

                controller.move(
                    -controller.linear_speed,
                    0.0,
                    "BACKWARD"
                )

            # -------------------------------------------------
            # Rotation
            # -------------------------------------------------

            elif lower_key == 'a':

                controller.move(
                    0.0,
                    controller.angular_speed,
                    "ROTATE LEFT"
                )

            elif lower_key == 'd':

                controller.move(
                    0.0,
                    -controller.angular_speed,
                    "ROTATE RIGHT"
                )

            # -------------------------------------------------
            # Forward curves
            # -------------------------------------------------

            elif lower_key == 'q':

                controller.move(
                    controller.linear_speed,
                    controller.angular_speed,
                    "FORWARD LEFT"
                )

            elif lower_key == 'e':

                controller.move(
                    controller.linear_speed,
                    -controller.angular_speed,
                    "FORWARD RIGHT"
                )

            # -------------------------------------------------
            # Reverse curves
            # -------------------------------------------------

            elif lower_key == 'z':

                controller.move(
                    -controller.linear_speed,
                    -controller.angular_speed,
                    "BACKWARD LEFT"
                )

            elif lower_key == 'c':

                controller.move(
                    -controller.linear_speed,
                    controller.angular_speed,
                    "BACKWARD RIGHT"
                )

            # -------------------------------------------------
            # Manual stop
            # -------------------------------------------------

            elif lower_key == 'x' or key == ' ':

                controller.stop_robot()

            # -------------------------------------------------
            # Linear speed control
            # -------------------------------------------------

            elif key == '+' or key == '=':

                controller.linear_speed += (
                    controller.linear_step
                )

                controller.linear_speed = min(
                    controller.linear_speed,
                    controller.max_linear_speed
                )

                controller.show_speed()

            elif key == '-':

                controller.linear_speed -= (
                    controller.linear_step
                )

                controller.linear_speed = max(
                    controller.linear_speed,
                    controller.min_linear_speed
                )

                controller.show_speed()

            # -------------------------------------------------
            # Angular speed control
            # -------------------------------------------------

            elif key == ']':

                controller.angular_speed += (
                    controller.angular_step
                )

                controller.angular_speed = min(
                    controller.angular_speed,
                    controller.max_angular_speed
                )

                controller.show_speed()

            elif key == '[':

                controller.angular_speed -= (
                    controller.angular_step
                )

                controller.angular_speed = max(
                    controller.angular_speed,
                    controller.min_angular_speed
                )

                controller.show_speed()

            # -------------------------------------------------
            # ESC = exit
            # -------------------------------------------------

            elif key == '\x1b':

                controller.stop_robot()

                print("EXIT")

                break

            rclpy.spin_once(
                controller,
                timeout_sec=0.0
            )

    except KeyboardInterrupt:

        pass

    finally:

        controller.stop_robot(
            show_message=False
        )

        termios.tcsetattr(
            sys.stdin,
            termios.TCSADRAIN,
            settings
        )

        controller.destroy_node()

        rclpy.shutdown()


if __name__ == '__main__':
    main()