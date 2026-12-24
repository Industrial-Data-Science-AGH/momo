// Firmware of the Momo base: hardware access only, all decisions are in lib/base_core.

#include <Arduino.h>
#include <Wire.h>

#if defined(ARDUINO_ARCH_ESP32)
#include <ESP32Servo.h>
#include <esp_timer.h>
#else
#include <Servo.h>
#endif

#include "base_core.h"
#include "config.h"

static BaseCore core;
static Servo servos[4];
static volatile bool tick = false;

// ---- 100 Hz tick from a hardware timer. I2C needs interrupts, so the work is done in loop(). ----

#if defined(ARDUINO_ARCH_ESP32)
static void on_timer(void *) { tick = true; }

static void start_timer() {
  esp_timer_create_args_t args = {};
  args.callback = on_timer;
  args.name = "pid";
  esp_timer_handle_t timer;
  esp_timer_create(&args, &timer);
  esp_timer_start_periodic(timer, 10000);
}
#else
ISR(TIMER2_COMPA_vect) {
  static uint8_t count = 0;
  if (++count == 5) {
    count = 0;
    tick = true;
  }
}

// Timer 0 belongs to millis() and timer 1 to the Servo library.
static void start_timer() {
  noInterrupts();
  TCCR2A = _BV(WGM21);              // CTC
  TCCR2B = _BV(CS22) | _BV(CS21);   // 16 MHz / 256
  OCR2A = 124;                      // / 125 = 500 Hz, every 5th interrupt is a tick
  TCNT2 = 0;
  TIMSK2 = _BV(OCIE2A);
  interrupts();
}
#endif

// ---- AS5600 behind TCA9548A ----

static void start_i2c() {
#if defined(ARDUINO_ARCH_ESP32)
  Wire.begin(SDA_PIN, SCL_PIN);
  Wire.setTimeOut(2);  // ms
#else
  Wire.begin();
  Wire.setWireTimeout(1000, true);  // us; without it a stuck bus hangs the whole loop
#endif
  Wire.setClock(400000);
}

static EncoderSample read_encoder(uint8_t wheel) {
  EncoderSample sample = {false, 0};
  Wire.beginTransmission(MUX_ADDRESS);
  Wire.write(1 << ENCODER_CHANNELS[wheel]);
  if (Wire.endTransmission() != 0) return sample;
  Wire.beginTransmission(AS5600_ADDRESS);
  Wire.write(0x0B);  // STATUS, then RAW ANGLE high and low
  if (Wire.endTransmission(false) != 0) return sample;
  if (Wire.requestFrom(AS5600_ADDRESS, static_cast<uint8_t>(3)) != 3) return sample;
  const uint8_t status = Wire.read();
  const uint8_t high = Wire.read();
  const uint8_t low = Wire.read();
  sample.ok = status & 0x20;  // MD: magnet detected
  sample.angle = (static_cast<uint16_t>(high & 0x0F) << 8) | low;
  if (ENCODER_SIGN[wheel] < 0) sample.angle = (4096 - sample.angle) & 4095;
  return sample;
}

// ---- Servos ----

// Disabled = no pulses at all, so nothing moves at power-up either.
static void write_servos(const int16_t output[4]) {
  for (uint8_t i = 0; i < 4; ++i) {
    if (!core.enabled()) {
      if (servos[i].attached()) servos[i].detach();
      continue;
    }
    const int16_t us =
        SERVO_NEUTRAL_US + static_cast<int32_t>(output[i]) * MOTOR_SIGN[i] * SERVO_RANGE_US / 1000;
    if (!servos[i].attached()) servos[i].attach(SERVO_PINS[i], 500, 2500);
    servos[i].writeMicroseconds(us);
  }
}

void setup() {
  pinMode(ESTOP_PIN, INPUT_PULLUP);
#if defined(ARDUINO_ARCH_ESP32)
  Serial.setTxBufferSize(256);
#endif
  Serial.begin(BAUD);
  start_i2c();
  start_timer();
}

void loop() {
  char frame[FRAME_SIZE];
  while (Serial.available()) {
    if (core.receive(Serial.read(), millis())) Serial.write(frame, core.info_frame(frame));
  }
  if (!tick) return;
  tick = false;

  EncoderSample samples[4];
  for (uint8_t i = 0; i < 4; ++i) samples[i] = read_encoder(i);
  int16_t output[4];
  core.step(samples, digitalRead(ESTOP_PIN) == ESTOP_PRESSED, millis(), output);
  write_servos(output);
  Serial.write(frame, core.state_frame(frame));
}
