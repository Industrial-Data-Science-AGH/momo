#!/usr/bin/env python3
"""
Fake base MCU on a virtual serial port. Speaks docs/base_protocol.md, needs only Python.

    fake_mcu.py --link /tmp/momo_base --estop-file /tmp/momo_estop

Then use port:=/tmp/momo_base. The E-STOP is pressed as long as the file exists
(touch /tmp/momo_estop, rm /tmp/momo_estop).
"""

import argparse
from binascii import crc_hqx
import os
from pathlib import Path
import re
import select
import signal
import sys
import time
import tty

VERSION = 1
DT = 0.01  # the control loop runs at 100 Hz

ENABLED, ESTOP, TIMEOUT, RESET = 0x01, 0x02, 0x04, 0x08

COMMANDS = {  # type: (number of values, min, max)
    b'Q': (0, 0, 0),
    b'E': (1, 0, 1),
    b'V': (4, -32767, 32767),
    b'T': (1, 20, 2000),
    b'P': (4, 0, 32767),
}


def frame(payload):
    """Wrap a payload: $payload*CRC and a newline."""
    data = payload.encode()
    return b'$%s*%04X\n' % (data, crc_hqx(data, 0xFFFF))


def info_frame(timeout_ms, gains):
    """Answer to Q, T and P."""
    return frame(' '.join(map(str, ['I', VERSION, timeout_ms, *gains])))


def state_frame(seq, flags, position_mrad, velocity_mrad_s):
    """Build the 100 Hz state frame."""
    return frame(' '.join(map(str, ['S', seq, f'{flags:02X}', *position_mrad, *velocity_mrad_s])))


class CommandReader:
    """Turns a byte stream into valid commands, silently dropping everything else."""

    MAX_LENGTH = 48

    def __init__(self):
        self.buffer = None  # None: waiting for '$'

    def feed(self, data):
        """Return a list of commands, each is [type, value, ...]."""
        commands = []
        for byte in data:
            if byte == ord('$'):
                self.buffer = b''
            elif self.buffer is None:
                continue
            elif byte == ord('\n'):
                command = self.parse(self.buffer.removesuffix(b'\r'))
                self.buffer = None
                if command:
                    commands.append(command)
            elif len(self.buffer) == self.MAX_LENGTH:
                self.buffer = None
            else:
                self.buffer += bytes([byte])
        return commands

    @staticmethod
    def parse(line):
        """Check the CRC, the number of values and their range."""
        match = re.fullmatch(rb'([^*]*)\*([0-9A-Fa-f]{4})', line)
        if not match or crc_hqx(match[1], 0xFFFF) != int(match[2], 16):
            return None
        kind, *values = match[1].split(b' ')
        count, low, high = COMMANDS.get(kind, (-1, 0, 0))
        if len(values) != count or not all(re.fullmatch(rb'-?[0-9]+', v) for v in values):
            return None
        values = [int(v) for v in values]
        return [kind.decode(), *values] if all(low <= v <= high for v in values) else None


