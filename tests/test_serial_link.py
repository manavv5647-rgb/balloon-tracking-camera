from types import SimpleNamespace

from balloon_tracker.serial_link import (
    ArduinoLink,
    ServoStatus,
    encode_move,
    find_arduino_port,
    parse_line,
)


class FakePort:
    """Stands in for a USB serial port: records writes, serves queued reads."""

    def __init__(self):
        self.written = bytearray()
        self.incoming = bytearray()
        self.is_open = True

    def write(self, data):
        self.written += data
        return len(data)

    @property
    def in_waiting(self):
        return len(self.incoming)

    def read(self, n=1):
        chunk = bytes(self.incoming[:n])
        del self.incoming[:n]
        return chunk

    def close(self):
        self.is_open = False


def test_move_command_uses_tenths_of_a_degree():
    assert encode_move(90.0, 45.5) == b"M 900 455\n"


def test_move_command_rounds_to_nearest_tenth():
    assert encode_move(12.34, 100.06) == b"M 123 1001\n"


def test_parses_a_status_line():
    msg = parse_line("S 900 455 5012 0")
    assert msg == ServoStatus(pan=90.0, tilt=45.5, servo_mv=5012, commands_timed_out=False, servo_power=True)


def test_parses_status_flags():
    msg = parse_line("S 900 900 120 3")
    assert msg.commands_timed_out is True
    assert msg.servo_power is False


def test_parses_the_ready_line():
    assert parse_line("READY balloon_camera v1") == ("ready", "balloon_camera v1")


def test_garbage_lines_are_ignored():
    assert parse_line("") is None
    assert parse_line("S abc def") is None
    assert parse_line("S 1 2") is None
    assert parse_line("hello") is None


def test_link_writes_moves_and_reads_status():
    port = FakePort()
    link = ArduinoLink(port)
    link.send(91.0, 80.0)
    assert bytes(port.written) == b"M 910 800\n"
    port.incoming += b"READY balloon_camera v1\nS 910 800 5100 0\n"
    link.poll()
    st = link.status()
    assert link.ready
    assert st.pan == 91.0 and st.servo_power is True


def test_link_handles_a_status_line_split_across_reads():
    port = FakePort()
    link = ArduinoLink(port)
    port.incoming += b"S 900 9"
    link.poll()
    assert link.status() is None
    port.incoming += b"00 5000 0\n"
    link.poll()
    assert link.status().tilt == 90.0


def test_finds_the_arduino_among_serial_ports():
    ports = [
        SimpleNamespace(device="/dev/cu.Bluetooth-Incoming-Port", vid=None, description="n/a"),
        SimpleNamespace(device="/dev/cu.usbmodem14101", vid=0x2341, description="Arduino Uno"),
    ]
    assert find_arduino_port(ports) == "/dev/cu.usbmodem14101"


def test_finds_a_clone_arduino_with_ch340_chip():
    ports = [SimpleNamespace(device="/dev/cu.wchusbserial1410", vid=0x1A86, description="USB2.0-Serial")]
    assert find_arduino_port(ports) == "/dev/cu.wchusbserial1410"


def test_returns_none_when_no_arduino_is_plugged_in():
    ports = [SimpleNamespace(device="/dev/cu.Bluetooth-Incoming-Port", vid=None, description="n/a")]
    assert find_arduino_port(ports) is None
