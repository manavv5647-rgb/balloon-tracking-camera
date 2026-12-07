"""Mark where the balloon is in each training photo.  Run:  ./run.sh label

For each photo the program shows its best guess as a green box.

  Y  the green box is right - keep it
  B  draw the box yourself: drag around the balloon, press ENTER,
     then press ESC when done (you can draw several if there are several balloons)
  N  there is NO balloon in this photo (this is useful, not a mistake!)
  S  skip this photo for now
  U  undo: go back to the previous photo
  Q  quit (your progress is saved; run again to continue)
"""

import sys

import cv2

from _paths import CONFIG, LABELS, RAW

from balloon_tracker.config import load_config
from balloon_tracker.dataset import label_path_for, unlabeled_images, write_label
from balloon_tracker.detect_classical import ClassicalDetector
from balloon_tracker.verify import BalloonChecker

WINDOW = "Label photos"


def best_guess(detector, checker, img):
    for det in detector.detect(img):
        if checker.check(img, det).ok:
            return (det.x, det.y, det.w, det.h)
    return None


def show(img, guess, index, total):
    view = img.copy()
    if guess is not None:
        x, y, w, h = (int(v) for v in guess)
        cv2.rectangle(view, (x, y), (x + w, y + h), (60, 230, 60), 2)
    lines = [
        f"Photo {index + 1} of {total}",
        "Y keep green box   B draw box   N no balloon   S skip   U undo   Q quit"
        if guess is not None else
        "No guess.  B draw box   N no balloon   S skip   U undo   Q quit",
    ]
    for i, text in enumerate(lines):
        y = 32 + i * 28
        cv2.putText(view, text, (12, y), cv2.FONT_HERSHEY_DUPLEX, 0.65, (0, 0, 0), 3, cv2.LINE_AA)
        cv2.putText(view, text, (12, y), cv2.FONT_HERSHEY_DUPLEX, 0.65, (255, 255, 255), 1, cv2.LINE_AA)
    cv2.imshow(WINDOW, view)


def main():
    cfg = load_config(CONFIG)
    detector = ClassicalDetector(cfg.detector, cfg.checks)
    checker = BalloonChecker(cfg.checks)
    todo = unlabeled_images(RAW, LABELS)
    if not todo:
        print(f"No unlabeled photos in {RAW}. Take some with: ./run.sh photos")
        return 0
    print(__doc__)
    cv2.namedWindow(WINDOW, cv2.WINDOW_NORMAL)
    done = []
    i = 0
    try:
        while i < len(todo):
            path = todo[i]
            img = cv2.imread(str(path))
            if img is None:
                print(f"Can't read {path.name}, skipping")
                i += 1
                continue
            h, w = img.shape[:2]
            guess = best_guess(detector, checker, img)
            show(img, guess, i, len(todo))
            key = cv2.waitKey(0) & 0xFF
            if key in (ord("q"), 27):
                break
            if key == ord("y") and guess is not None:
                write_label(path, LABELS, [guess], w, h)
            elif key == ord("b"):
                boxes = cv2.selectROIs(WINDOW, img, showCrosshair=True)
                boxes = [tuple(float(v) for v in b) for b in boxes]
                if not boxes:
                    continue  # nothing drawn: show the same photo again
                write_label(path, LABELS, boxes, w, h)
            elif key == ord("n"):
                write_label(path, LABELS, [], w, h)
            elif key == ord("s"):
                i += 1
                continue
            elif key == ord("u"):
                if done:
                    previous = done.pop()
                    label_path_for(previous, LABELS).unlink(missing_ok=True)
                    i = todo.index(previous)
                continue
            else:
                continue
            done.append(path)
            i += 1
    finally:
        cv2.destroyAllWindows()
        cv2.waitKey(1)
    left = len(unlabeled_images(RAW, LABELS))
    print(f"Labeled {len(done)} photos this time. {left} still unlabeled.")
    if left == 0:
        print("Next step: ./run.sh train")
    return 0


if __name__ == "__main__":
    sys.exit(main())
