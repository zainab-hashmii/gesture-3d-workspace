"""Hand geometry and temporal gesture recognition."""

from dataclasses import dataclass
from enum import StrEnum

import numpy as np

Landmark = tuple[float, float, float]
Point = tuple[float, float]


class Gesture(StrEnum):
    NONE = "none"
    UNKNOWN = "unknown"
    POINT = "point"
    PINCH = "pinch"
    FIST = "fist"
    SPREAD = "spread"
    RESET = "reset"


NEUTRAL = (Gesture.NONE, Gesture.UNKNOWN)


@dataclass(frozen=True)
class Hand:
    landmarks: tuple[Landmark, ...]
    handedness: str | None = None


@dataclass(frozen=True)
class GestureResult:
    timestamp_ms: int
    hand: Hand | None = None
    gesture: Gesture = Gesture.NONE
    activated: bool = False
    released: Gesture | None = None
    pointer_xy: Point | None = None
    hand_xyz: Landmark | None = None
    distance: float | None = None
    confirming: bool = False
    palm_angle: float | None = None
    candidate: Gesture | None = None
    palm_uncertain: bool = False

    @property
    def tracking_valid(self) -> bool:
        return self.hand is not None


def _bend(a: np.ndarray, b: np.ndarray) -> float:
    cosine = np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b))
    return float(np.degrees(np.arccos(np.clip(cosine, -1, 1))))


class GestureRecognizer:
    """Confirm poses over consecutive frames and release on the first mismatch."""

    def __init__(
        self, *, stable_frames: int = 3, pinch_enter: float = 0.28,
        pinch_exit: float = 0.42, screen_pinch: bool = False,
    ) -> None:
        if type(stable_frames) is not int or stable_frames < 1:
            raise ValueError("stable_frames must be a positive integer.")
        if not 0 < pinch_enter < pinch_exit < float("inf"):
            raise ValueError("Pinch thresholds must be positive and increasing.")
        self.stable_frames = stable_frames
        self.screen_pinch = screen_pinch
        self.pinch_enter = pinch_enter
        self.pinch_exit = pinch_exit
        self._previous: tuple[np.ndarray, float, str | None] | None = None
        self._active = self._candidate = Gesture.NONE
        self._frames = 0
        self._pinching = False

    def _classify(self, points: np.ndarray, bones: np.ndarray, palm: float) -> Gesture:
        pip = [_bend(a, b) for a, b, _ in bones]
        dip = [_bend(b, c) for _, b, c in bones]
        straight = [a <= 30 and b <= 35 for a, b in zip(pip, dip)]
        curled = [a >= 65 for a in pip]
        thumb_gap = np.linalg.norm(points[4] - points[8]) / palm
        if self.screen_pinch:
            # Depth estimates jitter when two fingertips overlap in a webcam frame.
            span = max(np.linalg.norm(points[9,:2]-points[0,:2]),
                       np.linalg.norm(points[5,:2]-points[17,:2]), 1e-6)
            thumb_gap = np.linalg.norm(points[4,:2]-points[8,:2]) / span
        limit = self.pinch_exit if self._pinching else self.pinch_enter
        # A true pinch keeps the index out of the palm or other fingers open.
        # A folded thumb can overlap a tucked index in a projected fist.
        tucked = pip[0]>=58 and sum(a>=55 for a in pip[1:])>=2 and not any(straight[1:])
        index_out = np.linalg.norm(points[8,:2]-points[0,:2]) > np.linalg.norm(points[6,:2]-points[0,:2]) + .08*palm
        eligible = (not tucked or index_out) if self.screen_pinch else pip[0]<=80
        self._pinching = thumb_gap<=limit and eligible
        if self._pinching:
            return Gesture.PINCH
        if all(curled) or (self.screen_pinch and tucked):
            return Gesture.FIST
        if straight[0] and all(curled[1:]):
            return Gesture.POINT
        if all(straight[:2]) and all(curled[2:]):
            if np.linalg.norm(points[8] - points[12]) / palm >= 0.35:
                return Gesture.RESET
        if all(straight) and thumb_gap >= 0.55:
            return Gesture.SPREAD
        return Gesture.UNKNOWN

    def update(
        self, hands: tuple[Hand, ...], timestamp_ms: int, *, aspect: float = 1.0,
    ) -> GestureResult:
        """Process a frame. Aspect is image height divided by width."""
        best = None
        for hand in hands:
            points = np.asarray(hand.landmarks, dtype=float)
            if points.shape != (21, 3) or not np.isfinite(points).all():
                continue
            points = points * (1, aspect, 1)
            palm = float(np.linalg.norm(points[9] - points[0]))
            bones = np.diff(points[5:].reshape(4, 4, 3), axis=1)
            if palm <= 1e-6 or np.any(np.linalg.norm(bones, axis=2) <= 1e-6):
                continue
            gap = 0.0
            if self._previous is not None:
                wrist, previous_palm, previous_side = self._previous
                gap = float(np.linalg.norm(points[0, :2] - wrist))
                other_side = previous_side and hand.handedness and previous_side != hand.handedness
                if other_side or gap > 1.5 * previous_palm:
                    continue
            key = (gap, -palm, hand.landmarks, hand.handedness or "")
            if best is None or key < best[0]:
                best = (key, hand, points, bones, palm)

        previous = self._active
        if best is None:
            self._previous = None
            self._pinching = False
            self._active = self._candidate = Gesture.NONE
            self._frames = 0
            return GestureResult(timestamp_ms, released=previous if previous not in NEUTRAL else None)

        _, hand, points, bones, palm = best
        self._previous = points[0, :2], palm, hand.handedness
        raw = self._classify(points, bones, palm)
        if raw != self._candidate:
            self._candidate = raw
            self._frames = 0
        self._frames = min(self._frames + 1, self.stable_frames)
        self._active = raw if self._frames >= self.stable_frames else Gesture.UNKNOWN
        changed = self._active != previous
        released = previous if changed and previous not in NEUTRAL else None
        activated = changed and self._active not in NEUTRAL

        pointer = position = distance = None
        if self._active == Gesture.POINT:
            pointer = hand.landmarks[8][:2]
        elif self._active in (Gesture.PINCH, Gesture.FIST):
            x, y, _ = hand.landmarks[0]
            position = (x, 1 - y, 0.0)
        elif self._active == Gesture.SPREAD:
            distance = float(np.linalg.norm(points[4] - points[8]) / palm)
        # Use aspect-corrected coordinates from the mirrored camera frame.
        # An upright fist tilted left has a positive, anticlockwise angle.
        dx, dy = points[[5,9,13,17], :2].mean(axis=0) - points[0,:2]
        tilt = None
        if self._active in (Gesture.PINCH,Gesture.FIST):
            # Reject foreshortened and edge-on palms in the mirrored image.
            wx, wy = points[5,:2] - points[17,:2]
            if np.hypot(dx,dy) > .52*palm and abs(dx*wy-dy*wx) > .23*palm*palm:
                tilt = float(np.degrees(np.arctan2(-dx,-dy)))
        return GestureResult(
            timestamp_ms, hand, self._active, activated, released,
            pointer, position, distance,
            palm_angle=tilt,
            candidate=raw,
            palm_uncertain=self._active == Gesture.FIST and tilt is None,
            confirming=raw not in NEUTRAL and self._frames < self.stable_frames,
        )
