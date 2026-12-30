// Copyright 2026 Industrial Data Science AGH

#include "momo_hardware/serial_port.hpp"

#include <fcntl.h>
#include <sys/file.h>
#include <termios.h>
#include <unistd.h>

#include <cerrno>
#include <map>
#include <system_error>

namespace momo_hardware
{

namespace
{
const std::map<int, speed_t> kSpeeds = {
  {57600, B57600}, {115200, B115200}, {230400, B230400}, {460800, B460800},
  {500000, B500000}, {921600, B921600}, {1000000, B1000000}};
}  // namespace

bool SerialPort::is_supported(int baud) {return kSpeeds.count(baud) != 0;}

void SerialPort::open(const std::string & path, int baud)
{
  close();
  const auto check = [this](bool ok, const char * what) {
      if (!ok) {
        const std::error_code error(errno, std::generic_category());
        close();
        throw std::system_error(error, what);
      }
    };
  fd_ = ::open(path.c_str(), O_RDWR | O_NOCTTY | O_NONBLOCK | O_CLOEXEC);
  check(fd_ >= 0, "open");
  check(flock(fd_, LOCK_EX | LOCK_NB) == 0, "port is used by another program");
  termios settings{};
  check(tcgetattr(fd_, &settings) == 0, "not a serial port");
  cfmakeraw(&settings);
  settings.c_cflag |= CLOCAL | CREAD;
  settings.c_cflag &= ~(CSTOPB | CRTSCTS);
  settings.c_cc[VMIN] = 1;  // with 0, "no data" could not be told from "unplugged"
  settings.c_cc[VTIME] = 0;
  cfsetspeed(&settings, kSpeeds.at(baud));
  check(tcsetattr(fd_, TCSANOW, &settings) == 0, "tcsetattr");
  tcflush(fd_, TCIOFLUSH);
}

void SerialPort::close()
{
  if (fd_ >= 0) {
    ::close(fd_);
    fd_ = -1;
  }
}

std::optional<size_t> SerialPort::read(char * buffer, size_t size)
{
  const auto n = ::read(fd_, buffer, size);
  if (n > 0) {
    return static_cast<size_t>(n);
  }
  if (n < 0 && (errno == EAGAIN || errno == EINTR)) {
    return 0;
  }
  return std::nullopt;
}

bool SerialPort::write(std::string_view data)
{
  return ::write(fd_, data.data(), data.size()) >= 0 || errno == EAGAIN || errno == EINTR;
}

}  // namespace momo_hardware
