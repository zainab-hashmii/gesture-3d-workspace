"""Studio miniatures. Each part has a centre, full extents and a Z tilt.
The renderer and picker use the same part layout, including the lamp joints.
"""

from math import cos, sin, radians
import numpy as np


def piece(color, x, y, z, w, h, d, shape="box", angle=0):
    return color, (x, y, z), (w, h, d), shape, angle


def airplane():
    yield piece("f84937", -0.47, 0.13, 0, 0.14, 0.38, 0.085, "box", 23)
    yield piece("fbe6a1", -0.515, 0.238, 0, 0.15, 0.045, 0.09, "box", 23)
    yield piece("ffb620", -0.45, 0.015, 0, 0.26, 0.04, 0.57, "ball")
    yield piece("ffbd29", -0.035, -0.04, 0, 1.16, 0.34, 0.32, "ball")
    yield piece("3385b7", 0.04, 0.097, 0, 0.39, 0.23, 0.23, "ball")
    yield piece("a5f3f6", 0.12, 0.14, 0.065, 0.135, 0.10, 0.12, "ball")
    yield piece("d43531", 0.425, -0.04, 0, 0.19, 0.295, 0.285, "ball")
    yield piece("35304b", 0.54, -0.04, 0, 0.059, 0.68, 0.085, "ball", -12)
    yield piece("ffd665", 0.57, -0.04, 0, 0.14, 0.13, 0.13, "ball")
    for y in (0.264, -0.344):
        yield piece("f94837", 0.54 - (y + 0.04) * -0.21, y, 0, 0.064, 0.077, 0.081, "ball", -12)
    yield piece("e13b30", 0.01, -0.098, 0, 0.38, 0.073, 1.32, "ball")
    yield piece("fff1b0", 0.01, -0.092, 0.55, 0.25, 0.054, 0.055)
    for x in (-0.26, 0.145):
        yield piece("693e39", x, -0.29, 0, 0.041, 0.225, 0.05, "box", 12)
        yield piece("27253b", x + 0.02, -0.405, 0, 0.19, 0.19, 0.104, "ball")
        yield piece("ffdaa3", x + 0.02, -0.405, 0.047, 0.096, 0.096, 0.05, "ball")


def house():
    yield piece("f8bf70", 0, -0.165, 0, 0.84, 0.67, 0.6)
    yield piece("92534a", 0, -0.465, 0, 0.90, 0.07, 0.65)
    yield piece("b64b46", 0.28, 0.32, -0.09, 0.145, 0.4, 0.19)
    yield piece("ffbf8a", 0.28, 0.52, -0.09, 0.185, 0.065, 0.23)
    for j in range(15):
        yield piece("ffe1a0", 0, 0.16 + j * 0.02, 0, 0.84 - 0.054 * j, 0.024, 0.60)
    for side in (-1, 1):
        yield piece("c43745", side * 0.24, 0.31, 0, 0.65, 0.085, 0.76, "box", -side * 35)
        yield piece("ff7352", side * 0.24, 0.31, 0.366, 0.65, 0.087, 0.06, "box", -side * 35)
    yield piece("287c88", -0.17, -0.237, 0.31, 0.221, 0.414, 0.054)
    yield piece("ffe596", -0.098, -0.25, 0.347, 0.04, 0.04, 0.04, "ball")
    yield piece("fff1c2", 0.185, -0.11, 0.32, 0.277, 0.269, 0.047)
    for x in (0.135, 0.239):
        for y in (-0.16, -0.054):
            yield piece("467197", x, y, 0.351, 0.082, 0.084, 0.027)
    yield piece("7c4849", 0.185, -0.247, 0.36, 0.32, 0.038, 0.09)
    yield piece("57577a", 0, 0.257, 0.306, 0.126, 0.126, 0.032, "ball")


def lamp():
    yield piece("167879", -0.10, -0.444, 0, 0.69, 0.112, 0.46, "ball")
    yield piece("67dcbe", -0.10, -0.412, 0, 0.59, 0.093, 0.41, "ball")
    yield piece("ff913d", 0.082, -0.368, 0.01, 0.081, 0.052, 0.08, "ball")
    for offset in (-0.04, 0.04):
        yield piece("39bbae", -0.069 + offset, -0.20, 0, 0.034, 0.43, 0.075, "box", -20)
        yield piece("69dfc4", -0.104 + offset, 0.163, 0, 0.034, 0.41, 0.075, "box", 32)
    for x, y in ((-0.142, -0.376), (0, 0), (-0.21, 0.329)):
        yield piece("24465d", x, y, 0, 0.174, 0.174, 0.14, "ball")
        yield piece("ffbc58", x, y, 0.068, 0.079, 0.079, 0.038, "ball")
    yield piece("24465d", -0.012, 0.378, 0, 0.46, 0.077, 0.096, "box", 15)
    yield piece("37bdaf", 0.197, 0.427, 0, 0.15, 0.168, 0.14, "ball")
    yield piece("ffcb5b", 0.365, 0.154, 0.004, 0.215, 0.23, 0.205, "ball")
    for j in range(13):
        yield piece(
            "138f8d" if j < 11 else "72ead2",
            0.22 + 0.011 * j,
            0.40 - 0.017 * j,
            0,
            0.188 + 0.024 * j,
            0.03,
            0.16 + 0.015 * j,
            "box",
            33,
        )


PARTS = {
    key: tuple(draw())
    for key, draw in (("airplane-2", airplane), ("house-2", house), ("lamp-2", lamp))
}


def hit(key, origin, direction, intersect_cube):
    nearest = None
    for _, center, size, _, angle in PARTS[key]:
        a = radians(angle)
        inv = np.array(((cos(a), sin(a), 0), (-sin(a), cos(a), 0), (0, 0, 1)))
        bounds = np.maximum(size, 0.075)
        t = intersect_cube(inv @ (origin - center) / bounds, inv @ direction / bounds)
        if t is not None and (nearest is None or t < nearest):
            nearest = t
    return nearest
