#include <chrono>
#include <cmath>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <memory>
#include <string>

#include "rclcpp/rclcpp.hpp"
#include "nav_msgs/msg/odometry.hpp"
#include "std_msgs/msg/float32.hpp"

using namespace std::chrono_literals;


class MaintenanceDataLogger : public rclcpp::Node
{
public:
    MaintenanceDataLogger()
    : Node("maintenance_data_logger"),
      linear_speed_(0.0),
      angular_speed_(0.0),
      motor_current_(0.0),
      motor_temperature_(0.0),
      battery_voltage_(0.0),
      battery_soc_(0.0),
      received_odom_(false),
      received_current_(false),
      received_temperature_(false),
      received_voltage_(false),
      received_soc_(false),
      sample_counter_(0),
      warning_counter_(0)
    {
        const char * home = std::getenv("HOME");

        if (home == nullptr)
        {
            throw std::runtime_error("HOME environment variable not found");
        }

        data_directory_ =
            std::string(home) +
            "/robot_maintenance_ws/data";

        std::filesystem::create_directories(
            data_directory_
        );

        csv_file_path_ =
            data_directory_ +
            "/maintenance_data.csv";

        bool file_exists =
            std::filesystem::exists(
                csv_file_path_
            );

        csv_file_.open(
            csv_file_path_,
            std::ios::out |
            std::ios::app
        );

        if (!csv_file_.is_open())
        {
            throw std::runtime_error(
                "Could not open CSV file"
            );
        }

        if (!file_exists)
        {
            csv_file_
                << "timestamp,"
                << "linear_speed,"
                << "angular_speed,"
                << "motor_current,"
                << "motor_temperature,"
                << "battery_voltage,"
                << "battery_soc"
                << "\n";

            csv_file_.flush();
        }

        const auto now =
            this->now();

        last_odom_time_ = now;
        last_current_time_ = now;
        last_temperature_time_ = now;
        last_voltage_time_ = now;
        last_soc_time_ = now;


        odom_sub_ =
            this->create_subscription<nav_msgs::msg::Odometry>(
                "/odom",
                10,
                std::bind(
                    &MaintenanceDataLogger::odom_callback,
                    this,
                    std::placeholders::_1
                )
            );

        current_sub_ =
            this->create_subscription<std_msgs::msg::Float32>(
                "/motor_current",
                10,
                std::bind(
                    &MaintenanceDataLogger::current_callback,
                    this,
                    std::placeholders::_1
                )
            );

        temperature_sub_ =
            this->create_subscription<std_msgs::msg::Float32>(
                "/motor_temperature",
                10,
                std::bind(
                    &MaintenanceDataLogger::temperature_callback,
                    this,
                    std::placeholders::_1
                )
            );

        voltage_sub_ =
            this->create_subscription<std_msgs::msg::Float32>(
                "/battery_voltage",
                10,
                std::bind(
                    &MaintenanceDataLogger::voltage_callback,
                    this,
                    std::placeholders::_1
                )
            );

        soc_sub_ =
            this->create_subscription<std_msgs::msg::Float32>(
                "/battery_soc",
                10,
                std::bind(
                    &MaintenanceDataLogger::soc_callback,
                    this,
                    std::placeholders::_1
                )
            );


        timer_ =
            this->create_wall_timer(
                200ms,
                std::bind(
                    &MaintenanceDataLogger::save_data,
                    this
                )
            );


        RCLCPP_INFO(
            this->get_logger(),
            "========================================"
        );

        RCLCPP_INFO(
            this->get_logger(),
            "Maintenance data logger started"
        );

        RCLCPP_INFO(
            this->get_logger(),
            "CSV file: %s",
            csv_file_path_.c_str()
        );

        RCLCPP_INFO(
            this->get_logger(),
            "Logging frequency: 5 Hz"
        );

        RCLCPP_INFO(
            this->get_logger(),
            "Freshness timeout: 1.0 second"
        );

        RCLCPP_INFO(
            this->get_logger(),
            "========================================"
        );
    }


    ~MaintenanceDataLogger()
    {
        if (csv_file_.is_open())
        {
            csv_file_.flush();
            csv_file_.close();
        }
    }


private:

    void odom_callback(
        const nav_msgs::msg::Odometry::SharedPtr msg)
    {
        const double vx =
            msg->twist.twist.linear.x;

        const double vy =
            msg->twist.twist.linear.y;

        linear_speed_ =
            std::sqrt(
                vx * vx +
                vy * vy
            );

        angular_speed_ =
            std::abs(
                msg->twist.twist.angular.z
            );

        received_odom_ = true;
        last_odom_time_ = this->now();
    }


