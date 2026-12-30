// Copyright 2026 Industrial Data Science AGH

// ros2_control plugin of the Momo mecanum base (hw:=real).

#ifndef MOMO_HARDWARE__MOMO_BASE_SYSTEM_HPP_
#define MOMO_HARDWARE__MOMO_BASE_SYSTEM_HPP_

#include <array>
#include <chrono>
#include <functional>
#include <optional>
#include <string>

#include "hardware_interface/system_interface.hpp"
#include "momo_hardware/protocol.hpp"
#include "momo_hardware/serial_port.hpp"

namespace momo_hardware
{

/**
 * Sends wheel velocities to the MCU and reads wheel positions and velocities back.
 *
 * Lost link, MCU restart and encoder faults make read() fail: ros2_control then stops the
 * controllers and the component goes back to "unconfigured", from where it can be started again.
 * E-STOP is not an error: odometry stays alive, and the drives are enabled again once the button
 * is released and the command has been zero for kStandstill.
 */
class MomoBaseSystem : public hardware_interface::SystemInterface
{
public:
  using CallbackReturn = hardware_interface::CallbackReturn;

  CallbackReturn on_init(
    const hardware_interface::HardwareComponentInterfaceParams & params) override;
  CallbackReturn on_configure(const rclcpp_lifecycle::State & previous) override;
  CallbackReturn on_activate(const rclcpp_lifecycle::State & previous) override;
  CallbackReturn on_deactivate(const rclcpp_lifecycle::State & previous) override;
  CallbackReturn on_cleanup(const rclcpp_lifecycle::State & previous) override;
  CallbackReturn on_shutdown(const rclcpp_lifecycle::State & previous) override;
  CallbackReturn on_error(const rclcpp_lifecycle::State & previous) override;

  hardware_interface::return_type read(
    const rclcpp::Time & time, const rclcpp::Duration & period) override;
  hardware_interface::return_type write(
    const rclcpp::Time & time, const rclcpp::Duration & period) override;

private:
  using Clock = std::chrono::steady_clock;

  struct Wheel
  {
    std::string position, velocity;  // interface names
    double direction = 1.0;
  };

  /// Read everything that has arrived. False when the port is gone.
  bool receive();
  /// Repeat a request until the condition holds.
  bool request(
    const std::string & data, const std::function<bool()> & done, std::chrono::milliseconds limit);
  void publish_state();
  void log_flag_changes();
  void stop_and_close();

  std::array<Wheel, 4> wheels_;  // in the protocol order
  std::string port_name_;
  int baud_ = 0;
  std::chrono::milliseconds timeout_{0};

  SerialPort port_;
  protocol::Parser parser_;
  std::optional<protocol::Info> info_reply_;
  std::optional<protocol::State> state_;
  Clock::time_point state_time_;
  Clock::time_point standstill_since_;
  uint8_t logged_flags_ = 0;
  unsigned lost_frames_ = 0;
};

}  // namespace momo_hardware

#endif  // MOMO_HARDWARE__MOMO_BASE_SYSTEM_HPP_
