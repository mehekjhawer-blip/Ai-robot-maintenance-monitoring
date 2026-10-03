#include <chrono>
#include <cmath>
#include <memory>

#include "rclcpp/rclcpp.hpp"
#include "nav_msgs/msg/odometry.hpp"
#include "std_msgs/msg/float32.hpp"

using namespace std::chrono_literals;


class MaintenanceMonitor : public rclcpp::Node
{
public:
    MaintenanceMonitor()
    : Node("maintenance_monitor"),
      linear_velocity_(0.0),
      angular_velocity_(0.0),
      battery_voltage_(24.0),
      battery_soc_(100.0),
      motor_current_(0.5),
      motor_temperature_(30.0),
      update_counter_(0)
    {
        // =====================================================
        // Subscribe to actual Gazebo odometry
        // =====================================================

        odom_sub_ =
            this->create_subscription<nav_msgs::msg::Odometry>(
                "/odom",
                10,
                std::bind(
                    &MaintenanceMonitor::odom_callback,
                    this,
                    std::placeholders::_1
                )
            );


        // =====================================================
        // Maintenance publishers
        // =====================================================

        battery_voltage_pub_ =
            this->create_publisher<std_msgs::msg::Float32>(
                "/battery_voltage",
                10
            );

        battery_soc_pub_ =
            this->create_publisher<std_msgs::msg::Float32>(
                "/battery_soc",
                10
            );

        current_pub_ =
            this->create_publisher<std_msgs::msg::Float32>(
                "/motor_current",
                10
            );

        temperature_pub_ =
            this->create_publisher<std_msgs::msg::Float32>(
                "/motor_temperature",
                10
            );


        // =====================================================
        // Run calculations at 10 Hz
        // =====================================================

        timer_ =
            this->create_wall_timer(
                100ms,
                std::bind(
                    &MaintenanceMonitor::update_maintenance_data,
                    this
                )
            );


        last_odom_time_ = this->now();


        RCLCPP_INFO(
            this->get_logger(),
            "=========================================="
        );

        RCLCPP_INFO(
            this->get_logger(),
            "Gazebo-linked maintenance monitor started"
        );

        RCLCPP_INFO(
            this->get_logger(),
            "Battery initialized at 24.00 V / 100%%"
        );

        RCLCPP_INFO(
            this->get_logger(),
            "=========================================="
        );
    }


private:

    // =========================================================
    // RECEIVE ACTUAL ROBOT MOTION
    // =========================================================

    void odom_callback(
        const nav_msgs::msg::Odometry::SharedPtr msg)
    {
        const double vx =
            msg->twist.twist.linear.x;

        const double vy =
            msg->twist.twist.linear.y;


        linear_velocity_ =
            std::sqrt(
                (vx * vx) +
                (vy * vy)
            );


        angular_velocity_ =
            std::abs(
                msg->twist.twist.angular.z
            );


        // Remember when fresh odometry was received.
        last_odom_time_ =
            this->now();
    }


    // =========================================================
    // UPDATE MAINTENANCE MODEL
    // =========================================================

