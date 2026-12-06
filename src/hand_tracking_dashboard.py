"""Render the standalone preview from a frame that has already been processed."""

import cv2
import numpy as np

from .gesture_recognition import Gesture
from .hand_tracking import TrackingFrame

WIDTH, HEIGHT = 1100, 720
BACKGROUND = (30, 24, 19)
PANEL = (43, 35, 28)
VIDEO_BACKGROUND = (23, 18, 14)
DIVIDER = (67, 55, 46)
TEXT = (240, 237, 231)
MUTED = (187, 176, 161)
TEAL = (179, 199, 118)
TEAL_BACKGROUND = (65, 69, 34)
FONT = cv2.FONT_HERSHEY_SIMPLEX

VIDEO = (24, 100, 704, 552)
SIDEBAR = (746, 100, 330, 552)
CHAINS = (
    (0, 1, 2, 3, 4), (0, 5, 6, 7, 8), (5, 9, 10, 11, 12),
    (9, 13, 14, 15, 16), (13, 17, 18, 19, 20), (17, 0),
)
GUIDE = {
    Gesture.POINT: ("Point", "Select object", "Extend your index finger."),
    Gesture.PINCH: ("Pinch", "Move object", "Bring thumb and index together."),
    Gesture.FIST: ("Fist", "Rotate object", "Curl your four fingers."),
    Gesture.SPREAD: ("Spread", "Scale object", "Open your hand and spread your thumb."),
    Gesture.RESET: ("Reset", "Reset selected object", "Hold up your index and middle fingers."),
}


def _fill(canvas, x, y, width, height, color):
    canvas[y:y + height, x:x + width] = color


def _text(canvas, value, x, baseline, width, *, scale=0.52, color=TEXT, bold=False, right=False):
    """Measure before placing text. Use a single anti-aliased pass."""
    thickness = 2 if bold else 1
    (text_width, _), _ = cv2.getTextSize(value, FONT, scale, thickness)
    if text_width > width:
        scale *= (width - thickness) / text_width
        (text_width, _), _ = cv2.getTextSize(value, FONT, scale, thickness)
    origin = x + width - text_width if right else x
    cv2.putText(canvas, value, (origin, baseline), FONT, scale, color, thickness, cv2.LINE_AA)


def preview_rect(frame_shape):
    """Fit the source into the video area, preserving its aspect ratio."""
    source_h, source_w = frame_shape[:2]
    x, y, width, height = VIDEO
    scale = min(width / source_w, height / source_h)
    fitted_w = max(1, round(source_w * scale))
    fitted_h = max(1, round(source_h * scale))
    return x + (width - fitted_w) // 2, y + (height - fitted_h) // 2, fitted_w, fitted_h


def _draw_video(canvas, output):
    if output.frame is None:
        x, y, width, height = VIDEO
        _text(canvas, "Camera feed unavailable", x + 24, y + height // 2, width - 48, color=MUTED)
        return
    x, y, width, height = preview_rect(output.frame.shape)
    interpolation = cv2.INTER_AREA if width < output.frame.shape[1] else cv2.INTER_LINEAR
    preview = canvas[y:y + height, x:x + width]
    preview[:] = cv2.resize(output.frame, (width, height), interpolation=interpolation)
    if output.result.hand is None:
        return
    points = [(round(px * width), round(py * height)) for px, py, _ in output.result.hand.landmarks]
    for chain in CHAINS:
        for start, end in zip(chain, chain[1:]):
            cv2.line(preview, points[start], points[end], TEAL, 1, cv2.LINE_AA)
    for point in points:
        cv2.circle(preview, point, 3, TEAL, -1, cv2.LINE_AA)


def _status(output):
    result = output.result
    if output.error is not None or output.frame is None:
        return "Tracking unavailable", "Unavailable", "See the terminal for recovery steps."
    if not result.tracking_valid:
        return "No hand detected", "None", "Place one hand fully in view."
    if result.confirming:
        return "Hand detected", "Confirming gesture", "Hold your pose steady."
    if result.gesture in GUIDE:
        name, _, instruction = GUIDE[result.gesture]
        return "Hand detected", name, instruction
    return "Hand detected", "Unknown pose", "Try a pose from the guide below."


def render_dashboard(output: TrackingFrame, fps: float | None, *, synthetic=False) -> np.ndarray:
    """Build a fresh display image. Keep input pixels and camera coordinates intact."""
    canvas = np.full((HEIGHT, WIDTH, 3), BACKGROUND, dtype=np.uint8)
    available = output.frame is not None and output.error is None
    _text(canvas, "Hand Tracking", 24, 43, 500, scale=0.98, bold=True)
    _text(canvas, "Gesture-controlled 3D workspace", 24, 71, 500, color=MUTED)
    badge = "Synthetic preview data" if synthetic else ("Camera active" if available else "Camera inactive")
    _fill(canvas, 866, 31, 210, 34, TEAL_BACKGROUND if available else PANEL)
    cv2.circle(canvas, (881, 48), 3, TEAL if available else MUTED, -1, cv2.LINE_AA)
    _text(canvas, badge, 894, 54, 170, color=TEAL if available else MUTED)

    _fill(canvas, *VIDEO, VIDEO_BACKGROUND)
    _draw_video(canvas, output)
    _fill(canvas, *SIDEBAR, PANEL)
    left, right = 766, 1056
    width = right - left
    tracking, gesture, instruction = _status(output)
    recognized = output.result.gesture if available and output.result.tracking_valid else Gesture.NONE
    hand = output.result.hand if available else None
    handedness = hand.handedness if hand and hand.handedness else "Unavailable"

    _text(canvas, "Tracking", left, 129, width, color=MUTED)
    _text(canvas, tracking, left, 155, width, scale=0.68, bold=True)
    _text(canvas, "Gesture", left, 190, width, color=MUTED)
    _text(canvas, gesture, left, 220, width, scale=0.88, bold=True,
          color=TEAL if recognized in GUIDE else TEXT)
    _text(canvas, instruction, left, 250, width, color=MUTED)

    _text(canvas, "Handedness", left, 284, width, color=MUTED)
    _text(canvas, handedness, 934, 284, right - 934, right=True)
    _text(canvas, "Processing / display FPS", left, 310, width, color=MUTED)
    rate = f"{fps:.1f}" if fps is not None and available else "--"
    _text(canvas, rate, 974, 310, right - 974, right=True)
    _fill(canvas, left, 330, width, 1, DIVIDER)

    _text(canvas, "Gesture guide", left, 359, width, scale=0.66, bold=True)
    for index, (label, (name, action, _)) in enumerate(GUIDE.items()):
        top = 373 + index * 40
        active = label == recognized
        if active:
            _fill(canvas, left, top, width, 36, TEAL_BACKGROUND)
            _fill(canvas, left, top, 2, 36, TEAL)
        _text(canvas, name, left + 12, top + 23, 104, color=TEAL if active else TEXT, bold=active)
        _text(canvas, action, left + 124, top + 23, width - 136, color=TEXT if active else MUTED)

    _fill(canvas, left, 583, width, 1, DIVIDER)
    _text(canvas, "Gesture preview only", left, 608, width)
    _text(canvas, "No 3D objects are connected.", left, 631, width, color=MUTED)

    _fill(canvas, 24, 668, 1052, 1, DIVIDER)
    _text(canvas, "Q / Esc: Exit", 24, 695, 165)
    _text(canvas, "Processed locally | Video is not recorded", 204, 695, 620, color=MUTED)
    _text(canvas, "Muskan Ejaz | 522695", 850, 695, 226, color=MUTED, right=True)
    return canvas
