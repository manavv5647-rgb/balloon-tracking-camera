from balloon_tracker.config import Config
from balloon_tracker.types import Detection
from balloon_tracker.verify import BalloonChecker
from tests.helpers import blank_scene, draw_balloon, draw_textured_disc


def checker():
    return BalloonChecker(Config().checks)


def box_around(cx, cy, rx, ry, conf=0.9):
    return Detection(cx - rx, cy - ry, 2 * rx, 2 * ry, conf, "yolo")


def test_accepts_a_smooth_dark_balloon():
    img = draw_balloon(blank_scene(), 320, 240, 50, 60)
    result = checker().check(img, box_around(320, 240, 50, 60))
    assert result.ok, result.reason


def test_rejects_a_bright_balloon():
    img = draw_balloon(blank_scene(value=90), 320, 240, 50, 60, value=210, highlight=False)
    result = checker().check(img, box_around(320, 240, 50, 60))
    assert not result.ok
    assert "dark" in result.reason


def test_rejects_a_textured_dark_round_thing_like_hair():
    img = draw_textured_disc(blank_scene(), 320, 240, 60)
    result = checker().check(img, box_around(320, 240, 60, 60))
    assert not result.ok
    assert "texture" in result.reason


def test_rejects_a_very_stretched_box():
    img = draw_balloon(blank_scene(), 320, 240, 150, 40, highlight=False)
    result = checker().check(img, box_around(320, 240, 150, 40))
    assert not result.ok
    assert "shape" in result.reason


def test_rejects_low_confidence():
    img = draw_balloon(blank_scene(), 320, 240, 50, 60)
    result = checker().check(img, box_around(320, 240, 50, 60, conf=0.05))
    assert not result.ok
    assert "confidence" in result.reason


def test_rejects_a_box_that_is_too_small():
    img = draw_balloon(blank_scene(), 320, 240, 5, 6, highlight=False)
    result = checker().check(img, box_around(320, 240, 5, 6))
    assert not result.ok
    assert "small" in result.reason


def test_box_partly_outside_the_frame_does_not_crash():
    img = draw_balloon(blank_scene(), 20, 240, 50, 60)
    result = checker().check(img, box_around(20, 240, 50, 60))
    assert result.ok, result.reason
