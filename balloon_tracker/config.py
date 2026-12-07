"""Settings for the whole program, read from config.yaml.

Every setting has a sensible default here, so config.yaml only needs the
values you want to change. Misspelled settings stop the program with a clear
message instead of being silently ignored.
"""

from dataclasses import dataclass, field, fields
from pathlib import Path

import yaml


class ConfigError(Exception):
    """config.yaml has a mistake in it."""


@dataclass
class CameraConfig:
    index: int = 0                     # 0 = first camera. Try 1 for a USB webcam if 0 is the built-in one.
    width: int = 1280
    height: int = 720
    fps: int = 30
    horizontal_fov_deg: float = 70.0   # how wide the camera sees, left to right, in degrees
    vertical_fov_deg: float = 43.0     # how tall the camera sees, in degrees
    flip_horizontal: bool = False
    flip_vertical: bool = False


@dataclass
class DetectorConfig:
    mode: str = "auto"                 # auto | yolo | classical
    model_path: str = "models/balloon.pt"
    min_confidence: float = 0.35       # YOLO detections below this are thrown away
    image_size: int = 640              # size YOLO looks at; smaller = faster
    device: str = "auto"               # auto | mps | cpu
    # Settings for the classical (no-AI) detector:
    min_circularity: float = 0.82      # 1.0 = perfect circle; squares are about 0.78
    min_ellipse_match: float = 0.85    # how closely the shape matches a smooth oval
    min_area_fraction: float = 0.0015  # smallest blob, as a fraction of the frame area
    max_area_fraction: float = 0.5     # largest blob, as a fraction of the frame area


@dataclass
class ChecksConfig:
    """Extra checks every detection must pass before it counts as the balloon."""

    enabled: bool = True
    dark_value_max: int = 75           # pixels darker than this (0-255) count as "black"
    min_dark_fraction: float = 0.6     # at least this much of the balloon must be dark
    min_aspect: float = 0.55           # width / height limits, to reject long thin things
    max_aspect: float = 1.8
    max_texture: float = 12.0          # balloons are smooth; hair and fabric are rough
    min_size_fraction: float = 0.02    # box must be at least this wide, as a fraction of frame width
    min_confidence: float = 0.3


@dataclass
class FollowConfig:
    frames_to_start: int = 4           # balloon must be seen in this many frames...
    window: int = 6                    # ...out of this many, before following starts
    lost_after_frames: int = 8         # missed frames in a row before "lost"
    search_after_seconds: float = 2.0  # time spent "lost" before going back to searching
    max_jump_fraction: float = 0.2     # biggest move per frame, as a fraction of the frame diagonal
    lead_seconds: float = 0.12         # aim slightly ahead of a moving balloon to cover delays


@dataclass
class ServoConfig:
    pan_min: float = 10.0
    pan_max: float = 170.0
    pan_center: float = 90.0
    tilt_min: float = 50.0
    tilt_max: float = 140.0
    tilt_center: float = 95.0
    invert_pan: bool = False           # set true if the camera turns AWAY from the balloon sideways
    invert_tilt: bool = False          # set true if the camera turns AWAY from the balloon up/down
    speed_gain: float = 3.0            # how strongly it chases the balloon (degrees/second per degree off-center)
    max_speed_deg_s: float = 90.0
    deadband_deg: float = 1.5          # ignore tiny offsets so the camera doesn't jitter
    recenter_after_seconds: float = 8.0  # 0 = never return to center on its own
    recenter_speed_deg_s: float = 15.0
    nudge_step_deg: float = 3.0        # how far W/A/S/D move the camera


@dataclass
class ArduinoConfig:
    enabled: bool = True
    port: str = "auto"                 # auto, or a name like /dev/cu.usbmodem14101
    baud: int = 115200
    send_rate_hz: float = 30.0


@dataclass
class DisplayConfig:
    window_name: str = "Balloon Tracking Camera"
    show_window: bool = True
    recordings_folder: str = "recordings"


@dataclass
class SimConfig:
    width: int = 960
    height: int = 540
    balloon_speed: float = 1.0         # 1.0 = normal; bigger = faster balloon
    decoys: bool = True                # add dark things that are NOT balloons, to test the checks
    seed: int = 7


@dataclass
class Config:
    camera: CameraConfig = field(default_factory=CameraConfig)
    detector: DetectorConfig = field(default_factory=DetectorConfig)
    checks: ChecksConfig = field(default_factory=ChecksConfig)
    follow: FollowConfig = field(default_factory=FollowConfig)
    servos: ServoConfig = field(default_factory=ServoConfig)
    arduino: ArduinoConfig = field(default_factory=ArduinoConfig)
    display: DisplayConfig = field(default_factory=DisplayConfig)
    sim: SimConfig = field(default_factory=SimConfig)


def _convert(section: str, name: str, value, wanted_type):
    """Check a value from the YAML file has the right type, converting ints to floats."""
    if wanted_type is float and isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    if wanted_type is int and isinstance(value, int) and not isinstance(value, bool):
        return value
    if wanted_type is bool and isinstance(value, bool):
        return value
    if wanted_type is str and isinstance(value, str):
        return value
    raise ConfigError(
        f"config.yaml: '{section}.{name}' should be a {wanted_type.__name__}, but it is {value!r}"
    )


def load_config(path) -> Config:
    """Read settings from a YAML file on top of the defaults. path=None gives the defaults."""
    cfg = Config()
    if path is None:
        return cfg
    path = Path(path)
    if not path.exists():
        raise ConfigError(f"Settings file not found: {path}")
    try:
        data = yaml.safe_load(path.read_text()) or {}
    except yaml.YAMLError as e:
        raise ConfigError(f"config.yaml is not valid YAML: {e}") from e
    if not isinstance(data, dict):
        raise ConfigError("config.yaml should contain sections like 'camera:' and 'servos:'")

    sections = {f.name: f for f in fields(Config)}
    for section_name, values in data.items():
        if section_name not in sections:
            raise ConfigError(
                f"config.yaml: unknown section '{section_name}'. "
                f"Valid sections: {', '.join(sections)}"
            )
        if values is None:
            continue
        if not isinstance(values, dict):
            raise ConfigError(f"config.yaml: section '{section_name}' should contain settings")
        target = getattr(cfg, section_name)
        known = {f.name: f for f in fields(target)}
        for name, value in values.items():
            if name not in known:
                raise ConfigError(
                    f"config.yaml: unknown setting '{section_name}.{name}'. "
                    f"Valid settings: {', '.join(known)}"
                )
            wanted = type(getattr(target, name))
            setattr(target, name, _convert(section_name, name, value, wanted))
    return cfg
