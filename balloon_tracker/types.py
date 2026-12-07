"""Small data types shared by every part of the program."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Detection:
    """One balloon-like thing found in a camera frame.

    x, y are the top-left corner of the box, w, h its size, all in pixels.
    confidence is 0..1. source says which detector found it.
    """

    x: float
    y: float
    w: float
    h: float
    confidence: float
    source: str = "unknown"

    @property
    def cx(self) -> float:
        return self.x + self.w / 2

    @property
    def cy(self) -> float:
        return self.y + self.h / 2

    @property
    def center(self) -> tuple:
        return (self.cx, self.cy)

    @property
    def area(self) -> float:
        return self.w * self.h
