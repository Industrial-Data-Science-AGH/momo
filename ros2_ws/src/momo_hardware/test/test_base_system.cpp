// Copyright 2026 Industrial Data Science AGH

// The plugin against a scripted MCU on a pty: start-up, directions and every fault it must survive.

#include <fcntl.h>
#include <gtest/gtest.h>
#include <poll.h>
#include <pty.h>
#include <termios.h>
#include <unistd.h>

#include <atomic>
#include <chrono>
#include <cmath>
#include <memory>
#include <mutex>
#include <string>
#include <thread>
#include <vector>

#include "momo_hardware/momo_base_system.hpp"
#include "momo_hardware/protocol.hpp"

using hardware_interface::CallbackReturn;
using hardware_interface::return_type;
using namespace std::chrono_literals;
namespace protocol = momo_hardware::protocol;

namespace
{

const std::vector<std::string> kWheels = {"front_left", "front_right", "rear_left", "rear_right"};

/// Answers like the firmware, but the test decides what goes wrong.
class ScriptedMcu
{
public:
  ScriptedMcu()
  {
    char name[128];
    termios raw{};
    cfmakeraw(&raw);
    raw.c_cc[VMIN] = 1;
    EXPECT_EQ(openpty(&master_, &slave_, name, &raw, nullptr), 0);
    port = name;
    thread_ = std::thread([this] {run();});
  }

  ~ScriptedMcu() {unplug();}

  void unplug()
  {
    if (thread_.joinable()) {
      stop_ = true;
      thread_.join();
      close(master_);
      close(slave_);
    }
  }

  std::string last_velocity()
  {
    std::lock_guard<std::mutex> lock(mutex_);
    return last_velocity_;
  }

  std::string port;
  std::atomic<bool> silent{false};
  std::atomic<int> version{protocol::kVersion};
  std::atomic<int> flags{protocol::kReset};
  std::atomic<int> enables{0};
  std::atomic<int> timeout_ms{200};

private:
  void send(const std::string & payload)
  {
    const auto data = protocol::frame(payload);
    EXPECT_EQ(::write(master_, data.data(), data.size()), static_cast<ssize_t>(data.size()));
  }

  void handle(const std::string & line)
  {
    const auto payload = line.substr(1, line.find('*') - 1);
    if (payload[0] == 'V') {
      std::lock_guard<std::mutex> lock(mutex_);
      last_velocity_ = payload;
    } else if (payload == "E 1") {
      ++enables;
      if (!(flags & protocol::kEstop)) {flags |= protocol::kEnabled;}
    } else if (payload == "E 0") {
      flags &= ~protocol::kEnabled;
    } else {
      if (payload[0] == 'Q') {flags &= ~protocol::kReset;}
      if (payload[0] == 'T') {timeout_ms = std::stoi(payload.substr(2));}
      send("I " + std::to_string(version) + " " + std::to_string(timeout_ms) + " 0 0 0 0");
    }
  }

  void run()
  {
    std::string buffer;
    int seq = 0;
    while (!stop_) {
      pollfd fd{master_, POLLIN, 0};
      if (poll(&fd, 1, 5) > 0) {
        char data[256];
        const auto n = ::read(master_, data, sizeof(data));
        buffer.append(data, n > 0 ? n : 0);
        for (size_t end; (end = buffer.find('\n')) != std::string::npos; buffer.erase(0, end + 1)) {
          if (!silent) {handle(buffer.substr(0, end));}
        }
      }
      if (!silent) {
        char text[96];
        snprintf(
          text, sizeof(text), "S %d %02X 1000 2000 3000 4000 100 200 300 400",
          seq++ % 256, static_cast<unsigned>(flags.load()));
        send(text);
      }
    }
  }

