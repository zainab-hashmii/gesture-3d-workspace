"""Timed recall game. The reference is an independent scene."""
from copy import deepcopy
from time import monotonic
from math import hypot, sin, pi
from random import Random

PALETTE = ("ed573e", "f5ad30", "18b9ac", "4f8de0", "aa72df", "e95b96", "87bc42")


class MemoryGame:
    seconds = 5
    shuffle_seconds = 1.35

    def __init__(self, controls, rng=None):
        self.controls = controls
        self.rng = rng or Random()
        self.phase = "ready"
        self.round = self.best = 0
        self.colors = ()
        self.compare = False
        self.fist = None
        self.last_turn = 0
        self.turn_mode = None

    def start(self, now):
        self.round += 1
        self.phase = "study"
        self.deadline = now + self.seconds
        self.compare = False
        self.fist = None
        self.controls.reset_all()
        self.controls.select(None)
        self.target = deepcopy(self.controls)
        colors = tuple(self.rng.sample(PALETTE, 3))
        while self.colors and any(a == b for a,b in zip(colors,self.colors)):
            colors = tuple(self.rng.sample(PALETTE, 3))
        self.colors = colors
        columns = self.rng.sample([-2.65,0,2.65], 3)
        angles = self.rng.sample([-90,-60,-30,30,60,90], 3)
        for obj,x,angle in zip(self.target.objects, columns, angles):
            obj.position[:] = (x+self.rng.uniform(-.26,.26), self.rng.choice([-.98,.86]), 0)
            obj.rotation[2] = angle

        # A cyclic shift guarantees every prop changes columns.
        self.scrambled = deepcopy(self.controls)
        shift = self.rng.choice((1, 2))
        for i, obj in enumerate(self.scrambled.objects):
            source = self.target.objects[i]
            obj.position[:] = (columns[(i+shift)%3], self.rng.uniform(-.75,.45), 0)
            obj.rotation[2] = self.rng.choice([-60,-30,0,30,60] if abs(source.rotation[2]) == 90
                                              else [-60,-30,0] if source.rotation[2] > 0 else [0,30,60])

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

    @property
    def scene(self):
        if self.phase == "study" or (self.phase == "result" and self.compare):
            return self.target
        return self.controls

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
            if abs(self.twist-self.turn_offset) >= 1.5:
                self.controls.rotate((0,0,self.twist-self.turn_offset))
                self.turn_offset = self.twist
        else:
            self.turn_hand(x)
        return True

    def finish_turn(self):
        if self.fist is not None:
            obj = self.turn_object
            angle = obj.rotation[2]
            nearest = round(angle / 30) * 30
            # Never undo a small correction by snapping back on release.
            if abs(nearest-angle) <= 7 and abs(self.turn_offset) > 7:
                obj.rotation[2] = nearest % 360
        self.fist = None
        self.turn_mode = None

    def turn_hand(self, x):
        obj = self.controls.selected_object
        if obj is None:
            return
        if self.fist is None or obj is not self.turn_object:
            self.turn_object = obj
            self.turn_origin = self.fist = x
            self.turn_offset = 0.0
            return
        if abs(self.fist-x) < .006:
            return
        # Use displacement from the start, so unequal gains never accumulate
        # drift when the palm moves back and forth around the same spot.
        displacement = self.turn_origin - x
        offset = displacement * (324 if displacement > 0 else 270)
        self.controls.rotate((0, 0, offset - self.turn_offset))
        self.turn_offset = offset
        self.fist = x

    def submit(self):
        if self.phase != "play":
            return
        self.finish_turn()
        self.submitted_at = monotonic()
        self.breakdown = []
        self.scores = []
        for obj, goal in zip(self.controls.objects, self.target.objects):
            distance = hypot(*(obj.position-goal.position)[:2])
            angle = abs((obj.rotation[2]-goal.rotation[2]+180)%360-180)
            placement = max(0,1-max(0,distance-.18)/3)
            rotation = max(0,1-max(0,angle-6)/120)
            total = round(60*placement+40*rotation)
            position_points = round(60*placement)
            self.breakdown.append((position_points, total-position_points))
            self.scores.append(total)
        self.score = round(sum(self.scores)/len(self.scores))
        self.best = max(self.best,self.score)
        self.controls.select(None)
        self.phase = "result"
