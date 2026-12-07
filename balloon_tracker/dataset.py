"""Helpers for the training photos: labels in YOLO format and train/val folders.

Folder layout (all inside dataset/):
  raw/       photos you took with tools/capture_photos.py
  labels/    one .txt per photo, written by tools/label_photos.py
             each line: 0 <center-x> <center-y> <width> <height>  (all 0..1)
             an EMPTY file means "this photo has no balloon" (that's useful:
             it teaches the model what NOT to follow)
  yolo/      made by tools/train_model.py from raw + labels
"""

from pathlib import Path
import random
import shutil

import yaml

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}


def yolo_line(box_xywh, img_w, img_h, cls=0):
    x, y, w, h = box_xywh
    x0, y0 = max(0.0, x), max(0.0, y)
    x1, y1 = min(float(img_w), x + w), min(float(img_h), y + h)
    cx, cy = (x0 + x1) / 2 / img_w, (y0 + y1) / 2 / img_h
    bw, bh = (x1 - x0) / img_w, (y1 - y0) / img_h
    return f"{cls} {cx:.6f} {cy:.6f} {bw:.6f} {bh:.6f}"


def label_path_for(image_path, labels_dir):
    return Path(labels_dir) / (Path(image_path).stem + ".txt")


def write_label(image_path, labels_dir, boxes_xywh, img_w, img_h):
    labels_dir = Path(labels_dir)
    labels_dir.mkdir(parents=True, exist_ok=True)
    lines = [yolo_line(b, img_w, img_h) for b in boxes_xywh if b[2] > 1 and b[3] > 1]
    label_path_for(image_path, labels_dir).write_text("\n".join(lines) + ("\n" if lines else ""))


def read_label(image_path, labels_dir):
    path = label_path_for(image_path, labels_dir)
    if not path.exists():
        return None
    rows = []
    for line in path.read_text().splitlines():
        parts = line.split()
        if len(parts) == 5:
            rows.append(tuple(float(v) for v in parts))
    return rows


def list_images(folder):
    folder = Path(folder)
    if not folder.exists():
        return []
    return sorted(p for p in folder.iterdir() if p.suffix.lower() in IMAGE_EXTENSIONS)


def unlabeled_images(raw_dir, labels_dir):
    return [p for p in list_images(raw_dir) if not label_path_for(p, labels_dir).exists()]


def prepare_training_folders(raw_dir, labels_dir, out_dir, val_fraction=0.15, seed=0, min_images=10):
    """Copy labeled photos into train/ and val/ folders and write data.yaml for YOLO."""
    labeled = [p for p in list_images(raw_dir) if label_path_for(p, labels_dir).exists()]
    if len(labeled) < min_images:
        raise ValueError(
            f"Need at least {min_images} labeled photos to train, found {len(labeled)}. "
            "Take more with tools/capture_photos.py and label them with tools/label_photos.py."
        )
    random.Random(seed).shuffle(labeled)
    n_val = max(1, round(len(labeled) * val_fraction))
    splits = {"val": labeled[:n_val], "train": labeled[n_val:]}

    out_dir = Path(out_dir)
    for split in ("train", "val"):
        shutil.rmtree(out_dir / split, ignore_errors=True)
    empty = 0
    for split, images in splits.items():
        img_out, lbl_out = out_dir / split / "images", out_dir / split / "labels"
        img_out.mkdir(parents=True, exist_ok=True)
        lbl_out.mkdir(parents=True, exist_ok=True)
        for img in images:
            label = label_path_for(img, labels_dir)
            shutil.copy2(img, img_out / img.name)
            shutil.copy2(label, lbl_out / label.name)
            if not label.read_text().strip():
                empty += 1

    data = {"path": str(out_dir.resolve()), "train": "train/images", "val": "val/images", "names": {0: "balloon"}}
    (out_dir / "data.yaml").write_text(yaml.safe_dump(data, sort_keys=False))
    return {"train": len(splits["train"]), "val": len(splits["val"]), "empty": empty}
