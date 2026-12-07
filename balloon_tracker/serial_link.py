"""Talks to the Arduino Uno over the USB cable.

Messages are short lines of text at 115200 baud:

  Mac -> Arduino
    M <pan> <tilt>       move to these angles, in tenths of a degree ("M 900 955")
                         Sent about 30 times a second. If these stop arriving for
                         half a second, the Arduino holds the servos still.

  Arduino -> Mac
    READY balloon_camera v1          sent once after the Arduino starts
    S <pan> <tilt> <mV> <flags>      status, 10 times a second
                                     mV    = servo power voltage in millivolts
                                     flags = 1: no commands lately (holding still)
                                             2: servo power is OFF (stop button pressed)
    E <message>                      the Arduino didn't understand a command
"""

from dataclasses import dataclass
import math
import time


@dataclass(frozen=True)
class ServoStatus:
    pan: float
    tilt: float
    servo_mv: int
    commands_timed_out: bool
    servo_power: bool


class ArduinoNotFound(Exception):
    pass


ARDUINO_USB_IDS = {0x2341, 0x2A03, 0x1A86, 0x0403, 0x10C4}  # Arduino, Arduino.org, CH340, FTDI, CP210x
ARDUINO_NAME_HINTS = ("usbmodem", "usbserial", "wchusbserial", "ttyACM", "ttyUSB")


def _tenths(angle):
    return int(math.floor(angle * 10 + 0.5))


def encode_move(pan, tilt) -> bytes:
    return f"M {_tenths(pan)} {_tenths(tilt)}\n".encode("ascii")


def parse_line(line):
    """Turn one line from the Arduino into a ServoStatus, ("ready", info), ("error", msg) or None."""
    parts = line.strip().split()
    if not parts:
        return None
    kind = parts[0]
    if kind == "READY":
        return ("ready", " ".join(parts[1:]))
    if kind == "E":
        return ("error", " ".join(parts[1:]))
    if kind == "S" and len(parts) == 5:
        try:
            pan, tilt, mv, flags = (int(p) for p in parts[1:])
        except ValueError:
            return None
        return ServoStatus(
            pan=pan / 10, tilt=tilt / 10, servo_mv=mv,
            commands_timed_out=bool(flags & 1), servo_power=not (flags & 2),
        )
    return None


def find_arduino_port(ports):
    """Pick the Arduino from a list of serial ports (from serial.tools.list_ports.comports())."""
    by_id = [p for p in ports if getattr(p, "vid", None) in ARDUINO_USB_IDS]
    if by_id:
        return by_id[0].device
    by_name = [p for p in ports if any(h in p.device for h in ARDUINO_NAME_HINTS)]
    return by_name[0].device if by_name else None


class ArduinoLink:
    """Sends angles to the Arduino and keeps the latest status it reported."""

    def __init__(self, port, port_name="(test)"):
        self.port = port
        self.port_name = port_name
        self.ready = False
        self.info = ""
        self.last_error = None
        self.connected = True
        self._buffer = bytearray()
        self._status = None
        self._status_time = None

    @classmethod
    def open(cls, port_name="auto", baud=115200, wait_ready_seconds=4.0):
        import serial
        from serial.tools import list_ports

        if port_name == "auto":
            port_name = find_arduino_port(list_ports.comports())
            if port_name is None:
                raise ArduinoNotFound(
                    "No Arduino found. Check the USB cable, and that the firmware is uploaded."
                )
        try:
            port = serial.Serial(port_name, baud, timeout=0, write_timeout=0.2)
        except serial.SerialException as e:
            raise ArduinoNotFound(
                f"Couldn't open {port_name}: {e}. Is the Arduino IDE's Serial Monitor still open?"
            ) from e
        link = cls(port, port_name)
        deadline = time.monotonic() + wait_ready_seconds  # the Uno restarts when the port opens
        while time.monotonic() < deadline and not link.ready:
            link.poll()
            time.sleep(0.02)
        if not link.ready:
            link.close()
            raise ArduinoNotFound(
                f"Found {port_name} but the balloon camera firmware didn't answer. "
                "Upload firmware/balloon_camera/balloon_camera.ino to the Arduino."
            )
        return link

    def send(self, pan, tilt):
        if not self.connected:
            return
        try:
            self.port.write(encode_move(pan, tilt))
        except Exception as e:  # cable pulled out, etc.
            self.connected = False
            self.last_error = str(e)

    def poll(self):
        """Read whatever the Arduino has sent since last time."""
        if not self.connected:
            return
        try:
            waiting = self.port.in_waiting
            if waiting:
                self._buffer += self.port.read(waiting)
        except Exception as e:
            self.connected = False
            self.last_error = str(e)
            return
        while b"\n" in self._buffer:
            raw, _, rest = self._buffer.partition(b"\n")
            self._buffer = bytearray(rest)
            msg = parse_line(raw.decode("ascii", errors="replace"))
            if isinstance(msg, ServoStatus):
                self._status = msg
                self._status_time = time.monotonic()
            elif isinstance(msg, tuple) and msg[0] == "ready":
                self.ready = True
                self.info = msg[1]
            elif isinstance(msg, tuple) and msg[0] == "error":
                self.last_error = msg[1]
        if len(self._buffer) > 256:  # never let junk pile up
            self._buffer.clear()

    def status(self):
        return self._status

    def status_age(self):
        """Seconds since the last status message, or None if none yet."""
        if self._status_time is None:
            return None
        return time.monotonic() - self._status_time

    def close(self):
        try:
            self.port.close()
        except Exception:
            pass
        self.connected = False
