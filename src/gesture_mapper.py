"""Translate recognized gesture samples into object edits."""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal

import numpy as np

from .object_manipulation import ActionResult, ObjectManipulator
from .scene_object import ObjectId
from .transformations import vector3

Action = Literal["select", "translate", "rotate", "scale"]
DEFAULT_BINDINGS: Mapping[str, Action] = {
    "point": "select", "pinch": "translate", "fist": "rotate", "spread": "scale",
}


@dataclass(frozen=True)
class GestureSample:
    """Absolute input measurements for one recognized frame."""

    label: str | None = None
    hand_xyz: tuple[float, float, float] | None = None
    distance: float | None = None
    picked_id: ObjectId | None = None


class GestureMapper:
    """Smooth continuous input and re-anchor when an interaction starts."""

    def __init__(
        self,
        manipulator: ObjectManipulator,
        *,
        bindings: Mapping[str, Action] = DEFAULT_BINDINGS,
        smoothing: float = 0.4,
        confirmation_frames: int = 2,
        translation_gain: float = 8.0,
        rotation_gain: float = 180.0,
        scale_gain: float = 3.0,
    ) -> None:
        if not 0 < smoothing <= 1:
            raise ValueError("Smoothing must be in (0, 1].")
        if not isinstance(confirmation_frames, int) or confirmation_frames < 1:
            raise ValueError("Confirmation needs a positive integer frame count.")
        if np.any(vector3((translation_gain, rotation_gain, scale_gain)) <= 0):
            raise ValueError("Gesture gains must be positive.")
        if set(bindings.values()) - {"select", "translate", "rotate", "scale"}:
            raise ValueError("Bindings must point to supported actions.")
        self.manipulator = manipulator
        self._bindings = dict(bindings)
        self._smoothing = smoothing
        self._confirmation_frames = confirmation_frames
        self._translation_gain = translation_gain
        self._rotation_gain = rotation_gain
        self._scale_gain = scale_gain
        self._interaction: tuple[str, ObjectId | None] | None = None
        self._frames = 0
        self._filtered: np.ndarray | None = None

    def clear(self) -> None:
        """Release the current gesture and discard its motion history."""
        self._interaction = None
        self._frames = 0
        self._filtered = None

    def update(self, sample: GestureSample) -> ActionResult:
        """Process one frame. Send an empty sample on tracking loss."""
        action = self._bindings.get(sample.label) if sample.label is not None else None
        selected_id = self.manipulator.selected_id
        if action is None:
            self.clear()
            return ActionResult("none", "idle", "No active gesture.", selected_id)

        # Selection follows the target under the pointer after it settles.
        # Continuous gestures get a fresh anchor whenever the selected object changes.
        target_id = sample.picked_id if action == "select" else selected_id
        interaction = (sample.label, target_id)
        if interaction != self._interaction:
            self.clear()
            self._interaction = interaction

        measurement = None
        try:
            if action in ("translate", "rotate"):
                measurement = vector3(sample.hand_xyz)
            elif action == "scale" and sample.distance is not None:
                if np.isfinite(sample.distance) and sample.distance >= 0:
                    measurement = np.array([sample.distance], dtype=float)
        except (TypeError, ValueError, OverflowError):
            pass

        if action != "select" and (measurement is None or selected_id is None):
            self.clear()
            message = "Select an object first." if selected_id is None else "Gesture measurement unavailable."
            return ActionResult(action, "ignored", message, selected_id)

        if self._frames <= self._confirmation_frames:
            self._frames += 1
        if self._frames < self._confirmation_frames:
            return ActionResult(action, "idle", "Confirming gesture.", selected_id)
        if action == "select":
            if self._frames == self._confirmation_frames:
                return self.manipulator.select(sample.picked_id)
            return ActionResult(action, "idle", "Pointing gesture held.", selected_id)

        if self._filtered is None:
            self._filtered = measurement
            return ActionResult(action, "idle", "Gesture ready.", selected_id)

        # Differentiate successive smoothed positions to get incremental motion.
        step = self._smoothing * (measurement - self._filtered)
        self._filtered += step
        if np.all(np.abs(step) <= 1e-9):
            return ActionResult(action, "idle", "Gesture held steady.", selected_id)
        if action == "translate":
            return self.manipulator.translate(step * self._translation_gain)
        if action == "rotate":
            x, y, z = step
            return self.manipulator.rotate(np.array([-y, x, z]) * self._rotation_gain)
        return self.manipulator.scale(float(step[0]) * self._scale_gain)
