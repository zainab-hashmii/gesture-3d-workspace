"""Anchored manipulation shared by hand, mouse and keyboard.

A drag or turn remembers the object's transform and the input position at
the moment it starts. Every later frame computes

    new transform = start transform + gain * (input now - input at start)

instead of adding up small per-frame steps. That means no drift, snapping
can be applied to the result, and Cancel can restore the exact start.

Modes (toggled by the user, shown in the HUD):
* precision      -> gains x PRECISION_FACTOR, smaller key steps
* position snap  -> X/Y/Z rounded to GRID world units
* angle snap     -> angles rounded to ANGLE_STEP degrees
"""

from dataclasses import dataclass

import numpy as np

from .hci_logic import MOVE_STEP, ROTATE_STEP, keyboard_action

GRID = 0.25            # world units (the props are about 1.65 units wide)
ANGLE_STEP = 15.0      # degrees
PRECISION_FACTOR = 0.3
PRECISION_MOVE_STEP = 0.05
PRECISION_ROTATE_STEP = 2.0
# Canvas pixels -> world units at the props' depth. Matches the original
# mouse mapping (dx * 8 / 700, dy * 8.4 / 700), so a 1:1 drag follows the cursor.
WORLD_PER_PX = (8.0 / 700, 8.4 / 700)
MOUSE_TURN_DEG_PER_PX = 0.5
NAMES = {"cube-1": "mug", "sphere-1": "camera", "pyramid-1": "cactus", "airplane-2":"toy airplane", "house-2":"small house","lamp-2":"desk lamp"}


def snap(value: float, step: float) -> float:
    return float(np.round(value / step) * step)


@dataclass
class Active:
    kind: str            # "drag" or "turn"
    source: str          # "hand" or "mouse"
    object_id: object
    start_position: np.ndarray
    start_rotation: np.ndarray
    anchor: tuple[float, float] | None = None


