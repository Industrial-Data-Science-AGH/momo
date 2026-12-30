// Copyright 2026 Industrial Data Science AGH

#include "momo_hardware/momo_base_system.hpp"

#include <algorithm>
#include <cmath>
#include <stdexcept>
#include <system_error>
#include <thread>

#include "hardware_interface/lexical_casts.hpp"
#include "pluginlib/class_list_macros.hpp"
#include "rclcpp/logging.hpp"

namespace momo_hardware
{

using hardware_interface::return_type;
using namespace std::chrono_literals;

namespace
{
constexpr std::array<const char *, 4> kJoints = {
  "front_left_wheel_joint", "front_right_wheel_joint",
  "rear_left_wheel_joint", "rear_right_wheel_joint"};

// Opening the port resets an Arduino Nano; its bootloader needs up to 2 s.
constexpr auto kStartupLimit = 5s;
constexpr auto kReplyLimit = 500ms;
constexpr auto kResendPeriod = 100ms;
// How long the command must be zero before the drives are enabled again after an E-STOP.
constexpr auto kStandstill = 500ms;
}  // namespace

hardware_interface::CallbackReturn MomoBaseSystem::on_init(
  const hardware_interface::HardwareComponentInterfaceParams & params)
{
  if (SystemInterface::on_init(params) != CallbackReturn::SUCCESS) {
    return CallbackReturn::ERROR;
  }
  const auto & info = get_hardware_info();
  const auto parameter = [&info](const std::string & name) {
      const auto found = info.hardware_parameters.find(name);
      if (found == info.hardware_parameters.end()) {
        throw std::invalid_argument("missing parameter " + name);
      }
      return found->second;
    };
  try {
    port_name_ = parameter("port");
    baud_ = hardware_interface::stoi32(parameter("baud"));
    if (!SerialPort::is_supported(baud_)) {
      throw std::invalid_argument("unsupported baud " + std::to_string(baud_));
    }
    const double timeout_ms = 1000 * hardware_interface::stod(parameter("cmd_timeout"));
    if (!(timeout_ms >= protocol::kMinTimeoutMs && timeout_ms <= protocol::kMaxTimeoutMs)) {
      throw std::invalid_argument("cmd_timeout must be between 0.02 and 2 s");
    }
    timeout_ = std::chrono::milliseconds(std::lround(timeout_ms));

    if (info.joints.size() != kJoints.size()) {
      throw std::invalid_argument("expected exactly four wheel joints");
    }
    for (size_t i = 0; i < kJoints.size(); ++i) {
      const std::string name = kJoints[i];
      const auto joint = std::find_if(
        info.joints.begin(), info.joints.end(), [&](const auto & j) {return j.name == name;});
      if (joint == info.joints.end()) {
        throw std::invalid_argument("missing joint " + name);
      }
      const auto direction = joint->parameters.find("direction");
      const double sign = direction == joint->parameters.end() ?
        1.0 : hardware_interface::stod(direction->second);
      if (std::abs(sign) != 1.0) {
        throw std::invalid_argument("direction of " + name + " must be 1 or -1");
      }
      wheels_[i] = {name + "/position", name + "/velocity", sign};
    }
  } catch (const std::exception & error) {
    RCLCPP_FATAL(get_logger(), "Wrong parameters in the <ros2_control> tag: %s", error.what());
    return CallbackReturn::ERROR;
  }
  return CallbackReturn::SUCCESS;
}

hardware_interface::CallbackReturn MomoBaseSystem::on_configure(const rclcpp_lifecycle::State &)
{
  const char * port = port_name_.c_str();
  try {
    port_.open(port_name_, baud_);
  } catch (const std::system_error & error) {
    RCLCPP_ERROR(
      get_logger(), "Cannot open %s: %s. Is the cable connected and are you in the dialout group?",
      port, error.what());
    return CallbackReturn::ERROR;
  }
  parser_ = {};
  info_reply_.reset();
  state_.reset();
  lost_frames_ = 0;

  if (!request(protocol::query(), [this] {return info_reply_.has_value();}, kStartupLimit)) {
    RCLCPP_ERROR(get_logger(), "No answer from the base MCU on %s at %d baud.", port, baud_);
    port_.close();
    return CallbackReturn::ERROR;
  }
  if (info_reply_->version != protocol::kVersion) {
    RCLCPP_ERROR(
      get_logger(), "The base MCU speaks protocol version %d, this plugin needs %d.",
      info_reply_->version, protocol::kVersion);
    port_.close();
    return CallbackReturn::ERROR;
  }
  const auto accepted = [this] {return info_reply_->cmd_timeout_ms == timeout_.count();};
  // Only a state sent after the greeting is free of the reset flag.
  const auto has_state = [this] {return state_ && !(state_->flags & protocol::kReset);};
  if (
    !request(protocol::cmd_timeout(static_cast<int>(timeout_.count())), accepted, kReplyLimit) ||
    !request("", has_state, kReplyLimit))
  {
    RCLCPP_ERROR(get_logger(), "The base MCU on %s answers, but does not send its state.", port);
    port_.close();
    return CallbackReturn::ERROR;
  }
  logged_flags_ = 0;
  publish_state();
  RCLCPP_INFO(get_logger(), "Base MCU ready on %s.", port);
  return CallbackReturn::SUCCESS;
}

hardware_interface::CallbackReturn MomoBaseSystem::on_activate(const rclcpp_lifecycle::State &)
{
  for (const auto & wheel : wheels_) {
    set_command(wheel.velocity, 0.0);
  }
  standstill_since_ = Clock::now() - kStandstill;  // write() may enable the drives at once
  return CallbackReturn::SUCCESS;
}

hardware_interface::CallbackReturn MomoBaseSystem::on_deactivate(const rclcpp_lifecycle::State &)
{
  port_.write(protocol::velocity({0, 0, 0, 0}) + protocol::enable(false));
  return CallbackReturn::SUCCESS;
}

hardware_interface::CallbackReturn MomoBaseSystem::on_cleanup(const rclcpp_lifecycle::State &)
{
  stop_and_close();
  return CallbackReturn::SUCCESS;
}

hardware_interface::CallbackReturn MomoBaseSystem::on_shutdown(const rclcpp_lifecycle::State &)
{
  stop_and_close();
  return CallbackReturn::SUCCESS;
}

hardware_interface::CallbackReturn MomoBaseSystem::on_error(const rclcpp_lifecycle::State &)
{
  stop_and_close();
  return CallbackReturn::SUCCESS;  // back to "unconfigured", so that it can be started again
}

return_type MomoBaseSystem::read(const rclcpp::Time &, const rclcpp::Duration &)
{
  if (!receive()) {
    RCLCPP_ERROR(get_logger(), "Serial port %s is gone.", port_name_.c_str());
    return return_type::ERROR;
  }
  if (Clock::now() - state_time_ > timeout_) {
    RCLCPP_ERROR(
      get_logger(), "No state from the base MCU for more than %d ms.",
      static_cast<int>(timeout_.count()));
    return return_type::ERROR;
  }
  log_flag_changes();
  if (state_->flags & protocol::kReset) {
    RCLCPP_ERROR(get_logger(), "The base MCU has restarted (power drop?).");
    return return_type::ERROR;
  }
  if (state_->flags & protocol::kEncoderMask) {
    RCLCPP_ERROR(
      get_logger(), "Encoder fault, mask 0x%X (1 FL, 2 FR, 4 RL, 8 RR).", state_->flags >> 4);
    return return_type::ERROR;
  }
  publish_state();
  return return_type::OK;
}

return_type MomoBaseSystem::write(const rclcpp::Time &, const rclcpp::Duration &)
{
  std::array<int32_t, 4> command;
  bool moving = false;
  for (size_t i = 0; i < wheels_.size(); ++i) {
    const double velocity = get_command(wheels_[i].velocity) * wheels_[i].direction * 1000;
    constexpr double kLimit = protocol::kMaxVelocity;
    command[i] = std::isfinite(velocity) ?
      static_cast<int32_t>(std::lround(std::clamp(velocity, -kLimit, kLimit))) : 0;
    moving = moving || command[i] != 0;
  }
  const auto now = Clock::now();
  bool ok = true;
  if (state_->flags & protocol::kEnabled) {
    ok = port_.write(protocol::velocity(command));
    standstill_since_ = now;
  } else if (moving || state_->flags & protocol::kEstop) {
    standstill_since_ = now;
  } else if (now - standstill_since_ >= kStandstill) {
    ok = port_.write(protocol::enable(true));
  }
  if (!ok) {
    RCLCPP_ERROR(get_logger(), "Cannot write to %s.", port_name_.c_str());
  }
  return ok ? return_type::OK : return_type::ERROR;
}

bool MomoBaseSystem::receive()
{
  char buffer[512];
  while (true) {
    const auto size = port_.read(buffer, sizeof(buffer));
    if (!size) {
      return false;
    }
    for (size_t i = 0; i < *size; ++i) {
      const auto message = parser_.feed(buffer[i]);
      if (!message) {
        continue;
      }
      if (const auto * state = std::get_if<protocol::State>(&*message)) {
        if (state_) {
          lost_frames_ += static_cast<uint8_t>(state->seq - state_->seq - 1);
        }
        state_ = *state;
        state_time_ = Clock::now();
      } else {
        info_reply_ = std::get<protocol::Info>(*message);
      }
    }
    if (*size < sizeof(buffer)) {
      return true;
    }
  }
}

bool MomoBaseSystem::request(
  const std::string & data, const std::function<bool()> & done, std::chrono::milliseconds limit)
{
  const auto end = Clock::now() + limit;
  auto next_send = Clock::now();
  while (Clock::now() < end) {
    if (!data.empty() && Clock::now() >= next_send) {
      if (!port_.write(data)) {return false;}
      next_send += kResendPeriod;
    }
    if (!receive()) {return false;}
    if (done()) {return true;}
    std::this_thread::sleep_for(2ms);
  }
  return false;
}

void MomoBaseSystem::publish_state()
{
  for (size_t i = 0; i < wheels_.size(); ++i) {
    set_state(wheels_[i].position, wheels_[i].direction * state_->position_mrad[i] / 1000);
    set_state(wheels_[i].velocity, wheels_[i].direction * state_->velocity_mrad_s[i] / 1000);
  }
}

void MomoBaseSystem::log_flag_changes()
{
  const uint8_t flags = state_->flags;
  const uint8_t changed = flags ^ logged_flags_;
  logged_flags_ = flags;
  if (changed & protocol::kEstop) {
    if (flags & protocol::kEstop) {
      RCLCPP_WARN(get_logger(), "E-STOP pressed.");
    } else {
      RCLCPP_WARN(get_logger(), "E-STOP released. Waiting for a zero velocity command to resume.");
    }
  }
  if (changed & protocol::kEnabled) {
    RCLCPP_INFO(get_logger(), "Drives %s.", flags & protocol::kEnabled ? "enabled" : "disabled");
  }
  if (changed & flags & protocol::kTimeout) {
    RCLCPP_WARN(get_logger(), "The base MCU stopped the wheels: no commands from the PC in time.");
  }
  if (lost_frames_ > 0) {
    RCLCPP_WARN_THROTTLE(
      get_logger(), *get_clock(), 5000, "Lost %u state frames since the start.", lost_frames_);
  }
}

void MomoBaseSystem::stop_and_close()
{
  if (port_.is_open()) {
    port_.write(protocol::velocity({0, 0, 0, 0}) + protocol::enable(false));
    port_.close();
  }
}

}  // namespace momo_hardware

PLUGINLIB_EXPORT_CLASS(momo_hardware::MomoBaseSystem, hardware_interface::SystemInterface)
