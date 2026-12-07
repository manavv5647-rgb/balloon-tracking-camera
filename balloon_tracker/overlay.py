"""Draws the live status screen on top of the camera picture."""

from dataclasses import dataclass, field

import cv2

from .follow import Status

GREEN = (60, 220, 60)
YELLOW = (40, 210, 240)
WHITE = (235, 235, 235)
GREY = (150, 150, 150)
CYAN = (230, 220, 40)
MAGENTA = (230, 80, 230)
RED = (0, 0, 200)
BLACK = (0, 0, 0)
FONT = cv2.FONT_HERSHEY_DUPLEX

STATUS_TEXT = {
    Status.SEARCHING: ("SEARCHING FOR BALLOON", WHITE),
    Status.FOLLOWING: ("FOLLOWING BALLOON", GREEN),
    Status.LOST: ("BALLOON LOST", YELLOW),
}

HELP_LINES = [
    "SPACE  pause / resume following",
    "W A S D  move the camera by hand",
    "C  point the camera at the center",
    "R  start / stop recording video",
    "V  show what the checks rejected",
    "H  show / hide this help",
    "Q  quit",
]


@dataclass
class OverlayInfo:
    state: object
    camera_fps: float
    model_fps: float
    detector_name: str
    pan: float
    tilt: float
    arduino_text: str
    servo_status: object = None
    paused: bool = False
    recording: bool = False
    rejected: list = field(default_factory=list)
    show_help: bool = False
    show_debug: bool = False
    sim_keys: bool = False


def _text(img, text, org, scale, color, thickness=1):
    # Outline drawn as shifted copies at the same thickness: OpenCV spaces thicker
    # text wider, so a thicker outline would not line up with the letters.
    x, y = org
    for dx, dy in ((-1, -1), (1, -1), (-1, 1), (1, 1), (0, 2), (2, 0)):
        cv2.putText(img, text, (x + dx, y + dy), FONT, scale, BLACK, thickness, cv2.LINE_AA)
    cv2.putText(img, text, org, FONT, scale, color, thickness, cv2.LINE_AA)


def _shade(img, x0, y0, x1, y1, alpha=0.55):
    x0, y0 = max(0, x0), max(0, y0)
    x1, y1 = min(img.shape[1], x1), min(img.shape[0], y1)
    if x1 <= x0 or y1 <= y0:
        return
    region = img[y0:y1, x0:x1]
    img[y0:y1, x0:x1] = (region * (1 - alpha)).astype(img.dtype)


