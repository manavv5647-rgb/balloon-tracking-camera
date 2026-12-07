import pytest

from balloon_tracker.config import Config
from balloon_tracker.control import ServoController
from balloon_tracker.follow import Status

FRAME = (640, 480)


def controller(**servo_overrides):
    cfg = Config()
    for k, v in servo_overrides.items():
        setattr(cfg.servos, k, v)
    return ServoController(cfg.servos, cfg.camera), cfg


def test_starts_pointing_at_the_center_angles():
    c, cfg = controller()
    assert c.pan == cfg.servos.pan_center
    assert c.tilt == cfg.servos.tilt_center


def test_balloon_right_of_center_turns_pan_angle_up():
    c, cfg = controller()
    c.update((600, 240), FRAME, 0.1, Status.FOLLOWING, now=0.0)
    assert c.pan > cfg.servos.pan_center
    assert c.tilt == pytest.approx(cfg.servos.tilt_center)


def test_balloon_below_center_turns_tilt_angle_up():
    c, cfg = controller()
    c.update((320, 460), FRAME, 0.1, Status.FOLLOWING, now=0.0)
    assert c.tilt > cfg.servos.tilt_center


def test_invert_pan_flips_the_direction():
    c, cfg = controller(invert_pan=True)
    c.update((600, 240), FRAME, 0.1, Status.FOLLOWING, now=0.0)
    assert c.pan < cfg.servos.pan_center


def test_invert_tilt_flips_the_direction():
    c, cfg = controller(invert_tilt=True)
    c.update((320, 460), FRAME, 0.1, Status.FOLLOWING, now=0.0)
    assert c.tilt < cfg.servos.tilt_center


def test_small_error_inside_the_deadband_does_not_move():
    c, cfg = controller(deadband_deg=2.0)
    c.update((322, 241), FRAME, 0.1, Status.FOLLOWING, now=0.0)
    assert c.pan == cfg.servos.pan_center
    assert c.tilt == cfg.servos.tilt_center


def test_speed_is_limited():
    c, cfg = controller(max_speed_deg_s=60.0, speed_gain=100.0)
    c.update((640, 240), FRAME, 0.1, Status.FOLLOWING, now=0.0)
    assert c.pan - cfg.servos.pan_center <= 6.0 + 1e-9


def test_angles_never_go_past_the_limits():
    c, cfg = controller()
    for i in range(500):
        c.update((640, 0), FRAME, 0.05, Status.FOLLOWING, now=i * 0.05)
    assert c.pan == pytest.approx(cfg.servos.pan_max)
    assert c.tilt == pytest.approx(cfg.servos.tilt_min)


def test_holds_still_when_there_is_nothing_to_follow():
    c, cfg = controller()
    c.update((600, 240), FRAME, 0.1, Status.FOLLOWING, now=0.0)
    pan_before = c.pan
    c.update(None, FRAME, 0.1, Status.LOST, now=0.1)
    assert c.pan == pan_before


def test_slowly_returns_to_center_after_searching_for_a_while():
    c, cfg = controller(recenter_after_seconds=3.0)
    for i in range(40):
        c.update((640, 240), FRAME, 0.05, Status.FOLLOWING, now=i * 0.05)
    moved_pan = c.pan
    assert moved_pan > cfg.servos.pan_center + 5
    c.update(None, FRAME, 0.05, Status.SEARCHING, now=2.0)
    c.update(None, FRAME, 0.05, Status.SEARCHING, now=4.0)  # before 3 s of searching
    assert c.pan == moved_pan
    for i in range(400):
        c.update(None, FRAME, 0.05, Status.SEARCHING, now=5.5 + i * 0.05)
    assert c.pan == pytest.approx(cfg.servos.pan_center, abs=0.5)


def test_nudge_moves_by_the_step_and_respects_limits():
    c, cfg = controller()
    c.nudge(5.0, -3.0)
    assert c.pan == pytest.approx(cfg.servos.pan_center + 5.0)
    assert c.tilt == pytest.approx(cfg.servos.tilt_center - 3.0)
    c.nudge(1000, 1000)
    assert c.pan == cfg.servos.pan_max and c.tilt == cfg.servos.tilt_max


def test_center_returns_to_home_angles():
    c, cfg = controller()
    c.nudge(20, 10)
    c.center()
    assert (c.pan, c.tilt) == (cfg.servos.pan_center, cfg.servos.tilt_center)
