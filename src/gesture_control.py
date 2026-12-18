"""Turn each recognised hand frame into scene actions.

Mapping (unchanged from the original app):
    point  -> hover-select the object under the fingertip
    pinch  -> grab: drag the selected object (or the one under the pointer)
    fist   -> challenge: turn the lean (twist or slide the fist)
              free play: tilt the object in 3D
    spread -> free play: resize           V sign -> free play: reset object

Reliability rules added here:
* The cursor is smoothed with a One Euro filter (low jitter, low lag).
* A drag is anchored at the pinch start (see interaction.py).
* Pinch release is debounced: the pinch must be gone for RELEASE_FRAMES
  frames in a row; the object does not move during that grace period.
* Tracking loss (no hand) ends any manipulation IMMEDIATELY.
* After a loss or a cancel the hand is "disarmed": a new grab needs a
  fresh pose change (open / point, then pinch again), so a hand that
  reappears already pinching never grabs by itself.
* Grabs and selections never start while the cursor is over a HUD panel.
"""

from .filters import OneEuroFilter
from .gesture_recognition import Gesture
from .layout import VIRTUAL_H, VIRTUAL_W

RELEASE_FRAMES = 3
DWELL_FRAMES = 5   # ~0.3 s at the ~17 fps measured on this laptop
NAMES = {"cube-1": "Mug", "sphere-1": "Camera", "pyramid-1": "Cactus"}


class GestureControl:
    def __init__(self, controls, interaction, history, game, adapter, pick, over_ui) -> None:
        """pick(norm_xy) -> object id or None; over_ui(canvas_xy) -> bool."""
        self.controls = controls
        self.interaction = interaction
        self.history = history
        self.game = game
        self.adapter = adapter
        self.pick = pick
        self.over_ui = over_ui
        self.filter = OneEuroFilter()
        self.cursor = None            # smoothed, normalized (0..1, 0..1)
        self.mode = None              # None, "drag", "turn", "tilt", "resize"
        self.armed = True
        self._release = 0
        self._dwell = (None, 0)       # (gesture, frames held) before fist/spread starts
        self.message = None           # latest feedback text for the HUD

    @property
    def cursor_canvas(self):
        return None if self.cursor is None else (self.cursor[0] * VIRTUAL_W, self.cursor[1] * VIRTUAL_H)

    @property
    def action_label(self) -> str | None:
        obj = self.controls.selected_object
        name = NAMES.get(obj.object_id, "object") if obj else "object"
        return {"drag": f"Dragging {name}", "turn": f"Turning {name}",
                "tilt": f"Tilting {name}", "resize": f"Resizing {name}"}.get(self.mode)

    # ---- ending ------------------------------------------------------------
    def _end(self, now) -> None:
        mode, self.mode, self._release = self.mode, None, 0
        if mode == "drag":
            self.interaction.end(now)
        elif mode == "turn":
            self.game.finish_turn()
            self.history.commit(now)
        elif mode in ("tilt", "resize"):
            self.adapter.clear()
            self.history.commit(now)

    def lost(self, now, reason="Hand lost: manipulation stopped") -> None:
        """No hand / camera stopped: stop at once and require a fresh grab."""
        if self.mode is not None:
            self._end(now)
            self.message = reason
        self.armed = False
        self._dwell = (None, 0)
        self.cursor = None
        self.filter.reset()

    def cancel(self) -> bool:
        """Esc: put the object back where this manipulation started."""
        if self.mode is None:
            return False
        mode, self.mode = self.mode, None
        if mode == "drag":
            self.interaction.cancel()
        else:
            self.game.fist = None
            self.game.turn_mode = None
            self.adapter.clear()
            self.history.cancel()
        self.armed = False
        self.message = "Manipulation cancelled"
        return True

    # ---- per frame ------------------------------------------------------------
    def update(self, result, now) -> None:
        if result.hand is None:
            self.lost(now)
            return
        g = result.gesture
        lm = result.hand.landmarks
        # During a pinch the thumb/index midpoint is steadier than the tip.
        raw = ((lm[4][0] + lm[8][0]) / 2, (lm[4][1] + lm[8][1]) / 2) if g == Gesture.PINCH \
            else lm[8][:2]
        self.cursor = self.filter(raw, now)

        if not self.armed and g in (Gesture.POINT, Gesture.UNKNOWN) and not result.confirming:
            self.armed = True

        if self.mode is not None:
            self._continue(result, now)
            return
        if self.interaction.active is not None:
            return  # the mouse owns the current manipulation
        self._idle(result, now)

    def _continue(self, result, now) -> None:
        g = result.gesture
        if self.mode == "drag":
            if g == Gesture.PINCH:
                self._release = 0
                self.interaction.drag_to(self.cursor_canvas)
            else:
                self._release += 1
                if self._release >= RELEASE_FRAMES:
                    self._end(now)
        elif self.mode == "turn":
            self.game.track_turn(result, now)
            if self.game.fist is None:
                self._end(now)
        elif self.mode in ("tilt", "resize"):
            wanted = Gesture.FIST if self.mode == "tilt" else Gesture.SPREAD
            if g == wanted:
                self.adapter.update(result)
            else:
                self._end(now)

    def _idle(self, result, now) -> None:
        g = result.gesture
        free = self.game.phase == "free"
        if self.over_ui(self.cursor_canvas):
            return
        if g == Gesture.POINT:
            target = self.pick(self.cursor)
            if target is not None and target != self.controls.selected_id:
                self.controls.select(target)
                self.message = f"Selected {NAMES.get(target, target)}"
            return
        # Fist and spread are poses a resting hand falls into by accident
        # (seen in live testing), so they must be HELD for DWELL_FRAMES after
        # they are recognised before they start turning/tilting/resizing.
        if g in (Gesture.FIST, Gesture.SPREAD) and self.armed:
            if result.activated or self._dwell[0] != g:
                self._dwell = (g, 1)
            else:
                self._dwell = (g, self._dwell[1] + 1)
            if self._dwell[1] < DWELL_FRAMES:
                return
            self._dwell = (None, 0)
        elif not (result.activated and self.armed):
            self._dwell = (None, 0)
            return
        if g == Gesture.PINCH:
            target = self.pick(self.cursor)
            if target is not None:
                self.controls.select(target)
            if self.controls.selected_object is None:
                self.message = "Point at an object, then pinch to grab it"
                return
            if self.interaction.begin_drag("hand", self.cursor_canvas):
                self.mode = "drag"
                self._release = 0
        elif g == Gesture.FIST:
            if self.controls.selected_object is None:
                self.message = "Select an object first, then make a fist to turn it"
                return
            self.history.begin(f"{'Turn' if not free else 'Tilt'} {NAMES.get(self.controls.selected_id)}")
            if free:
                self.mode = "tilt"
                self.adapter.update(result)
            else:
                self.mode = "turn"
                self.game.track_turn(result, now)
        elif g == Gesture.SPREAD and free and self.controls.selected_object is not None:
            self.history.begin(f"Resize {NAMES.get(self.controls.selected_id)}")
            self.mode = "resize"
            self.adapter.update(result)
        elif g == Gesture.RESET and free and self.controls.selected_object is not None:
            self.history.record("Reset", self.controls.reset_selected, now=now)
            self.message = "Object reset (Ctrl+Z to undo)"
