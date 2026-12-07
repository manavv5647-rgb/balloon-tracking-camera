# How it works

## The system

```
 ┌──────────────────────────────── Mac ────────────────────────────────┐
 │                                                                      │
 │  webcam ─► camera.py ─► detector ─► verify.py ─► follow.py ─► control.py ─► serial_link.py ──USB──┐
 │            (newest       (YOLO or     (dark?      (SEARCHING/   (pixels →      ("M 900 955")      │
 │             frame only)   classical)   smooth?     FOLLOWING/    degrees,                          │
 │                                        shaped?)    LOST +        speed limit,                      │
 │                                                    Kalman)       angle limits)                     │
 │                        overlay.py ─► live screen (+ recording)                                     │
 └────────────────────────────────────────────────────────────────────────────────────────────────────┘
                                                                                                      │
 ┌──────────────────────── Arduino Uno (balloon_camera.ino) ────────────────────────┐                 │
 │  read line ─► parse ─► clamp to limits ─► smooth (max 200°/s) ─► servo pulses ◄──┘                 │
 │  safety: no command for 0.5 s → hold still;  servo power off → hold still                         │
 │  every 0.1 s: "S <pan> <tilt> <mV> <flags>" back to the Mac                                       │
 └──────────────────────────────────────────────────────────────────────────────────┘
        D9 ─► pan servo      D10 ─► tilt servo      A0 ◄─ servo voltage (through 10k/10k)
```

The Mac does everything that needs computing power. The Arduino does what
needs exact timing (servo pulses every 20 ms) and the last line of safety.

## One frame, step by step

Each camera frame (about 30 per second) goes through these steps:

1. **Camera** (`camera.py`): a background thread keeps reading the webcam and
   keeps only the newest frame. If the program falls behind, it skips old
   frames instead of reacting to where the balloon used to be.
2. **Detector:** finds balloon-shaped things.
   - *Classical* (`detect_classical.py`): marks dark pixels, finds dark blobs,
     keeps those that are round (circularity ≥ 0.82, so squares at 0.78 fail)
     and match a smooth oval. No training needed.
   - *YOLO* (`detect_yolo.py`): a small neural network (YOLO26-nano) trained on
     photos of **your** balloon. It runs on the Mac's GPU at about 100+ frames
     per second. It only accepts a class named "balloon", so a general model
     can never make the camera follow people.
3. **Checks** (`verify.py`): every detection must also be confident enough,
   big enough, balloon-proportioned (width/height 0.55–1.8), **smooth inside**
   (balloons are smooth; hair and fabric aren't) and **mostly dark**. This is
   the main defense against false detections: black shirts, hair, screens and
   colored balloons all fail at least one check. Press **V** in the app to see
   what was rejected and why.
4. **Follower** (`follow.py`): decides what to follow (see below).
5. **Controller** (`control.py`): converts "the balloon is 120 pixels right of
   center" into degrees using the camera's field of view (70° across 1280 px
   means 120 px ≈ 6.6°). It turns at a speed proportional to the error
   (`speed_gain`), capped at `max_speed_deg_s`, ignores tiny errors
   (`deadband_deg`), and keeps the angles inside the limits.
6. **Serial link** (`serial_link.py`): sends the angles to the Arduino about
   30 times a second and reads back its status.
7. **Overlay** (`overlay.py`): draws the live screen.

## The follower's three states

```
                 balloon seen in 4 of the last 6 frames,
                 in about the same place
   ┌───────────┐ ───────────────────────────────► ┌───────────┐
   │ SEARCHING │                                  │ FOLLOWING │ ◄─┐  balloon seen again
   └───────────┘ ◄───────────┐                    └───────────┘   │  near where it was
         ▲                   │                          │         │
         │          lost for 2 seconds                  │ missing for 8 frames in a row
         │                   │                          ▼         │
         │                   └──────────────────── ┌───────────┐  │
         └──────────────────────────────────────── │   LOST    │ ─┘
                                                   └───────────┘
```

- **SEARCHING:** the camera holds still (after 8 seconds it slowly returns to
  center). A detection has to repeat in the same place before following
  starts, so one-frame flickers never move the camera.
- **FOLLOWING:** a **Kalman filter** smooths the balloon's position and
  estimates its speed. Short gaps (a hand passing in front, a blurry frame)
  are bridged by the filter's prediction. The camera aims slightly *ahead* of
  a moving balloon (`lead_seconds`, the cyan circle on screen) to make up for
  the time the camera, the program and the servos take to react. If two
  balloon-like things are visible, the one nearest the followed balloon wins;
  a sudden far-away jump is ignored.
- **LOST:** the camera holds still. If the balloon reappears near its last
  position, following resumes at once; otherwise it's back to SEARCHING after
  `search_after_seconds`.

All the numbers are in `config.yaml`.

## Mac ↔ Arduino messages

Plain text lines over USB at 115200 baud:

| Direction | Message | Meaning |
|---|---|---|
| Mac → Arduino | `M 900 955` | go to pan 90.0°, tilt 95.5° (tenths of a degree) |
| Mac → Arduino | `?` | say hello again |
| Arduino → Mac | `READY balloon_camera v1` | sent when the Arduino starts |
| Arduino → Mac | `S 900 955 5012 0` | now at pan 90.0°, tilt 95.5°, servo supply 5.012 V, flags |
| Arduino → Mac | `E bad command` | didn't understand a line |

Flags: `1` = no commands for 0.5 s (holding still), `2` = servo power off.

## Safety layers

| Layer | Where | What it does |
|---|---|---|
| Stop button | wiring | cuts the servo power wire directly; works even if all software freezes |
| Power sensing | Arduino + Mac | Arduino reports power off; Mac pauses following and shows a red banner; resuming needs a key press |
| Command timeout | Arduino | no command for 0.5 s → servos hold still |
| Angle limits | Mac **and** Arduino | the bracket can never be driven past its limits, even by a bug in one of them |
| Speed limit | Mac **and** Arduino | smooth motion, max 90°/s requested and 200°/s allowed |
| Start-up | Arduino | servos are set to center **before** being switched on, so they don't jump |

## Testing

- `tests/`: 87 automatic tests of the Mac program. They include
  whole-system runs in the simulator: the balloon must be followed more than
  90% of the time and stay within 8% of the center, and with only decoys in
  the room the camera must never start following.
- `firmware/test/`: the real Arduino program compiled on the Mac against fake
  hardware, checking smooth motion, limits, the timeout, the stop button,
  status messages and the 49-day `millis()` rollover.

Run everything with `./run.sh test`.
