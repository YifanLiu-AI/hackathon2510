"""Gesture geometry. Normalized camera coordinates in, pixel coordinates out."""

from __future__ import annotations

import math

Point = tuple[int, int]


def target(
    x: float,
    y: float,
    width: int,
    height: int,
    power_factor: float,
    edge_boost: float,
    dead_zone: float = 0.05,
) -> Point | None:
    """Return None when the service should leave the last position untouched."""
    dx, dy = x - 0.5, y - 0.5
    distance = math.sqrt(dx * dx + dy * dy)
    if distance < dead_zone:
        return None
    if distance < 0.3:
        factor = (distance / 0.3) ** power_factor
    else:
        factor = 1.0 + (distance - 0.3) * edge_boost

    return (
        int(max(0.0, min(1.0, 0.5 + dx * factor)) * width),
        int(max(0.0, min(1.0, 0.5 + dy * factor)) * height),
    )


def follow(previous: Point | None, goal: Point, smoothing: float) -> Point:
    """Match the live cursor's per-frame rounding, including the very first frame."""
    if previous is None:
        return goal
    x, y = previous
    return int(x + smoothing * (goal[0] - x)), int(y + smoothing * (goal[1] - y))
