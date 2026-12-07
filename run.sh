#!/bin/sh
# Shortcuts for everything you need. Run ./run.sh help to see them.
set -e
cd "$(dirname "$0")"

if [ ! -x .venv/bin/python ]; then
  echo "Run ./setup.sh first."
  exit 1
fi
PY=.venv/bin/python

case "${1:-start}" in
  start)   shift 2>/dev/null || true; exec $PY -m balloon_tracker "$@" ;;
  -*)      exec $PY -m balloon_tracker "$@" ;;
  sim)     shift; exec $PY -m balloon_tracker --sim "$@" ;;
  check)   exec $PY tools/check_setup.py ;;
  servos)  exec $PY tools/test_servos.py ;;
  photos)  exec $PY tools/capture_photos.py ;;
  label)   exec $PY tools/label_photos.py ;;
  train)   shift; exec $PY tools/train_model.py "$@" ;;
  upload)
    if ! command -v arduino-cli >/dev/null 2>&1; then
      echo "Needs the Arduino command-line tool. Install it with:  brew install arduino-cli"
      echo "(or upload firmware/balloon_camera/balloon_camera.ino with the Arduino IDE)"
      exit 1
    fi
    PORT=$($PY -c "from serial.tools import list_ports; from balloon_tracker.serial_link import find_arduino_port; print(find_arduino_port(list_ports.comports()) or '')")
    if [ -z "$PORT" ]; then
      echo "No Arduino found. Plug the Uno into the Mac with a data USB cable and try again."
      exit 1
    fi
    echo "Uploading the firmware to the Arduino Uno on $PORT ..."
    arduino-cli compile --fqbn arduino:avr:uno --upload -p "$PORT" firmware/balloon_camera
    echo "Done. Next: ./run.sh check"
    ;;
  test)
    $PY -m pytest -q
    ./firmware/test/run_tests.sh
    if command -v arduino-cli >/dev/null 2>&1; then
      echo "Compiling the firmware for a real Arduino Uno..."
      arduino-cli compile --fqbn arduino:avr:uno firmware/balloon_camera | tail -2
    fi
    ;;
  help|*)
    echo "./run.sh          start the balloon camera"
    echo "./run.sh sim      try it in the pretend room (no hardware needed)"
    echo "./run.sh check    check the camera, Arduino and packages"
    echo "./run.sh servos   test the servos and their directions"
    echo "./run.sh photos   take training photos"
    echo "./run.sh label    mark the balloon in the photos"
    echo "./run.sh train    train the AI model on the photos"
    echo "./run.sh upload   put the firmware on the Arduino Uno"
    echo "./run.sh test     run all the automatic tests"
    ;;
esac
