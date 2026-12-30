// Runs on the computer: pio test -e native
// Protocol vectors shared with the ROS side, and the logic with a simple wheel model.

#include <unity.h>

#include <cmath>
#include <cstdlib>
#include <fstream>
#include <sstream>
#include <string>
#include <vector>

#include "base_core.h"

struct Vector { std::string direction, kind, name, bytes, expected; };

static std::string unescape(const std::string &text) {
  std::string out;
  for (size_t i = 0; i < text.size(); ++i) {
    if (text[i] != '\\') {
      out += text[i];
    } else if (text[++i] == 'x') {
      out += static_cast<char>(std::stoi(text.substr(i + 1, 2), nullptr, 16));
      i += 2;
    } else {
      out += text[i] == 'n' ? '\n' : '\r';
    }
  }
  return out;
}

static std::vector<Vector> load(const std::string &direction) {
  std::ifstream file(VECTORS_FILE);
  std::vector<Vector> vectors;
  for (std::string line; std::getline(file, line);) {
    if (line.empty() || line[0] == '#') continue;
    std::vector<std::string> f;
    size_t start = 0;
    for (size_t end; (end = line.find(" |", start)) != std::string::npos; start = end + 2)
      f.push_back(line.substr(start, end - start));
    f.push_back(line.substr(start));
    for (size_t i = 1; i < f.size(); ++i)
      if (!f[i].empty()) f[i].erase(0, 1);
    if (f.size() == 5 && f[0] == direction)
      vectors.push_back({f[0], f[1], f[2], unescape(f[3]), f[4]});
  }
  return vectors;
}

static void test_decodes_every_command_vector() {
  const auto vectors = load("to_mcu");
  TEST_ASSERT_GREATER_THAN(30, vectors.size());
  for (const auto &vector : vectors) {
    CommandParser parser;
    std::string decoded;
    for (char c : vector.bytes) {
      Command command;
      if (!parser.feed(c, command)) continue;
      if (!decoded.empty()) decoded += " ; ";
      decoded += command.type;
      for (int i = 0; i < command.count; ++i) decoded += " " + std::to_string(command.values[i]);
    }
    TEST_ASSERT_EQUAL_STRING_MESSAGE(vector.expected.c_str(), decoded.c_str(), vector.name.c_str());
  }
}

static void test_encodes_every_state_vector() {
  int checked = 0;
  for (const auto &vector : load("to_pc")) {
    if (vector.kind != "frame") continue;
    std::istringstream in(vector.expected);
    std::string type;
    in >> type;
    std::vector<long long> v;
    for (long long x; in >> x;) v.push_back(x);
    if (type == "I" && v[0] != PROTOCOL_VERSION) continue;
    char buffer[FRAME_SIZE];
    size_t size;
    if (type == "I") {
      const int16_t gains[4] = {(int16_t)v[2], (int16_t)v[3], (int16_t)v[4], (int16_t)v[5]};
      size = format_info(buffer, v[1], gains);
    } else {
      int32_t position[4];
      int16_t velocity[4];
      for (int i = 0; i < 4; ++i) {
        position[i] = v[2 + i];
        velocity[i] = v[6 + i];
      }
      size = format_state(buffer, v[0], v[1], position, velocity);
    }
    TEST_ASSERT_LESS_OR_EQUAL(FRAME_SIZE, size);
    TEST_ASSERT_EQUAL_STRING_MESSAGE(vector.bytes.c_str(), std::string(buffer, size).c_str(),
                                     vector.name.c_str());
    ++checked;
  }
  TEST_ASSERT_EQUAL(7, checked);
}

// Four wheels with inertia, seen through a 12-bit absolute encoder.
struct Rig {
  BaseCore core;
  double speed[4] = {}, angle[4] = {3.1, 3.1, 0.01, 0};
  int16_t pwm[4] = {};
  uint32_t now = 0;
  bool encoder_ok = true;

  bool send(const std::string &payload) {
    char tail[8];
    uint16_t crc = 0xFFFF;
    for (char c : payload) crc = crc16_update(crc, c);
    snprintf(tail, sizeof(tail), "*%04X\n", crc);
    bool reply = false;
    for (char c : "$" + payload + tail) reply |= core.receive(c, now);
    return reply;
  }

  void run(double seconds, const std::string &payload = "", bool estop = false) {
    for (int step = 0; step < std::lround(seconds * 100); ++step) {
      if (!payload.empty()) send(payload);
      EncoderSample samples[4];
      for (int i = 0; i < 4; ++i) {
        speed[i] += (pwm[i] / 1000.0 * 12 - speed[i]) * 0.01 / 0.08;
        angle[i] += speed[i] * 0.01;
        const double turns = angle[i] / (2 * M_PI);
        samples[i].ok = encoder_ok || i != 3;
        samples[i].angle = static_cast<uint16_t>((turns - std::floor(turns)) * 4096) & 4095;
      }
      now += 10;
      core.step(samples, estop, now, pwm);
    }
  }

  void drive() {
    run(0.01);  // the drives cannot be enabled before the first encoder sample
    send("Q");
    send("E 1");
    run(1.5, "V 5000 -5000 2000 0");
  }
};

static void test_starts_disabled() {
  Rig rig;
  rig.run(0.5, "V 5000 5000 5000 5000");
  TEST_ASSERT_EQUAL(FLAG_RESET, rig.core.flags());
  TEST_ASSERT_EQUAL(0, rig.pwm[0]);
  TEST_ASSERT_TRUE(rig.send("Q"));
  TEST_ASSERT_EQUAL(0, rig.core.flags());
}

