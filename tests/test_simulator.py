from balloon_tracker.config import Config
from balloon_tracker.simulator import SimWorld


def world(path=lambda t: (0.0, 0.0), decoys=False):
    cfg = Config()
    cfg.sim.decoys = decoys
    return SimWorld(cfg, balloon_path=path), cfg


def settle(w, frames=30):
    frame = None
    for _ in range(frames):
        frame, _t = w.read()
    return frame


def test_frames_have_the_configured_size():
    w, cfg = world()
    frame, t = w.read()
    assert frame.shape == (cfg.sim.height, cfg.sim.width, 3)
    assert t > 0


def test_balloon_straight_ahead_appears_in_the_middle():
    w, cfg = world()
    settle(w, 2)
    x, y = w.balloon_pixel()
    assert abs(x - cfg.sim.width / 2) < 2
    assert abs(y - cfg.sim.height / 2) < 2


def test_turning_pan_angle_up_moves_the_balloon_left_in_the_picture():
    w, cfg = world()
    w.send(cfg.servos.pan_center + 10, cfg.servos.tilt_center)
    settle(w)
    x, _ = w.balloon_pixel()
    assert x < cfg.sim.width / 2 - 50


def test_turning_tilt_angle_up_moves_the_balloon_up_in_the_picture():
    w, cfg = world()
    w.send(cfg.servos.pan_center, cfg.servos.tilt_center + 8)
    settle(w)
    _, y = w.balloon_pixel()
    assert y < cfg.sim.height / 2 - 50


def test_virtual_servos_move_at_a_limited_speed():
    w, cfg = world()
    w.send(cfg.servos.pan_center + 60, cfg.servos.tilt_center)
    w.read()
    w.read()
    w.read()
    assert w.status().pan < cfg.servos.pan_center + 60


def test_stop_button_cuts_servo_power_and_freezes_the_servos():
    w, cfg = world()
    w.press_stop()
    w.send(cfg.servos.pan_center + 30, cfg.servos.tilt_center)
    settle(w)
    st = w.status()
    assert st.servo_power is False
    assert st.pan == cfg.servos.pan_center


def test_no_balloon_means_no_balloon_pixel():
    w, _ = world(path=None)
    settle(w, 1)
    assert w.balloon_pixel() is None


def test_simulator_reports_its_field_of_view():
    w, cfg = world()
    assert w.horizontal_fov_deg == cfg.camera.horizontal_fov_deg
    assert abs(w.vertical_fov_deg - cfg.camera.horizontal_fov_deg * cfg.sim.height / cfg.sim.width) < 1e-6
