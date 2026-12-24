// Wszystko, co zależy od okablowania. KAŻDA wartość tutaj to ZAŁOŻENIE do sprawdzenia na sprzęcie
// (lista w README.md). Kolejność kół: przód lewy, przód prawy, tył lewy, tył prawy.
#pragma once

#include <Arduino.h>

const uint32_t BAUD = 115200;

#if defined(ARDUINO_ARCH_ESP32)
const uint8_t SERVO_PINS[4] = {25, 26, 27, 14};
const uint8_t ESTOP_PIN = 33;
const uint8_t SDA_PIN = 21, SCL_PIN = 22;
#else
const uint8_t SERVO_PINS[4] = {5, 6, 9, 10};
const uint8_t ESTOP_PIN = 2;  // I2C: A4 = SDA, A5 = SCL
#endif

// Styk NC do masy + pull-up: wciśnięty grzybek albo urwany przewód daje stan wysoki.
const uint8_t ESTOP_PRESSED = HIGH;

// Serwo ciągłe: 1500 us = stop, +-SERVO_RANGE_US = pełna prędkość.
const int16_t SERVO_NEUTRAL_US = 1500;
const int16_t SERVO_RANGE_US = 500;

// 1 albo -1. Dodatni sygnał ma dawać dodatni kierunek enkodera. Jeśli nie, zmień MOTOR_SIGN:
// zły znak = dodatnie sprzężenie zwrotne i koło samo rozpędza się do maksimum.
const int8_t MOTOR_SIGN[4] = {1, 1, 1, 1};
const int8_t ENCODER_SIGN[4] = {1, 1, 1, 1};

const uint8_t MUX_ADDRESS = 0x70;               // TCA9548A z A0..A2 do masy
const uint8_t ENCODER_CHANNELS[4] = {0, 1, 2, 3};
const uint8_t AS5600_ADDRESS = 0x36;            // stały, dlatego potrzebny jest multiplekser
