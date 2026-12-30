// Copyright 2026 Industrial Data Science AGH

// The plugin side of the protocol: encodes commands (to_mcu), decodes state (to_pc).

#include <gtest/gtest.h>

#include <fstream>
#include <sstream>
#include <string>
#include <vector>

#include "momo_hardware/protocol.hpp"

namespace protocol = momo_hardware::protocol;

namespace
{

struct Vector
{
  std::string direction, kind, name, bytes, expected;
};

std::string unescape(const std::string & text)
{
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

std::vector<Vector> load(const std::string & direction)
{
  std::ifstream file(VECTORS_FILE);
  std::vector<Vector> vectors;
  for (std::string line; std::getline(file, line); ) {
    if (line.empty() || line[0] == '#') {
      continue;
    }
    std::vector<std::string> fields;
    size_t start = 0;
    for (size_t end; (end = line.find(" |", start)) != std::string::npos; start = end + 2) {
      fields.push_back(line.substr(start, end - start));
    }
    fields.push_back(line.substr(start));
    for (size_t i = 1; i < fields.size(); ++i) {
      fields[i].erase(0, fields[i].empty() ? 0 : 1);  // the space after '|'
    }
    if (fields.size() == 5 && fields[0] == direction) {
      vectors.push_back({fields[0], fields[1], fields[2], unescape(fields[3]), fields[4]});
    }
  }
  return vectors;
}

std::string to_text(const protocol::Message & message)
{
  std::ostringstream out;
  if (const auto * info = std::get_if<protocol::Info>(&message)) {
    out << "I " << info->version << ' ' << info->cmd_timeout_ms;
    for (auto gain : info->gains) {out << ' ' << gain;}
  } else {
    const auto & state = std::get<protocol::State>(message);
    out << "S " << int{state.seq} << ' ' << int{state.flags};
    for (auto p : state.position_mrad) {out << ' ' << p;}
    for (auto v : state.velocity_mrad_s) {out << ' ' << v;}
  }
  return out.str();
}

}  // namespace

TEST(Protocol, CrcMatchesThePublishedCheckValue)
{
  EXPECT_EQ(protocol::crc16("123456789"), 0x29B1);
}

TEST(Protocol, DecodesEveryVectorFromTheMcu)
{
  const auto vectors = load("to_pc");
  ASSERT_GT(vectors.size(), 20u);
  for (const auto & vector : vectors) {
    protocol::Parser parser;
    std::string decoded;
    for (char c : vector.bytes) {
      if (const auto message = parser.feed(c)) {
        decoded += (decoded.empty() ? "" : " ; ") + to_text(*message);
      }
    }
    EXPECT_EQ(decoded, vector.expected) << vector.name;
  }
}

TEST(Protocol, EncodesEveryCommandVector)
{
  int checked = 0;
  for (const auto & vector : load("to_mcu")) {
    if (vector.kind != "frame") {
      continue;
    }
    std::istringstream in(vector.expected);
    char type;
    std::array<int32_t, 4> v{};
    in >> type;
    for (auto & value : v) {in >> value;}
    std::string encoded;
    switch (type) {
      case 'Q': encoded = protocol::query(); break;
      case 'E': encoded = protocol::enable(v[0] == 1); break;
      case 'V': encoded = protocol::velocity(v); break;
      case 'T': encoded = protocol::cmd_timeout(v[0]); break;
      default: continue;  // P (gains) is for tuning by hand, the plugin does not send it
    }
    EXPECT_EQ(encoded, vector.bytes) << vector.name;
    ++checked;
  }
  EXPECT_EQ(checked, 9);
}

TEST(Protocol, VelocityCommandIsClampedToTheAllowedRange)
{
  EXPECT_EQ(
    protocol::velocity({100000, -100000, 40000, -40000}),
    protocol::velocity({32767, -32767, 32767, -32767}));
}
