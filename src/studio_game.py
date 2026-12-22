"""Two authored XY challenges, independent of the window and camera."""

from dataclasses import dataclass
import json
from math import hypot, isfinite
from pathlib import Path
from .history import History
from .interaction import Interaction, NAMES
from .object_manipulation import ObjectManipulator
from .scene_object import SceneObject
from .gesture_recognition import Gesture


def delta(a, b):
    return (a - b + 180) % 360 - 180


class StudioInteraction(Interaction):
    """The standalone transformation demos retain their optional modes."""

    @property
    def fixed_mode(self):
        return False

    @fixed_mode.setter
    def fixed_mode(self, value):
        # Ignore old preference values, including during Interaction.__init__.
        pass

    precision = snap_position = snap_rotation = fixed_mode


# The shared tracker names the index/middle V pose RESET for the older
# standalone demo. In Studio it is a horizontal turn, never a scene reset.
V_TURN = Gesture.RESET


class Palm:
    """Only confirmed tracker poses start edits. Open fingers rearm the next edit."""

    def __init__(self, interaction):
        self.i = interaction
        self.action = None
        self.armed = False
        self.hover = None
        self.dwell = 0
        self.open_frames = 0
        self.mismatches = 0
        self.unreliable = 0
        self.filtered = 0
        self.event = None
        self.hint = "Show an open hand"

    @property
    def held(self):
        return self.action is not None

    @property
    def status(self):
        active = self.i.active
        if not active:
            return "Ready"
        return "Moving" if active.kind == "drag" else "Rotating"

    def lost(self, now):
        if self.held:
            self.i.end(now)
        self.__init__(self.i)

    def aim(self, result, now, pick):
        key = pick(result.hand.landmarks[8][:2]) if result.gesture == Gesture.POINT else None
        if not key or key != self.hover:
            self.hover = key
            self.since = now
            self.dwell = 0
        if key and self.dwell < 1:
            self.dwell = min(1, (now - self.since) / 0.42)
            if self.dwell == 1:
                self.i.controls.select(key)
                self.event = "selected"

    def feed(self, result, now, pick):
        self.event = None
        if not result.hand:
            self.lost(now)
            return
        if self.i.active and not self.held:
            return
        pose = result.gesture
        raw = result.candidate or pose
        # Count real open observations only. A pose transition passes through
        # UNKNOWN, which must never act as a release.
        if raw in (Gesture.POINT, Gesture.SPREAD):
            self.mismatches = 0
            self.open_frames += 1
            if self.open_frames >= 2 and not result.confirming:
                if self.held:
                    self.event = "dropped" if self.action == Gesture.PINCH else "opened"
                    self.i.end(now)
                    self.action = None
                self.armed = True
                self.hint = "Point and hold to select"
                self.aim(result, now, pick)
            return
        self.open_frames = 0
        self.hover = None
        self.dwell = 0
        if self.held and raw != self.action:
            # Opening a pinch can give UNKNOWN rather than a full spread.
            # Finish after three such frames, but stay disarmed until open.
            if raw == Gesture.UNKNOWN and self.action == Gesture.PINCH and self.mismatches >= 2:
                self.lost(now)
                self.event = "dropped"
                return
            self.mismatches += 1
            if self.mismatches < 3:
                return
            self.hint = "Open hand before switching"
            self.armed = False
            self.blocked = True
            return
        self.mismatches = 0
        if self.held and self.blocked:
            return
        if result.confirming or pose not in (Gesture.PINCH, Gesture.FIST, V_TURN):
            return
        x, y = result.hand.landmarks[0][:2]
        xy = (900 * x, 700 * y)
        angle = result.palm_angle
        if pose == Gesture.FIST and angle is None:
            self.unreliable += 1
            if not self.held or not result.palm_uncertain or self.unreliable > 2:
                self.lost(now)
            self.hint = "Face knuckles toward camera"
            return
        if not self.held:
            if not self.armed:
                return
            self.armed = False
            if self.i.controls.selected_object is None:
                self.hint = "Point at an object first"
                return
            self.action = pose
            self.blocked = False
            self.unreliable = 0
            self.previous = angle
            self.total = self.filtered = 0
            self.hint = "Open hand to finish"
            if pose in (Gesture.FIST, V_TURN):
                self.anchor_x = x
                self.i.begin_turn("hand")
            else:
                self.i.begin_drag("hand", xy)
        elif self.action == Gesture.PINCH:
            self.i.drag_to(xy)
        elif self.action == V_TURN:
            self.total = (self.anchor_x - x) * 270
            self.filtered += 0.52 * (self.total - self.filtered)
            self.i.turn_by(self.filtered if abs(self.filtered) > 1.2 else 0)
        elif self.unreliable:
            self.previous = angle
            self.total = self.filtered
            self.unreliable = 0
            self.hint = "Open hand to finish"
        else:
            change = delta(angle, self.previous)
            if abs(change) > 48:
                self.lost(now)
                return
            self.previous = angle
            self.total += change
            self.filtered += 0.52 * (self.total - self.filtered)
            self.i.turn_by(self.filtered if abs(self.filtered) > 1.2 else 0)