    void current_callback(
        const std_msgs::msg::Float32::SharedPtr msg)
    {
        motor_current_ = msg->data;

        received_current_ = true;
        last_current_time_ = this->now();
    }


    void temperature_callback(
        const std_msgs::msg::Float32::SharedPtr msg)
    {
        motor_temperature_ = msg->data;

        received_temperature_ = true;
        last_temperature_time_ = this->now();
    }


    void voltage_callback(
        const std_msgs::msg::Float32::SharedPtr msg)
    {
        battery_voltage_ = msg->data;

        received_voltage_ = true;
        last_voltage_time_ = this->now();
    }


    void soc_callback(
        const std_msgs::msg::Float32::SharedPtr msg)
    {
        battery_soc_ = msg->data;

        received_soc_ = true;
        last_soc_time_ = this->now();
    }


    bool all_data_received() const
    {
        return
            received_odom_ &&
            received_current_ &&
            received_temperature_ &&
            received_voltage_ &&
            received_soc_;
    }


    bool all_data_fresh()
    {
        const auto now =
            this->now();

        constexpr double timeout =
            1.0;

        const double odom_age =
            (now - last_odom_time_).seconds();

        const double current_age =
            (now - last_current_time_).seconds();

        const double temperature_age =
            (now - last_temperature_time_).seconds();

        const double voltage_age =
            (now - last_voltage_time_).seconds();

        const double soc_age =
            (now - last_soc_time_).seconds();


        return
            odom_age < timeout &&
            current_age < timeout &&
            temperature_age < timeout &&
            voltage_age < timeout &&
            soc_age < timeout;
    }


    void save_data()
    {
        if (!all_data_received())
        {
            warning_counter_++;

            if (warning_counter_ >= 25)
            {
                warning_counter_ = 0;

                RCLCPP_WARN(
                    this->get_logger(),
                    "Waiting for initial data from all required topics"
                );
            }

            return;
        }


        if (!all_data_fresh())
        {
            warning_counter_++;

            if (warning_counter_ >= 25)
            {
                warning_counter_ = 0;

                RCLCPP_WARN(
                    this->get_logger(),
                    "Stale data detected - CSV logging paused"
                );
            }

            return;
        }


        warning_counter_ = 0;


        const double timestamp =
            this->now().seconds();


        csv_file_
            << std::fixed
            << std::setprecision(6)

            << timestamp
            << ","

            << linear_speed_
            << ","

            << angular_speed_
            << ","

            << motor_current_
            << ","

            << motor_temperature_
            << ","

            << battery_voltage_
            << ","

            << battery_soc_

            << "\n";


        csv_file_.flush();


        sample_counter_++;


        if (sample_counter_ >= 25)
        {
            sample_counter_ = 0;

            RCLCPP_INFO(
                this->get_logger(),

                "DATA SAVED | "
                "Speed %.2f | "
                "Current %.2f A | "
                "Temp %.2f C | "
                "Battery %.2f V | "
                "SOC %.1f%%",

                linear_speed_,
                motor_current_,
                motor_temperature_,
                battery_voltage_,
                battery_soc_
            );
        }
    }


    rclcpp::Subscription<
        nav_msgs::msg::Odometry
    >::SharedPtr odom_sub_;

    rclcpp::Subscription<
        std_msgs::msg::Float32
    >::SharedPtr current_sub_;

    rclcpp::Subscription<
        std_msgs::msg::Float32
    >::SharedPtr temperature_sub_;

    rclcpp::Subscription<
        std_msgs::msg::Float32
    >::SharedPtr voltage_sub_;

    rclcpp::Subscription<
        std_msgs::msg::Float32
    >::SharedPtr soc_sub_;


    rclcpp::TimerBase::SharedPtr timer_;


    std::ofstream csv_file_;

    std::string data_directory_;
    std::string csv_file_path_;


    double linear_speed_;
    double angular_speed_;

    double motor_current_;
    double motor_temperature_;

    double battery_voltage_;
    double battery_soc_;


    bool received_odom_;
    bool received_current_;
    bool received_temperature_;
    bool received_voltage_;
    bool received_soc_;


    rclcpp::Time last_odom_time_;
    rclcpp::Time last_current_time_;
    rclcpp::Time last_temperature_time_;
    rclcpp::Time last_voltage_time_;
    rclcpp::Time last_soc_time_;


    int sample_counter_;
    int warning_counter_;
};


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
            MaintenanceDataLogger
        >();

    rclcpp::spin(
        node
    );

    rclcpp::shutdown();

    return 0;
}