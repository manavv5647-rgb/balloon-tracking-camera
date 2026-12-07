import numpy as np

from balloon_tracker.follow import FollowState, Status
from balloon_tracker.overlay import OverlayInfo, draw_overlay
from balloon_tracker.serial_link import ServoStatus
from balloon_tracker.types import Detection


def frame():
    return np.full((540, 960, 3), 140, np.uint8)


def info(state, servo=None, **kw):
    defaults = dict(
        state=state, camera_fps=29.7, model_fps=61.2, detector_name="classical",
        pan=90.0, tilt=95.0, arduino_text="ARDUINO: SIMULATED", servo_status=servo,
        paused=False, recording=False, rejected=[], show_help=False,
    )
    defaults.update(kw)
    return OverlayInfo(**defaults)


def following_state():
    box = Detection(430, 220, 100, 120, 0.83, "followed")
    return FollowState(Status.FOLLOWING, aim_point=(480, 280), predicted_point=(495, 280), box=box, confidence=0.83)


def test_overlay_draws_for_every_status():
    states = [
        FollowState(Status.SEARCHING, sightings=2),
        following_state(),
        FollowState(Status.LOST, box=Detection(430, 220, 100, 120, 0.8), lost_seconds=0.6),
    ]
    for s in states:
        src = frame()
        out = draw_overlay(src.copy(), info(s))
        assert out.shape == src.shape
        assert np.any(out != src)


def test_following_box_is_drawn_in_green():
    out = draw_overlay(frame(), info(following_state()))
    left_edge = out[260:320, 430]
    assert np.any((left_edge[:, 1] > 180) & (left_edge[:, 2] < 120))


def test_servo_power_off_shows_a_red_warning_banner():
    servo = ServoStatus(pan=90, tilt=95, servo_mv=200, commands_timed_out=False, servo_power=False)
    out = draw_overlay(frame(), info(following_state(), servo=servo))
    banner = out[60:100, 300:660]
    reds = (banner[:, :, 2] > 150) & (banner[:, :, 1] < 80) & (banner[:, :, 0] < 80)
    assert reds.mean() > 0.3


def test_help_and_debug_extras_draw_without_errors():
    out = draw_overlay(
        frame(),
        info(following_state(), show_help=True, paused=True, recording=True,
             rejected=[(Detection(100, 100, 60, 60, 0.5), "too much texture (40.0)")]),
    )
    assert out.shape == (540, 960, 3)