STEPS = (
    "Allow camera access and show an open hand.",
    "Point at the mug and hold until the ring fills.",
    "Pinch thumb and index, then move your hand.",
    "Release the pinch and spread your fingers.",
    "Turn a fist in the image plane or slide a V sideways.",
    "Open your hand to finish the turn.",
    "Choose Undo to reverse your last edit.",
)


@dataclass(frozen=True)
class Pose:
    key: str
    x: float
    y: float
    z_angle: float
    scale: float = 1.55

    def model(self):
        return SceneObject(
            self.key, self.key.split("-")[0], (self.x, self.y, 0), (0, 0, self.z_angle), self.scale
        )


FOUNDATIONS = ("cube-1", "sphere-1", "pyramid-1")
MINIATURES = ("airplane-2", "house-2", "lamp-2")


def arrangement(*rows, keys=FOUNDATIONS):
    if len(rows) != 3 or any(
        not (-3.5 <= x <= 3.5 and -2 <= y <= 1.5 and -180 <= a <= 180) for x, y, a in rows
    ):
        raise ValueError("Unsupported XY position or Z turn")
    return tuple(Pose(k, *r) for k, r in zip(keys, rows))


START = arrangement((-2.75, -1.75, 0), (0, -1.75, 0), (2.75, -1.75, 0))


@dataclass(frozen=True)
class Level:
    title: str
    distance: float
    angle: float
    poses: tuple
    start: tuple = START


LEVELS = (
    Level("Foundations", 0.32, 10, arrangement((-2.5, 0.75, 15), (0.25, 1, -15), (2.75, 0.75, 15))),
    Level(
        "Precision Challenge",
        0.20,
        6,
        arrangement((2.75, 0.8, 45), (-2.75, 0.8, -30), (0, 1, -45), keys=MINIATURES),
        arrangement((-2.8, -1.7, 0), (0, -1.7, 0), (2.8, -1.7, 0), keys=MINIATURES),
    ),
)


@dataclass(frozen=True)
class Error:
    key: str
    dx: float
    dy: float
    turn: float
    position_ok: bool
    angle_ok: bool

    @property
    def aligned(self):
        return self.position_ok and self.angle_ok


@dataclass(frozen=True)
class Result:
    accuracy: float
    position: float
    rotation: float
    seconds: float
    assisted: bool
    passed: bool
    errors: tuple


def evaluate(level, controls, seconds, assisted):
    objects = {o.object_id: o for o in controls.objects}
    errors = []
    pos = rot = 0
    for p in level.poses:
        o = objects[p.key]
        dx, dy = float(p.x - o.position[0]), float(p.y - o.position[1])
        d = hypot(dx, dy)
        a = float(delta(p.z_angle, o.rotation[2]))
        errors.append(Error(p.key, dx, dy, a, d <= level.distance, abs(a) <= level.angle))
        pos += max(0, 1 - d / 7)
        rot += 1 - abs(a) / 180
    pos, rot = pos * 100 / 3, rot * 100 / 3
    accuracy = (pos + rot) / 2
    return Result(
        accuracy,
        pos,
        rot,
        seconds,
        assisted,
        accuracy >= 90 and all(e.aligned for e in errors),
        tuple(errors),
    )


