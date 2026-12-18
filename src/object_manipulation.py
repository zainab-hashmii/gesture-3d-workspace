"""Shared scene controls for gestures, mouse and keyboard."""

from collections.abc import Iterable
from dataclasses import dataclass

import numpy as np
from numpy.typing import ArrayLike

from .scene_object import ObjectId, SceneObject
from .transformations import vector3


@dataclass(frozen=True)
class ActionResult:
    """Action outcome and feedback text for the interface."""

    action: str
    status: str
    message: str
    selected_id: ObjectId | None


@dataclass(frozen=True)
class Sensitivity:
    """Positive multipliers for the three manipulation controls."""

    translation: float = 1.0
    rotation: float = 1.0
    scaling: float = 1.0

    def __post_init__(self) -> None:
        values = vector3((self.translation, self.rotation, self.scaling))
        if np.any(values <= 0):
            raise ValueError("Sensitivities must be positive.")


class ObjectManipulator:
    """Keep selection and apply bounded edits to registered objects."""

    def __init__(
        self,
        objects: Iterable[SceneObject],
        *,
        minimum: ArrayLike = (-5, -5, -5),
        maximum: ArrayLike = (5, 5, 5),
        scale_limits: tuple[float, float] = (0.25, 4.0),
        sensitivity: Sensitivity = Sensitivity(),
    ) -> None:
        self._minimum, self._maximum = vector3(minimum), vector3(maximum)
        low, high = scale_limits
        if np.any(self._minimum >= self._maximum):
            raise ValueError("Workspace minimum must be below maximum on every axis.")
        if not np.all(np.isfinite(scale_limits)) or not 0 < low <= high:
            raise ValueError("Scale limits must be positive and ordered.")
        self._scale_limits = low, high
        self.objects = tuple(objects)
        self._objects_by_id = {obj.object_id: obj for obj in self.objects}
        if None in self._objects_by_id or len(self._objects_by_id) != len(self.objects):
            raise ValueError("Each scene object needs a unique, non-None ID.")
        for obj in self.objects:
            if (np.any(obj.position < self._minimum) or np.any(obj.position > self._maximum)
                    or not low <= obj.scale <= high):
                raise ValueError(f"Starting pose for {obj.object_id} is outside the limits.")
        self._selected_id: ObjectId | None = None
        self.sensitivity = sensitivity

    @property
    def selected_id(self) -> ObjectId | None:
        return self._selected_id

    @property
    def selected_object(self) -> SceneObject | None:
        return self._objects_by_id.get(self._selected_id)

    def set_sensitivity(self, sensitivity: Sensitivity) -> None:
        self.sensitivity = sensitivity

    def select(self, object_id: ObjectId | None) -> ActionResult:
        """Select a picked ID, or clear selection when the pick misses."""
        if object_id is None:
            return self.deselect()
        if object_id not in self._objects_by_id:
            return ActionResult("select", "ignored", "Unknown object.", self.selected_id)
        if self.selected_id == object_id:
            return ActionResult("select", "idle", "Object is already selected.", self.selected_id)
        self._selected_id = object_id
        return ActionResult("select", "applied", f"Selected {object_id}.", self.selected_id)

    def deselect(self) -> ActionResult:
        status = "applied" if self.selected_id is not None else "idle"
        self._selected_id = None
        return ActionResult("deselect", status, "Selection cleared.", None)

    def translate(self, delta: ArrayLike) -> ActionResult:
        obj = self.selected_object
        if obj is None:
            return self._no_selection("translate")
        target = obj.position + vector3(delta) * self.sensitivity.translation
        obj.position = np.clip(target, self._minimum, self._maximum)
        return self._bounded_result("translate", target, obj.position, "Workspace boundary reached.", "Object moved.")

    def set_limits(self, minimum: ArrayLike, maximum: ArrayLike) -> None:
        """Change the workspace box (the challenge uses a smaller, on-screen box)."""
        minimum, maximum = vector3(minimum), vector3(maximum)
        if np.any(minimum >= maximum):
            raise ValueError("Workspace minimum must be below maximum on every axis.")
        self._minimum, self._maximum = minimum, maximum

    @property
    def limits(self) -> tuple[np.ndarray, np.ndarray]:
        return self._minimum.copy(), self._maximum.copy()

    def place(self, position: ArrayLike) -> ActionResult:
        """Set the selected object's absolute position, clamped to the workspace."""
        obj = self.selected_object
        if obj is None:
            return self._no_selection("translate")
        target = vector3(position)
        obj.position = np.clip(target, self._minimum, self._maximum)
        return self._bounded_result("translate", target, obj.position, "Workspace boundary reached.", "Object moved.")

    def orient(self, rotation_degrees: ArrayLike) -> ActionResult:
        """Set the selected object's absolute Euler angles (wrapped to 0-360)."""
        obj = self.selected_object
        if obj is None:
            return self._no_selection("rotate")
        obj.rotation = np.remainder(vector3(rotation_degrees), 360.0)
        return ActionResult("rotate", "applied", "Object rotated.", self.selected_id)

    def rotate(self, delta_degrees: ArrayLike) -> ActionResult:
        obj = self.selected_object
        if obj is None:
            return self._no_selection("rotate")
        delta = vector3(delta_degrees) * self.sensitivity.rotation
        obj.rotation = np.remainder(obj.rotation + delta, 360.0)
        return ActionResult("rotate", "applied", "Object rotated.", self.selected_id)

    def scale(self, delta: float) -> ActionResult:
        """Add a signed change to the uniform scale multiplier."""
        obj = self.selected_object
        if obj is None:
            return self._no_selection("scale")
        if not np.isfinite(delta):
            raise ValueError("Scale delta must be finite.")
        target = obj.scale + delta * self.sensitivity.scaling
        obj.scale = float(np.clip(target, *self._scale_limits))
        return self._bounded_result("scale", target, obj.scale, "Scale limit reached.", "Object resized.")

    def reset_selected(self) -> ActionResult:
        obj = self.selected_object
        if obj is None:
            return self._no_selection("reset_selected")
        obj.reset()
        return ActionResult("reset_selected", "applied", "Selected object reset.", self.selected_id)

    def reset_all(self) -> ActionResult:
        for obj in self.objects:
            obj.reset()
        status = "applied" if self.objects else "idle"
        return ActionResult("reset_all", status, "Scene transforms reset.", self.selected_id)

    def _no_selection(self, action: str) -> ActionResult:
        return ActionResult(action, "ignored", "Select an object first.", None)

    def _bounded_result(
        self, action: str, target: ArrayLike, actual: ArrayLike, limit: str, success: str
    ) -> ActionResult:
        limited = not np.array_equal(target, actual)
        return ActionResult(action, "limited" if limited else "applied",
                            limit if limited else success, self.selected_id)
