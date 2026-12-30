#include "base_core.h"

namespace {
const float DT = 0.01f;
// One encoder step is 153 mrad/s at 100 Hz, so the velocity has to be smoothed (about 45 ms).
const float VELOCITY_FILTER = 0.2f;
const uint8_t MAX_FAILURES = 5;  // this many bad samples in a row are a fault
}  // namespace

bool BaseCore::receive(char c, uint32_t now_ms) {
  Command command;
  if (!parser_.feed(c, command)) return false;
  switch (command.type) {
    case 'V':
      if (enabled_) {
        for (uint8_t i = 0; i < 4; ++i) wheels_[i].target = command.values[i] * 0.001f;
        command_time_ = now_ms;
        timed_out_ = false;
      }
      return false;
    case 'E':
      if (command.values[0] == 0) {
        enabled_ = false;
      } else if (!enabled_ && !estop_ && healthy()) {
        enable();
        command_time_ = now_ms;
      }
      return false;
    case 'Q':
      reset_ = false;
      return true;
    case 'T':
      timeout_ms_ = command.values[0];
      return true;
    default:  // P
      for (uint8_t i = 0; i < 4; ++i) gains_[i] = command.values[i];
      return true;
  }
}

void BaseCore::enable() {
  enabled_ = true;
  timed_out_ = false;
  for (uint8_t i = 0; i < 4; ++i) wheels_[i].target = wheels_[i].integral = 0;
}

bool BaseCore::healthy() const {
  for (uint8_t i = 0; i < 4; ++i)
    if (wheels_[i].failures >= MAX_FAILURES) return false;
  return true;
}

void BaseCore::step(const EncoderSample samples[4], bool estop, uint32_t now_ms,
                    int16_t output[4]) {
  float acceleration[4];
  for (uint8_t i = 0; i < 4; ++i) acceleration[i] = update_encoder(wheels_[i], samples[i]);
  estop_ = estop;
  if (estop_ || !healthy()) enabled_ = false;  // stays off until the next "E 1"
  // Unsigned subtraction also works when millis() overflows.
  if (enabled_ && now_ms - command_time_ > timeout_ms_) timed_out_ = true;
  for (uint8_t i = 0; i < 4; ++i) {
    output[i] =
        enabled_ ? control(wheels_[i], timed_out_ ? 0 : wheels_[i].target, acceleration[i]) : 0;
  }
}

// Returns the acceleration in rad/s^2.
float BaseCore::update_encoder(Wheel &wheel, const EncoderSample &sample) {
  if (!sample.ok) {
    if (wheel.failures < MAX_FAILURES) ++wheel.failures;
    return 0;
  }
  if (wheel.failures >= MAX_FAILURES) {  // first sample, or first one after a fault
    wheel.angle = sample.angle;
    wheel.velocity = 0;
  }
  const uint8_t periods = wheel.failures >= MAX_FAILURES ? 1 : wheel.failures + 1;
  wheel.failures = 0;
  // Shortest way round: correct as long as the wheel turns less than half a turn between samples.
  const int16_t steps = static_cast<int16_t>((sample.angle - wheel.angle + 2048) & 4095) - 2048;
  wheel.angle = sample.angle;
  // 1 step = 2000 * pi / 4096 mrad = 25133 / 16384 mrad; the remainder is kept, so nothing drifts.
  const int32_t scaled = steps * 25133L + wheel.remainder;
  wheel.remainder = scaled & 16383;
  wheel.position =
      static_cast<int32_t>(static_cast<uint32_t>(wheel.position) + static_cast<uint32_t>(scaled >> 14));
  const float measured = steps * (0.00153398f / DT) / periods;
  const float change = VELOCITY_FILTER * (measured - wheel.velocity);
  wheel.velocity += change;
  return change / DT;
}

int16_t BaseCore::control(Wheel &wheel, float target, float acceleration) const {
  const float error = target - wheel.velocity;
  float result = gains_[0] * 0.01f * error;
  if (target == 0) {
    wheel.integral = 0;  // otherwise the stored integral would push the wheel backwards
  } else {
    const float integral = wheel.integral + error * DT;
    result += gains_[1] * 0.01f * integral - gains_[2] * 0.01f * acceleration +
              gains_[3] * 0.01f * target;
    const bool saturated = result > 1000 || result < -1000;
    if (!saturated || result * error < 0) wheel.integral = integral;  // anti-windup
  }
  if (result > 1000) return 1000;
  if (result < -1000) return -1000;
  return static_cast<int16_t>(result);
}

uint8_t BaseCore::flags() const {
  uint8_t flags = 0;
  if (enabled_) flags |= FLAG_ENABLED;
  if (estop_) flags |= FLAG_ESTOP;
  if (enabled_ && timed_out_) flags |= FLAG_TIMEOUT;
  if (reset_) flags |= FLAG_RESET;
  for (uint8_t i = 0; i < 4; ++i)
    if (wheels_[i].failures >= MAX_FAILURES) flags |= FLAG_ENCODER << i;
  return flags;
}

int16_t BaseCore::velocity_mrad_s(uint8_t wheel) const {
  const float velocity = wheels_[wheel].velocity * 1000;
  if (velocity > 32767) return 32767;
  if (velocity < -32767) return -32767;
  return static_cast<int16_t>(velocity);
}

size_t BaseCore::state_frame(char *out) {
  int32_t position[4];
  int16_t velocity[4];
  for (uint8_t i = 0; i < 4; ++i) {
    position[i] = position_mrad(i);
    velocity[i] = velocity_mrad_s(i);
  }
  return format_state(out, seq_++, flags(), position, velocity);
}
