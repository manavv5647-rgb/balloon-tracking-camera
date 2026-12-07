import cv2
import numpy as np
import pytest
import yaml

from balloon_tracker.dataset import (
    label_path_for,
    prepare_training_folders,
    read_label,
    unlabeled_images,
    write_label,
    yolo_line,
)


def make_image(path, w=640, h=480):
    path.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(path), np.full((h, w, 3), 128, np.uint8))
    return path


def test_yolo_line_uses_normalised_center_and_size():
    line = yolo_line((100, 120, 200, 240), img_w=640, img_h=480)
    cls, cx, cy, w, h = line.split()
    assert cls == "0"
    assert float(cx) == pytest.approx(200 / 640)
    assert float(cy) == pytest.approx(240 / 480)
    assert float(w) == pytest.approx(200 / 640)
    assert float(h) == pytest.approx(240 / 480)


def test_yolo_line_clips_boxes_that_stick_out_of_the_image():
    line = yolo_line((-50, -50, 150, 150), img_w=640, img_h=480)
    _, cx, cy, w, h = (float(v) for v in line.split())
    assert cx - w / 2 >= -1e-9 and cy - h / 2 >= -1e-9


def test_write_and_read_back_a_label(tmp_path):
    img = make_image(tmp_path / "raw" / "a.jpg")
    labels = tmp_path / "labels"
    write_label(img, labels, [(10, 20, 100, 120)], img_w=640, img_h=480)
    assert label_path_for(img, labels).exists()
    assert len(read_label(img, labels)) == 1


def test_a_photo_with_no_balloon_gets_an_empty_label(tmp_path):
    img = make_image(tmp_path / "raw" / "b.jpg")
    labels = tmp_path / "labels"
    write_label(img, labels, [], img_w=640, img_h=480)
    assert label_path_for(img, labels).read_text() == ""
    assert read_label(img, labels) == []


def test_unlabeled_images_skips_ones_already_labeled(tmp_path):
    raw, labels = tmp_path / "raw", tmp_path / "labels"
    a = make_image(raw / "a.jpg")
    make_image(raw / "b.jpg")
    write_label(a, labels, [], 640, 480)
    assert [p.name for p in unlabeled_images(raw, labels)] == ["b.jpg"]


def test_prepare_training_folders_splits_and_writes_data_yaml(tmp_path):
    raw, labels, out = tmp_path / "raw", tmp_path / "labels", tmp_path / "yolo"
    for i in range(20):
        img = make_image(raw / f"img{i:02d}.jpg")
        boxes = [(10, 10, 100, 100)] if i % 4 else []  # every 4th photo has no balloon
        write_label(img, labels, boxes, 640, 480)
    make_image(raw / "unlabeled.jpg")

    summary = prepare_training_folders(raw, labels, out, val_fraction=0.2, seed=1)

    assert summary["train"] + summary["val"] == 20
    assert summary["val"] == 4
    assert summary["empty"] == 5
    data = yaml.safe_load((out / "data.yaml").read_text())
    assert data["names"] == {0: "balloon"}
    assert len(list((out / "train" / "images").iterdir())) == summary["train"]
    assert len(list((out / "val" / "labels").iterdir())) == summary["val"]


def test_prepare_training_folders_refuses_too_few_photos(tmp_path):
    raw, labels, out = tmp_path / "raw", tmp_path / "labels", tmp_path / "yolo"
    for i in range(3):
        write_label(make_image(raw / f"{i}.jpg"), labels, [(1, 1, 50, 50)], 640, 480)
    with pytest.raises(ValueError, match="at least"):
        prepare_training_folders(raw, labels, out)