class Game:
    HOLD_SECONDS = 0.7
    CELEBRATION_SECONDS = 2.5

    def __init__(self, path=Path.home() / ".lakeside-progress.json"):
        self.path = path
        self.notice = ""
        self.best = {}
        try:
            data = json.loads(path.read_text(encoding="utf8"))
            if data["version"] in (1, 2) and isinstance(data["best"], dict):
                for k, v in data["best"].items():
                    if data["version"] == 1 and k.startswith("1"):
                        continue  # old prop set, keep the Foundations unlock
                    if (
                        k in ("0A", "0M", "1A", "1M")
                        and isinstance(v, list)
                        and len(v) == 2
                        and all(type(n) in (int, float) and isfinite(n) for n in v)
                        and 90 <= v[0] <= 100
                        and v[1] >= 0
                    ):
                        self.best[k] = v
        except FileNotFoundError:
            pass
        except (OSError, ValueError, KeyError, TypeError, OverflowError, RecursionError):
            self.notice = "Progress unreadable. Starting fresh."
        self.saved_best = self.best.copy()
        self.index = self.step = 0
        self.phase = "Welcome"
        self.outlines = True
        self.seconds = 0
        self.result = None
        self.rounds = {}
        self.setup(START)

    @property
    def unlocked(self):
        return any(k.startswith("0") for k in self.best)

    @property
    def level(self):
        return LEVELS[self.index]

    def save(self):
        try:
            temp = self.path.with_suffix(".tmp")
            temp.write_text(json.dumps(dict(version=2, best=self.best)), encoding="utf8")
            temp.replace(self.path)
            self.saved_best = self.best.copy()
        except OSError:
            self.notice = "Could not save progress."

    def ensure_progress_saved(self):
        """Retry a failed write without submitting the current attempt."""
        if self.saved_best != self.best or (self.best and not self.path.is_file()):
            self.save()
            return self.saved_best == self.best and self.path.is_file()
        return True

    def setup(self, poses):
        self.aligned_since = None
        self.won_at = None
        self.c = ObjectManipulator([p.model() for p in poses])
        if self.phase != "Free Play":
            self.c.set_limits((-3.5, -2, -1), (3.5, 1.5, 1))
        self.c.tabletop = True
        if self.phase == "Tutorial":
            self.c.set_limits((-3, -1.8, -1), (3, 0.1, 1))
        if self.phase in ("Playing", "Free Play"):
            self.c.select(self.c.objects[0].object_id)
        self.history = History(self.c)
        self.i = StudioInteraction(self.c, self.history)
        self.palm = Palm(self.i)

    def tutorial(self):
        self.phase = "Tutorial"
        self.seconds = 0
        self.step = 0
        self.setup((Pose("cube-1", 0, -0.5, 0, 2),))

    def next_step(self):
        if self.step == len(STEPS) - 1:
            self.menu()
        else:
            self.step += 1
            if self.step in (2, 4):
                self.c.select("cube-1")

    def menu(self):
        self.phase = "Level Select"
        self.setup(START)

    def preview(self, index):
        if index not in (0, 1) or (index and not self.unlocked):
            return
        self.phase, self.index = "Preview", index
        self.outlines = True
        self.seconds = 0
        self.result = None
        self.setup(self.level.poses)

    def start(self, now):
        if self.phase != "Preview":
            return
        self.phase = "Playing"
        self.setup(self.level.start)
        self.assisted = self.outlines
        self.since, self.seconds = now, 0
        self.result = None

    def toggle(self):
        self.outlines = not self.outlines
        if self.phase == "Playing":
            self.assisted |= self.outlines

    def elapsed(self, now):
        return self.seconds + (now - self.since if self.phase == "Playing" else 0)

    def pause(self, now):
        self.aligned_since = None
        if self.phase == "Playing":
            self.i.end(now)
            self.palm.lost(now)
            self.seconds = self.elapsed(now)
            self.phase = "Paused"
        elif self.phase == "Paused":
            self.since, self.phase = now, "Playing"

    def submit(self, now):
        return self.update(now, check=True)

    def update(self, now, *, check=False):
        """Sample the same score for placement hints, manual checks and automatic wins."""
        if self.phase != "Playing":
            return None
        r = evaluate(self.level, self.c, self.elapsed(now), self.assisted)
        if r.passed:
            if self.aligned_since is None:
                self.aligned_since = now
            if now < self.aligned_since + self.HOLD_SECONDS:
                return r
        else:
            self.aligned_since = None
            if not check:
                return r

        # Leave Playing before publishing the result, even when a grab is held.
        self.pause(now)
        self.phase = "Completion" if r.passed and self.index == 1 else "Results"
        self.result = r
        self.rounds[self.index] = r
        if r.passed:
            self.won_at = now
            key = str(self.index) + ("A" if self.assisted else "M")
            score = [r.accuracy, r.seconds]
            old = self.best.get(key, [0, 0])
            if (score[0], -score[1]) > (old[0], -old[1]):
                self.best[key] = score
                self.save()
        return r
