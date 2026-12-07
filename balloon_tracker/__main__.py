"""Start the balloon camera:  python -m balloon_tracker   (add --sim to try it with no hardware)."""

import argparse
import sys

from .config import ConfigError, load_config
from .detect_yolo import PROJECT_ROOT


def main(argv=None):
    parser = argparse.ArgumentParser(prog="balloon_tracker", description="Balloon-tracking pan-tilt camera")
    parser.add_argument("--sim", action="store_true", help="use the pretend room instead of a camera and servos")
    parser.add_argument("--config", default=str(PROJECT_ROOT / "config.yaml"), help="settings file")
    parser.add_argument("--camera", type=int, help="camera number (overrides config.yaml)")
    parser.add_argument("--detector", choices=["auto", "yolo", "classical"], help="which detector to use")
    parser.add_argument("--no-arduino", action="store_true", help="don't look for the Arduino")
    parser.add_argument("--frames", type=int, help="stop after this many frames (for testing)")
    args = parser.parse_args(argv)

    try:
        cfg = load_config(args.config)
    except ConfigError as e:
        print(f"Settings problem: {e}")
        return 2
    if args.camera is not None:
        cfg.camera.index = args.camera
    if args.detector:
        cfg.detector.mode = args.detector
    if args.no_arduino:
        cfg.arduino.enabled = False

    from .app import run_app
    from .camera import CameraError

    try:
        summary = run_app(cfg, sim=args.sim, max_frames=args.frames)
    except (CameraError, FileNotFoundError, ValueError) as e:
        print(f"Problem: {e}")
        return 1
    except KeyboardInterrupt:
        return 0
    print(f"Done. {summary['frames']} frames, following the balloon in {summary['following_frames']} of them.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
