"""Decode a dense YOLO export and apply class-aware suppression."""

from dataclasses import dataclass
from math import isfinite

import numpy as np

from .vision import Detection, DetectorUnavailable


@dataclass(frozen=True)
class Frame:
    width: int
    height: int
    scale: float
    left: int
    top: int


def overlaps(first: Detection, second: Detection) -> bool:
    ax, ay, bx, by = first.bbox
    cx, cy, dx, dy = second.bbox
    intersection = max(0.0, min(bx, dx) - max(ax, cx)) * max(0.0, min(by, dy) - max(ay, cy))
    union = (bx - ax) * (by - ay) + (dx - cx) * (dy - cy) - intersection
    return intersection > 0.45 * union


def normalized_box(row: np.ndarray, frame: Frame) -> tuple[float, float, float, float]:
    x, y, width, height = (float(value) for value in row[:4])

    def clamp(value: float) -> float:
        return max(0.0, min(1.0, value))

    return (
        clamp((x - width / 2 - frame.left) / frame.scale / frame.width),
        clamp((y - height / 2 - frame.top) / frame.scale / frame.height),
        clamp((x + width / 2 - frame.left) / frame.scale / frame.width),
        clamp((y + height / 2 - frame.top) / frame.scale / frame.height),
    )


def decode(output: np.ndarray, labels: tuple[str, ...], frame: Frame, threshold: float) -> list[Detection]:
    channels = 4 + len(labels)
    if output.ndim != 3 or output.shape[0] != 1 or output.shape[1] != channels:
        raise DetectorUnavailable("Expected dense YOLO [1, 4+classes, candidates] output")
    rows = output[0].T
    winners = rows[:, 4:].argmax(axis=1)
    scores = rows[np.arange(len(rows)), 4 + winners]
    selected = np.flatnonzero(scores >= threshold)
    order = selected[np.argsort(-scores[selected], kind="stable")]
    detections: list[Detection] = []
    for index in order[:300]:
        score = float(scores[index])
        row = rows[index]
        if not isfinite(score) or score > 1 or not np.isfinite(row[:4]).all():
            continue
        box = normalized_box(row, frame)
        if box[0] >= box[2] or box[1] >= box[3]:
            continue
        detection = Detection(label=labels[winners[index]], confidence=score, bbox=box)
        if not any(
            detection.label == previous.label and overlaps(detection, previous) for previous in detections
        ):
            detections.append(detection)
    return detections
