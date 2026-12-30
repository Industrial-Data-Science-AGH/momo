// Everything the base MCU decides: commands, watchdog, E-STOP, encoder faults and velocity PID.
// No hardware access here, main.cpp feeds it with samples. Tested on a computer (test/test_core).
//
// Wheel order everywhere: front left, front right, rear left, rear right.
#pragma once

#include "protocol.h"

struct EncoderSample {
  bool ok;
  uint16_t angle;  // 0..4095, one turn of the wheel
};

class BaseCore {
 public:
  // Feed one byte from the UART. True: answer with info_frame().
  bool receive(char c, uint32_t now_ms);

  // Call at 100 Hz. Output: -1000..1000, all zeros unless enabled().
  void step(const EncoderSample samples[4], bool estop, uint32_t now_ms, int16_t output[4]);

  bool enabled() const { return enabled_; }
  uint8_t flags() const;
  int32_t position_mrad(uint8_t wheel) const { return wheels_[wheel].position; }
  int16_t velocity_mrad_s(uint8_t wheel) const;

  size_t state_frame(char *out);
  size_t info_frame(char *out) const { return format_info(out, timeout_ms_, gains_); }

 private:
  struct Wheel {
    int32_t position = 0;  // mrad
    uint16_t remainder = 0;
    uint16_t angle = 0;
    uint8_t failures = 255;  // 255: no good sample yet
    float velocity = 0;      // rad/s, filtered
    float target = 0;        // rad/s
    float integral = 0;      // rad
  };

  void enable();
  bool healthy() const;
  float update_encoder(Wheel &wheel, const EncoderSample &sample);
  int16_t control(Wheel &wheel, float target, float acceleration) const;

  CommandParser parser_;
  Wheel wheels_[4];
  int16_t gains_[4] = {2000, 30000, 0, 10000};  // kp ki kd ff, see docs/base_protocol.md
  uint16_t timeout_ms_ = 200;
  uint32_t command_time_ = 0;
  bool enabled_ = false;
  bool estop_ = false;
  bool timed_out_ = false;
  bool reset_ = true;
  uint8_t seq_ = 0;
};
