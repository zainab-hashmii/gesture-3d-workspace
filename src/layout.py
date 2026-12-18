"""Keep the 1000 x 700 artwork intact in any window size.

The scene and HUD are designed on a fixed virtual canvas. When the window
is resized, the canvas is scaled uniformly and centred (letterboxed), so
the painted background, the 3D props and the HUD always line up, and
mouse/hand coordinates map back to the same canvas positions.
"""

VIRTUAL_W, VIRTUAL_H = 1000, 700


class Letterbox:
    def __init__(self, width: int = VIRTUAL_W, height: int = VIRTUAL_H) -> None:
        self.resize(width, height)

    def resize(self, width: int, height: int) -> None:
        self.window = (max(1, int(width)), max(1, int(height)))
        w, h = self.window
        self.scale = min(w / VIRTUAL_W, h / VIRTUAL_H)
        self.width = round(VIRTUAL_W * self.scale)
        self.height = round(VIRTUAL_H * self.scale)
        self.left = (w - self.width) // 2
        self.top = (h - self.height) // 2

    def to_canvas(self, px: float, py: float):
        """Window pixel -> canvas coordinate, or None in the black bars."""
        x = (px - self.left) / self.scale
        y = (py - self.top) / self.scale
        if 0 <= x < VIRTUAL_W and 0 <= y < VIRTUAL_H:
            return x, y
        return None

    def gl_viewport(self, x: float = 0, y: float = 0, w: float = VIRTUAL_W, h: float = VIRTUAL_H):
        """Canvas rect (top-left origin) -> glViewport args (bottom-left origin)."""
        s = self.scale
        return (round(self.left + x * s),
                round(self.window[1] - self.top - (y + h) * s),
                max(1, round(w * s)), max(1, round(h * s)))