static void test_velocity_and_position_are_tracked_across_the_encoder_wrap() {
  Rig rig;
  rig.drive();
  const double expected[4] = {5, -5, 2, 0};
  int32_t before[4];
  double angle_before[4];
  for (int i = 0; i < 4; ++i) {
    TEST_ASSERT_FLOAT_WITHIN(0.1, expected[i], rig.speed[i]);
    TEST_ASSERT_FLOAT_WITHIN(200, expected[i] * 1000, rig.core.velocity_mrad_s(i));
    before[i] = rig.core.position_mrad(i);
    angle_before[i] = rig.angle[i];
  }
  rig.run(20, "V 5000 -5000 2000 0");
  for (int i = 0; i < 4; ++i)
    TEST_ASSERT_INT_WITHIN(5, std::lround(1000 * (rig.angle[i] - angle_before[i])),
                           rig.core.position_mrad(i) - before[i]);
}

static void test_watchdog_stops_and_a_new_command_resumes() {
  Rig rig;
  rig.drive();
  rig.run(0.19);
  TEST_ASSERT_EQUAL(FLAG_ENABLED, rig.core.flags());
  rig.run(0.5);
  TEST_ASSERT_EQUAL(FLAG_ENABLED | FLAG_TIMEOUT, rig.core.flags());
  TEST_ASSERT_FLOAT_WITHIN(0.1, 0, rig.speed[0]);
  rig.run(1.5, "V 3000 3000 3000 3000");
  TEST_ASSERT_EQUAL(FLAG_ENABLED, rig.core.flags());
  TEST_ASSERT_FLOAT_WITHIN(0.1, 3, rig.speed[0]);
}

static void test_watchdog_survives_the_overflow_of_millis() {
  Rig rig;
  rig.now = 0xFFFFFFFFu - 700;
  rig.drive();
  TEST_ASSERT_EQUAL(FLAG_ENABLED, rig.core.flags());
  rig.run(0.3);
  TEST_ASSERT_EQUAL(FLAG_ENABLED | FLAG_TIMEOUT, rig.core.flags());
}

static void test_timeout_is_configurable() {
  Rig rig;
  TEST_ASSERT_TRUE(rig.send("T 500"));
  rig.drive();
  rig.run(0.45);
  TEST_ASSERT_EQUAL(FLAG_ENABLED, rig.core.flags());
  rig.run(0.1);
  TEST_ASSERT_EQUAL(FLAG_ENABLED | FLAG_TIMEOUT, rig.core.flags());
}

static void test_estop_latches_until_enabled_again() {
  Rig rig;
  rig.drive();
  rig.run(0.01, "V 5000 5000 5000 5000", true);
  TEST_ASSERT_EQUAL(FLAG_ESTOP, rig.core.flags());
  TEST_ASSERT_EQUAL(0, rig.pwm[0]);
  rig.send("E 1");  // refused while pressed
  rig.run(0.5, "V 5000 5000 5000 5000");
  TEST_ASSERT_EQUAL(0, rig.core.flags());
  TEST_ASSERT_EQUAL(0, rig.pwm[0]);
  rig.send("E 1");
  rig.run(0.05);
  TEST_ASSERT_EQUAL(FLAG_ENABLED, rig.core.flags());
  TEST_ASSERT_EQUAL(0, rig.pwm[0]);  // the old command is not replayed
}

static void test_single_encoder_glitch_is_ignored_but_a_fault_stops_the_base() {
  Rig rig;
  rig.drive();
  rig.encoder_ok = false;
  rig.run(0.04, "V 5000 -5000 2000 0");
  TEST_ASSERT_EQUAL(FLAG_ENABLED, rig.core.flags());
  rig.run(0.01, "V 5000 -5000 2000 0");
  TEST_ASSERT_EQUAL(0x80, rig.core.flags());
  TEST_ASSERT_EQUAL(0, rig.pwm[0]);
  rig.send("E 1");
  TEST_ASSERT_EQUAL(0x80, rig.core.flags());
  rig.encoder_ok = true;
  rig.run(0.01);
  TEST_ASSERT_EQUAL(0, rig.core.flags());  // healthy again, but still disabled
}

static void test_gains_can_be_set() {
  Rig rig;
  TEST_ASSERT_TRUE(rig.send("P 0 0 0 0"));
  rig.drive();
  TEST_ASSERT_EQUAL(0, rig.pwm[0]);
}

void setUp() {}
void tearDown() {}

int main() {
  UNITY_BEGIN();
  RUN_TEST(test_decodes_every_command_vector);
  RUN_TEST(test_encodes_every_state_vector);
  RUN_TEST(test_starts_disabled);
  RUN_TEST(test_velocity_and_position_are_tracked_across_the_encoder_wrap);
  RUN_TEST(test_watchdog_stops_and_a_new_command_resumes);
  RUN_TEST(test_watchdog_survives_the_overflow_of_millis);
  RUN_TEST(test_timeout_is_configurable);
  RUN_TEST(test_estop_latches_until_enabled_again);
  RUN_TEST(test_single_encoder_glitch_is_ignored_but_a_fault_stops_the_base);
  RUN_TEST(test_gains_can_be_set);
  return UNITY_END();
}
