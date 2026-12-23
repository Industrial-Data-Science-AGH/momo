// The MCU side of docs/base_protocol.md: decodes commands, encodes state.
// Plain C++11 without Arduino, heap or printf, so it also runs in tests on a computer.
#pragma once

#include <stddef.h>
#include <stdint.h>

const uint8_t PROTOCOL_VERSION = 1;
const size_t FRAME_SIZE = 92;  // the longest state frame has 91 bytes

enum Flags : uint8_t {
  FLAG_ENABLED = 0x01,
  FLAG_ESTOP = 0x02,
  FLAG_TIMEOUT = 0x04,
  FLAG_RESET = 0x08,    // set at power-up, cleared by the first Q
  FLAG_ENCODER = 0x10,  // front left; << 1 front right, << 2 rear left, << 3 rear right
};

struct Command {
  char type;  // Q E V T P
  uint8_t count;
  int16_t values[4];
};

// CRC-16/CCITT-FALSE, start with 0xFFFF.
uint16_t crc16_update(uint16_t crc, uint8_t byte);

class CommandParser {
 public:
  // True when this byte completes a valid command. Everything else is silently dropped.
  bool feed(char c, Command &command);

 private:
  bool parse(Command &command) const;

  char buffer_[40];
  uint8_t size_ = 0;
  bool inside_ = false;
};

// Both write a complete frame (without a terminating zero) and return its length.
size_t format_state(char *out, uint8_t seq, uint8_t flags, const int32_t position_mrad[4],
                    const int16_t velocity_mrad_s[4]);
size_t format_info(char *out, uint16_t timeout_ms, const int16_t gains[4]);
