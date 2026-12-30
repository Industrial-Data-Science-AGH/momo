// Copyright 2026 Industrial Data Science AGH

#include "momo_hardware/protocol.hpp"

#include <algorithm>
#include <charconv>
#include <cstdio>
#include <limits>

namespace momo_hardware::protocol
{

namespace
{

/// Takes space separated numbers one by one; remembers the first mistake.
class Fields
{
public:
  explicit Fields(std::string_view text)
  : text_(text) {}

  int64_t number(int64_t low, int64_t high, int base = 10, size_t exact_digits = 0)
  {
    int64_t value = 0;
    if (text_.empty() || text_[0] != ' ') {
      ok_ = false;
      return 0;
    }
    text_.remove_prefix(1);
    const auto end = std::min(text_.find(' '), text_.size());
    const auto result = std::from_chars(text_.data(), text_.data() + end, value, base);
    ok_ = ok_ && result.ec == std::errc() && result.ptr == text_.data() + end &&
      value >= low && value <= high && (exact_digits == 0 || end == exact_digits);
    text_.remove_prefix(end);
    return value;
  }

  bool complete() const {return ok_ && text_.empty();}

private:
  std::string_view text_;
  bool ok_ = true;
};

std::optional<Message> parse_payload(std::string_view payload)
{
  constexpr int64_t kInt32Min = std::numeric_limits<int32_t>::min();
  constexpr int64_t kInt32Max = std::numeric_limits<int32_t>::max();
  if (payload.empty()) {
    return std::nullopt;
  }
  Fields fields(payload.substr(1));
  if (payload[0] == 'S') {
    State state;
    state.seq = static_cast<uint8_t>(fields.number(0, 255));
    state.flags = static_cast<uint8_t>(fields.number(0, 255, 16, 2));
    for (auto & p : state.position_mrad) {
      p = static_cast<int32_t>(fields.number(kInt32Min, kInt32Max));
    }
    for (auto & v : state.velocity_mrad_s) {
      v = static_cast<int32_t>(fields.number(-kMaxVelocity, kMaxVelocity));
    }
    if (fields.complete()) {return state;}
  } else if (payload[0] == 'I') {
    Info info;
    info.version = static_cast<int>(fields.number(0, 255));
    info.cmd_timeout_ms = static_cast<int>(fields.number(0, kMaxTimeoutMs));
    for (auto & gain : info.gains) {
      gain = static_cast<int32_t>(fields.number(0, 32767));
    }
    if (fields.complete()) {return info;}
  }
  return std::nullopt;
}

std::optional<Message> parse_line(std::string_view line)
{
  if (!line.empty() && line.back() == '\r') {
    line.remove_suffix(1);
  }
  const auto star = line.find('*');
  if (star == std::string_view::npos || line.size() - star != 5) {
    return std::nullopt;
  }
  uint16_t crc = 0;
  const auto end = line.data() + line.size();
  const auto result = std::from_chars(line.data() + star + 1, end, crc, 16);
  if (result.ec != std::errc() || result.ptr != end || crc != crc16(line.substr(0, star))) {
    return std::nullopt;
  }
  return parse_payload(line.substr(0, star));
}

}  // namespace

uint16_t crc16(std::string_view data)
{
  uint16_t crc = 0xFFFF;
  for (const char c : data) {
    crc ^= static_cast<uint16_t>(static_cast<uint8_t>(c) << 8);
    for (int bit = 0; bit < 8; ++bit) {
      crc = static_cast<uint16_t>(crc & 0x8000 ? (crc << 1) ^ 0x1021 : crc << 1);
    }
  }
  return crc;
}

std::string frame(std::string_view payload)
{
  char tail[8];
  std::snprintf(tail, sizeof(tail), "*%04X\n", static_cast<unsigned>(crc16(payload)));
  return "$" + std::string(payload) + tail;
}

std::string query() {return frame("Q");}

std::string enable(bool on) {return frame(on ? "E 1" : "E 0");}

std::string velocity(std::array<int32_t, 4> mrad_s)
{
  std::string payload = "V";
  for (const auto v : mrad_s) {
    payload += ' ' + std::to_string(std::clamp(v, -kMaxVelocity, kMaxVelocity));
  }
  return frame(payload);
}

std::string cmd_timeout(int ms) {return frame("T " + std::to_string(ms));}

std::optional<Message> Parser::feed(char c)
{
  if (c == '$') {  // always a new frame, also when the previous one was cut
    inside_ = true;
    size_ = 0;
  } else if (inside_ && c == '\n') {
    inside_ = false;
    return parse_line({buffer_.data(), size_});
  } else if (inside_ && size_ == buffer_.size()) {
    inside_ = false;
  } else if (inside_) {
    buffer_[size_++] = c;
  }
  return std::nullopt;
}

}  // namespace momo_hardware::protocol
