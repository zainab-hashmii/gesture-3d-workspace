"""On-screen interface drawn in 2D over the 3D scene.

Everything is laid out on the fixed 1000 x 700 canvas (see layout.py), so it
scales with the window. Decisions live elsewhere; this file only draws and
reports which panel/button is under a point (so clicks and hand grabs on
the HUD never reach the 3D objects).
"""
import time
from math import ceil

import pygame
from OpenGL.GL import *

from .camera_controller import ACTIVE, ERROR, OFF, STARTING
from .hci_logic import CAMERA_BADGE, FREE_HELP, PLAY_HELP, PRIVACY_NOTE

WHITE = (255, 255, 255)
GOLD = (255, 213, 137)
MUTED = (207, 195, 223)
PEACH = (255, 218, 188)
NAVY = (0.14, 0.102, 0.195)
STATUS_COLORS = {
    "applied": (120, 230, 140),
    "limited": (255, 190, 80),
    "ignored": (255, 120, 110),
}
NAMES = {"cube-1": "Mug", "sphere-1": "Camera", "pyramid-1": "Cactus"}
W, H = 1000, 700
CAMERA_PANEL = pygame.Rect(792, 8, 200, 214)


def wrap(text: str, limit: int) -> list[str]:
    lines, line = [], ""
    for word in text.split():
        if line and len(line) + 1 + len(word) > limit:
            lines.append(line)
            line = word
        else:
            line = f"{line} {word}".strip()
    return lines + ([line] if line else [])