  int master_ = -1, slave_ = -1;
  std::atomic<bool> stop_{false};
  std::mutex mutex_;
  std::string last_velocity_;
  std::thread thread_;
};

class BaseSystem : public ::testing::Test
{
protected:
  hardware_interface::HardwareInfo info(const std::string & port)
  {
    hardware_interface::HardwareInfo info;
    info.name = "momo_real";
    info.type = "system";
    info.hardware_plugin_name = "momo_hardware/MomoBaseSystem";
    info.hardware_parameters = {{"port", port}, {"baud", "115200"}, {"cmd_timeout", "0.15"}};
    // Deliberately not in the protocol order: wheels are matched by name.
    for (int i : {3, 1, 2, 0}) {
      hardware_interface::ComponentInfo joint;
      joint.name = kWheels[i] + "_wheel_joint";
      joint.type = "joint";
      joint.parameters["direction"] = i % 2 ? "-1" : "1";
      const auto interface = [](const std::string & name) {
          hardware_interface::InterfaceInfo result;
          result.name = name;
          result.data_type = "double";
          return result;
        };
      joint.command_interfaces = {interface("velocity")};
      joint.state_interfaces = {interface("position"), interface("velocity")};
      info.joints.push_back(joint);
    }
    return info;
  }

  CallbackReturn init(const hardware_interface::HardwareInfo & info)
  {
    system = std::make_unique<momo_hardware::MomoBaseSystem>();
    hardware_interface::HardwareComponentParams params;
    params.hardware_info = info;
    params.clock = std::make_shared<rclcpp::Clock>(RCL_STEADY_TIME);
    const auto result = system->init(params);
    if (result == CallbackReturn::SUCCESS) {
      states = system->on_export_state_interfaces();
      commands = system->on_export_command_interfaces();
    }
    return result;
  }

  void start()
  {
    ASSERT_EQ(init(info(mcu.port)), CallbackReturn::SUCCESS);
    ASSERT_EQ(system->on_configure(none), CallbackReturn::SUCCESS);
    ASSERT_EQ(system->on_activate(none), CallbackReturn::SUCCESS);
  }

  /// Run the control loop at 100 Hz; stops at the first error.
  return_type spin(std::chrono::milliseconds duration)
  {
    const auto end = std::chrono::steady_clock::now() + duration;
    while (std::chrono::steady_clock::now() < end) {
      if (
        system->read(rclcpp::Time(), period) != return_type::OK ||
        system->write(rclcpp::Time(), period) != return_type::OK)
      {
        return return_type::ERROR;
      }
      std::this_thread::sleep_for(10ms);
    }
    return return_type::OK;
  }

  void command_all(double velocity)
  {
    for (const auto & wheel : kWheels) {
      system->set_command(wheel + "_wheel_joint/velocity", velocity);
    }
  }

  ScriptedMcu mcu;
  std::unique_ptr<momo_hardware::MomoBaseSystem> system;
  std::vector<hardware_interface::StateInterface::ConstSharedPtr> states;
  std::vector<hardware_interface::CommandInterface::SharedPtr> commands;
  const rclcpp_lifecycle::State none;
  const rclcpp::Duration period{10ms};
};

}  // namespace

TEST_F(BaseSystem, MapsWheelsByNameAndAppliesDirections)
{
  start();
  EXPECT_EQ(mcu.timeout_ms, 150);
  ASSERT_EQ(spin(100ms), return_type::OK);  // commands are still NaN: must be sent as zero
  EXPECT_EQ(mcu.last_velocity(), "V 0 0 0 0");
  for (int i = 0; i < 4; ++i) {
    const auto joint = kWheels[i] + "_wheel_joint/";
    const double sign = i % 2 ? -1 : 1;
    EXPECT_DOUBLE_EQ(system->get_state<double>(joint + "position"), sign * (i + 1));
    EXPECT_DOUBLE_EQ(system->get_state<double>(joint + "velocity"), sign * (i + 1) / 10);
    system->set_command(joint + "velocity", i + 1.0);
  }
  ASSERT_EQ(spin(100ms), return_type::OK);
  EXPECT_EQ(mcu.last_velocity(), "V 1000 -2000 3000 -4000");
}

TEST_F(BaseSystem, DeactivationStopsAndDisables)
{
  start();
  command_all(1.0);
  spin(50ms);
  EXPECT_EQ(system->on_deactivate(none), CallbackReturn::SUCCESS);
  std::this_thread::sleep_for(50ms);
  EXPECT_EQ(mcu.last_velocity(), "V 0 0 0 0");
  EXPECT_EQ(mcu.flags, 0);
}

