"""Simple balloon detector that needs no AI model.

It looks for dark, smooth, oval blobs:
  1. mark every pixel darker than checks.dark_value_max
  2. clean up the marks and find the outline of each dark blob
  3. keep only blobs that are big enough, round enough and oval-shaped

It works from day one, before you have trained the YOLO model, and is fast.
Its weakness is other dark round things (like the back of a head), which is why
every detection also goes through BalloonChecker in verify.py.
"""

import math

import cv2
import numpy as np

from .types import Detection


class ClassicalDetector:
    name = "classical"

    def __init__(self, detector_cfg, checks_cfg):
        self.cfg = detector_cfg
        self.checks = checks_cfg
        self.last_dark_mask = None  # kept for the debug view

    def detect(self, frame):
        h, w = frame.shape[:2]
        mask = self._dark_mask(frame)
        self.last_dark_mask = mask
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)

        frame_area = float(w * h)
        min_area = self.cfg.min_area_fraction * frame_area
        max_area = self.cfg.max_area_fraction * frame_area
        found = []
        for contour in contours:
            if len(contour) < 5:
                continue
            hull = cv2.convexHull(contour)
            hull_area = cv2.contourArea(hull)
            if not (min_area <= hull_area <= max_area):
                continue
            perimeter = cv2.arcLength(hull, True)
            if perimeter <= 0:
                continue
            circularity = min(1.0, 4 * math.pi * hull_area / (perimeter * perimeter))
            if circularity < self.cfg.min_circularity:
                continue
            match = _ellipse_match(contour, hull)
            if match < self.cfg.min_ellipse_match:
                continue
            solidity = cv2.contourArea(contour) / hull_area
            x, y, bw, bh = cv2.boundingRect(contour)
            confidence = self._confidence(circularity, match, solidity)
            found.append(Detection(float(x), float(y), float(bw), float(bh), confidence, self.name))

        found.sort(key=lambda d: d.confidence, reverse=True)
        return found

    def _dark_mask(self, frame):
        h, w = frame.shape[:2]
        blurred = cv2.GaussianBlur(frame, (5, 5), 0)
        value = cv2.cvtColor(blurred, cv2.COLOR_BGR2HSV)[:, :, 2]
        mask = np.where(value < self.checks.dark_value_max, 255, 0).astype(np.uint8)
        k = max(3, int(round(min(w, h) / 160)) | 1)
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel, iterations=2)
        return mask

    def _confidence(self, circularity, match, solidity):
        c_min, m_min = self.cfg.min_circularity, self.cfg.min_ellipse_match
        c_score = (circularity - c_min) / max(1e-6, 1.0 - c_min)
        m_score = (match - m_min) / max(1e-6, 1.0 - m_min)
        score = 0.25 + 0.35 * c_score + 0.25 * m_score + 0.15 * solidity
        return float(max(0.0, min(1.0, score)))


def _ellipse_match(contour, hull):
    """How well the blob matches its best-fit oval: 1.0 = perfect, lower = lumpy or boxy."""
    try:
        (ex, ey), (ew, eh), angle = cv2.fitEllipse(hull if len(hull) >= 5 else contour)
    except cv2.error:
        return 0.0
    if ew <= 0 or eh <= 0:
        return 0.0
    x, y, bw, bh = cv2.boundingRect(contour)
    pad = int(max(ew, eh) * 0.6) + 4
    ox, oy = x - pad, y - pad
    size = (bh + 2 * pad, bw + 2 * pad)
    blob = np.zeros(size, np.uint8)
    oval = np.zeros(size, np.uint8)
    cv2.drawContours(blob, [contour - [ox, oy]], -1, 255, -1)
    cv2.ellipse(oval, ((ex - ox, ey - oy), (ew, eh), angle), 255, -1)
    inter = np.count_nonzero(blob & oval)
    union = np.count_nonzero(blob | oval)
    return inter / union if union else 0.0
