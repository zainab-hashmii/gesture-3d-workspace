"""Connect stabilized hand input to the existing manipulation controller."""

from collections.abc import Callable

from .gesture_mapper import GestureMapper, GestureSample
from .gesture_recognition import Gesture, GestureResult, Point
from .object_manipulation import ActionResult
from .scene_object import ObjectId


class HandGestureAdapter:
    """Consume each fresh result once, in order, on the scene's input thread."""

    def __init__(
        self, mapper: GestureMapper, pick: Callable[[Point], ObjectId | None] | None = None,
    ) -> None:
        self.mapper = mapper
        self.pick = pick
        self._point_sample: GestureSample | None = None

    def clear(self) -> None:
        self._point_sample = None
        self.mapper.clear()

    def update(self, result: GestureResult) -> ActionResult:
        if result.tracking_valid and result.gesture == Gesture.POINT:
            if result.activated and self.pick is not None and result.pointer_xy is not None:
                self._point_sample = GestureSample(
                    "point", picked_id=self.pick(result.pointer_xy),
                )
            # One pick per hold, with the mapper's normal frame confirmation.
            return self.mapper.update(self._point_sample or GestureSample())

        self._point_sample = None
        if result.tracking_valid:
            if result.gesture == Gesture.RESET and result.activated:
                self.mapper.clear()
                return self.mapper.manipulator.reset_selected()
            if result.gesture in (Gesture.PINCH, Gesture.FIST, Gesture.SPREAD):
                return self.mapper.update(GestureSample(
                    result.gesture.value, hand_xyz=result.hand_xyz, distance=result.distance,
                ))
        return self.mapper.update(GestureSample())
