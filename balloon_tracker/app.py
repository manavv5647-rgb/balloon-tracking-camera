"""The main program: camera -> detector -> checks -> follower -> servos, plus the live screen."""

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
import time

import cv2

from .control import ServoController
from .detect_yolo import PROJECT_ROOT, make_detector
from .follow import BalloonFollower, FollowState, Status
from .overlay import OverlayInfo, draw_overlay
from .verify import BalloonChecker


@dataclass
class PipelineResult:
    detections: list
    accepted: list
    rejected: list          # list of (Detection, reason)
    state: FollowState
    pan: float
    tilt: float
    detect_seconds: float


class Pipeline:
    """Everything that happens to one camera frame, with no screen or hardware involved."""

    MAX_CHECKED = 10  # only check the 10 most confident detections per frame

    def __init__(self, cfg, detector, frame_size):
        self.cfg = cfg
        self.detector = detector
        self.frame_size = frame_size
        self.checker = BalloonChecker(cfg.checks)
        self.follower = BalloonFollower(cfg.follow, frame_size)
        self.controller = ServoController(cfg.servos, cfg.camera)
        self.paused = False
        self._last_t = None

    def process(self, frame, t):
        start = time.perf_counter()
        detections = self.detector.detect(frame)
        detect_seconds = time.perf_counter() - start

        accepted, rejected = [], []
        for det in detections[: self.MAX_CHECKED]:
            result = self.checker.check(frame, det)
            if result.ok:
                accepted.append(det)
            else:
                rejected.append((det, result.reason))

        state = self.follower.update(accepted, t)
        dt = 1 / 30 if self._last_t is None else min(max(t - self._last_t, 0.0), 0.2)
        self._last_t = t
        if not self.paused:
            aim = state.predicted_point if state.predicted_point is not None else state.aim_point
            self.controller.update(aim, self.frame_size, dt, state.status, now=t)
        return PipelineResult(
            detections, accepted, rejected, state,
            self.controller.pan, self.controller.tilt, detect_seconds,
        )


class NoServos:
    """Used when no Arduino is connected: the program still detects and follows on screen."""

    port_name = "none"

    def send(self, pan, tilt):
        pass

    def poll(self):
        pass

    def status(self):
        return None

    def status_age(self):
        return None

    def close(self):
        pass


class Recorder:
    """Saves what's on screen (camera + overlay) as an .mp4 video."""

    def __init__(self, folder):
        self.folder = Path(folder) if Path(folder).is_absolute() else PROJECT_ROOT / folder
        self.writer = None
        self.path = None

    @property
    def active(self):
        return self.writer is not None

    def start(self, frame_size, fps):
        self.folder.mkdir(parents=True, exist_ok=True)
        self.path = self.folder / f"balloon-{datetime.now():%Y%m%d-%H%M%S}.mp4"
        for codec in ("avc1", "mp4v"):
            writer = cv2.VideoWriter(str(self.path), cv2.VideoWriter_fourcc(*codec), fps, frame_size)
            if writer.isOpened():
                self.writer = writer
                return self.path
        raise RuntimeError("Couldn't start recording: no video encoder available")

    def write(self, frame):
        if self.writer is not None:
            self.writer.write(frame)

    def stop(self):
        if self.writer is not None:
            self.writer.release()
            self.writer = None
        return self.path


def _connect_servos(cfg):
    if not cfg.arduino.enabled:
        print("Arduino turned off in config.yaml: following on screen only.")
        return NoServos()
    from .serial_link import ArduinoLink, ArduinoNotFound

    try:
        link = ArduinoLink.open(cfg.arduino.port, cfg.arduino.baud)
        print(f"Arduino connected on {link.port_name} ({link.info})")
        return link
    except ArduinoNotFound as e:
        print(f"WARNING: {e}\nContinuing without servos: following on screen only.")
        return NoServos()


def _arduino_text(output):
    if isinstance(output, NoServos):
        return "ARDUINO: NOT CONNECTED"
    if output.port_name == "simulator":
        return "SERVOS: SIMULATED"
    if not getattr(output, "connected", True):
        return "ARDUINO: DISCONNECTED"
    age = output.status_age()
    if age is None or age > 1.0:
        return "ARDUINO: NO REPLY"
    return f"ARDUINO: {output.port_name.split('/')[-1]}"


