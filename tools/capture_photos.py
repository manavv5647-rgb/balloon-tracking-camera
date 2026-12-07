"""Take training photos for the AI model.  Run:  ./run.sh photos

  SPACE  save one photo
  A      auto mode: save a photo every half second (move the balloon around!)
  Q      quit

Aim for 150-300 photos:
  * the balloon near and far, left and right, high and low
  * different lighting (lamp on/off, daytime/evening)
  * the balloon partly hidden by a hand or the string
  * about 1 in 5 photos with NO balloon but other dark things in view:
    a black shirt, hair, the monitor, a black bag. These teach the model
    what NOT to follow.
"""

from datetime import datetime
import sys
import time

import cv2

from _paths import CONFIG, RAW

from balloon_tracker.camera import Camera, CameraError
from balloon_tracker.config import load_config
from balloon_tracker.dataset import list_images


def main():
    cfg = load_config(CONFIG)
    try:
        camera = Camera(cfg.camera)
    except CameraError as e:
        print(f"Problem: {e}")
        return 1
    RAW.mkdir(parents=True, exist_ok=True)
    count = len(list_images(RAW))
    auto = False
    last_auto = 0.0
    window = "Take training photos"
    cv2.namedWindow(window, cv2.WINDOW_NORMAL)
    print(__doc__)
    try:
        while True:
            frame, _ = camera.read()
            now = time.monotonic()
            save = auto and now - last_auto >= 0.5
            preview = frame.copy()
            lines = [
                f"Photos saved: {count}   (aim for 150-300)",
                "SPACE save   A auto " + ("ON" if auto else "off") + "   Q quit",
                "Include ~20% photos with NO balloon (black shirt, hair, screen)",
            ]
            for i, text in enumerate(lines):
                y = 34 + i * 30
                cv2.putText(preview, text, (14, y), cv2.FONT_HERSHEY_DUPLEX, 0.7, (0, 0, 0), 3, cv2.LINE_AA)
                cv2.putText(preview, text, (14, y), cv2.FONT_HERSHEY_DUPLEX, 0.7, (60, 230, 60), 1, cv2.LINE_AA)
            if auto:
                cv2.circle(preview, (preview.shape[1] - 30, 30), 10, (0, 0, 255), -1)
            cv2.imshow(window, preview)
            key = cv2.waitKey(1) & 0xFF
            if key in (ord("q"), 27):
                break
            if key == ord("a"):
                auto = not auto
            if key == ord(" ") or save:
                name = f"photo-{datetime.now():%Y%m%d-%H%M%S-%f}"[:-3] + ".jpg"
                cv2.imwrite(str(RAW / name), frame, [cv2.IMWRITE_JPEG_QUALITY, 92])
                count += 1
                last_auto = now
    finally:
        camera.close()
        cv2.destroyAllWindows()
        cv2.waitKey(1)
    print(f"{count} photos in {RAW}. Next step: ./run.sh label")
    return 0


if __name__ == "__main__":
    sys.exit(main())
