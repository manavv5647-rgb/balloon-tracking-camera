from pathlib import Path

import pytest

from balloon_tracker.config import Config
from balloon_tracker.detect_yolo import boxes_to_detections, make_detector, pick_device


def test_converts_yolo_boxes_to_detections_keeping_only_balloons():
    names = {0: "balloon", 1: "person"}
    boxes = [(10, 20, 110, 140), (200, 50, 260, 300), (300, 300, 340, 350)]
    confs = [0.91, 0.88, 0.2]
    classes = [0, 1, 0]
    dets = boxes_to_detections(boxes, confs, classes, names, min_confidence=0.35)
    assert len(dets) == 1
    d = dets[0]
    assert (d.x, d.y, d.w, d.h) == (10, 20, 100, 120)
    assert d.confidence == pytest.approx(0.91)
    assert d.source == "yolo"


def test_a_single_class_model_counts_every_box_as_a_balloon():
    dets = boxes_to_detections([(0, 0, 50, 60)], [0.7], [0], {0: "object"}, min_confidence=0.35)
    assert len(dets) == 1


def test_detections_come_back_most_confident_first():
    names = {0: "balloon"}
    dets = boxes_to_detections([(0, 0, 10, 10), (50, 50, 90, 90)], [0.5, 0.9], [0, 0], names, 0.35)
    assert [d.confidence for d in dets] == [0.9, 0.5]


def test_auto_mode_uses_the_simple_detector_when_no_model_is_trained(tmp_path):
    cfg = Config()
    cfg.detector.mode = "auto"
    cfg.detector.model_path = str(tmp_path / "missing.pt")
    assert make_detector(cfg).name == "classical"


def test_yolo_mode_without_a_model_explains_what_to_do(tmp_path):
    cfg = Config()
    cfg.detector.mode = "yolo"
    cfg.detector.model_path = str(tmp_path / "missing.pt")
    with pytest.raises(FileNotFoundError, match="train_model"):
        make_detector(cfg)


def test_classical_mode_is_honoured():
    cfg = Config()
    cfg.detector.mode = "classical"
    assert make_detector(cfg).name == "classical"


def test_device_auto_prefers_the_mac_gpu_when_available():
    assert pick_device("auto", mps_available=True) == "mps"
    assert pick_device("auto", mps_available=False) == "cpu"
    assert pick_device("cpu", mps_available=True) == "cpu"


TRAINED = Path(__file__).resolve().parents[1] / "models" / "balloon.pt"


@pytest.mark.skipif(not TRAINED.exists(), reason="no trained model yet (run tools/train_model.py)")
def test_trained_model_loads_and_runs_on_a_frame():
    import numpy as np

    cfg = Config()
    cfg.detector.mode = "yolo"
    cfg.detector.model_path = str(TRAINED)
    det = make_detector(cfg)
    out = det.detect(np.full((480, 640, 3), 128, np.uint8))
    assert isinstance(out, list)
