// Copyright 2026 Industrial Data Science AGH

// The PC side of docs/base_protocol.md: encodes commands, decodes state. No ROS here.

#ifndef MOMO_HARDWARE__PROTOCOL_HPP_
#define MOMO_HARDWARE__PROTOCOL_HPP_

#include <array>
#include <cstdint>
#include <optional>
#include <string>
#include <string_view>
#include <variant>

namespace momo_hardware::protocol
{

constexpr int kVersion = 1;
constexpr int32_t kMaxVelocity = 32767;  // mrad/s
constexpr int kMinTimeoutMs = 20;
constexpr int kMaxTimeoutMs = 2000;

enum Flags : uint8_t
{
  kEnabled = 0x01,
  kEstop = 0x02,
  kTimeout = 0x04,
  kReset = 0x08,         // the MCU has started and has not seen Q yet
  kEncoderMask = 0xF0,   // one bit per wheel, 0x10 is the front left one
};

/// Wheel order everywhere: front left, front right, rear left, rear right.
struct State
{
  uint8_t seq;
  uint8_t flags;
  std::array<int32_t, 4> position_mrad;
  std::array<int32_t, 4> velocity_mrad_s;
};

struct Info
{
  int version;
  int cmd_timeout_ms;
  std::array<int32_t, 4> gains;
};

using Message = std::variant<State, Info>;

/// CRC-16/CCITT-FALSE.
uint16_t crc16(std::string_view data);

/// Wrap a payload: $payload*CRC and a newline.
std::string frame(std::string_view payload);

std::string query();
std::string enable(bool on);
std::string velocity(std::array<int32_t, 4> mrad_s);
std::string cmd_timeout(int ms);

/// Finds valid messages in a byte stream and silently drops everything else.
class Parser
{
public:
  std::optional<Message> feed(char c);

private:
  std::array<char, 104> buffer_;  // the longest line from the MCU has 90 characters
  size_t size_ = 0;
  bool inside_ = false;
};

}  // namespace momo_hardware::protocol

#endif  // MOMO_HARDWARE__PROTOCOL_HPP_
