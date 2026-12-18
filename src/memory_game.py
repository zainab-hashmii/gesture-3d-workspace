"""Timed recall challenge. The target is stored as plain data, separate from
the editable scene.

Phases (shown on screen):
    ready   -> intro card
    study   -> PREVIEW: the target arrangement, with a countdown.
               Enter starts the reconstruction early.
    shuffle -> short animation from target to the scrambled start
    play    -> RECONSTRUCT: the timer runs from here
    result  -> RESULTS: accuracy, time, per-object feedback.
               R retries the same target (preview again), Space = new round.
Submissions: one per attempt. Retrying keeps the same target and counts
a new attempt; the preview is shown again before every attempt.
"""
from copy import deepcopy
from time import monotonic
from math import sin, pi
from random import Random

from .scoring import score_arrangement

PALETTE = ("ed573e", "f5ad30", "18b9ac", "4f8de0", "aa72df", "e95b96", "87bc42")
# On-screen box for the challenge (props stay visible above the table edge).
PLAY_LIMITS = ((-4.25, -1.95, -5.0), (4.25, 1.15, 5.0))
FREE_LIMITS = ((-5.0, -5.0, -5.0), (5.0, 5.0, 5.0))


class MemoryGame:
    seconds = 5
    shuffle_seconds = 1.35

    def __init__(self, controls, rng=None):
        self.controls = controls
        self.rng = rng or Random()
        self.phase = "ready"
        self.round = self.best = 0
        self.attempt = 0
        self.colors = ()
        self.compare = False
        self.fist = None
        self.last_turn = 0
        self.turn_mode = None
        self.turn_offset = 0.0
        self.angle_snap = None   # degrees, or None: set by the angle-snap toggle
        self.turn_scale = 1.0    # precision mode lowers this
        self.play_started = None
        self.completion_time = None
        self.target_data = {}

    # ---- phases ------------------------------------------------------------
    def start(self, now):
        """New round: new target colours, positions and angles."""
        self.round += 1
        self.attempt = 0
        self.compare = False
        self.fist = None
        self.controls.reset_all()
        self.controls.select(None)
        self.target = deepcopy(self.controls)   # used only to draw the preview
        colors = tuple(self.rng.sample(PALETTE, 3))
        while self.colors and any(a == b for a,b in zip(colors,self.colors)):
            colors = tuple(self.rng.sample(PALETTE, 3))
        self.colors = colors
        columns = self.rng.sample([-2.65,0,2.65], 3)
        angles = self.rng.sample([-90,-60,-30,30,60,90], 3)
        for obj,x,angle in zip(self.target.objects, columns, angles):
            obj.position[:] = (x+self.rng.uniform(-.26,.26), self.rng.choice([-.98,.86]), 0)
            obj.rotation[2] = angle
        # Frozen copy used for scoring, so nothing that edits the scene can change it.
        self.target_data = {obj.object_id: (tuple(obj.position), float(obj.rotation[2]))
                            for obj in self.target.objects}

        # A cyclic shift guarantees every prop changes columns, so the start
        # layout can never already match the target (no accidental instant win).
        self.scrambled = deepcopy(self.controls)
        shift = self.rng.choice((1, 2))
        for i, obj in enumerate(self.scrambled.objects):
            source = self.target.objects[i]
            obj.position[:] = (columns[(i+shift)%3], self.rng.uniform(-.75,.45), 0)
            obj.rotation[2] = self.rng.choice([-60,-30,0,30,60] if abs(source.rotation[2]) == 90
                                              else [-60,-30,0] if source.rotation[2] > 0 else [0,30,60])
        self._begin_preview(now)

    def retry(self, now):
        """Same target again, from the same scrambled start, after a new preview."""
        if self.phase != "result":
            return
        self.compare = False
        self._begin_preview(now)

    def _begin_preview(self, now):
        self.attempt += 1
        self.phase = "study"
        self.deadline = now + self.seconds
        self.fist = None
        self.play_started = self.completion_time = None
        self.controls.select(None)
        self.controls.set_limits(*FREE_LIMITS)

    def begin_reconstruction(self, now):
        """Enter during the preview: stop studying and start now."""
        if self.phase == "study":
            self.deadline = now

    def enter_free_play(self):
        self.finish_turn()
        self.phase = "free"
        self.controls.set_limits(*FREE_LIMITS)
        self.controls.reset_all()

    def reset_layout(self, selected_only=False):
        for obj, start in zip(self.controls.objects, self.scrambled.objects):
            if not selected_only or obj.object_id == self.controls.selected_id:
                obj.position[:] = start.position
                obj.rotation[:] = start.rotation

    def tick(self, now):
        if self.phase in ("study", "shuffle") and now >= self.deadline:
            t = min(1, (now-self.deadline)/self.shuffle_seconds)
            if t >= 1:
                self.reset_layout()
                self.phase = "play"
                self.play_started = now          # timer starts with reconstruction
                self.controls.set_limits(*PLAY_LIMITS)
            else:
                self.phase = "shuffle"
                ease = t*t*(3-2*t)
                for i, obj in enumerate(self.controls.objects):
                    start, end = self.target.objects[i], self.scrambled.objects[i]
                    obj.position[:] = (1-ease)*start.position + ease*end.position
                    obj.position[1] += (i-1)*1.18*sin(pi*t)
                    obj.position[2] += (i-1)*.55*sin(pi*t)
                    obj.rotation[:] = (1-ease)*start.rotation + ease*end.rotation
                    obj.rotation[2] += (1 if i%2 else -1)*45*sin(pi*t)
        if self.phase == "play":
            for obj in self.controls.objects:
                obj.position[0] = max(-4.25,min(4.25,obj.position[0]))
                obj.position[1] = max(-1.95,min(1.15,obj.position[1]))

    def elapsed(self, now):
        """Reconstruction time: runs during play, frozen at submission."""
        if self.completion_time is not None:
            return self.completion_time
        if self.phase == "play" and self.play_started is not None:
            return max(0.0, now - self.play_started)
        return None

    @property
    def scene(self):
        if self.phase == "study" or (self.phase == "result" and self.compare):
            return self.target
        return self.controls

    # ---- fist turning (challenge) ------------------------------------------
    def track_turn(self, result, now):
        """Consume fist frames and ignore brief misclassifications during a turn."""
        obj = self.controls.selected_object
        if self.fist is not None and (obj is not self.turn_object or now-self.last_turn > .22):
            self.finish_turn()
        if result.gesture != "fist":
            if result.gesture in ("point", "spread", "reset"):
                self.finish_turn()
            return self.fist is not None
        if obj is None:
            return True
        self.turn_object = obj
        self.last_turn = now
        # Palm center stays steadier than the wrist when the fingers curl.
        x = sum(result.hand.landmarks[i][0] for i in (0,5,9,13,17))/5
        angle = result.palm_angle
        if self.fist is None:
            self.turn_hand(x)
            self.last_angle = angle
            self.twist = 0.0
            self.turn_mode = None
            return True
        if self.turn_mode != "slide" and angle is not None:
            if self.last_angle is not None:
                # Shortest signed change, so crossing +-180 deg is a small step.
                delta = (angle-self.last_angle+180)%360-180
                if abs(delta) < 70:
                    self.twist += delta
            self.last_angle = angle
        # Choose one input per hold. A twist also moves the knuckles sideways,
        # so adding both signals would double-count the same motion.
        if self.turn_mode is None:
            if abs(self.twist) >= 6 and abs(x-self.turn_origin)*180 < abs(self.twist):
                self.turn_mode = "twist"
            elif abs(x-self.turn_origin) >= .035:
                self.turn_mode = "slide"
        if self.turn_mode == "twist":
            offset = self.twist * self.turn_scale
            if abs(offset-self.turn_offset) >= 1.5:
                self._apply_turn(offset)
        else:
            self.turn_hand(x)
        return True

    def _apply_turn(self, offset):
        """Set the angle from the start of this turn (no accumulated drift)."""
        obj = self.turn_object
        obj.rotation[2] = (self.turn_start + offset) % 360
        self.turn_offset = offset

    def finish_turn(self):
        if self.fist is not None and self.angle_snap:
            # Optional angle snap (user toggle), applied once on release.
            obj = self.turn_object
            obj.rotation[2] = (round(obj.rotation[2] / self.angle_snap) * self.angle_snap) % 360
        self.fist = None
        self.turn_mode = None

    def turn_hand(self, x):
        obj = self.controls.selected_object
        if obj is None:
            return
        if self.fist is None or obj is not self.turn_object:
            self.turn_object = obj
            self.turn_origin = self.fist = x
            self.turn_start = float(obj.rotation[2])
            self.turn_offset = 0.0
            return
        if abs(self.fist-x) < .006:
            return
        # Use displacement from the start, so unequal gains never accumulate
        # drift when the palm moves back and forth around the same spot.
        # Sliding left (smaller x in the mirrored image) turns anticlockwise.
        displacement = self.turn_origin - x
        offset = displacement * (324 if displacement > 0 else 270) * self.turn_scale
        self._apply_turn(offset)
        self.fist = x

    # ---- scoring -------------------------------------------------------------
    def current_data(self):
        return {obj.object_id: (tuple(obj.position), float(obj.rotation[2]))
                for obj in self.controls.objects}

    def submit(self, now=None):
        if self.phase != "play":
            return
        now = monotonic() if now is None else now
        self.finish_turn()
        self.submitted_at = monotonic()
        self.completion_time = self.elapsed(now)
        self.score, self.results = score_arrangement(self.current_data(), self.target_data)
        self.scores = [r.total for r in self.results]
        self.breakdown = [(r.position_points, r.angle_points) for r in self.results]
        self.best = max(self.best,self.score)
        self.controls.select(None)
        self.phase = "result"
