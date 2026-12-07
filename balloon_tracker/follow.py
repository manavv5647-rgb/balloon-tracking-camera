"""Decides which balloon to follow and smooths its movement.

The follower is always in one of three states:

  SEARCHING  No balloon yet. A balloon-like thing has to be seen in several
             recent frames, in about the same place, before following starts.
             One-frame flickers never start anything.
  FOLLOWING  A balloon is being followed. A Kalman filter smooths its position
             and estimates its speed, so short dropouts (a hand passing in
             front, one blurry frame) don't interrupt anything.
  LOST       The balloon has been missing for several frames. The camera holds
             still. If the balloon reappears near where it was, following
             resumes; after a couple of seconds it goes back to SEARCHING.
"""

from collections import deque
from dataclasses import dataclass
from enum import Enum
import math

import numpy as np

from .types import Detection


class Status(Enum):
    SEARCHING = "searching"
    FOLLOWING = "following"
    LOST = "lost"


@dataclass(frozen=True)
class FollowState:
    status: Status
    aim_point: tuple = None        # smoothed balloon center right now (pixels), None unless following
    predicted_point: tuple = None  # where the balloon should be after the system's delay; the camera aims here
    box: Detection = None          # smoothed box around the followed balloon (last known box while lost)
    confidence: float = 0.0
    sightings: int = 0             # recent sightings while searching
    missed_frames: int = 0
    lost_seconds: float = 0.0


class Kalman2D:
    """Constant-velocity Kalman filter for a point moving in the image."""

    def __init__(self, x, y, accel_noise, measurement_noise):
        self.state = np.array([x, y, 0.0, 0.0])
        self.P = np.diag([measurement_noise**2, measurement_noise**2, 500.0**2, 500.0**2])
        self.accel_noise = accel_noise
        self.R = np.eye(2) * measurement_noise**2
        self.H = np.array([[1.0, 0, 0, 0], [0, 1.0, 0, 0]])

    def predict(self, dt):
        F = np.array([[1, 0, dt, 0], [0, 1, 0, dt], [0, 0, 1, 0], [0, 0, 0, 1]], dtype=float)
        g = np.array([0.5 * dt * dt, 0.5 * dt * dt, dt, dt])
        Q = np.diag(g * g) * self.accel_noise**2
        self.state = F @ self.state
        self.P = F @ self.P @ F.T + Q

    def correct(self, x, y):
        z = np.array([x, y])
        innovation = z - self.H @ self.state
        S = self.H @ self.P @ self.H.T + self.R
        K = self.P @ self.H.T @ np.linalg.inv(S)
        self.state = self.state + K @ innovation
        self.P = (np.eye(4) - K @ self.H) @ self.P

    def damp_velocity(self, factor):
        self.state[2:] *= factor

    @property
    def position(self):
        return (float(self.state[0]), float(self.state[1]))

    @property
    def velocity(self):
        return (float(self.state[2]), float(self.state[3]))