def run_app(cfg, sim=False, max_frames=None, realtime=True):
    """Run the balloon camera. Returns a short summary when it stops."""
    detector = make_detector(cfg)
    print(f"Detector: {detector.name}" + (" (trained AI model)" if detector.name == "yolo" else
                                          " (simple dark-oval finder; train a model for better results)"))
    if sim:
        from .simulator import SimWorld, default_balloon_path

        world = SimWorld(cfg, default_balloon_path(cfg.sim.balloon_speed))
        cfg.camera.horizontal_fov_deg = world.horizontal_fov_deg
        cfg.camera.vertical_fov_deg = world.vertical_fov_deg
        source, output = world, world
    else:
        from .camera import Camera

        source = Camera(cfg.camera)
        output = _connect_servos(cfg)

    show = cfg.display.show_window
    window = cfg.display.window_name
    recorder = Recorder(cfg.display.recordings_folder)
    send_interval = 1.0 / cfg.arduino.send_rate_hz
    last_send = 0.0
    frames = following = 0
    model_fps = 0.0
    show_help, show_debug = True, False
    power_paused = False
    pipeline = None
    sim_fps_clock = time.monotonic()
    camera_fps = 0.0

    try:
        if show:
            cv2.namedWindow(window, cv2.WINDOW_NORMAL)
        while max_frames is None or frames < max_frames:
            frame, t = source.read()
            if pipeline is None:
                pipeline = Pipeline(cfg, detector, (frame.shape[1], frame.shape[0]))
                show_help = show

            result = pipeline.process(frame, t)
            instant = 1.0 / max(result.detect_seconds, 1e-4)
            model_fps = instant if model_fps == 0 else 0.9 * model_fps + 0.1 * instant

            output.poll()
            servo = output.status()
            if servo is not None and not servo.servo_power and not power_paused:
                power_paused = True
                pipeline.paused = True
                print("Stop button pressed: servo power is off. Following paused.")
            elif servo is not None and servo.servo_power and power_paused:
                power_paused = False
                print("Servo power is back. Press SPACE to resume following.")

            now = time.monotonic()
            if sim or now - last_send >= send_interval:
                output.send(pipeline.controller.pan, pipeline.controller.tilt)
                last_send = now

            frames += 1
            if result.state.status is Status.FOLLOWING:
                following += 1

            if sim:
                elapsed = now - sim_fps_clock
                sim_fps_clock = now
                if elapsed > 0:
                    instant_fps = 1.0 / elapsed
                    camera_fps = instant_fps if camera_fps == 0 else 0.9 * camera_fps + 0.1 * instant_fps
            else:
                camera_fps = source.fps

            if show or recorder.active:
                screen = draw_overlay(frame.copy(), OverlayInfo(
                    state=result.state, camera_fps=camera_fps, model_fps=model_fps,
                    detector_name=detector.name, pan=pipeline.controller.pan, tilt=pipeline.controller.tilt,
                    arduino_text=_arduino_text(output), servo_status=servo, paused=pipeline.paused,
                    recording=recorder.active, rejected=result.rejected,
                    show_help=show_help, show_debug=show_debug, sim_keys=sim,
                ))
                recorder.write(screen)
            if show:
                cv2.imshow(window, screen)
                key = cv2.waitKey(1) & 0xFF
                if key in (ord("q"), 27):
                    break
                elif key == ord(" "):
                    if servo is not None and not servo.servo_power:
                        print("Can't resume: servo power is off. Release the stop button first.")
                    else:
                        pipeline.paused = not pipeline.paused
                elif key in (ord("w"), ord("a"), ord("s"), ord("d")):
                    pipeline.paused = True
                    step = cfg.servos.nudge_step_deg
                    d_pan = {ord("a"): -step, ord("d"): step}.get(key, 0.0)
                    d_tilt = {ord("w"): -step, ord("s"): step}.get(key, 0.0)
                    pipeline.controller.nudge(-d_pan if cfg.servos.invert_pan else d_pan,
                                              -d_tilt if cfg.servos.invert_tilt else d_tilt)
                elif key == ord("c"):
                    pipeline.controller.center()
                elif key == ord("h"):
                    show_help = not show_help
                elif key == ord("v"):
                    show_debug = not show_debug
                elif key == ord("r"):
                    if recorder.active:
                        print(f"Saved video: {recorder.stop()}")
                    else:
                        video_fps = min(60.0, max(10.0, camera_fps or 30.0))
                        path = recorder.start((frame.shape[1], frame.shape[0]), video_fps)
                        print(f"Recording to {path} (press R again to stop)")
                elif key == ord("e") and sim:
                    source.toggle_stop()
            if sim and realtime:
                spare = (1.0 / 30) - (time.monotonic() - now)
                if spare > 0:
                    time.sleep(spare)
    finally:
        if recorder.active:
            print(f"Saved video: {recorder.stop()}")
        source.close()
        output.close()
        if show:
            cv2.destroyAllWindows()
            cv2.waitKey(1)

    return {"frames": frames, "following_frames": following, "detector": detector.name}
