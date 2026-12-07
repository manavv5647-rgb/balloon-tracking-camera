from balloon_tracker.config import Config
from balloon_tracker.detect_classical import ClassicalDetector
from tests.helpers import blank_scene, draw_balloon, draw_rect


def make_detector():
    cfg = Config()
    return ClassicalDetector(cfg.detector, cfg.checks)


def test_finds_a_dark_balloon_on_a_light_wall():
    img = draw_balloon(blank_scene(), 320, 240, 50, 60)
    dets = make_detector().detect(img)
    assert len(dets) >= 1
    d = dets[0]
    assert abs(d.cx - 320) < 6 and abs(d.cy - 240) < 6
    assert 85 <= d.w <= 115 and 105 <= d.h <= 135
    assert 0.0 < d.confidence <= 1.0
    assert d.source == "classical"


def test_balloon_without_shiny_spot_is_also_found():
    img = draw_balloon(blank_scene(), 300, 200, 45, 55, highlight=False)
    assert len(make_detector().detect(img)) == 1


def test_ignores_a_dark_rectangle():
    img = draw_rect(blank_scene(), 200, 150, 200, 110)
    assert make_detector().detect(img) == []


def test_ignores_a_dark_square():
    img = draw_rect(blank_scene(), 250, 170, 120, 120)
    assert make_detector().detect(img) == []


def test_ignores_a_light_round_object():
    img = draw_balloon(blank_scene(value=110), 320, 240, 50, 55, value=230, highlight=False)
    assert make_detector().detect(img) == []


def test_ignores_tiny_dark_spots():
    img = blank_scene()
    for x in range(60, 600, 60):
        draw_balloon(img, x, 100, 4, 4, highlight=False)
    assert make_detector().detect(img) == []


def test_most_balloon_like_shape_comes_first():
    img = blank_scene()
    draw_balloon(img, 450, 240, 50, 60)
    draw_balloon(img, 150, 240, 70, 38, highlight=False)  # stretched, less balloon-like
    dets = make_detector().detect(img)
    assert len(dets) >= 1
    assert abs(dets[0].cx - 450) < 8