def _dashed_rect(img, x0, y0, x1, y1, color, thickness, dash):
    for (ax, ay), (bx, by) in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))):
        length = max(abs(bx - ax), abs(by - ay))
        for s in range(0, length, dash * 2):
            e = min(length, s + dash)
            p = (ax + (bx - ax) * s // max(1, length), ay + (by - ay) * s // max(1, length))
            q = (ax + (bx - ax) * e // max(1, length), ay + (by - ay) * e // max(1, length))
            cv2.line(img, p, q, color, thickness, cv2.LINE_AA)


def draw_overlay(img, info: OverlayInfo):
    h, w = img.shape[:2]
    s = w / 1280.0
    line = max(1, int(round(2 * s)))
    state = info.state

    # crosshair through the middle of the picture
    cross = img.copy()
    cv2.line(cross, (w // 2, 0), (w // 2, h), WHITE, 1, cv2.LINE_AA)
    cv2.line(cross, (0, h // 2), (w, h // 2), WHITE, 1, cv2.LINE_AA)
    cv2.addWeighted(cross, 0.6, img, 0.4, 0, dst=img)

    if info.show_debug:
        for det, reason in info.rejected:
            p0, p1 = (int(det.x), int(det.y)), (int(det.x + det.w), int(det.y + det.h))
            cv2.rectangle(img, p0, p1, GREY, 1, cv2.LINE_AA)
            _text(img, reason, (p0[0], max(12, p0[1] - 6)), 0.45 * s + 0.1, GREY)

    # the balloon box
    if state.box is not None:
        b = state.box
        p0, p1 = (int(b.x), int(b.y)), (int(b.x + b.w), int(b.y + b.h))
        if state.status is Status.FOLLOWING:
            cv2.rectangle(img, p0, p1, GREEN, line + 1, cv2.LINE_AA)
            _text(img, f"BALLOON {state.confidence:.2f}", (p0[0], max(16, p0[1] - 8)), 0.55 * s + 0.1, GREEN)
        else:
            _dashed_rect(img, p0[0], p0[1], p1[0], p1[1], YELLOW, line, max(4, int(10 * s)))
    if state.status is Status.FOLLOWING and state.predicted_point is not None:
        px, py = (int(v) for v in state.predicted_point)
        r = max(6, int(12 * s))
        cv2.circle(img, (px, py), r, CYAN, line, cv2.LINE_AA)
        cv2.line(img, (px - r // 2, py), (px + r // 2, py), CYAN, 1, cv2.LINE_AA)
        cv2.line(img, (px, py - r // 2), (px, py + r // 2), CYAN, 1, cv2.LINE_AA)

    # top-left status block
    title, color = STATUS_TEXT[state.status]
    _text(img, title, (int(16 * s), int(42 * s)), 1.05 * s, color, max(1, int(2 * s)))
    mode = "MODE: PAUSED (manual)" if info.paused else "MODE: AUTO FOLLOW"
    _text(img, mode, (int(16 * s), int(74 * s)), 0.6 * s, YELLOW)
    _text(img, "PREDICTION: ON", (int(16 * s), int(100 * s)), 0.55 * s, WHITE)
    if state.status is Status.SEARCHING:
        _text(img, f"SIGHTINGS: {state.sightings}", (int(16 * s), int(126 * s)), 0.55 * s, MAGENTA)
    elif state.status is Status.LOST:
        _text(img, f"LOST FOR {state.lost_seconds:.1f}s", (int(16 * s), int(126 * s)), 0.55 * s, YELLOW)

    # top-right hardware block
    servo = info.servo_status
    rx = w - int(330 * s)
    _shade(img, rx - int(10 * s), int(12 * s), w - int(8 * s), int(110 * s), 0.45)
    _text(img, f"PAN {info.pan:6.1f}  TILT {info.tilt:6.1f}", (rx, int(38 * s)), 0.55 * s, WHITE)
    _text(img, info.arduino_text, (rx, int(66 * s)), 0.5 * s, WHITE)
    if servo is None:
        power_text, power_color = "SERVO POWER: UNKNOWN", GREY
    elif servo.servo_power:
        volts = f" ({servo.servo_mv / 1000:.1f}V)" if servo.servo_mv else ""
        power_text, power_color = f"SERVO POWER: ON{volts}", GREEN
    else:
        power_text, power_color = "SERVO POWER: OFF", (60, 60, 255)
    _text(img, power_text, (rx, int(94 * s)), 0.5 * s, power_color)
    if info.recording:
        cv2.circle(img, (w - int(30 * s), int(140 * s)), max(5, int(9 * s)), (0, 0, 255), -1, cv2.LINE_AA)
        _text(img, "REC", (w - int(90 * s), int(148 * s)), 0.6 * s, (60, 60, 255))

    # banner for important warnings
    banner = None
    if servo is not None and not servo.servo_power:
        banner = ("SERVO POWER OFF (stop button / supply)", RED)
    elif info.paused:
        banner = ("PAUSED - press SPACE to resume following", (0, 140, 200))
    if banner:
        text, bg = banner
        half = int(w * 0.23)  # narrow enough to stay clear of the top-right panel
        top, bottom = int(h * 0.11), int(h * 0.11) + max(28, int(48 * s))
        cv2.rectangle(img, (w // 2 - half, top), (w // 2 + half, bottom), bg, -1)
        scale = 0.6 * s + 0.1
        size = cv2.getTextSize(text, FONT, scale, 1)[0]
        while size[0] > 2 * half - 16 and scale > 0.3:
            scale *= 0.92
            size = cv2.getTextSize(text, FONT, scale, 1)[0]
        _text(img, text, (w // 2 - size[0] // 2, (top + bottom) // 2 + size[1] // 2), scale, WHITE)

    # bottom bar
    bar = max(26, int(40 * s))
    _shade(img, 0, h - bar, w, h, 0.6)
    _text(img, f"CAM FPS: {info.camera_fps:4.1f} | MODEL FPS: {info.model_fps:5.1f} | DETECTOR: {info.detector_name.upper()}",
          (int(14 * s), h - bar // 3), 0.5 * s + 0.05, WHITE)
    conf = state.confidence if state.status is Status.FOLLOWING else 0.0
    conf_text = f"CONF: {conf:.2f}"
    size = cv2.getTextSize(conf_text, FONT, 0.6 * s + 0.05, 1)[0]
    _text(img, conf_text, (w - size[0] - int(16 * s), h - bar // 3), 0.6 * s + 0.05, GREEN if conf else GREY)

    if info.show_help:
        lines = HELP_LINES + (["E  press / release the pretend stop button"] if info.sim_keys else [])
        lh = int(28 * s) + 4
        x0, y0 = int(16 * s), int(150 * s)
        _shade(img, x0 - 8, y0 - lh, x0 + int(470 * s), y0 + lh * len(lines), 0.6)
        for i, text in enumerate(lines):
            _text(img, text, (x0, y0 + i * lh), 0.55 * s + 0.05, WHITE)
    return img
