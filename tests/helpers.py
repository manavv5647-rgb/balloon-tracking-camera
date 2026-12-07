"""Drawing helpers that build fake camera frames for the tests."""

import cv2
import numpy as np


def blank_scene(width=640, height=480, value=170, seed=0):
    """A light, slightly noisy wall, like an indoor room."""
    rng = np.random.default_rng(seed)
    img = np.full((height, width, 3), value, np.int16)
    gradient = np.linspace(-12, 12, width, dtype=np.int16)[None, :, None]
    img = img + gradient + rng.integers(-4, 5, size=img.shape, dtype=np.int16)
    return np.clip(img, 0, 255).astype(np.uint8)


def draw_balloon(img, cx, cy, rx, ry, value=30, highlight=True):
    """A smooth dark ellipse with a small shiny spot, like a black balloon."""
    cv2.ellipse(img, (cx, cy), (rx, ry), 0, 0, 360, (value, value, value), -1)
    if highlight:
        hx, hy = cx - rx // 3, cy - ry // 3
        cv2.circle(img, (hx, hy), max(2, rx // 8), (200, 200, 200), -1)
    return img


def draw_rect(img, x, y, w, h, value=25):
    """A dark rectangle, like a monitor, a door or a black bag."""
    cv2.rectangle(img, (x, y), (x + w, y + h), (value, value, value), -1)
    return img


def draw_textured_disc(img, cx, cy, r, base=35, spread=90, seed=1):
    """A dark round patch with strong texture, like the back of a head of hair."""
    rng = np.random.default_rng(seed)
    patch = rng.integers(base - 25, base + spread, size=img.shape[:2], dtype=np.int16)
    patch = np.clip(patch, 0, 255).astype(np.uint8)
    mask = np.zeros(img.shape[:2], np.uint8)
    cv2.circle(mask, (cx, cy), r, 255, -1)
    for c in range(3):
        img[:, :, c][mask > 0] = patch[mask > 0]
    return img
