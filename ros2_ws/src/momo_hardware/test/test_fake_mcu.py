"""The fake MCU: protocol vectors, wheel dynamics, watchdog and E-STOP."""

import os
from pathlib import Path
import re
import select
import signal
import subprocess
import sys
import time
import tty

import pytest

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import fake_mcu  # noqa: E402, I100

DT = fake_mcu.DT


def load(direction, only_frames=False):
    """Return the vectors as (bytes, expected)."""
    for line in (ROOT / 'test/protocol_vectors.txt').read_text().splitlines():
        if line and not line.startswith('#'):
            where, kind, name, raw, expected = [f.strip() for f in line.split('|')]
            if where == direction and (kind == 'frame' or not only_frames):
                raw = re.sub(r'\\(n|r|x..)', lambda m: {'n': '\n', 'r': '\r'}.get(
                    m[1]) or chr(int(m[1][1:], 16)), raw)
                yield pytest.param(raw.encode('latin-1'), expected, id=name)


@pytest.mark.parametrize('raw,expected', load('to_mcu'))
def test_decodes_commands(raw, expected):
    """Bytes from the PC give exactly the expected commands."""
    commands = fake_mcu.CommandReader().feed(raw)
    assert ' ; '.join(' '.join(map(str, c)) for c in commands) == expected


@pytest.mark.parametrize('raw,expected', load('to_pc', only_frames=True))
def test_encodes_state(raw, expected):
    """State and info frames match the vectors byte for byte."""
    kind, *v = expected.split()
    v = list(map(int, v))
    if kind == 'I' and v[0] != fake_mcu.VERSION:
        return  # a frame from the future, only for the receiving side
    encoded = (fake_mcu.info_frame(v[1], v[2:]) if kind == 'I'
               else fake_mcu.state_frame(v[0], v[1], v[2:6], v[6:]))
    assert encoded == raw


class Rig:
    """Runs the MCU logic step by step, without real time."""

    def __init__(self):
        self.mcu = fake_mcu.FakeMcu()

    def send(self, payload):
        return self.mcu.receive(fake_mcu.frame(payload))

    def run(self, seconds, payload=None, estop=False):
        """Advance the time, repeating a command in every step."""
        for _ in range(round(seconds / DT)):
            if payload:
                self.send(payload)
            self.mcu.step(estop)

    def driving(self):
        self.send('Q')
        self.send('E 1')
        self.run(1.0, 'V 5000 -5000 2000 0')
        return self


def test_starts_disabled_and_reports_the_reset():
    """Nothing moves after power-up until somebody enables the drives."""
    rig = Rig()
    rig.run(0.5, 'V 5000 5000 5000 5000')
    assert rig.mcu.flags == fake_mcu.RESET
    assert rig.mcu.velocity == [0, 0, 0, 0]
    assert rig.send('Q') == fake_mcu.info_frame(200, [2000, 30000, 0, 10000])
    assert rig.mcu.flags == 0


def test_wheels_reach_the_commanded_velocity():
    rig = Rig().driving()
    assert rig.mcu.velocity == pytest.approx([5, -5, 2, 0], abs=0.1)
    before = list(rig.mcu.position)
    rig.run(1.0, 'V 5000 -5000 2000 0')
    assert [b - a for a, b in zip(before, rig.mcu.position)] == pytest.approx(
        [5, -5, 2, 0], abs=0.1)


def test_wheels_have_inertia():
    rig = Rig()
    rig.send('E 1')
    rig.run(0.03, 'V 5000 5000 5000 5000')
    assert 0 < rig.mcu.velocity[0] < 4


def test_watchdog_stops_the_wheels_and_a_new_command_resumes():
    rig = Rig().driving()
    rig.run(0.18)
    assert rig.mcu.velocity[0] == pytest.approx(5, abs=0.1)
    assert not rig.mcu.flags & fake_mcu.TIMEOUT
    rig.run(0.5)
    assert rig.mcu.flags == fake_mcu.ENABLED | fake_mcu.TIMEOUT
    assert rig.mcu.velocity == pytest.approx([0, 0, 0, 0], abs=0.05)
    rig.run(1.0, 'V 3000 3000 3000 3000')
    assert rig.mcu.flags == fake_mcu.ENABLED
    assert rig.mcu.velocity == pytest.approx([3, 3, 3, 3], abs=0.1)


def test_timeout_is_configurable():
    rig = Rig()
    assert rig.send('T 500').startswith(b'$I 1 500 ')
    rig.driving()
    rig.run(0.45)
    assert not rig.mcu.flags & fake_mcu.TIMEOUT
    rig.run(0.1)
    assert rig.mcu.flags & fake_mcu.TIMEOUT


def test_estop_latches_until_enabled_again():
    """Releasing the button must not start the wheels."""
    rig = Rig().driving()
    rig.run(1.0, 'V 5000 5000 5000 5000', estop=True)
    assert rig.mcu.flags == fake_mcu.ESTOP
    assert rig.mcu.velocity == pytest.approx([0, 0, 0, 0], abs=0.05)
    rig.send('E 1')  # refused while the button is pressed
    rig.run(0.5, 'V 5000 5000 5000 5000')
    assert rig.mcu.flags == 0
    assert rig.mcu.velocity == pytest.approx([0, 0, 0, 0], abs=0.05)
    rig.send('E 1')
    rig.run(1.0, 'V 5000 5000 5000 5000')
    assert rig.mcu.velocity[0] == pytest.approx(5, abs=0.1)


def test_enable_does_not_replay_an_old_command():
    rig = Rig().driving()
    rig.send('E 0')
    rig.run(1.0)
    rig.send('E 1')
    rig.run(0.1)
    assert rig.mcu.velocity == pytest.approx([0, 0, 0, 0], abs=0.05)


def test_gains_can_be_set():
    rig = Rig()
    assert rig.send('P 0 0 0 0') == fake_mcu.info_frame(200, [0, 0, 0, 0])
    rig.driving()
    assert rig.mcu.velocity == [0, 0, 0, 0]


def test_runs_on_a_serial_port(tmp_path):
    """The script serves 100 Hz state on a pty and reacts to the E-STOP file."""
    link, estop = tmp_path / 'port', tmp_path / 'estop'
    process = subprocess.Popen([sys.executable, ROOT / 'scripts/fake_mcu.py',
                                '--link', link, '--estop-file', estop])
    try:
        end = time.monotonic() + 5
        while not link.exists():
            assert time.monotonic() < end
            time.sleep(0.02)
        port = os.open(link, os.O_RDWR | os.O_NOCTTY)
        tty.setraw(port)

        def listen(seconds):
            data, end = b'', time.monotonic() + seconds
            while (left := end - time.monotonic()) > 0:
                if select.select([port], [], [], left)[0]:
                    data += os.read(port, 4096)
            return data

        os.write(port, fake_mcu.frame('Q'))
        data = listen(1.0)
        assert b'$I 1 200 ' in data
        assert 90 <= data.count(b'$S ') <= 110
        estop.touch()
        listen(0.1)
        assert listen(0.2).splitlines()[1].split()[2] == b'02'
        process.send_signal(signal.SIGINT)
        assert process.wait(5) == 0
        assert not link.is_symlink()
    finally:
        process.kill()
