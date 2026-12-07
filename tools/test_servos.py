"""Test the servos and find which way they turn.  Run:  ./run.sh servos

  A / D   pan left / right     (raw servo angle down / up)
  W / S   tilt up / down       (raw servo angle down / up)
  C       go to the center
  SPACE   gentle sweep back and forth
  Q       quit

Direction check (do this once):
  1. Press D a few times. The camera should turn to ITS RIGHT
     (the same way as your right hand if you stood behind it).
     If it turned left, set  invert_pan: true  in config.yaml.
  2. Press S a few times. The camera should tilt DOWN.
     If it tilted up, set  invert_tilt: true  in config.yaml.
"""

import math
import sys
import time

import cv2
import numpy as np

from _paths import CONFIG

from balloon_tracker.camera import Camera, CameraError
from balloon_tracker.config import load_config
from balloon_tracker.serial_link import ArduinoLink, ArduinoNotFound


def main():
    cfg = load_config(CONFIG)
    s = cfg.servos
    try:
        link = ArduinoLink.open(cfg.arduino.port, cfg.arduino.baud)
    except ArduinoNotFound as e:
        print(f"Problem: {e}")
        return 1
    print(__doc__)
    try:
        camera = Camera(cfg.camera)
    except CameraError:
        camera = None
    pan, tilt = s.pan_center, s.tilt_center
    sweep_start = None
    window = "Servo test"
    cv2.namedWindow(window, cv2.WINDOW_NORMAL)
    try:
        while True:
            if camera is not None:
                view, _ = camera.read()
                view = view.copy()
            else:
                view = np.zeros((480, 800, 3), np.uint8)
                time.sleep(1 / 30)
            if sweep_start is not None:
                t = time.monotonic() - sweep_start
                pan = s.pan_center + 25 * math.sin(t * 1.2)
                tilt = s.tilt_center + 10 * math.sin(t * 0.8)
            link.send(pan, tilt)
            link.poll()
            st = link.status()
            lines = [
                f"PAN {pan:5.1f}   TILT {tilt:5.1f}   (limits pan {s.pan_min:.0f}-{s.pan_max:.0f}, "
                f"tilt {s.tilt_min:.0f}-{s.tilt_max:.0f})",
                "A/D pan   W/S tilt   C center   SPACE sweep   Q quit",
                "D should turn the camera RIGHT, S should tilt it DOWN",
            ]
            if st is not None:
                lines.append("SERVO POWER: " + ("ON" if st.servo_power else "OFF - release the stop button"))
            for i, text in enumerate(lines):
                y = 34 + i * 30
                cv2.putText(view, text, (14, y), cv2.FONT_HERSHEY_DUPLEX, 0.65, (0, 0, 0), 3, cv2.LINE_AA)
                cv2.putText(view, text, (14, y), cv2.FONT_HERSHEY_DUPLEX, 0.65, (255, 255, 255), 1, cv2.LINE_AA)
            cv2.imshow(window, view)
            key = cv2.waitKey(1) & 0xFF
            step = s.nudge_step_deg
            if key in (ord("q"), 27):
                break
            if key in (ord("a"), ord("d"), ord("w"), ord("s"), ord("c")):
                sweep_start = None
            if key == ord("a"):
                pan -= step
            elif key == ord("d"):
                pan += step
            elif key == ord("w"):
                tilt -= step
            elif key == ord("s"):
                tilt += step
            elif key == ord("c"):
                pan, tilt = s.pan_center, s.tilt_center
            elif key == ord(" "):
                sweep_start = None if sweep_start is not None else time.monotonic()
            pan = min(max(pan, s.pan_min), s.pan_max)
            tilt = min(max(tilt, s.tilt_min), s.tilt_max)
    finally:
        link.close()
        if camera is not None:
            camera.close()
        cv2.destroyAllWindows()
        cv2.waitKey(1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