TEST_F(BaseSystem, EstopKeepsTheLinkAndNeedsZeroCommandToResume)
{
  start();
  ASSERT_EQ(spin(100ms), return_type::OK);
  ASSERT_TRUE(mcu.flags & protocol::kEnabled);
  command_all(1.0);
  mcu.flags = protocol::kEstop;
  ASSERT_EQ(spin(100ms), return_type::OK);
  mcu.flags = 0;  // released, but the old command is still there
  mcu.enables = 0;
  ASSERT_EQ(spin(800ms), return_type::OK);
  EXPECT_EQ(mcu.enables, 0);
  command_all(0.0);
  ASSERT_EQ(spin(300ms), return_type::OK);
  EXPECT_EQ(mcu.enables, 0);
  ASSERT_EQ(spin(400ms), return_type::OK);
  EXPECT_TRUE(mcu.flags & protocol::kEnabled);
}

TEST_F(BaseSystem, SilentMcuIsAnErrorAfterTheTimeout)
{
  start();
  ASSERT_EQ(spin(100ms), return_type::OK);
  mcu.silent = true;
  ASSERT_EQ(spin(100ms), return_type::OK);
  const auto begin = std::chrono::steady_clock::now();
  EXPECT_EQ(spin(1000ms), return_type::ERROR);
  EXPECT_LT(std::chrono::steady_clock::now() - begin, 150ms);
}

TEST_F(BaseSystem, UnpluggedPortIsAnErrorAndCanBeConfiguredAgain)
{
  start();
  ASSERT_EQ(spin(50ms), return_type::OK);
  mcu.unplug();
  EXPECT_EQ(spin(100ms), return_type::ERROR);
  EXPECT_EQ(system->on_error(none), CallbackReturn::SUCCESS);  // back to unconfigured
  EXPECT_EQ(system->on_configure(none), CallbackReturn::ERROR);  // the port does not exist now
}

TEST_F(BaseSystem, RestartOfTheMcuIsAnError)
{
  start();
  ASSERT_EQ(spin(50ms), return_type::OK);
  mcu.flags = protocol::kReset;
  EXPECT_EQ(spin(100ms), return_type::ERROR);
}

TEST_F(BaseSystem, EncoderFaultIsAnError)
{
  start();
  ASSERT_EQ(spin(50ms), return_type::OK);
  mcu.flags = 0x20;
  EXPECT_EQ(spin(100ms), return_type::ERROR);
}

TEST_F(BaseSystem, OtherProtocolVersionIsRefused)
{
  mcu.version = protocol::kVersion + 1;
  ASSERT_EQ(init(info(mcu.port)), CallbackReturn::SUCCESS);
  EXPECT_EQ(system->on_configure(none), CallbackReturn::ERROR);
}

TEST_F(BaseSystem, ConfigureGivesUpWhenNobodyAnswers)
{
  mcu.silent = true;
  ASSERT_EQ(init(info(mcu.port)), CallbackReturn::SUCCESS);
  const auto begin = std::chrono::steady_clock::now();
  EXPECT_EQ(system->on_configure(none), CallbackReturn::ERROR);
  EXPECT_LT(std::chrono::steady_clock::now() - begin, 7s);
}

TEST_F(BaseSystem, WrongParametersAreRefused)
{
  const auto refused = [this](auto change) {
      auto wrong = info(mcu.port);
      change(wrong);
      return init(wrong) == CallbackReturn::ERROR;
    };
  EXPECT_TRUE(refused([](auto & i) {i.hardware_parameters.erase("port");}));
  EXPECT_TRUE(refused([](auto & i) {i.hardware_parameters["baud"] = "123";}));
  EXPECT_TRUE(refused([](auto & i) {i.hardware_parameters["cmd_timeout"] = "0";}));
  EXPECT_TRUE(refused([](auto & i) {i.hardware_parameters["cmd_timeout"] = "fast";}));
  EXPECT_TRUE(refused([](auto & i) {i.joints[0].parameters["direction"] = "2";}));
  EXPECT_TRUE(refused([](auto & i) {i.joints[0].name = "other_joint";}));
  EXPECT_TRUE(refused([](auto & i) {i.joints.pop_back();}));
}
