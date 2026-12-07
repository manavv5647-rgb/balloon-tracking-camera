"""Extra checks that every detection must pass before it counts as the balloon.

Whether a box came from the AI model or the simple detector, it must be:
  * confident enough
  * big enough to be real (not a few pixels of noise)
  * roughly balloon-shaped (not a long thin box)
  * smooth inside (balloons are smooth; hair, fabric and patterns are rough)
  * mostly dark (it is a BLACK balloon)

These checks are what stop black shirts, hair, screens and colored balloons
from being followed.
"""

from dataclasses import dataclass

import cv2
import numpy as np


@dataclass(frozen=True)
class CheckResult:
    ok: bool
    reason: str
    dark_fraction: float = 0.0
    texture: float = 0.0
    aspect: float = 0.0


class BalloonChecker:
    def __init__(self, checks_cfg):
        self.cfg = checks_cfg

    def check(self, frame, det) -> CheckResult:
        cfg = self.cfg
        if not cfg.enabled:
            return CheckResult(True, "checks off")

        frame_h, frame_w = frame.shape[:2]
        if det.confidence < cfg.min_confidence:
            return CheckResult(False, f"low confidence ({det.confidence:.2f})")
        if det.w < cfg.min_size_fraction * frame_w or det.h < 2:
            return CheckResult(False, f"too small ({det.w:.0f}px wide)")

        aspect = det.w / det.h
        if not (cfg.min_aspect <= aspect <= cfg.max_aspect):
            return CheckResult(False, f"wrong shape (width/height {aspect:.2f})", aspect=aspect)

        x0, y0 = max(0, int(det.x)), max(0, int(det.y))
        x1, y1 = min(frame_w, int(round(det.x + det.w))), min(frame_h, int(round(det.y + det.h)))
        if x1 - x0 < 4 or y1 - y0 < 4:
            return CheckResult(False, "mostly outside the picture", aspect=aspect)

        roi = frame[y0:y1, x0:x1]
        inside = np.zeros(roi.shape[:2], np.uint8)
        center = (int(round(det.cx - x0)), int(round(det.cy - y0)))
        axes = (max(1, int(det.w * 0.4)), max(1, int(det.h * 0.4)))
        cv2.ellipse(inside, center, axes, 0, 0, 360, 255, -1)
        if not inside.any():
            return CheckResult(False, "mostly outside the picture", aspect=aspect)

        texture = _texture(roi, inside)
        if texture > cfg.max_texture:
            return CheckResult(False, f"too much texture ({texture:.1f})", texture=texture, aspect=aspect)

        value = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)[:, :, 2]
        dark_fraction = float(np.mean(value[inside > 0] < cfg.dark_value_max))
        if dark_fraction < cfg.min_dark_fraction:
            return CheckResult(
                False, f"not dark enough ({dark_fraction:.0%} dark)",
                dark_fraction=dark_fraction, texture=texture, aspect=aspect,
            )

        return CheckResult(True, "ok", dark_fraction=dark_fraction, texture=texture, aspect=aspect)


def _texture(roi, inside_mask):
    """Typical amount of fine detail inside the oval. Smooth surfaces give values near 0."""
    gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
    gray = cv2.GaussianBlur(gray, (3, 3), 0)
    detail = np.abs(cv2.Laplacian(gray, cv2.CV_32F, ksize=3))
    core = cv2.erode(inside_mask, np.ones((3, 3), np.uint8))
    values = detail[core > 0] if core.any() else detail[inside_mask > 0]
    return float(np.median(values))