class Interaction:
    def __init__(self, controls, history) -> None:
        self.controls = controls
        self.history = history
        self.precision = False
        self.snap_position = False
        self.snap_rotation = False
        self.active: Active | None = None

    # ---- modes ---------------------------------------------------------
    @property
    def factor(self) -> float:
        return PRECISION_FACTOR if self.precision else 1.0

    def toggle(self, name: str) -> str:
        """Mode changes are not undoable; they never move an object."""
        setattr(self, name, not getattr(self, name))
        return self.mode_text()

    def mode_text(self) -> str:
        parts = []
        if self.precision:
            parts.append("PRECISION")
        if self.snap_position:
            parts.append("GRID")
        if self.snap_rotation:
            parts.append(f"{ANGLE_STEP:g}\u00b0 SNAP")
        return "  ".join(parts)

    def _snapped_position(self, position):
        position = np.array(position, dtype=float)
        if self.snap_position:
            position = np.round(position / GRID) * GRID
        return position

    def _snapped_rotation(self, rotation):
        rotation = np.array(rotation, dtype=float)
        if self.snap_rotation:
            rotation = np.round(rotation / ANGLE_STEP) * ANGLE_STEP
        return rotation

    # ---- continuous manipulations ---------------------------------------
    def _begin(self, kind, source, label, anchor=None) -> bool:
        obj = self.controls.selected_object
        if obj is None or self.active is not None:
            return False
        self.history.begin(f"{label} {NAMES.get(obj.object_id, obj.object_id)}")
        self.active = Active(kind, source, obj.object_id, obj.position.copy(),
                             obj.rotation.copy(), anchor)
        return True

    def begin_drag(self, source: str, xy) -> bool:
        return self._begin("drag", source, "Move", tuple(xy))

    def begin_turn(self, source: str, xy=None) -> bool:
        return self._begin("turn", source, "Turn", None if xy is None else tuple(xy))

    def drag_to(self, xy):
        a = self.active
        if a is None or a.kind != "drag":
            return None
        gain = self.factor * self.controls.sensitivity.translation
        dx = (xy[0] - a.anchor[0]) * WORLD_PER_PX[0] * gain
        dy = -(xy[1] - a.anchor[1]) * WORLD_PER_PX[1] * gain
        target = a.start_position + (dx, dy, 0.0)
        return self.controls.place(self._snapped_position(target))

    def turn_by(self, offset_degrees: float):
        """Turn about Z (the on-screen lean) by an offset from the start angle.
        Positive = anticlockwise as seen by the user."""
        a = self.active
        if a is None or a.kind != "turn":
            return None
        gain = self.factor * self.controls.sensitivity.rotation
        rotation = a.start_rotation.copy()
        rotation[2] += offset_degrees * gain
        return self.controls.orient(self._snapped_rotation(rotation))

    def mouse_turn_to(self, xy):
        a = self.active
        if a is None or a.anchor is None:
            return None
        return self.turn_by(-(xy[0] - a.anchor[0]) * MOUSE_TURN_DEG_PER_PX)

    def end(self, now: float = 0.0) -> bool:
        """Finish the current manipulation as ONE history entry."""
        if self.active is None:
            return False
        self.active = None
        return self.history.commit(now)

    def cancel(self) -> bool:
        """Restore the transform from when the manipulation started."""
        if self.active is None:
            return False
        self.active = None
        return self.history.cancel()

    # ---- keyboard --------------------------------------------------------
    def steps(self) -> tuple[float, float]:
        move = GRID if self.snap_position else (PRECISION_MOVE_STEP if self.precision else MOVE_STEP)
        turn = ANGLE_STEP if self.snap_rotation else (
            PRECISION_ROTATE_STEP if self.precision else ROTATE_STEP)
        return move, turn

    def key(self, key: str, now: float, *, challenge: bool = False):
        """Run a manipulation key as an undoable, mergeable history step."""
        if self.active is not None:
            return None  # never split a drag/turn that is in progress
        obj = self.controls.selected_object
        move, turn = self.steps()
        if challenge and key in ("a", "d"):
            # Challenge: A/D turn the on-screen lean (Z). A = anticlockwise.
            if obj is None:
                return self.controls.rotate((0, 0, 0))
            rotation = obj.rotation.copy()
            rotation[2] += turn if key == "a" else -turn
            return self.history.record(
                "Turn", lambda: self.controls.orient(self._snapped_rotation(rotation)),
                merge_key=("turn", obj.object_id), now=now)
        merge = {"left": "move", "right": "move", "up": "move", "down": "move", "q": "move",
                 "e": "move", "w": "turn", "s": "turn", "a": "turn", "d": "turn",
                 "=": "scale", "+": "scale", "-": "scale"}.get(key)

        def run():
            # The sensitivity slider multiplies these steps, but snapping
            # needs exactly one grid step, so divide it back out.
            sens = self.controls.sensitivity
            m = move / sens.translation if self.snap_position else move
            t = turn / sens.rotation if self.snap_rotation else turn
            result = keyboard_action(key, self.controls, move_step=m, rotate_step=t)
            selected = self.controls.selected_object
            if result is not None and selected is not None and merge in ("move", "turn"):
                self.controls.place(self._snapped_position(selected.position))
                self.controls.orient(self._snapped_rotation(selected.rotation))
            return result

        if key in ("r", "t"):
            return self.history.record("Reset", run, now=now)
        if merge is None or obj is None:
            return run()
        return self.history.record(merge.capitalize(), run,
                                   merge_key=(merge, obj.object_id), now=now)

    def scroll_turn(self, clicks: int, now: float, *, degrees=None):
        if self.active is not None:
            return None
        obj = self.controls.selected_object
        if obj is None:
            return self.controls.rotate((0, 0, 0))
        turn = self.steps()[1] if degrees is None else degrees
        rotation = obj.rotation.copy()
        rotation[2] += clicks * turn
        return self.history.record(
            "Turn", lambda: self.controls.orient(self._snapped_rotation(rotation)),
            merge_key=("turn", obj.object_id), now=now)