class Hud:
    start_button = pygame.Rect(365, 487, 270, 54)

    def __init__(self) -> None:
        self.preview = None
        self.gesture = "none"
        pygame.font.init()
        self._font = pygame.font.Font(None, 24)
        self._small = pygame.font.Font(None, 20)
        self._cache: dict[tuple, tuple[int, int, int]] = {}
        self._preview_tex = None
        self.buttons: dict[str, pygame.Rect] = {}
        self.panels: list[pygame.Rect] = []
        self.game = None

    # ---- hit testing ---------------------------------------------------------
    def button_at(self, xy):
        if xy is None:
            return None
        for name, rect in self.buttons.items():
            if rect.collidepoint(xy):
                return name
        return None

    def over_ui(self, xy) -> bool:
        return xy is not None and any(r.collidepoint(xy) for r in self.panels)

    # ---- primitives -----------------------------------------------------------
    def _texture(self, text: str, color, small: bool):
        key = (text, color, small)
        if key not in self._cache:
            if len(self._cache) > 160:  # keep memory bounded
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

    def _quad(self, tex, x, y, w, h) -> None:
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

    def _text(self, text: str, x: float, y: float, color=WHITE, small: bool = False) -> int:
        tex, w, h = self._texture(text, color, small)
        self._quad(tex, x, y, w, h)
        return w

    def _center(self, text, cx, y, color=WHITE, small=False) -> None:
        _, w, _ = self._texture(text, color, small)
        self._text(text, cx - w / 2, y, color, small)

    @staticmethod
    def _rect(x, y, w, h, color, alpha=1.0) -> None:
        glColor4f(color[0], color[1], color[2], alpha)
        glBegin(GL_QUADS)
        glVertex2f(x, y)
        glVertex2f(x + w, y)
        glVertex2f(x + w, y + h)
        glVertex2f(x, y + h)
        glEnd()

    def _panel(self, x, y, w, h, alpha=0.92) -> None:
        self._rect(x, y, w, h, NAVY, alpha)
        self.panels.append(pygame.Rect(x, y, w, h))

    def _button(self, name, x, y, w, label) -> None:
        rect = pygame.Rect(x, y, w, 26)
        self.buttons[name] = rect
        self._rect(x, y, w, 26, (0.33, 0.25, 0.42), 1)
        self._rect(x, y + 24, w, 2, (1, .74, .35), 1)
        self._center(label, x + w / 2, y + 6, WHITE, True)

    def _draw_preview(self, x, y) -> None:
        frame = self.preview
        h, w = frame.shape[:2]
        if self._preview_tex is None:
            self._preview_tex = glGenTextures(1)
        glBindTexture(GL_TEXTURE_2D, self._preview_tex)
        glPixelStorei(GL_UNPACK_ALIGNMENT, 1)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR)
        glTexImage2D(GL_TEXTURE_2D, 0, GL_RGB, w, h, 0, GL_BGR, GL_UNSIGNED_BYTE, frame.tobytes())
        self._quad(self._preview_tex, x, y, 192, 144)

    # ---- camera panel -----------------------------------------------------------
    def _camera_panel(self, camera, hand_visible, preview_on) -> None:
        x, y, w, _ = CAMERA_PANEL
        self._panel(*CAMERA_PANEL)
        state = camera.state
        if state == ACTIVE and preview_on and self.preview is not None:
            self._draw_preview(x + 4, y + 4)
            label = self.gesture.upper() if hand_visible else "NO HAND DETECTED"
            self._text(label, x + 10, y + 152, (113, 255, 182) if hand_visible else GOLD, True)
        else:
            title = {OFF: "Camera off", STARTING: "Starting camera...",
                     ACTIVE: "Camera active", ERROR: camera.title}[state]
            color = {ERROR: (255, 150, 130), STARTING: GOLD}.get(state, WHITE)
            title_lines = wrap(title, 19)[:2]
            for i, line in enumerate(title_lines):
                self._text(line, x + 10, y + 10 + 21 * i, color)
            top = y + 16 + 21 * len(title_lines)
            if state == ACTIVE:
                detail = (f"{camera.detail}. " if camera.detail else "") + \
                         ("Hand tracked." if hand_visible else "No hand detected: show one hand.") + \
                         " Preview hidden (I)."
            elif state == OFF:
                detail = "Mouse and keyboard work. Press C or click Start to use hand tracking."
            else:
                detail = camera.detail or ""
            room = (y + 178 - top) // 17
            for i, line in enumerate(wrap(detail, 26)[:room]):
                self._text(line, x + 10, top + 17 * i, MUTED, True)
        label = {OFF: "Start  C", STARTING: "Cancel  C", ACTIVE: "Stop  C", ERROR: "Retry  C"}[state]
        self._button("camera", x + 6, y + 182, 104, label)
        self._button("next_camera", x + 116, y + 182, 78, f"Cam {camera.index}  K")

    # ---- results ----------------------------------------------------------------
    def _results(self, game, camera) -> None:
        self._rect(0, 0, W, 96, NAVY)
        self._rect(0, 432, W, 268, NAVY)
        self._rect(495, 96, 10, 336, NAVY)
        self.panels.extend([pygame.Rect(0, 0, W, 96), pygame.Rect(0, 432, W, 268)])
        self._center(f"LAKESIDE MEMORY   /   ROUND {game.round:02d}   /   ATTEMPT {game.attempt}",
                     500, 20, GOLD)
        badge = CAMERA_BADGE[camera.state if camera.state != ACTIVE else "active"][0]
        self._text(badge, 20, 22, MUTED, small=True)
        for x, label in ((15, "Target (original)"), (505, "Your arrangement")):
            self._rect(x, 55, 480, 41, (.23, .16, .28))
            self._center(label, x + 240, 68)
        if time.monotonic() - game.submitted_at < 0.8:
            self._center("Comparing positions and angles...", 500, 484, GOLD)
        else:
            seconds = f"{game.completion_time:.1f} s" if game.completion_time is not None else "-"
            self._center(f"Accuracy  {game.score} / 100        Time  {seconds}        Best  {game.best} / 100",
                         500, 444, GOLD)
            for i, r in enumerate(game.results):
                x = 22 + 322 * i
                self._rect(x, 470, 312, 136, (.22, .16, .28))
                self._center(f"{r.name.capitalize()}   {r.total} / 100", x + 156, 478)
                self._text(f"Position {r.position_points}/60   {r.distance:.2f} units off",
                           x + 14, 504, MUTED, True)
                self._text(f"Angle {r.angle_points}/40   {abs(r.angle_error):.0f}\u00b0 off",
                           x + 14, 522, MUTED, True)
                for j, tip in enumerate(r.suggestions[:2]):
                    self._text(tip, x + 14, 546 + 18 * j, PEACH, True)
                self._rect(x + 21, 594, 270, 5, (.36, .28, .40))
                self._rect(x + 21, 594, 270 * r.total / 100, 5, (.98, .74, .36))
            self._center("Accuracy is the mean object score; time is reported separately.",
                         500, 616, MUTED, True)
        self._center("R  Retry same layout      SPACE  Next round      TAB  Enlarge target      F  Free play",
                     500, 654, GOLD)

    # ---- main draw --------------------------------------------------------------
    def draw(self, *, camera, hand_visible, selected_id, panel, message, show_help,
             interaction, history, action_label, preview_on, now) -> None:
        self.buttons, self.panels = {}, []
        glPushAttrib(GL_ALL_ATTRIB_BITS)
        glDisable(GL_LIGHTING)
        glDisable(GL_DEPTH_TEST)
        glEnable(GL_BLEND)
        glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
        glMatrixMode(GL_PROJECTION)
        glPushMatrix()
        glLoadIdentity()
        glOrtho(0, W, H, 0, -1, 1)
        glMatrixMode(GL_MODELVIEW)
        glPushMatrix()
        glLoadIdentity()
        try:
            self._draw(camera, hand_visible, selected_id, panel, message, show_help,
                       interaction, history, action_label, preview_on, now)
        finally:
            glPopMatrix()
            glMatrixMode(GL_PROJECTION)
            glPopMatrix()
            glMatrixMode(GL_MODELVIEW)
            glPopAttrib()

    def _draw(self, camera, hand_visible, selected_id, panel, message, show_help,
              interaction, history, action_label, preview_on, now) -> None:
        game = self.game
        if game.phase == "result" and not game.compare:
            self._results(game, camera)
            return
        free = game.phase == "free"

        # ---- status panel (top left) ----
        self._panel(10, 8, 216, 232 if free else 112)
        key = camera.state
        if key == ACTIVE and not hand_visible:
            key = "no_hand"
        text, color = CAMERA_BADGE[key]
        _, tw, th = self._texture(text, WHITE, True)
        self._rect(16, 12, tw + 34, th + 10, color, 0.95)
        self._rect(23, 12 + (th + 10) / 2 - 4, 8, 8, (1, 1, 1), 1.0)
        self._text(text, 38, 17, small=True)
        label = f"{NAMES[selected_id]} selected" if selected_id in NAMES else "Point or click to select"
        obj = game.controls.selected_object
        if obj is not None:
            label += f"   {(obj.rotation[2] + 180) % 360 - 180:+.0f}\u00b0"
        self._text(label, 18, 42, GOLD if action_label else (200, 220, 255))
        self._text(action_label or "Idle", 18, 66, (113, 255, 182) if action_label else MUTED, True)
        modes = interaction.mode_text()
        self._text(modes or "Precision off   Snap off", 18, 84, GOLD if modes else MUTED, True)
        undo, redo = history.counts()
        self._text(f"Undo {undo}   Redo {redo}", 128, 66, MUTED, True)
        if free:
            for slider in panel.sliders:
                self._text(f"{slider.name} x{slider.value:.2f}", slider.x, slider.y - 18, (200, 200, 210), small=True)
                self._rect(slider.x, slider.y, slider.width, slider.height, (0.25, 0.27, 0.35), 0.9)
                self._rect(slider.x, slider.y, slider.width * slider.fraction, slider.height, (0.3, 0.6, 1.0), 0.95)
                knob_x = slider.x + slider.width * slider.fraction
                self._rect(knob_x - 4, slider.y - 4, 8, slider.height + 8, (1, 1, 1), 1.0)

        self._camera_panel(camera, hand_visible, preview_on)

        # ---- title panel (top centre) ----
        self._panel(235, 8, 530, 96, 0.94)
        self._center(f"LAKESIDE MEMORY   /   ROUND {game.round:02d}   /   BEST {game.best}", 500, 16, GOLD, True)
        if game.phase == "ready":
            title, subtitle, action = ("Lakeside Memory", "Match the scene from memory",
                                       "Click Start Game or press Space")
        elif game.phase == "shuffle":
            title, subtitle, action = ("Shuffling...", "Get ready to put the objects back.",
                                       "Wait for the objects to settle")
        elif game.phase == "study":
            left = max(0, game.deadline - now)
            title = f"PREVIEW   Memorize the scene   {ceil(left)}"
            subtitle = "Remember where each object is and which way it leans."
            action = "ENTER  Start reconstruction now"
            self._rect(235, 100, 530 * left / game.seconds, 4, (1, .72, .32))
        elif game.phase == "result":
            title = f"Target (enlarged)   {game.score} / 100"
            subtitle = "     ".join(f"{r.name.capitalize()} {r.total}" for r in game.results)
            action = "TAB  Back to comparison      R  Retry      SPACE  Next round"
        elif game.phase == "play":
            elapsed = game.elapsed(now) or 0.0
            title = f"RECONSTRUCT   {int(elapsed // 60)}:{elapsed % 60:04.1f}"
            subtitle = "Point to select. Pinch to drag. Open to drop. Fist to turn."
            action = "ENTER  Submit      Mouse drag / arrows move      A / D or wheel turn"
        else:
            title, subtitle, action = ("Free play", "Pinch to drag, fist to tilt, spread to resize.",
                                       "SPACE  Start memory game      Ctrl+S save      Ctrl+O load")
        if game.phase == "play" and game.fist is not None:
            subtitle = {
                "twist": "Twisting: turn your fist. Open your hand to finish.",
                "slide": "Sliding: left = anticlockwise, right = clockwise.",
            }.get(game.turn_mode, "Twist or slide your fist. Open your hand to finish.")
        self._center(title, 500, 40)
        self._center(subtitle, 500, 70, PEACH, True)

        # ---- bottom bar ----
        self._panel(0, H - 74, W, 74, 0.94)
        self._center(action, 500, 640, GOLD)
        self._center("1 2 3 select    Ctrl+Z / Ctrl+Y undo / redo    P precision    G / L snap    "
                     "C camera    H help    F free play", 500, 673, WHITE, True)

        # ---- feedback message (just above the bar) ----
        if message:
            msg_text, status = message
            for key_id, name in NAMES.items():
                msg_text = msg_text.replace(key_id, name)
            _, mw, mh = self._texture(msg_text, WHITE, False)
            # With help open (bottom left), centre the message in the space beside it.
            x = (W - mw) / 2 if not show_help else max(492, (492 + W - mw) / 2)
            self._rect(x - 12, H - 108, mw + 24, mh + 12, (0.05, 0.06, 0.10), 0.85)
            self._text(msg_text, x, H - 102, STATUS_COLORS.get(status, WHITE))

        # ---- help (bottom left) ----
        if show_help:
            lines = (FREE_HELP if free else PLAY_HELP) + (PRIVACY_NOTE,)
            top = H - 86 - 19 * len(lines)
            self._rect(10, top - 8, 470, 19 * len(lines) + 12, (0.05, 0.06, 0.10), 0.86)
            self.panels.append(pygame.Rect(10, top - 8, 470, 19 * len(lines) + 12))
            for i, line in enumerate(lines):
                self._text(line, 18, top + 19 * i, (225, 225, 235), small=True)

        if game.phase == "ready":
            self._ready_card()

    def _ready_card(self) -> None:
        self._rect(0, 0, W, H, (.02, .06, .12), .64)
        self._rect(204, 119, 600, 480, (.02, .04, .09), .45)
        self._rect(200, 110, 600, 480, NAVY)
        self._rect(200, 110, 600, 5, (1, .76, .39))
        self.panels.append(pygame.Rect(0, 0, W, H))
        self._center("L A K E S I D E    /    M E M O R Y", 500, 140, GOLD)
        self._center("1  Preview the target.   2  Rebuild it.   3  Submit.", 500, 178)
        self._center("Accuracy and time are scored separately.", 500, 204)
        self._rect(228, 243, 544, 197, (.225, .155, .26))
        self._center("Keep one hand in view. Green lines mean tracking is active.", 500, 258, (159, 241, 213), True)
        steps = (
            ("Select", "Point with your index finger at an object."),
            ("Move", "Pinch thumb and index together and move your hand."),
            ("Drop", "Open your fingers. Ctrl+Z undoes the last move."),
            ("Rotate", "Twist or slide a fist. Open your hand to finish."),
            ("Submit", "Press Enter to compare both scenes."),
        )
        for i, (label, detail) in enumerate(steps):
            y = 292 + i * 28
            self._text(label, 247, y, GOLD, small=True)
            self._text(detail, 327, y, WHITE, small=True)
        self._center("No camera? Left-drag moves, right-drag / wheel / A D turn.", 500, 454, PEACH, True)
        button = self.start_button
        self.buttons["start"] = button
        self._rect(*button, (1, .74, .35))
        self._center("Start Game", 500, 506, (14, 32, 50))
        self._center("SPACE  Start      F  Free play      ESC  Exit", 500, 558, PEACH, True)
