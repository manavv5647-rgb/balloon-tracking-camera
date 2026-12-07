"""Checks that everything is installed and plugged in. Run:  ./run.sh check"""

import importlib
import platform
import sys
import time

from _paths import CONFIG, ROOT

OK, BAD, INFO = "  [ OK ]", "  [FAIL]", "  [ -- ]"
problems = 0


def report(ok, text, fix=None):
    global problems
    print(f"{OK if ok else BAD} {text}")
    if not ok:
        problems += 1
        if fix:
            print(f"         fix: {fix}")


def main():
    print("Balloon Tracking Camera - setup check\n")

    v = sys.version_info
    report((3, 10) <= (v.major, v.minor) < (3, 14), f"Python {platform.python_version()}",
           "run ./setup.sh, which uses Python 3.12")

    for name in ("numpy", "cv2", "serial", "yaml", "torch", "ultralytics"):
        try:
            mod = importlib.import_module(name)
            report(True, f"{name} {getattr(mod, '__version__', '')}")
        except Exception as e:
            report(False, f"{name} missing ({e})", "run ./setup.sh")

    try:
        import torch

        if torch.backends.mps.is_available():
            report(True, "Mac GPU (MPS) available for the AI model")
        else:
            print(f"{INFO} Mac GPU not available: the AI model will run on the CPU (slower but works)")
    except Exception:
        pass

    from balloon_tracker.config import ConfigError, load_config

    try:
        cfg = load_config(CONFIG)
        report(True, "config.yaml is valid")
    except ConfigError as e:
        report(False, f"config.yaml: {e}")
        cfg = load_config(None)

    import cv2

    print("\nCameras:")
    found = False
    for index in range(4):
        cap = cv2.VideoCapture(index, cv2.CAP_AVFOUNDATION if sys.platform == "darwin" else cv2.CAP_ANY)
        if cap.isOpened():
            ok, frame = False, None
            deadline = time.monotonic() + 2
            while time.monotonic() < deadline and not ok:
                ok, frame = cap.read()
            if ok:
                found = True
                mark = "  <- camera.index in config.yaml" if index == cfg.camera.index else ""
                print(f"{OK} camera {index}: {frame.shape[1]}x{frame.shape[0]}{mark}")
        cap.release()
    report(found, "at least one camera works",
           "plug in the webcam, and allow camera access for Terminal in "
           "System Settings > Privacy & Security > Camera")

    print("\nArduino:")
    from serial.tools import list_ports

    from balloon_tracker.serial_link import ArduinoLink, ArduinoNotFound, find_arduino_port

    ports = list(list_ports.comports())
    for p in ports:
        print(f"{INFO} serial port {p.device} ({p.description})")
    guess = find_arduino_port(ports)
    if guess is None:
        report(False, "no Arduino found", "plug in the Arduino Uno with a data USB cable (not charge-only)")
    else:
        try:
            link = ArduinoLink.open(cfg.arduino.port if cfg.arduino.port != "auto" else guess, cfg.arduino.baud)
            time.sleep(0.3)
            link.poll()
            st = link.status()
            report(True, f"Arduino firmware answered on {link.port_name}: {link.info}")
            if st is not None:
                if st.servo_power:
                    volts = f" ({st.servo_mv / 1000:.1f} V)" if st.servo_mv else ""
                    report(True, f"servo power is on{volts}")
                else:
                    report(False, "servo power is OFF",
                           "release the stop button and check the servo power supply is plugged in")
            link.close()
        except ArduinoNotFound as e:
            report(False, str(e))

    print("\nAI model:")
    from balloon_tracker.detect_yolo import resolve_model_path

    model = resolve_model_path(cfg.detector.model_path)
    if model.exists():
        report(True, f"trained model found: {model.relative_to(ROOT)}")
    else:
        print(f"{INFO} no trained model yet - the simple detector will be used. "
              "Train one with: ./run.sh photos, ./run.sh label, ./run.sh train")

    print("\n" + ("Everything looks good!" if problems == 0 else f"{problems} problem(s) found - see the fixes above."))
    return 0 if problems == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
