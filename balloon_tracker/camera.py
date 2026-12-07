"""Reads frames from a webcam on a background thread, always keeping only the newest one.

Keeping only the newest frame matters: if the program falls behind, it skips
old frames instead of reacting to where the balloon was a second ago.
"""

import sys
import threading
import time

import cv2


class CameraError(Exception):
    pass


class Camera:
    def __init__(self, camera_cfg):
        self.cfg = camera_cfg
        backend = cv2.CAP_AVFOUNDATION if sys.platform == "darwin" else cv2.CAP_ANY
        self.cap = cv2.VideoCapture(camera_cfg.index, backend)
        if not self.cap.isOpened():
            raise CameraError(
                f"Couldn't open camera {camera_cfg.index}. Check it's plugged in, try another "
                "camera.index in config.yaml, and allow camera access for your Terminal app in "
                "System Settings > Privacy & Security > Camera."
            )
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, camera_cfg.width)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, camera_cfg.height)
        self.cap.set(cv2.CAP_PROP_FPS, camera_cfg.fps)

        self._lock = threading.Condition()
        self._frame = None
        self._frame_time = 0.0
        self._frame_id = 0
        self._read_id = 0
        self._fps = 0.0
        self._running = True
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

        deadline = time.monotonic() + 5.0
        with self._lock:
            while self._frame is None and time.monotonic() < deadline:
                self._lock.wait(0.1)
        if self._frame is None:
            self.close()
            raise CameraError(
                f"Camera {camera_cfg.index} opened but sent no pictures. On a Mac, allow camera "
                "access for your Terminal app in System Settings > Privacy & Security > Camera."
            )

    def _loop(self):
        last = None
        while self._running:
            ok, frame = self.cap.read()
            now = time.monotonic()
            if not ok:
                time.sleep(0.01)
                continue
            if self.cfg.flip_horizontal and self.cfg.flip_vertical:
                frame = cv2.flip(frame, -1)
            elif self.cfg.flip_horizontal:
                frame = cv2.flip(frame, 1)
            elif self.cfg.flip_vertical:
                frame = cv2.flip(frame, 0)
            with self._lock:
                if last is not None and now > last:
                    instant = 1.0 / (now - last)
                    self._fps = instant if self._fps == 0 else 0.9 * self._fps + 0.1 * instant
                last = now
                self._frame, self._frame_time = frame, now
                self._frame_id += 1
                self._lock.notify_all()

    def read(self, timeout=2.0):
        """Wait for a frame newer than the last one returned. Returns (frame, time)."""
        deadline = time.monotonic() + timeout
        with self._lock:
            while self._frame_id == self._read_id:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise CameraError("The camera stopped sending pictures. Is the cable loose?")
                self._lock.wait(remaining)
            self._read_id = self._frame_id
            return self._frame, self._frame_time

    @property
    def fps(self):
        return self._fps

    def close(self):
        self._running = False
        if self._thread.is_alive():
            self._thread.join(timeout=1.0)
        self.cap.release()