class FakeMcu:
    """Firmware logic plus a simple model of four motors. Units: rad, rad/s, s."""

    MAX_SPEED = 12.0  # wheel speed at full PWM
    TIME_CONSTANT = 0.08  # inertia: time to 63% of the final speed

    def __init__(self):
        self.reader = CommandReader()
        self.position = [0.0] * 4
        self.velocity = [0.0] * 4
        self.target = [0.0] * 4
        self.integral = [0.0] * 4
        self.previous = [0.0] * 4
        self.gains = [2000, 30000, 0, 10000]  # kp ki kd ff in 1/100 permille of PWM
        self.timeout_ms = 200
        self.since_command = 0.0
        self.enabled = self.estop = False
        self.reset = True
        self.seq = 0

    @property
    def timed_out(self):
        """No V command for longer than the timeout."""
        return self.enabled and self.since_command > self.timeout_ms / 1000 + 1e-9

    @property
    def flags(self):
        """Return the flags as in the S frame."""
        return (ENABLED * self.enabled | ESTOP * self.estop
                | TIMEOUT * self.timed_out | RESET * self.reset)

    def receive(self, data):
        """Handle bytes from the PC and return the answer."""
        answer = b''
        for kind, *values in self.reader.feed(data):
            if kind == 'V':
                if self.enabled:
                    self.target = [v / 1000 for v in values]
                    self.since_command = 0.0
            elif kind == 'E':
                self.enable(values[0] == 1)
            else:
                if kind == 'Q':
                    self.reset = False
                elif kind == 'T':
                    self.timeout_ms = values[0]
                elif kind == 'P':
                    self.gains = values
                answer += info_frame(self.timeout_ms, self.gains)
        return answer

    def enable(self, on):
        """Enable from a standstill command; refused while the E-STOP is pressed."""
        if on and not self.enabled and not self.estop:
            self.enabled = True
            self.target = [0.0] * 4
            self.integral = [0.0] * 4
            self.since_command = 0.0
        elif not on:
            self.enabled = False

    def step(self, estop=False):
        """Run one 10 ms period of the control loop and return the state frame."""
        self.since_command += DT
        self.estop = estop
        if estop:
            self.enabled = False
        for i in range(4):
            output = self.pid(i) if self.enabled else 0.0
            self.previous[i] = self.velocity[i]
            self.velocity[i] += (output * self.MAX_SPEED - self.velocity[i]) * DT / (
                self.TIME_CONSTANT)
            self.position[i] += self.velocity[i] * DT
        self.seq = (self.seq + 1) % 256
        return state_frame(self.seq, self.flags,
                           [self.wrap(round(p * 1000)) for p in self.position],
                           [round(v * 1000) for v in self.velocity])

    def pid(self, i):
        """Return the PWM of one wheel, -1..1."""
        kp, ki, kd, ff = [g / 100 / 1000 for g in self.gains]
        target = 0.0 if self.timed_out else self.target[i]
        error = target - self.velocity[i]
        integral = self.integral[i] + error * DT
        output = (ff * target + kp * error + ki * integral
                  - kd * (self.velocity[i] - self.previous[i]) / DT)
        if target == 0:  # otherwise the stored integral would push the wheel backwards
            self.integral[i] = 0.0
            output = kp * error
        elif abs(output) <= 1 or output * error < 0:  # anti-windup
            self.integral[i] = integral
        return max(-1.0, min(1.0, output))

    @staticmethod
    def wrap(value):
        """Overflow like int32."""
        return (value + 2**31) % 2**32 - 2**31


def serve(link, estop_file):
    """Run in real time until interrupted."""
    master, slave = os.openpty()  # keep the slave open, so that clients may come and go
    tty.setraw(slave)
    os.set_blocking(master, False)
    if link.is_symlink():
        link.unlink()
    link.symlink_to(os.ttyname(slave))
    mcu = FakeMcu()
    print(f'fake MCU on {link} -> {os.ttyname(slave)}', flush=True)
    last_flags = None
    deadline = time.monotonic()
    try:
        while True:
            deadline += DT
            while (left := deadline - time.monotonic()) > 0:
                if select.select([master], [], [], left)[0]:
                    send(master, mcu.receive(os.read(master, 4096)))
            if left < -1:  # the process was suspended: do not catch up
                deadline = time.monotonic()
            send(master, mcu.step(estop_file is not None and estop_file.exists()))
            if mcu.flags != last_flags:
                last_flags = mcu.flags
                names = {'ENABLED': ENABLED, 'ESTOP': ESTOP, 'TIMEOUT': TIMEOUT, 'RESET': RESET}
                print('flags:', ' '.join(n for n, f in names.items() if f & last_flags) or '-',
                      flush=True)
    finally:
        link.unlink(missing_ok=True)


def send(port, data):
    """Write like a UART: when nobody reads, the data is lost."""
    try:
        os.write(port, data)
    except BlockingIOError:
        pass


def main():
    """Parse the arguments and run."""
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--link', type=Path, default=Path('/tmp/momo_base'),
                        help='symlink to the virtual port (default: %(default)s)')
    parser.add_argument('--estop-file', type=Path,
                        help='the E-STOP is pressed while this file exists')
    args, _ = parser.parse_known_args()  # ignore --ros-args
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    try:
        serve(args.link, args.estop_file)
    except KeyboardInterrupt:
        pass


if __name__ == '__main__':
    main()
