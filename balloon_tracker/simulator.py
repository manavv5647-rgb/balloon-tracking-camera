"""A pretend room with a moving black balloon and pretend servos.

Lets you run and test the whole program with no camera, no Arduino and no
servos:  python -m balloon_tracker --sim

The room is a wide picture. The virtual camera shows the part of it the
virtual servos point at, so when the program turns the "servos", the view
moves exactly like a real pan-tilt camera would. The virtual servos have a
speed limit and a small delay, like real ones. Optional decoys (a dark
monitor, a black bag, and a person with dark hair) test that the program
ignores dark things that are not balloons.
"""

from collections import deque
import math

import cv2
import numpy as np

from .serial_link import ServoStatus

SERVO_SPEED_DEG_S = 200.0      # matches the Arduino firmware's smoothing limit
COMMAND_DELAY_FRAMES = 2       # USB + servo reaction delay
COMMAND_TIMEOUT_S = 0.5        # matches the firmware's safety timeout
PANO_AZ = 120.0                # the room picture spans -120..120 degrees sideways
PANO_EL = 70.0                 # and -70..70 degrees up/down


def default_balloon_path(speed=1.0):
    """A smooth, wandering path for the balloon, in degrees (right +, down +)."""

    def path(t):
        s = t * speed
        az = 18.0 * math.sin(0.33 * s + 0.6) + 3.0 * math.sin(1.1 * s)
        el = -3.0 + 7.0 * math.sin(0.51 * s + 1.9)
        return az, el

    return path


