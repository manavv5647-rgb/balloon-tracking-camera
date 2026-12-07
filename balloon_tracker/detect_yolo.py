"""Balloon detector using a YOLO model you train on photos of your own balloon.

Train it with tools/train_model.py. It runs on the Mac's GPU ("mps") when
available. Every detection still goes through the checks in verify.py.
"""

from pathlib import Path

import numpy as np

from .detect_classical import ClassicalDetector
from .types import Detection

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def pick_device(setting, mps_available=None):
    if setting != "auto":
        return setting
    if mps_available is None:
        import torch

        mps_available = torch.backends.mps.is_available()
    return "mps" if mps_available else "cpu"


def boxes_to_detections(boxes_xyxy, confidences, classes, names, min_confidence):
    """Turn raw YOLO output into Detections, keeping only balloons above min_confidence.

    A model with a class called "balloon" keeps only that class. A model with a
    single class (whatever its name) keeps everything. Any other model keeps
    nothing, so a general model can't make the camera follow people.
    """
    balloon_ids = {int(i) for i, n in names.items() if "balloon" in str(n).lower()}
    accept_all = not balloon_ids and len(names) == 1
    found = []
    for (x1, y1, x2, y2), conf, cls in zip(boxes_xyxy, confidences, classes):
        if conf < min_confidence:
            continue
        if not accept_all and int(cls) not in balloon_ids:
            continue
        found.append(Detection(float(x1), float(y1), float(x2 - x1), float(y2 - y1), float(conf), "yolo"))
    found.sort(key=lambda d: d.confidence, reverse=True)
    return found


class YoloDetector:
    name = "yolo"

    def __init__(self, detector_cfg, model_path):
        from ultralytics import YOLO

        self.cfg = detector_cfg
        self.model = YOLO(str(model_path))
        self.names = dict(self.model.names)
        self.device = pick_device(detector_cfg.device)
        if not any("balloon" in str(n).lower() for n in self.names.values()) and len(self.names) != 1:
            raise ValueError(
                f"The model at {model_path} has no 'balloon' class. Train one with tools/train_model.py."
            )
        size = detector_cfg.image_size
        self.model.predict(np.zeros((size, size, 3), np.uint8), device=self.device, verbose=False)  # warm-up

    def detect(self, frame):
        result = self.model.predict(
            frame, imgsz=self.cfg.image_size, conf=self.cfg.min_confidence,
            device=self.device, verbose=False,
        )[0]
        boxes = result.boxes
        return boxes_to_detections(
            boxes.xyxy.cpu().numpy(), boxes.conf.cpu().numpy(), boxes.cls.cpu().numpy(),
            self.names, self.cfg.min_confidence,
        )


def resolve_model_path(model_path):
    p = Path(model_path)
    return p if p.is_absolute() else PROJECT_ROOT / p


def make_detector(cfg):
    """Pick the detector the settings ask for."""
    mode = cfg.detector.mode
    path = resolve_model_path(cfg.detector.model_path)
    if mode == "classical":
        return ClassicalDetector(cfg.detector, cfg.checks)
    if mode == "yolo":
        if not path.exists():
            raise FileNotFoundError(
                f"No trained model at {path}. Train one first with: ./run.sh train  (tools/train_model.py)"
            )
        return YoloDetector(cfg.detector, path)
    if mode == "auto":
        if path.exists():
            return YoloDetector(cfg.detector, path)
        return ClassicalDetector(cfg.detector, cfg.checks)
    raise ValueError(f"detector.mode must be auto, yolo or classical, not {mode!r}")
