"""Turns "the balloon is X pixels off-center" into pan and tilt servo angles.

How it works:
  * The pixel offset is converted to degrees using the camera's field of view.
    (If the camera sees 70 degrees across 1280 pixels, 128 pixels = 7 degrees.)
  * The camera turns at a speed proportional to how far off-center the
    balloon is (speed_gain), capped at max_speed_deg_s, so it moves fast when
    far away and slows down smoothly as the balloon reaches the center.
  * Tiny offsets inside deadband_deg are ignored so the camera doesn't jitter.
  * Angles are always kept inside the pan/tilt limits in config.yaml.

Angle convention (before any invert_* setting):
  pan angle going UP turns the camera to the RIGHT (from the camera's view),
  tilt angle going UP turns the camera DOWN.
If your servos are mounted the other way, set invert_pan / invert_tilt.
"""

from .follow import Status


class ServoController:
    def __init__(self, servo_cfg, camera_cfg):
        self.cfg = servo_cfg
        self.camera = camera_cfg
        self.pan = float(servo_cfg.pan_center)
        self.tilt = float(servo_cfg.tilt_center)
        self._searching_since = None

    def update(self, aim_point, frame_size, dt, status, now):
        cfg = self.cfg
        if status is Status.SEARCHING:
            if self._searching_since is None:
                self._searching_since = now
        else:
            self._searching_since = None

        if status is Status.FOLLOWING and aim_point is not None:
            w, h = frame_size
            err_pan = (aim_point[0] - w / 2) / w * self.camera.horizontal_fov_deg
            err_tilt = (aim_point[1] - h / 2) / h * self.camera.vertical_fov_deg
            self.pan += self._step(err_pan, dt, cfg.invert_pan)
            self.tilt += self._step(err_tilt, dt, cfg.invert_tilt)
        elif self._should_recenter(now):
            self.pan = _move_toward(self.pan, cfg.pan_center, cfg.recenter_speed_deg_s * dt)
            self.tilt = _move_toward(self.tilt, cfg.tilt_center, cfg.recenter_speed_deg_s * dt)

        self._clamp()
        return self.pan, self.tilt

    def nudge(self, d_pan, d_tilt):
        """Move by a fixed amount (keyboard control)."""
        self.pan += d_pan
        self.tilt += d_tilt
        self._clamp()

    def center(self):
        self.pan = float(self.cfg.pan_center)
        self.tilt = float(self.cfg.tilt_center)

    def _step(self, error_deg, dt, invert):
        if abs(error_deg) < self.cfg.deadband_deg:
            return 0.0
        speed = self.cfg.speed_gain * error_deg
        limit = self.cfg.max_speed_deg_s
        speed = max(-limit, min(limit, speed))
        return (-speed if invert else speed) * dt

    def _should_recenter(self, now):
        after = self.cfg.recenter_after_seconds
        return after > 0 and self._searching_since is not None and now - self._searching_since >= after

    def _clamp(self):
        cfg = self.cfg
        self.pan = min(max(self.pan, cfg.pan_min), cfg.pan_max)
        self.tilt = min(max(self.tilt, cfg.tilt_min), cfg.tilt_max)


def _move_toward(value, goal, max_step):
    if abs(goal - value) <= max_step:
        return float(goal)
    return value + max_step if goal > value else value - max_step