class SimWorld:
    """Acts as both the camera (read) and the servo controller (send/status)."""

    port_name = "simulator"
    ready = True
    connected = True

    def __init__(self, cfg, balloon_path="default"):
        self.cfg = cfg
        self.width, self.height = cfg.sim.width, cfg.sim.height
        self.horizontal_fov_deg = cfg.camera.horizontal_fov_deg
        self.ppd = self.width / self.horizontal_fov_deg  # pixels per degree
        self.vertical_fov_deg = self.height / self.ppd
        self.fps = 30.0
        if balloon_path == "default":
            balloon_path = default_balloon_path(cfg.sim.balloon_speed)
        self.balloon_path = balloon_path

        s = cfg.servos
        self.pan, self.tilt = float(s.pan_center), float(s.tilt_center)
        self._commanded = (self.pan, self.tilt)
        self._queue = deque([self._commanded] * COMMAND_DELAY_FRAMES)
        self._last_command_t = 0.0
        self._timed_out = False
        self.servo_power = True
        self.t = 0.0

        self._rng = np.random.default_rng(cfg.sim.seed)
        self._room = self._build_room(cfg.sim.decoys)
        self._noise = [
            self._rng.integers(-3, 4, size=(self.height, self.width, 3), dtype=np.int16) for _ in range(4)
        ]
        self._frame_count = 0
        self._balloon_px = None

    # --- camera side -------------------------------------------------------
    def read(self):
        self.t += 1.0 / self.fps
        self._queue.append(self._commanded)
        target = self._queue.popleft()
        self._timed_out = self.t - self._last_command_t > COMMAND_TIMEOUT_S
        if self.servo_power and not self._timed_out:
            step = SERVO_SPEED_DEG_S / self.fps
            self.pan = _toward(self.pan, target[0], step)
            self.tilt = _toward(self.tilt, target[1], step)
        return self._render(), self.t

    def balloon_pixel(self):
        """Where the balloon really is in the last frame (for tests), or None."""
        return self._balloon_px

    def close(self):
        pass

    # --- servo side --------------------------------------------------------
    def send(self, pan, tilt):
        s = self.cfg.servos
        self._commanded = (min(max(pan, s.pan_min), s.pan_max), min(max(tilt, s.tilt_min), s.tilt_max))
        self._last_command_t = self.t

    def poll(self):
        pass

    def status(self):
        return ServoStatus(
            pan=round(self.pan, 1), tilt=round(self.tilt, 1),
            servo_mv=5000 if self.servo_power else 0,
            commands_timed_out=self._timed_out, servo_power=self.servo_power,
        )

    def status_age(self):
        return 0.0

    def press_stop(self):
        self.servo_power = False

    def release_stop(self):
        self.servo_power = True

    def toggle_stop(self):
        self.servo_power = not self.servo_power

    # --- drawing -----------------------------------------------------------
    def _view_center(self):
        s = self.cfg.servos
        return self.pan - s.pan_center, self.tilt - s.tilt_center  # degrees right, degrees down

    def _to_room_px(self, az, el):
        return (az + PANO_AZ) * self.ppd, (el + PANO_EL) * self.ppd

    def _render(self):
        az0, el0 = self._view_center()
        cx, cy = self._to_room_px(az0, el0)
        view = cv2.getRectSubPix(self._room, (self.width, self.height), (cx, cy))

        self._balloon_px = None
        if self.balloon_path is not None:
            baz, bel = self.balloon_path(self.t)
            bx = (baz - az0) * self.ppd + self.width / 2
            by = (bel - el0) * self.ppd + self.height / 2
            self._draw_balloon(view, bx, by)
            self._balloon_px = (bx, by)

        noisy = view.astype(np.int16) + self._noise[self._frame_count % len(self._noise)]
        self._frame_count += 1
        return np.clip(noisy, 0, 255).astype(np.uint8)

    def _draw_balloon(self, img, bx, by):
        p = self.ppd
        rx, ry = 3.4 * p, 4.1 * p
        S = 16  # sub-pixel drawing precision

        def pt(x, y):
            return (int(round(x * S)), int(round(y * S)))

        sway = 0.6 * p * math.sin(self.t * 2.0)
        cv2.line(img, pt(bx, by + ry), pt(bx + sway, by + ry + 7 * p), (70, 70, 70), 1, cv2.LINE_AA, 4)
        cv2.ellipse(img, pt(bx, by), pt(rx, ry), 0, 0, 360, (26, 26, 30), -1, cv2.LINE_AA, 4)
        cv2.ellipse(img, pt(bx - rx * 0.15, by - ry * 0.15), pt(rx * 0.7, ry * 0.7), 0, 0, 360,
                    (36, 36, 40), -1, cv2.LINE_AA, 4)
        cv2.ellipse(img, pt(bx - rx * 0.38, by - ry * 0.42), pt(rx * 0.13, ry * 0.2), -30, 0, 360,
                    (185, 185, 190), -1, cv2.LINE_AA, 4)
        knot = np.array([pt(bx - 0.4 * p, by + ry + 0.5 * p), pt(bx + 0.4 * p, by + ry + 0.5 * p),
                         pt(bx, by + ry - 0.2 * p)], np.int32)
        cv2.fillConvexPoly(img, knot, (26, 26, 30), cv2.LINE_AA, 4)

    def _build_room(self, decoys):
        p = self.ppd
        w, h = int(2 * PANO_AZ * p), int(2 * PANO_EL * p)
        yy = np.linspace(0, 1, h, dtype=np.float32)[:, None]
        xx = np.linspace(0, 1, w, dtype=np.float32)[None, :]
        wall = 188 - 22 * yy + 6 * np.sin(xx * 9)
        room = np.dstack([wall - 8, wall - 2, wall + 4]).clip(0, 255).astype(np.uint8)

        def rect(az1, el1, az2, el2, color):
            x1, y1 = self._to_room_px(az1, el1)
            x2, y2 = self._to_room_px(az2, el2)
            cv2.rectangle(room, (int(x1), int(y1)), (int(x2), int(y2)), color, -1)

        rect(-PANO_AZ, 27, PANO_AZ, PANO_EL, (92, 108, 124))          # floor
        rect(-PANO_AZ, -PANO_EL, PANO_AZ, -45, (205, 205, 210))        # ceiling
        rect(-70, -25, -50, 5, (235, 238, 240))                        # window
        rect(45, -28, 70, 2, (232, 236, 238))                          # window
        rect(-95, -30, -78, 27, (130, 140, 150))                       # door
        rect(-48, 17, -8, 20, (95, 112, 128))                          # desk top
        rect(-46, 20, -43, 27, (85, 100, 115))                         # desk leg
        rect(-13, 20, -10, 27, (85, 100, 115))                         # desk leg
        rect(85, -10, 100, 27, (150, 120, 110))                        # cupboard

        if decoys:
            rect(-36, 2, -21, 11, (22, 22, 24))                        # dark monitor
            rect(-29.5, 11, -27.5, 17, (40, 40, 42))                   # monitor stand
            rect(2, 15, 8, 21, (25, 25, 28))                           # black square bag
            rect(23, 1, 33, 27, (105, 100, 98))                        # person's body (grey shirt)
            hx, hy = self._to_room_px(28, -3)
            r = int(4 * p)
            hair = self._rng.integers(8, 86, size=(2 * r + 1, 2 * r + 1), dtype=np.int16).astype(np.uint8)
            disc = np.zeros_like(hair)
            cv2.circle(disc, (r, r), r, 255, -1)
            x0, y0 = int(hx) - r, int(hy) - r
            patch = room[y0:y0 + 2 * r + 1, x0:x0 + 2 * r + 1]
            for c in range(3):
                patch[:, :, c][disc > 0] = hair[disc > 0]
        return room


def _toward(value, goal, max_step):
    if abs(goal - value) <= max_step:
        return float(goal)
    return value + max_step if goal > value else value - max_step
