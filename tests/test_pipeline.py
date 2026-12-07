"""Whole-system tests: simulated room + detector + checks + follower + servo control."""

import math
import statistics

from balloon_tracker.app import Pipeline, run_app
from balloon_tracker.config import Config
from balloon_tracker.detect_classical import ClassicalDetector
from balloon_tracker.follow import Status
from balloon_tracker.simulator import SimWorld, default_balloon_path


def sim_config(decoys=True):
    cfg = Config()
    cfg.sim.decoys = decoys
    cfg.arduino.enabled = False
    cfg.display.show_window = False
    return cfg


def run_sim(cfg, world, frames):
    cfg.camera.horizontal_fov_deg = world.horizontal_fov_deg
    cfg.camera.vertical_fov_deg = world.vertical_fov_deg
    pipe = Pipeline(cfg, ClassicalDetector(cfg.detector, cfg.checks), (cfg.sim.width, cfg.sim.height))
    log = []
    for _ in range(frames):
        frame, t = world.read()
        result = pipe.process(frame, t)
        world.send(result.pan, result.tilt)
        log.append((t, result, world.balloon_pixel()))
    return log


def test_keeps_a_moving_balloon_near_the_center():
    cfg = sim_config(decoys=True)
    world = SimWorld(cfg, balloon_path=default_balloon_path(cfg.sim.balloon_speed))
    log = run_sim(cfg, world, 30 * 15)

    after_start = [(r, px) for t, r, px in log if t > 3.0]
    following = [r for r, _ in after_start if r.state.status is Status.FOLLOWING]
    assert len(following) / len(after_start) > 0.9

    cx, cy = cfg.sim.width / 2, cfg.sim.height / 2
    offsets = [math.hypot(px[0] - cx, px[1] - cy) / cfg.sim.width for _, px in after_start]
    assert statistics.median(offsets) < 0.08
    assert max(offsets) < 0.3


def test_never_follows_decoys_when_there_is_no_balloon():
    cfg = sim_config(decoys=True)
    world = SimWorld(cfg, balloon_path=None)
    log = run_sim(cfg, world, 30 * 10)
    assert all(r.state.status is not Status.FOLLOWING for _, r, _ in log)


def test_decoys_are_actually_seen_by_the_detector_and_rejected_by_the_checks():
    cfg = sim_config(decoys=True)
    world = SimWorld(cfg, balloon_path=None)
    log = run_sim(cfg, world, 5)
    rejected = [rej for _, r, _ in log for rej in r.rejected]
    assert rejected, "expected the hair-like decoy to be detected and then rejected"
    assert any("texture" in reason for _, reason in rejected)


def test_paused_pipeline_does_not_move_the_servos():
    cfg = sim_config(decoys=False)
    world = SimWorld(cfg, balloon_path=lambda t: (15.0, 0.0))
    cfg.camera.horizontal_fov_deg = world.horizontal_fov_deg
    cfg.camera.vertical_fov_deg = world.vertical_fov_deg
    pipe = Pipeline(cfg, ClassicalDetector(cfg.detector, cfg.checks), (cfg.sim.width, cfg.sim.height))
    pipe.paused = True
    for _ in range(60):
        frame, t = world.read()
        result = pipe.process(frame, t)
    assert result.pan == cfg.servos.pan_center
    assert result.state.status is Status.FOLLOWING  # still sees and boxes the balloon


def test_full_app_runs_in_simulator_mode_without_a_window():
    cfg = sim_config(decoys=True)
    summary = run_app(cfg, sim=True, max_frames=150, realtime=False)
    assert summary["frames"] == 150
    assert summary["following_frames"] > 60
    assert summary["detector"] == "classical"
