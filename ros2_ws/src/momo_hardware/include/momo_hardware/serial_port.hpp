// Copyright 2026 Industrial Data Science AGH

// Non-blocking serial port. Never waits, so it can be used in the control loop.

#ifndef MOMO_HARDWARE__SERIAL_PORT_HPP_
#define MOMO_HARDWARE__SERIAL_PORT_HPP_

#include <cstddef>
#include <optional>
#include <string>
#include <string_view>

namespace momo_hardware
{

class SerialPort
{
public:
  SerialPort() = default;
  SerialPort(const SerialPort &) = delete;
  SerialPort & operator=(const SerialPort &) = delete;
  ~SerialPort() {close();}

  static bool is_supported(int baud);

  /// Open in raw 8N1 mode and drop old data. Throws std::system_error.
  void open(const std::string & path, int baud);
  void close();
  bool is_open() const {return fd_ >= 0;}

  /// Number of bytes read (0: nothing new), or nothing when the port is gone.
  std::optional<size_t> read(char * buffer, size_t size);

  /// False when the port is gone. Data that does not fit in the system buffer is dropped.
  bool write(std::string_view data);

private:
  int fd_ = -1;
};

}  // namespace momo_hardware

#endif  // MOMO_HARDWARE__SERIAL_PORT_HPP_
