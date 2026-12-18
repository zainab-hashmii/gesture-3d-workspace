"""Part 4 HCI logic: feedback, sensitivity sliders, keyboard fallback, camera status.

Pure Python (no pygame/OpenGL), so it can be unit-tested without a window.
Drawing lives in hci_ui.py.
"""

from dataclasses import dataclass

from .object_manipulation import ActionResult, ObjectManipulator, Sensitivity

# Camera badge: the camera_controller state plus "no hand" while active.
# Every colour is paired with text, so status never relies on colour alone.
CAMERA_BADGE = {
    "off": ("CAMERA OFF", (0.35, 0.35, 0.40)),
    "starting": ("STARTING CAMERA", (0.62, 0.47, 0.12)),
    "active": ("HAND TRACKED", (0.10, 0.55, 0.25)),
    "no_hand": ("NO HAND DETECTED", (0.20, 0.42, 0.55)),
    "error": ("CAMERA ERROR", (0.70, 0.25, 0.15)),
}
PRIVACY_NOTE = "Video is processed on this computer only. Nothing is recorded or uploaded."


# feedback
class FeedbackLog:
    """Keep the latest meaningful message and hide it after a few seconds."""

    def __init__(self, duration: float = 3.0) -> None:
        self.duration = duration
        self._text = ""
        self._status = "idle"
        self._time = 0.0

    def record(self, result: ActionResult | None, now: float) -> None:
        """Store a result. Idle results and exact repeats are skipped."""
        if result is None or result.status == "idle":
            return
        text = result.message
        if text == self._text and result.status == self._status and now - self._time < self.duration:
            self._time = now  # same message again: keep it visible, no flicker
            return
        self._text, self._status, self._time = text, result.status, now

    def say(self, text: str, status: str, now: float) -> None:
        """Show a message that did not come from the controller (for example camera)."""
        self._text, self._status, self._time = text, status, now

    def current(self, now: float) -> tuple[str, str] | None:
        if self._text and now - self._time <= self.duration:
            return self._text, self._status
        return None


# sensitivity
SLIDER_MIN = 0.25
SLIDER_MAX = 3.0
SLIDER_NAMES = ("translation", "rotation", "scaling")


@dataclass
class Slider:
    name: str
    x: int
    y: int
    width: int
    height: int = 14
    value: float = 1.0

    def contains(self, px: float, py: float) -> bool:
        # taller hit area than the drawn bar, so it is easy to click
        return self.x <= px <= self.x + self.width and self.y - 8 <= py <= self.y + self.height + 8

    def set_from_x(self, px: float) -> None:
        fraction = min(1.0, max(0.0, (px - self.x) / self.width))
        self.value = round(SLIDER_MIN + fraction * (SLIDER_MAX - SLIDER_MIN), 2)

    @property
    def fraction(self) -> float:
        return (self.value - SLIDER_MIN) / (SLIDER_MAX - SLIDER_MIN)


class SensitivityPanel:
    """Three sliders that feed ObjectManipulator.set_sensitivity()."""

    def __init__(self, controls: ObjectManipulator, x: int = 20, y: int = 120, width: int = 180) -> None:
        self.controls = controls
        self.sliders = [Slider(name, x, y + i * 38, width) for i, name in enumerate(SLIDER_NAMES)]
        self._dragging: Slider | None = None
        self.apply()

    def apply(self) -> None:
        values = {s.name: s.value for s in self.sliders}
        self.controls.set_sensitivity(Sensitivity(**values))

    def mouse_down(self, px: float, py: float) -> bool:
        """Return True when the click hit a slider (so it must not pick an object)."""
        for slider in self.sliders:
            if slider.contains(px, py):
                self._dragging = slider
                slider.set_from_x(px)
                self.apply()
                return True
        return False

    def mouse_move(self, px: float) -> bool:
        if self._dragging is None:
            return False
        self._dragging.set_from_x(px)
        self.apply()
        return True

    def mouse_up(self) -> None:
        self._dragging = None

    def nudge(self, index: int, step: float) -> None:
        """Keyboard alternative to dragging a slider."""
        slider = self.sliders[index]
        slider.value = round(min(SLIDER_MAX, max(SLIDER_MIN, slider.value + step)), 2)
        self.apply()


# keyboard
MOVE_STEP = 0.2
ROTATE_STEP = 10
SCALE_STEP = 0.1

# Key names are the ones returned by pygame.key.name().
# Help text is generated from these tables so it always matches the code.
COMMON_HELP = (
    "Hand: point = select   pinch + move = drag   open = drop",
    "1 2 3 select   Arrows move   Ctrl+Z undo   Ctrl+Y redo",
    "P precision   G grid snap   L angle snap   Esc cancel drag",
    "C camera on/off   K next camera   I preview   H help",
)
FREE_HELP = COMMON_HELP + (
    "Fist = tilt   spread = resize   V sign = reset object",
    "Q/E depth   W/S/A/D tilt/spin   Wheel turn   + / - size",
    "R reset object   T reset all   Ctrl+S save   Ctrl+O load",
    "Sliders: drag, or Z/X move, V/B rotate, N/M resize",
    "Space start challenge   Esc (idle) quit",
)
PLAY_HELP = COMMON_HELP + (
    "Fist: twist, or slide left = anticlockwise / right = clockwise",
    "A / D or wheel turn   Right-drag turn   Left-drag move",
    "R reset object   T reset all   Enter submit",
    "Score: position 60 + angle 40 per object (see README)",
    "F free play   Esc (idle) quit",
)
HELP_LINES = FREE_HELP


def keyboard_action(key: str, controls: ObjectManipulator, *, move_step: float = MOVE_STEP,
                    rotate_step: float = ROTATE_STEP) -> ActionResult | None:
    """Run a fallback key on the controller. None means the key is not ours.
    Precision mode passes smaller steps; snapping passes one grid step."""
    ids = {"1": "cube-1", "2": "sphere-1", "3": "pyramid-1"}
    if key in ids:
        return controls.select(ids[key])
    m, t = move_step, rotate_step
    moves = {
        "left": (-m, 0, 0), "right": (m, 0, 0),
        "up": (0, m, 0), "down": (0, -m, 0),
        "e": (0, 0, m), "q": (0, 0, -m),
    }
    if key in moves:
        return controls.translate(moves[key])
    turns = {
        "w": (t, 0, 0), "s": (-t, 0, 0),
        "a": (0, -t, 0), "d": (0, t, 0),
    }
    if key in turns:
        return controls.rotate(turns[key])
    if key in ("=", "+"):
        return controls.scale(SCALE_STEP)
    if key == "-":
        return controls.scale(-SCALE_STEP)
    if key == "r":
        return controls.reset_selected()
    if key == "t":
        return controls.reset_all()
    return None


# sensitivity keys: (slider index, step)
SLIDER_KEYS = {
    "z": (0, -0.25), "x": (0, 0.25),
    "v": (1, -0.25), "b": (1, 0.25),
    "n": (2, -0.25), "m": (2, 0.25),
}