class BalloonFollower:
    def __init__(self, follow_cfg, frame_size):
        self.cfg = follow_cfg
        self.frame_w, self.frame_h = frame_size
        self.diagonal = math.hypot(self.frame_w, self.frame_h)
        self._reset()

    def _reset(self):
        self.status = Status.SEARCHING
        self._history = deque(maxlen=self.cfg.window)
        self._candidate = None
        self._kalman = None
        self._box_size = None
        self._confidence = 0.0
        self._missed = 0
        self._lost_since = None
        self._last_t = None
        self._last_box = None

    @property
    def _gate(self):
        return self.cfg.max_jump_fraction * self.diagonal

    def update(self, detections, t):
        dt = (t - self._last_t) if self._last_t is not None else 1 / 30
        if dt <= 0:
            dt = 1 / 30
        self._last_t = t

        if self.status is Status.SEARCHING:
            return self._update_searching(detections)
        if self.status is Status.FOLLOWING:
            return self._update_following(detections, dt)
        return self._update_lost(detections, dt, t)

    # --- SEARCHING ---------------------------------------------------------
    def _update_searching(self, detections):
        if detections:
            best = max(detections, key=lambda d: d.confidence)
            if self._candidate is None:
                self._candidate = best
                self._history.append(True)
            else:
                near = _nearest(detections, self._candidate.center, self._gate)
                if near is not None:
                    self._candidate = near
                    self._history.append(True)
                elif sum(self._history) <= 1:
                    self._history.clear()
                    self._candidate = best
                    self._history.append(True)
                else:
                    self._history.append(False)
        else:
            self._history.append(False)

        sightings = sum(self._history)
        if self._candidate is not None and sightings >= self.cfg.frames_to_start:
            self._start_following(self._candidate)
            return self._following_state()
        return FollowState(Status.SEARCHING, sightings=sightings)

    def _start_following(self, det):
        self.status = Status.FOLLOWING
        self._kalman = Kalman2D(
            det.cx, det.cy,
            accel_noise=3.0 * self.diagonal,
            measurement_noise=0.01 * self.diagonal,
        )
        self._box_size = (det.w, det.h)
        self._confidence = det.confidence
        self._missed = 0
        self._history.clear()
        self._candidate = None

    # --- FOLLOWING ---------------------------------------------------------
    def _update_following(self, detections, dt):
        self._kalman.predict(dt)
        gate = self._gate * (1 + 0.5 * self._missed)
        match = _nearest(detections, self._kalman.position, gate)
        if match is not None:
            self._absorb(match)
        else:
            self._missed += 1
            self._kalman.damp_velocity(0.9)
            if self._missed >= self.cfg.lost_after_frames:
                self.status = Status.LOST
                self._lost_since = self._last_t
                self._last_box = self._current_box()
                return FollowState(Status.LOST, box=self._last_box, missed_frames=self._missed)
        return self._following_state()

    def _absorb(self, det):
        self._kalman.correct(det.cx, det.cy)
        w, h = self._box_size
        self._box_size = (0.5 * w + 0.5 * det.w, 0.5 * h + 0.5 * det.h)
        self._confidence = 0.5 * self._confidence + 0.5 * det.confidence
        self._missed = 0

    def _current_box(self):
        cx, cy = self._kalman.position
        w, h = self._box_size
        return Detection(cx - w / 2, cy - h / 2, w, h, self._confidence, "followed")

    def _following_state(self):
        cx, cy = self._kalman.position
        vx, vy = self._kalman.velocity
        lead = self.cfg.lead_seconds
        aim = self._clamp(cx, cy)
        predicted = self._clamp(cx + vx * lead, cy + vy * lead)
        return FollowState(
            Status.FOLLOWING,
            aim_point=aim,
            predicted_point=predicted,
            box=self._current_box(),
            confidence=self._confidence,
            missed_frames=self._missed,
        )

    # --- LOST --------------------------------------------------------------
    def _update_lost(self, detections, dt, t):
        self._kalman.predict(dt)
        self._kalman.damp_velocity(0.8)
        match = _nearest(detections, self._kalman.position, self._gate * 3)
        if match is not None:
            self.status = Status.FOLLOWING
            self._absorb(match)
            self._lost_since = None
            return self._following_state()
        lost_for = t - self._lost_since
        if lost_for >= self.cfg.search_after_seconds:
            self._reset()
            self._last_t = t
            return FollowState(Status.SEARCHING)
        return FollowState(Status.LOST, box=self._last_box, missed_frames=self._missed, lost_seconds=lost_for)

    def _clamp(self, x, y):
        return (min(max(x, 0.0), float(self.frame_w)), min(max(y, 0.0), float(self.frame_h)))


def _nearest(detections, point, max_distance):
    best, best_d = None, max_distance
    for d in detections:
        dist = math.hypot(d.cx - point[0], d.cy - point[1])
        if dist <= best_d:
            best, best_d = d, dist
    return best