    void update_maintenance_data()
    {
        constexpr double dt = 0.1;


        // =====================================================
        // ODOMETRY SAFETY
        //
        // If Gazebo /odom disappears, don't keep using an old
        // speed forever.
        // =====================================================

        const double time_since_odom =
            (this->now() - last_odom_time_).seconds();


        if (time_since_odom > 0.5)
        {
            linear_velocity_ = 0.0;
            angular_velocity_ = 0.0;
        }


        // =====================================================
        // MOTOR LOAD MODEL
        // =====================================================

        const double linear_load =
            linear_velocity_ * 4.0;

        const double turning_load =
            angular_velocity_ * 2.5;


        const double total_motion_load =
            linear_load +
            turning_load;


        // =====================================================
        // MOTOR CURRENT
        //
        // Idle:
        //      ~0.5 A
        //
        // Straight 0.5 m/s:
        //      ~2.5 A
        //
        // Rotation 0.8 rad/s:
        //      ~2.5 A
        //
        // Moving + rotating:
        //      ~4.5 A
        // =====================================================

        motor_current_ =
            0.5 +
            total_motion_load;


        if (motor_current_ > 15.0)
        {
            motor_current_ = 15.0;
        }


        // =====================================================
        // BATTERY DISCHARGE MODEL
        // =====================================================
        //
        // IMPORTANT:
        //
        // Battery voltage is now STATEFUL.
        //
        // It decreases from its previous value instead of being
        // recalculated from scratch every cycle.
        //
        // Therefore:
        //
        // 23.90 V
        // robot stops
        // -> remains around 23.90 V
        //
        // It will NOT jump back to 23.99 V.
        // =====================================================


        // Accelerated simulation factor.
        //
        // This is intentionally faster than a real 24 V robot
        // battery so that battery discharge is visible during
        // short Gazebo tests.
        double voltage_drop_rate;


        if (motor_current_ <= 0.6)
        {
            // Robot idle:
            // extremely small drain
            voltage_drop_rate = 0.00002;
        }
        else
        {
            // Robot operating:
            // higher current causes faster discharge
            voltage_drop_rate =
                0.00030 *
                motor_current_;
        }


        battery_voltage_ -=
            voltage_drop_rate;


        // Battery cannot go below 18 V in this simulation.
        if (battery_voltage_ < 18.0)
        {
            battery_voltage_ = 18.0;
        }


        // =====================================================
        // BATTERY STATE OF CHARGE
        // =====================================================
        //
        // Map:
        //
        // 24 V -> 100 %
        // 18 V ->   0 %
        // =====================================================

        battery_soc_ =
            ((battery_voltage_ - 18.0) / 6.0)
            * 100.0;


        if (battery_soc_ > 100.0)
        {
            battery_soc_ = 100.0;
        }

        if (battery_soc_ < 0.0)
        {
            battery_soc_ = 0.0;
        }


        // =====================================================
        // MOTOR TEMPERATURE MODEL
        // =====================================================

        constexpr double ambient_temperature =
            28.0;


        // Approximate I^2 heating.
        const double heating =
            motor_current_ *
            motor_current_ *
            0.015;


        // Natural cooling toward ambient temperature.
        const double cooling =
            (motor_temperature_ -
             ambient_temperature)
            * 0.035;


        motor_temperature_ +=
            (heating - cooling)
            * dt;


        if (motor_temperature_ <
            ambient_temperature)
        {
            motor_temperature_ =
                ambient_temperature;
        }


        // Safety cap for simulation.
        if (motor_temperature_ > 120.0)
        {
            motor_temperature_ = 120.0;
        }


        // =====================================================
        // PUBLISH ROS 2 TOPICS
        // =====================================================

        std_msgs::msg::Float32 voltage_msg;
        std_msgs::msg::Float32 soc_msg;
        std_msgs::msg::Float32 current_msg;
        std_msgs::msg::Float32 temperature_msg;


        voltage_msg.data =
            static_cast<float>(
                battery_voltage_
            );


        soc_msg.data =
            static_cast<float>(
                battery_soc_
            );


        current_msg.data =
            static_cast<float>(
                motor_current_
            );


        temperature_msg.data =
            static_cast<float>(
                motor_temperature_
            );


        battery_voltage_pub_->publish(
            voltage_msg
        );

        battery_soc_pub_->publish(
            soc_msg
        );

        current_pub_->publish(
            current_msg
        );

        temperature_pub_->publish(
            temperature_msg
        );


        // =====================================================
        // TERMINAL OUTPUT
        // =====================================================
        //
        // Calculations happen at 10 Hz.
        //
        // But print only once per second so the terminal remains
        // readable.
        // =====================================================

        update_counter_++;


        if (update_counter_ >= 10)
        {
            update_counter_ = 0;


            RCLCPP_INFO(
                this->get_logger(),

                "Speed: %.2f m/s | "
                "Rotation: %.2f rad/s | "
                "Current: %.2f A | "
                "Battery: %.3f V | "
                "SOC: %.1f %% | "
                "Temp: %.2f C",

                linear_velocity_,
                angular_velocity_,
                motor_current_,
                battery_voltage_,
                battery_soc_,
                motor_temperature_
            );
        }
    }


    // =========================================================
    // ROS INTERFACES
    // =========================================================

    rclcpp::Subscription<
        nav_msgs::msg::Odometry
    >::SharedPtr odom_sub_;


    rclcpp::Publisher<
        std_msgs::msg::Float32
    >::SharedPtr battery_voltage_pub_;


    rclcpp::Publisher<
        std_msgs::msg::Float32
    >::SharedPtr battery_soc_pub_;


    rclcpp::Publisher<
        std_msgs::msg::Float32
    >::SharedPtr current_pub_;


    rclcpp::Publisher<
        std_msgs::msg::Float32
    >::SharedPtr temperature_pub_;


    rclcpp::TimerBase::SharedPtr timer_;


    // =========================================================
    // ROBOT STATE
    // =========================================================

    double linear_velocity_;
    double angular_velocity_;


    // =========================================================
    // MAINTENANCE STATE
    // =========================================================

    double battery_voltage_;
    double battery_soc_;

    double motor_current_;
    double motor_temperature_;


    // =========================================================
    // SAFETY / DISPLAY
    // =========================================================

    rclcpp::Time last_odom_time_;

    int update_counter_;
};


// =============================================================
// MAIN
// =============================================================

int main(
    int argc,
    char * argv[])
{
    rclcpp::init(
        argc,
        argv
    );


    auto node =
        std::make_shared<
            MaintenanceMonitor
        >();


    rclcpp::spin(
        node
    );


    rclcpp::shutdown();

    return 0;
}