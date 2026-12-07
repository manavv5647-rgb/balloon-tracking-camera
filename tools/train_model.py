"""Train the AI balloon detector on your labeled photos.  Run:  ./run.sh train

Takes roughly 10-40 minutes on an Apple-silicon Mac, depending on how many
photos you have. When it finishes, the model is saved to models/balloon.pt
and the main program uses it automatically.
"""

import argparse
from pathlib import Path
import shutil
import sys

from _paths import DATASET, LABELS, RAW, ROOT

from balloon_tracker.dataset import prepare_training_folders
from balloon_tracker.detect_yolo import pick_device


def main(argv=None):
    parser = argparse.ArgumentParser(description="Train the balloon detector")
    parser.add_argument("--epochs", type=int, default=80, help="training rounds (more = slower, usually better)")
    parser.add_argument("--base", default="yolo26n.pt", help="starting model (downloaded automatically, ~5 MB)")
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--batch", type=int, default=16)
    parser.add_argument("--raw", default=str(RAW), help="folder of photos")
    parser.add_argument("--labels", default=str(LABELS), help="folder of labels")
    parser.add_argument("--work", default=str(DATASET / "yolo"), help="folder for training copies")
    parser.add_argument("--output", default=str(ROOT / "models" / "balloon.pt"), help="where to save the model")
    args = parser.parse_args(argv)

    try:
        summary = prepare_training_folders(args.raw, args.labels, args.work)
    except ValueError as e:
        print(f"Problem: {e}")
        return 1
    print(f"Training on {summary['train']} photos, checking on {summary['val']} "
          f"({summary['empty']} photos have no balloon).")
    if summary["empty"] == 0:
        print("Tip: add some photos with NO balloon (label them with N) to reduce mistakes.")

    from ultralytics import YOLO

    device = pick_device("auto")
    print(f"Using device: {device}")
    model = YOLO(args.base)
    model.train(
        data=str(Path(args.work) / "data.yaml"),
        epochs=args.epochs,
        imgsz=args.imgsz,
        batch=args.batch,
        device=device,
        project=str(ROOT / "runs"),
        name="balloon",
        exist_ok=True,
        patience=25,
        plots=False,
        verbose=False,
    )
    best = Path(model.trainer.best)
    if not best.exists():
        print(f"Problem: training finished but no model was saved at {best}")
        return 1
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(best, output)

    metrics = model.trainer.metrics or {}
    map50 = metrics.get("metrics/mAP50(B)")
    if map50 is not None:
        print(f"\nAccuracy score (mAP50): {map50:.2f}  (1.0 is perfect; above 0.85 is good)")
    print(f"Saved the trained model to {output}")
    print("Run ./run.sh to use it.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
