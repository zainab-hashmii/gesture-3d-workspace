"""Part 4 on-screen interface: camera badge, feedback text, sliders, help panel.

Draws in 2D on top of the 3D scene using pygame fonts turned into OpenGL textures.
All decisions live in hci_logic.py; this file only draws.
"""

import pygame
from OpenGL.GL import *

from .hci_logic import CAMERA_OFF, CAMERA_ON, CAMERA_TEXT, HELP_LINES

WHITE = (255, 255, 255)
BADGE_COLORS = {
    CAMERA_ON: (0.10, 0.55, 0.25),
    CAMERA_OFF: (0.35, 0.35, 0.40),
}
UNAVAILABLE_COLOR = (0.70, 0.25, 0.15)
STATUS_COLORS = {
    "applied": (120, 230, 140),
    "limited": (255, 190, 80),
    "ignored": (255, 120, 110),
}


class Hud:
    def __init__(self) -> None:
        pygame.font.init()
        self._font = pygame.font.Font(None, 24)
        self._small = pygame.font.Font(None, 20)
        self._cache: dict[tuple, tuple[int, int, int]] = {}

    # text helpers
    def _texture(self, text: str, color, small: bool):
        key = (text, color, small)
        if key not in self._cache:
            if len(self._cache) > 120:  # keep memory bounded
                glDeleteTextures([t[0] for t in self._cache.values()])
                self._cache.clear()
            font = self._small if small else self._font
            surface = font.render(text, True, color)
            w, h = surface.get_size()
            data = pygame.image.tostring(surface, "RGBA", False)
            tex = glGenTextures(1)
            glBindTexture(GL_TEXTURE_2D, tex)
            glPixelStorei(GL_UNPACK_ALIGNMENT, 1)
            glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR)
            glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR)
            glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA, w, h, 0, GL_RGBA, GL_UNSIGNED_BYTE, data)
            self._cache[key] = (tex, w, h)
        return self._cache[key]

    def _text(self, text: str, x: float, y: float, color=WHITE, small: bool = False) -> int:
        tex, w, h = self._texture(text, color, small)
        glEnable(GL_TEXTURE_2D)
        glBindTexture(GL_TEXTURE_2D, tex)
        glColor4f(1, 1, 1, 1)
        glBegin(GL_QUADS)
        glTexCoord2f(0, 0); glVertex2f(x, y)
        glTexCoord2f(1, 0); glVertex2f(x + w, y)
        glTexCoord2f(1, 1); glVertex2f(x + w, y + h)
        glTexCoord2f(0, 1); glVertex2f(x, y + h)
        glEnd()
        glDisable(GL_TEXTURE_2D)
        return w

    @staticmethod
    def _rect(x, y, w, h, color, alpha=1.0) -> None:
        glColor4f(color[0], color[1], color[2], alpha)
        glBegin(GL_QUADS)
        glVertex2f(x, y)
        glVertex2f(x + w, y)
        glVertex2f(x + w, y + h)
        glVertex2f(x, y + h)
        glEnd()

    # draw
    def draw(self, width, height, *, camera_status, selected_id, panel, message, show_help) -> None:
        glPushAttrib(GL_ALL_ATTRIB_BITS)
        glDisable(GL_LIGHTING)
        glDisable(GL_DEPTH_TEST)
        glEnable(GL_BLEND)
        glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)

        glMatrixMode(GL_PROJECTION)
        glPushMatrix()
        glLoadIdentity()
        glOrtho(0, width, height, 0, -1, 1)
        glMatrixMode(GL_MODELVIEW)
        glPushMatrix()
        glLoadIdentity()

        # privacy badge (top left)
        text = CAMERA_TEXT[camera_status]
        _, tw, th = self._texture(text, WHITE, False)
        color = BADGE_COLORS.get(camera_status, UNAVAILABLE_COLOR)
        self._rect(12, 10, tw + 36, th + 12, color, 0.85)
        self._rect(20, 10 + (th + 12) / 2 - 5, 10, 10, (1, 1, 1), 1.0)  # status dot
        self._text(text, 38, 16)

        # selection line
        label = f"Selected: {selected_id}" if selected_id else "Selected: nothing (press 1, 2, 3 or click)"
        self._text(label, 20, 58, (200, 220, 255))

        # sensitivity sliders
        self._text("Sensitivity", 20, 92, WHITE)
        for slider in panel.sliders:
            self._text(f"{slider.name} x{slider.value:.2f}", slider.x, slider.y - 18, (200, 200, 210), small=True)
            self._rect(slider.x, slider.y, slider.width, slider.height, (0.25, 0.27, 0.35), 0.9)
            self._rect(slider.x, slider.y, slider.width * slider.fraction, slider.height, (0.3, 0.6, 1.0), 0.95)
            knob_x = slider.x + slider.width * slider.fraction
            self._rect(knob_x - 4, slider.y - 4, 8, slider.height + 8, (1, 1, 1), 1.0)

        # feedback message (bottom centre)
        if message:
            msg_text, status = message
            _, mw, mh = self._texture(msg_text, WHITE, False)
            x = (width - mw) / 2
            self._rect(x - 12, height - 52, mw + 24, mh + 14, (0.05, 0.06, 0.10), 0.85)
            self._text(msg_text, x, height - 45, STATUS_COLORS.get(status, WHITE))

        # help panel (bottom left)
        if show_help:
            top = height - 60 - 22 * len(HELP_LINES)
            self._rect(12, top - 8, 560, 22 * len(HELP_LINES) + 14, (0.05, 0.06, 0.10), 0.75)
            for i, line in enumerate(HELP_LINES):
                self._text(line, 20, top + 22 * i, (220, 220, 230), small=True)
        else:
            self._text("H = help", 20, height - 26, (170, 170, 180), small=True)

        glPopMatrix()
        glMatrixMode(GL_PROJECTION)
        glPopMatrix()
        glMatrixMode(GL_MODELVIEW)
        glPopAttrib()
