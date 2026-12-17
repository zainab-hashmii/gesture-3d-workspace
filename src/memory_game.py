"""Timed recall game. The reference is an independent scene."""
from copy import deepcopy
from math import hypot
from random import Random

PALETTE = ("ff5145", "ffb524", "18c8bb", "6285ff", "c56aff", "ef5898", "8cce42")


class MemoryGame:
    seconds = 5

    def __init__(self, controls, rng=None):
        self.controls = controls
        self.rng = rng or Random()
        self.phase = "ready"
        self.round = self.best = 0
        self.colors = ()
        self.compare = False
        self.fist = None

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

    def tick(self, now):
        if self.phase == "study" and now >= self.deadline:
            self.phase = "play"
        if self.phase in ("ready", "play"):
            for obj in self.controls.objects:
                obj.position[0] = max(-4.25,min(4.25,obj.position[0]))
                obj.position[1] = max(-1.95,min(1.15,obj.position[1]))

    @property
    def scene(self):
        if self.phase == "study" or (self.phase == "result" and self.compare):
            return self.target
        return self.controls

    def turn_hand(self, x):
        if self.fist is not None:
            self.controls.rotate((0,0,(self.fist-x)*360))
        self.fist = x

    def submit(self):
        if self.phase != "play":
            return
        self.scores = []
        for obj, goal in zip(self.controls.objects, self.target.objects):
            distance = hypot(*(obj.position-goal.position)[:2])
            angle = abs((obj.rotation[2]-goal.rotation[2]+180)%360-180)
            placement = max(0,1-max(0,distance-.18)/3)
            rotation = max(0,1-max(0,angle-6)/120)
            self.scores.append(round(60*placement+40*rotation))
        self.score = round(sum(self.scores)/len(self.scores))
        self.best = max(self.best,self.score)
        self.controls.select(None)
        self.phase = "result"
