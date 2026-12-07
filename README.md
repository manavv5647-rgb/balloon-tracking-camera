# Balloon Tracking Camera

![Python 3.12](https://img.shields.io/badge/python-3.12-blue)
![Arduino Uno](https://img.shields.io/badge/Arduino-Uno-00979D)
![OpenCV + YOLO](https://img.shields.io/badge/vision-OpenCV%20%2B%20YOLO-5C3EE8)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

A pan-tilt camera that finds a **black balloon** and turns to keep it in the
middle of the picture as it moves around the room. A Mac does the vision
(OpenCV + a YOLO AI model running on the Apple-silicon GPU), and an Arduino Uno
drives two servos. A live screen shows the camera picture with a box around
the balloon, the confidence, frame rates and status. Press **R** to record
that screen as a video.

![The live screen, running in the simulator](docs/images/simulator.png)

*Above: the built-in simulator. The camera is following the balloon (green
box). The dark round thing on the right is a decoy with hair-like texture,
which the checks reject ("too much texture").*

## Features

- **Two detectors:** a classical dark-oval detector that needs no training,
  and a YOLO model you train on photos of your own balloon (100+ FPS on Apple silicon).
- **False-positive checks:** every detection must be dark, smooth and
  balloon-shaped, so hair, clothes and monitors are rejected.
- **Smooth following:** a SEARCHING / FOLLOWING / LOST state machine with a
  Kalman filter, speed limits, a deadband and angle limits.
- **Safety in hardware and firmware:** a stop button that cuts servo power
  directly, a 0.5 s command timeout on the Arduino, and power sensing.
- **Built-in simulator:** try everything with no hardware at all.
- **Complete data pipeline:** photo capture, labeling and training tools included.
- **Tested:** 87 Python tests plus firmware logic checks compiled and run on the
  computer, and a compile check for a real Arduino Uno.

---

## What you need

- A Mac with Apple silicon and Python 3.12 (`brew install python@3.12`)
- An Arduino Uno
- The parts in **[docs/parts-list.md](docs/parts-list.md)**: about $35–55 total

You can try everything in the simulator **before buying anything**.

---

## Step 1: Install (once)

Open the **Terminal** app, then copy and paste these lines one at a time
and press Enter after each:

```bash
git clone https://github.com/manavv5647-rgb/balloon-tracking-camera.git
```

```bash
cd balloon-tracking-camera
```

```bash
./setup.sh
```

This creates a private Python folder (`.venv`) and downloads the packages
(about 1 GB, a few minutes).

## Step 2: Try the simulator (no hardware needed)

```bash
./run.sh sim
```

A window opens with a pretend room and a moving black balloon. The pretend
camera follows it. Try the keys:

| Key | What it does |
|---|---|
| **SPACE** | pause / resume following |
| **W A S D** | move the camera by hand (this also pauses following) |
| **C** | point the camera at the center |
| **R** | start / stop recording the screen to the `recordings/` folder |
| **V** | show the things the checks rejected, and why |
| **H** | show / hide the key list |
| **E** | (simulator only) press / release the pretend stop button |
| **Q** | quit |

## Step 3: Build the hardware

1. Buy the parts in [docs/parts-list.md](docs/parts-list.md).
2. Put the pan-tilt bracket together with its two servos and screw it onto a
   heavy base (a piece of wood) so it can't tip over.
3. Fix the webcam on the top (tilt) bracket.
4. Wire everything as shown in **[docs/wiring.md](docs/wiring.md)**.
   **The servos must NOT be powered from the Arduino's 5V pin.**

## Step 4: Put the program on the Arduino (once)

**Easiest way:** plug the Arduino Uno into the Mac with a USB cable, then run:

```bash
./run.sh upload
```

(This uses the Arduino command-line tool, `arduino-cli`. If you don't have it,
install it first with `brew install arduino-cli`, then run
`arduino-cli core install arduino:avr` and `arduino-cli lib install Servo`.)

**Or with the Arduino IDE:**

1. Download and install the **Arduino IDE** from <https://www.arduino.cc/en/software>.
2. Plug the Arduino Uno into the Mac with a USB cable.
3. In the Arduino IDE: **File > Open** and choose
   `firmware/balloon_camera/balloon_camera.ino` from this project folder.
4. **Tools > Board > Arduino AVR Boards > Arduino Uno**.
5. **Tools > Port**: choose the one that says `usbmodem` or `usbserial`.
6. Click the **Upload** button (the right-arrow at the top). Wait for "Done uploading".
7. Close the Arduino IDE. If its Serial Monitor is open, the Mac program can't talk to the Arduino.

If you **didn't** wire the two 10k resistors to A0 (they're optional), open the
`.ino` file first and change `USE_POWER_SENSE = true` to `false`.

## Step 5: Check everything is connected

```bash
./run.sh check
```

The first time, macOS asks whether Terminal may use the camera: click **Allow**.
Fix anything marked `[FAIL]` (each one prints how).

If camera 0 is the Mac's built-in camera, open `config.yaml` and change
`camera: index: 0` to the number `check` shows for your USB webcam (usually 1).

## Step 6: Test the servos and their directions (once)

Turn on the servo power supply, then:

```bash
./run.sh servos
```

- Press **D** a few times. The camera should turn to **its right**. If it turned
  left, open `config.yaml` and set `invert_pan: true`.
- Press **S** a few times. The camera should tilt **down**. If it tilted up, set
  `invert_tilt: true`.
- Press **SPACE** for a gentle sweep, **Q** to quit.

## Step 7: Run it

```bash
./run.sh
```

Hold up the black balloon. When it's been seen steadily for a few frames the
box turns green ("FOLLOWING BALLOON") and the camera starts following it.

To begin with, this uses the **simple detector**, which looks for dark,
smooth, oval shapes. It works well against a light wall. For a busy room,
train the AI model (Step 8).

## Step 8: Train the AI model on your balloon (recommended)

```bash
./run.sh photos
```

Take 150–300 photos (press **A** for automatic, then move the balloon around):
near and far, every part of the picture, different lighting, partly hidden by
your hand. Make about **1 in 5 photos without the balloon** but with other
dark things in view (black shirt, your hair, the monitor). These teach the
model what NOT to follow.

```bash
./run.sh label
```

For each photo: **Y** keeps the green guess, **B** lets you draw the box
yourself (drag, ENTER, then ESC), **N** means "no balloon in this photo".

```bash
./run.sh train
```

This takes about 10–40 minutes. When it's done, `./run.sh` uses the AI model
automatically (the bottom of the screen says `DETECTOR: YOLO`).

## Step 9: Record your video

While `./run.sh` is running, press **R** to start recording and **R** again to
stop. Videos are saved in the `recordings/` folder as `.mp4` (H.264), ready to
upload.

---

## Safety

- Keep fingers out of the bracket while the servo power is on.
- The **stop button** cuts power to the servos directly, so it works even if
  the program or the Arduino freezes. The screen shows a red "SERVO POWER OFF"
  banner. After you release it, press **SPACE** to resume following.
- If the Mac program stops sending commands for half a second (crash, cable
  pulled), the Arduino holds the servos still.
- The servo angles are limited in **both** `config.yaml` and the Arduino
  program, so the bracket can't twist into itself.

---

## Fixing problems

| Problem | Fix |
|---|---|
| The window shows the Mac's built-in camera | Set `camera: index:` to 1 (or 2) in `config.yaml`. `./run.sh check` lists the cameras. |
| "Couldn't open camera" | System Settings > Privacy & Security > Camera: allow Terminal. |
| "No Arduino found" | Use a data USB cable (some are charge-only). Upload the firmware (Step 4). Close the Arduino IDE. |
| Camera turns AWAY from the balloon | Flip `invert_pan` or `invert_tilt` in `config.yaml` (Step 6). |
| Camera wobbles back and forth | Lower `speed_gain` (try 2.0) or raise `deadband_deg` (try 2.5). |
| Camera is slow to follow | Raise `speed_gain` (try 4.0) and `max_speed_deg_s`. |
| Servos jitter or the Arduino restarts | The servo supply is too weak: use 5–6 V with **at least 3 A**, and fit the 1000 µF capacitor. |
| Balloon not detected in a dim room | Raise `dark_value_max` to 90–100 in `config.yaml`, add light, or train the AI model. |
| It follows hair or dark clothes | Lower `max_texture` (try 8), and train the AI model with "no balloon" photos. Press **V** to see why things are rejected. |
| Red "SERVO POWER OFF" banner but the button isn't pressed | Check the servo supply is plugged in. If you didn't fit the 10k resistors, set `USE_POWER_SENSE = false` in the `.ino` file and upload again. |
| A setting in `config.yaml` is ignored | The program stops with a message if a name is misspelled. Read it and fix the spelling. |

---

## How it works

See **[docs/how-it-works.md](docs/how-it-works.md)** for the system design,
how the Mac and Arduino talk to each other, and how the follower decides
what to do.

## Project layout

```
balloon-tracking-camera/
├── run.sh, setup.sh        shortcuts you run from Terminal
├── config.yaml             all the settings you can change
├── balloon_tracker/        the Mac program
│   ├── app.py              main loop: camera -> detect -> check -> follow -> servos -> screen
│   ├── camera.py           reads the webcam on a background thread
│   ├── detect_classical.py simple dark-oval detector (no AI needed)
│   ├── detect_yolo.py      AI detector (your trained YOLO model)
│   ├── verify.py           extra checks: dark, smooth, balloon-shaped
│   ├── follow.py           SEARCHING / FOLLOWING / LOST, with a Kalman filter
│   ├── control.py          turns "off-center" into servo angles
│   ├── serial_link.py      talks to the Arduino over USB
│   ├── overlay.py          draws the live screen
│   ├── simulator.py        the pretend room and servos
│   ├── dataset.py          training photo labels
│   └── config.py           reads config.yaml
├── firmware/
│   ├── balloon_camera/     the Arduino Uno program (open the .ino in the Arduino IDE)
│   └── test/               runs the Arduino program on the Mac to test it
├── tools/                  photos, labeling, training, servo test, setup check
├── tests/                  automatic tests (./run.sh test)
└── docs/                   parts list, wiring, how it works
```

## Running the tests

```bash
./run.sh test
```

This runs 87 tests of the Mac program (including whole-system runs in the
simulator; one more runs once you've trained a model), 12 groups of
Arduino-program checks compiled on the Mac, and, if `arduino-cli` is
installed, a compile of the firmware for a real Arduino Uno.

## Contributing

Ideas, bug reports and pull requests are welcome. Please open an issue first
for bigger changes, and run `./run.sh test` before sending a pull request.

## License

[MIT](LICENSE). You are free to use, change and share this project.
