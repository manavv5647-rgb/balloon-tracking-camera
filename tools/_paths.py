"""Lets the tools in this folder import the balloon_tracker package."""

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

DATASET = ROOT / "dataset"
RAW = DATASET / "raw"
LABELS = DATASET / "labels"
CONFIG = ROOT / "config.yaml"
