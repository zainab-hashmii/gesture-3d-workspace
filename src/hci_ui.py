import time
from math import ceil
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
    start_button = pygame.Rect(365, 487, 270, 54)
    def __init__(self) -> None:
        self.preview = None
        self.gesture = "none"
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

    def _results(self, game, camera_status, navy):
        gold = (255, 213, 137)
        muted = (207, 195, 223)
        def centered(text, x, y, tint=WHITE, small=False):
            _, w, _ = self._texture(text, tint, small)
            self._text(text, x-w/2, y, tint, small)

        self._rect(0, 0, 1000, 96, navy)
        self._rect(0, 432, 1000, 268, navy)
        self._rect(495, 96, 10, 336, navy)
        centered(f"LAKESIDE MEMORY     /     ROUND {game.round:02d}", 500, 20, gold)
        self._text(CAMERA_TEXT[camera_status].split(" - ")[0], 20, 22, muted, small=True)
        for x, label in ((15,"Original picture"),(505,"Your arrangement")):
            self._rect(x, 55, 480, 41, (.23,.16,.28))
            centered(label, x+240, 68)
        elapsed = time.monotonic()-game.submitted_at
        if elapsed < 1:
            centered("Comparing positions and angles...",500,484,gold)
        else:
            centered(f"Your score    {game.score} / 100       |       Best    {game.best} / 100",500,451,gold)
            for i,(name,points,total) in enumerate(zip(("Mug","Camera","Cactus"),game.breakdown,game.scores)):
                x = 22 + 322*i
                self._rect(x, 491, 312, 95, (.22,.16,.28))
                centered(f"{name}     {total}/100",x+156,505)
                centered(f"Position  {points[0]}/60      Angle  {points[1]}/40",x+156,536,muted,True)
                self._rect(x+21, 564, 270, 5, (.36,.28,.40))
                self._rect(x+21, 564, 270*total/100, 5, (.98,.74,.36))
            centered("Your score is the average of the three object scores.",500,602,muted,True)
        centered("TAB   Enlarge original          SPACE   Next round          ESC   Exit",500,654,gold)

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

        navy = (0.14, 0.102, 0.195)
        names = {"cube-1":"Mug", "sphere-1":"Camera", "pyramid-1":"Cactus"}
        game = self.game
        if game.phase == "result" and not game.compare:
            self._results(game, camera_status, navy)
            glPopMatrix()
            glMatrixMode(GL_PROJECTION)
            glPopMatrix()
            glMatrixMode(GL_MODELVIEW)
            glPopAttrib()
            return
        self._rect(10, 8, 206, 207 if game.phase == "free" else 92, navy, .91)
        self._rect(792, 8, 200, 178, navy, .93)
        if camera_status == CAMERA_ON and self.preview is not None:
            glRasterPos2i(796, 156)
            glDrawPixels(192, 144, GL_BGR, GL_UNSIGNED_BYTE, self.preview[::-1].copy())
            self._text(self.gesture.upper(), 804, 161, (255,213,137) if self.gesture=="show hand" else (113,255,182))
        else:
            self._text("Starting..." if camera_status == CAMERA_ON else "C   Start camera", 817, 82)
        self._rect(0, height-74, width, 74, navy, .94)
        gold = (255, 213, 137)
        self._rect(235, 8, 530, 95, navy, .94)
        def center(text, y, tint=WHITE, small=False):
            _, w, _ = self._texture(text, tint, small)
            self._text(text, (width-w)/2, y, tint, small)

        center(f"LAKESIDE MEMORY     /     ROUND {game.round:02d}     /     BEST {game.best}", 20, gold, True)
        if game.phase == "ready":
            title = "Lakeside Memory"
            subtitle = "Match the scene from memory"
            action = "Click Start Game or press Space"
        elif game.phase == "shuffle":
            title = "Shuffling..."
            subtitle = "Get ready to put the objects back."
            action = "Wait for the objects to settle"
        elif game.phase == "study":
            left = max(0, game.deadline-time.monotonic())
            title = f"Memorize the scene     {ceil(left)}"
            subtitle = "Remember where each object is and which way it leans."
            action = "Watch the colors, positions and angles"
            self._rect(235,99,530*left/game.seconds,4,(1,.72,.32))
        elif game.phase == "result":
            title = ("Reference" if game.compare else "Your scene") + f"     {game.score} / 100"
            subtitle = "     ".join(f"{n}  {v}%" for n,v in zip(("Mug","Camera","Cactus"),game.scores))
            action = "TAB   Back to comparison             SPACE   Next round"
        elif game.phase == "play":
            title = "Match the original positions and angles"
            subtitle = "Point to select. Pinch to drag. Release to drop. Slide a fist to turn."
            action = "Mouse drag or arrows to move     A / D or wheel to turn     ENTER   Check"
        else:
            title, subtitle, action = "Free play", "Pinch to drag, fist to rotate, spread to resize.", "SPACE   Start memory game"
        if game.phase == "play" and game.fist is not None:
            subtitle = {
                "twist": "Twist your fist to turn. Open your hand to finish.",
                "slide": "Slide left for anticlockwise, right for clockwise.",
            }.get(game.turn_mode, "Twist or slide your fist. Open your hand to finish.")
        center(title, 43)
        center(subtitle, 73, (255,218,188), True)
        center(action, 640, gold)
        center("1   Mug       2   Camera       3   Cactus         /         F   Free play       C   Webcam       H   Help       Esc   Exit", 673, WHITE, True)

        # privacy badge (top left)
        text = CAMERA_TEXT[camera_status].split(" - ")[0]
        _, tw, th = self._texture(text, WHITE, True)
        color = BADGE_COLORS.get(camera_status, UNAVAILABLE_COLOR)
        self._rect(12, 10, tw + 36, th + 12, color, 0.85)
        self._rect(20, 10 + (th + 12) / 2 - 5, 10, 10, (1, 1, 1), 1.0)  # status dot
        self._text(text, 38, 16, small=True)

        # selection line
        label = names.get(selected_id, "Point or click to select")
        if game.phase == "play" and selected_id is not None:
            angle = game.controls.selected_object.rotation[2]
            label += f"    {(angle+180)%360-180:+.0f} deg"
        self._text(label, 20, 48, gold if game.fist is not None else (200, 220, 255))

        # sensitivity sliders
        self._text("Sensitivity" if game.phase == "free" else "T   Reset scene", 20, 77, WHITE, small=True)
        for slider in (panel.sliders if game.phase == "free" else ()):
            self._text(f"{slider.name} x{slider.value:.2f}", slider.x, slider.y - 18, (200, 200, 210), small=True)
            self._rect(slider.x, slider.y, slider.width, slider.height, (0.25, 0.27, 0.35), 0.9)
            self._rect(slider.x, slider.y, slider.width * slider.fraction, slider.height, (0.3, 0.6, 1.0), 0.95)
            knob_x = slider.x + slider.width * slider.fraction
            self._rect(knob_x - 4, slider.y - 4, 8, slider.height + 8, (1, 1, 1), 1.0)

        # feedback message (bottom centre)
        if message and game.phase == "free":
            msg_text, status = message
            for key, name in names.items():
                msg_text = msg_text.replace(key, name)
            _, mw, mh = self._texture(msg_text, WHITE, False)
            x = (width - mw) / 2
            self._rect(x - 12, height - 113, mw + 24, mh + 14, (0.05, 0.06, 0.10), 0.85)
            self._text(msg_text, x, height - 106, STATUS_COLORS.get(status, WHITE))

        # help panel (bottom left)
        if show_help:
            lines = HELP_LINES if game.phase == "free" else (
                "Keep your whole hand in view. Green lines mean tracking is active.",
                "Aim your index finger at an object until its base glows yellow.",
                "Pinch thumb and index finger, move your hand, then release.",
                "Twist your fist or slide it left to turn anticlockwise. A also turns left.",
                "Use R to reset one object or T to reset all.",
                "Position earns 60 points and tilt earns 40 per object.",
                "Enter compares both scenes. Tab enlarges the original.",
            )
            top = height - 85 - 22 * len(lines)
            self._rect(12, top - 8, 560, 22 * len(lines) + 14, (0.05, 0.06, 0.10), 0.75)
            for i, line in enumerate(lines):
                self._text(line, 20, top + 22 * i, (220, 220, 230), small=True)


        if game.phase == "ready":
            self._rect(0, 0, width, height, (.02,.06,.12), .64)
            self._rect(204, 119, 600, 480, (.02,.04,.09), .45)
            self._rect(200, 110, 600, 480, navy)
            self._rect(200, 110, 600, 5, (1,.76,.39))
            center("L A K E S I D E    /    M E M O R Y", 140, gold)
            center("Study the scene for 5 seconds.", 178)
            center("After the shuffle, match each object's position and angle.", 204)
            self._rect(228, 243, 544, 197, (.225,.155,.26))
            center("Keep your hand in view. Green lines mean tracking is active.", 258, (159,241,213), True)
            steps = (
                ("Select", "Point with your index finger until the base turns yellow."),
                ("Move", "Pinch your thumb and index finger together and drag."),
                ("Drop", "Separate your fingers to leave the object in place."),
                ("Rotate", "Twist or slide a fist. Open your hand to finish."),
                ("Check", "Press Enter to compare both scenes and see your score."),
            )
            for i, (label, detail) in enumerate(steps):
                y = 292 + i*28
                self._text(label, 247, y, gold, small=True)
                self._text(detail, 327, y, WHITE, small=True)
            center("Left-drag to move. Right-drag, scroll or press A / D to rotate.", 454, (255,218,188), True)
            button = self.start_button
            hover = button.collidepoint(pygame.mouse.get_pos())
            self._rect(*button, (1,.87,.57) if hover else (1,.74,.35))
            center("Start Game", 506, (14,32,50))
            center("SPACE   Start       /       ESC   Exit", 558, (255,218,188), True)

        glPopMatrix()
        glMatrixMode(GL_PROJECTION)
        glPopMatrix()
        glMatrixMode(GL_MODELVIEW)
        glPopAttrib()
