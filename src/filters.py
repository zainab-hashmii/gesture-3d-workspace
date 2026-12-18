"""One Euro filter for the hand cursor (Casiez, Roussel & Vogel, CHI 2012).

A fixed moving average must trade jitter against lag. The One Euro filter
adapts: when the hand is still it smooths strongly (low cutoff, no jitter);
when the hand moves fast the cutoff rises, so the cursor keeps up.

    cutoff = min_cutoff + beta * |speed|

Values are normalized image coordinates (0..1), speed is per second.
The constants were chosen for a ~15-30 fps webcam and are tunable.
"""

from math import pi


def _alpha(cutoff: float, dt: float) -> float:
    tau = 1.0 / (2 * pi * cutoff)
    return 1.0 / (1.0 + tau / dt)


class OneEuroFilter:
    def __init__(self, min_cutoff: float = 1.5, beta: float = 8.0, d_cutoff: float = 1.0) -> None:
        if min_cutoff <= 0 or beta < 0 or d_cutoff <= 0:
            raise ValueError("Cutoffs must be positive and beta non-negative.")
        self.min_cutoff, self.beta, self.d_cutoff = min_cutoff, beta, d_cutoff
        self.reset()

    def reset(self) -> None:
        self._value = self._speed = self._time = None

    def __call__(self, value, t: float):
        value = tuple(float(v) for v in value)
        if self._value is None or t <= self._time:
            if self._value is None:
                self._value, self._speed = value, (0.0,) * len(value)
            self._time = t
            return self._value
        dt = t - self._time
        self._time = t
        raw_speed = tuple((v - p) / dt for v, p in zip(value, self._value))
        a_d = _alpha(self.d_cutoff, dt)
        self._speed = tuple(a_d * r + (1 - a_d) * s for r, s in zip(raw_speed, self._speed))
        speed = sum(s * s for s in self._speed) ** 0.5
        a = _alpha(self.min_cutoff + self.beta * speed, dt)
        self._value = tuple(a * v + (1 - a) * p for v, p in zip(value, self._value))
        return self._value
