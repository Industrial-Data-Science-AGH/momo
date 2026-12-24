#include "protocol.h"

namespace {

char hex_digit(uint8_t value) { return value < 10 ? '0' + value : 'A' + value - 10; }

int8_t hex_value(char c) {
  if (c >= '0' && c <= '9') return c - '0';
  if (c >= 'A' && c <= 'F') return c - 'A' + 10;
  if (c >= 'a' && c <= 'f') return c - 'a' + 10;
  return -1;
}

// Subtracting powers of ten is much faster than division on the ATmega.
char *append_int(char *out, int32_t value) {
  static const uint32_t powers[] = {1000000000, 100000000, 10000000, 1000000, 100000,
                                    10000,      1000,      100,      10,      1};
  uint32_t rest = value;
  *out++ = ' ';
  if (value < 0) {
    *out++ = '-';
    rest = 0 - rest;
  }
  bool started = false;
  for (uint8_t i = 0; i < 10; ++i) {
    char digit = '0';
    while (rest >= powers[i]) {
      rest -= powers[i];
      ++digit;
    }
    started = started || digit != '0' || i == 9;
    if (started) *out++ = digit;
  }
  return out;
}

// The payload is already in the buffer after '$'.
size_t finish(char *begin, char *end) {
  uint16_t crc = 0xFFFF;
  for (const char *c = begin + 1; c != end; ++c) crc = crc16_update(crc, *c);
  *end++ = '*';
  for (int8_t shift = 12; shift >= 0; shift -= 4) *end++ = hex_digit((crc >> shift) & 0xF);
  *end++ = '\n';
  return end - begin;
}

}  // namespace

uint16_t crc16_update(uint16_t crc, uint8_t byte) {
  crc ^= static_cast<uint16_t>(byte) << 8;
  for (uint8_t bit = 0; bit < 8; ++bit) crc = crc & 0x8000 ? (crc << 1) ^ 0x1021 : crc << 1;
  return crc;
}

bool CommandParser::feed(char c, Command &command) {
  if (c == '$') {  // always a new frame, also when the previous one was cut
    inside_ = true;
    size_ = 0;
  } else if (inside_ && c == '\n') {
    inside_ = false;
    if (size_ > 0 && buffer_[size_ - 1] == '\r') --size_;
    return parse(command);
  } else if (inside_ && size_ == sizeof(buffer_)) {
    inside_ = false;
  } else if (inside_) {
    buffer_[size_++] = c;
  }
  return false;
}

bool CommandParser::parse(Command &command) const {
  if (size_ < 6 || buffer_[size_ - 5] != '*') return false;
  const uint8_t length = size_ - 5;
  uint16_t received = 0, computed = 0xFFFF;
  for (uint8_t i = length + 1; i < size_; ++i) {
    const int8_t digit = hex_value(buffer_[i]);
    if (digit < 0) return false;
    received = received << 4 | digit;
  }
  for (uint8_t i = 0; i < length; ++i) computed = crc16_update(computed, buffer_[i]);
  if (received != computed) return false;

  int16_t low = 0, high = 0;
  command.type = buffer_[0];
  switch (command.type) {
    case 'Q': command.count = 0; break;
    case 'E': command.count = 1; high = 1; break;
    case 'V': command.count = 4; low = -32767; high = 32767; break;
    case 'T': command.count = 1; low = 20; high = 2000; break;
    case 'P': command.count = 4; high = 32767; break;
    default: return false;
  }
  uint8_t i = 1;
  for (uint8_t n = 0; n < command.count; ++n) {
    if (i >= length || buffer_[i++] != ' ') return false;
    const bool negative = i < length && buffer_[i] == '-';
    if (negative) ++i;
    const uint8_t first = i;
    int32_t value = 0;
    for (; i < length && buffer_[i] >= '0' && buffer_[i] <= '9'; ++i) {
      value = value * 10 + (buffer_[i] - '0');
      if (value > 32767) return false;
    }
    if (i == first) return false;
    if (negative) value = -value;
    if (value < low || value > high) return false;
    command.values[n] = value;
  }
  return i == length;
}

size_t format_state(char *out, uint8_t seq, uint8_t flags, const int32_t position_mrad[4],
                    const int16_t velocity_mrad_s[4]) {
  char *end = out;
  *end++ = '$';
  *end++ = 'S';
  end = append_int(end, seq);
  *end++ = ' ';
  *end++ = hex_digit(flags >> 4);
  *end++ = hex_digit(flags & 0xF);
  for (uint8_t i = 0; i < 4; ++i) end = append_int(end, position_mrad[i]);
  for (uint8_t i = 0; i < 4; ++i) end = append_int(end, velocity_mrad_s[i]);
  return finish(out, end);
}

size_t format_info(char *out, uint16_t timeout_ms, const int16_t gains[4]) {
  char *end = out;
  *end++ = '$';
  *end++ = 'I';
  end = append_int(end, PROTOCOL_VERSION);
  end = append_int(end, timeout_ms);
  for (uint8_t i = 0; i < 4; ++i) end = append_int(end, gains[i]);
  return finish(out, end);
}
