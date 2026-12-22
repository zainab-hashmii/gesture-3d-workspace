"""Logical coordinates are shared by buttons, keyboard focus and hit tests."""

from math import sin, cos, radians, hypot
import pygame as pg
from pathlib import Path
from .studio_view import W, H, VIEW, INK, PANEL, WHITE, LINE, LILAC, CYAN
from .studio_game import V_TURN, NAMES, STEPS, level_at
from .camera_controller import ACTIVE, STARTING, ERROR


def duration(t):
    return f"{int(t)//60:02}:{int(t)%60:02}"


def guidance(e):
    d = hypot(e.dx, e.dy)
    way = (
        ("right" if e.dx > 0 else "left")
        if abs(e.dx) > abs(e.dy)
        else ("up" if e.dy > 0 else "down")
    )
    turn = "left" if e.turn > 0 else "right"
    return (
        "Position matched" if e.position_ok else f"Move {way}  ·  {d:.2f}",
        "Angle matched" if e.angle_ok else f"Turn {turn}  ·  {abs(e.turn):.1f}°",
    )


class Interface:
    def __init__(self, view):
        self.v, self.s = view, view.ui
        self.fonts = {}
        self.buttons = {}
        self.focus = self.press = None

    def text(self, t, x, y, size=18, color=WHITE, center=False, width=900):
        key = size, size >= 21
        if key not in self.fonts:
            path = Path("C:/Windows/Fonts") / ("segoeuib.ttf" if key[1] else "segoeui.ttf")
            self.fonts[key] = (
                pg.font.Font(str(path), size)
                if path.exists()
                else pg.font.SysFont("dejavusans", size, bold=key[1])
            )
        font = self.fonts[key]
        img = font.render(t.replace("✓", "   "), True, color)
        if "✓" in t:
            left = font.size(t.split("✓")[0])[0]
            pg.draw.lines(img, color, False, [(left, 13), (left + 5, 18), (left + 13, 6)], 3)
        if img.get_width() > width:
            img = pg.transform.smoothscale(img, (width, img.get_height()))
        self.s.blit(img, (x - img.get_width() // 2 if center else x, y))

    def box(self, r, color=PANEL, border=None):
        pg.draw.rect(self.s, color, r, border_radius=10)
        if border:
            pg.draw.rect(self.s, border, r, 2, border_radius=10)

    def tag(self, t, x, y):
        self.box((x - 72, y, 144, 29), INK)
        self.text(t, x, y + 2, 16, WHITE, True, 138)

    def button(self, key, t, x, y, w, on=False, enabled=True, h=40):
        r = pg.Rect(x, y, w, h)
        hot = r.collidepoint(self.mouse)
        fill = LILAC if on else "#493659" if hot else PANEL
        if enabled:
            self.buttons[key] = r
            if self.press == key:
                fill = WHITE
        else:
            fill = INK
        self.box(r, fill, CYAN if enabled and (hot or key == self.focus) else LINE)
        if key == self.focus:
            pg.draw.rect(self.s, WHITE, r.inflate(6, 6), 2, 10)
        self.text(
            t,
            r.centerx,
            r.centery - 13,
            18,
            INK if fill in (LILAC, WHITE) else WHITE if enabled else LINE,
            True,
            w - 14,
        )

    def hit(self, p):
        return next((k for k, r in reversed(self.buttons.items()) if r.collidepoint(p)), None)

    def draw(self, a, now):
        self.s = self.v.ui
        W, H = self.s.get_size()
        right = W - 258
        g, cam = a.g, a.cam
        p, c, i = g.phase, g.c, g.i
        self.mouse = self.v.logical(pg.mouse.get_pos())
        self.buttons = {}
        a.popover = None
        b, t = self.button, self.text
        edit = p in ("Playing", "Tutorial", "Free Play")
        self.box((0, 0, W, 58), INK)
        self.box((0, 62, 200, H - 106), INK)
        self.box((W - 270, 62, 270, H - 106), INK)
        self.box((0, H - 40, W, 40), INK)
        pg.draw.polygon(self.s, LILAC, [(15, 40), (35, 12), (55, 40)])
        pg.draw.line(self.s, LILAC, (22, 46), (49, 46), 3)
        t("GestureQuest 3D", 68, 1, 23)
        t("Move. Rotate. Match.", 69, 31, 15, LILAC)
        if p == "Playing":
            b("quit", "Quit game", W - 329, 9, 132)
        b("levels", "Level Select", 295, 9, 145, p == "Level Select")
        b("free", "Free Play", 450, 9, 130, p == "Free Play")
        b("sound", a.audio.label, 590, 9, 135, enabled=a.audio.available)
        b("undo", "Undo", 735, 9, 92, False, edit and g.history.can_undo)
        b("redo", "Redo", 837, 9, 92, False, edit and g.history.can_redo)
        if p == "Free Play":
            b("save", "Save scene", 940, 9, 134)
            b("load", "Load", 1085, 9, 95)
        b("help", "Help   H", W - 151, 9, 130)
        t("Scene objects", 18, 77, 23)
        for j, o in enumerate(c.objects):
            selected = c.selected_id == o.object_id
            b(
                o.object_id,
                ("●   " if selected else f"{j+1}    ") + NAMES[o.object_id].title(),
                16,
                120 + 49 * j,
                168,
                selected,
                edit,
            )
        t("Hand gestures", 16, 282, 21)
        t("Point + hold", 16, 324, 16)
        t("Select", 122, 324, 16)
        t("Pinch", 16, 354, 16)
        t("Move", 122, 354, 16)
        t("Fist or V", 16, 384, 16)
        t("Rotate", 122, 384, 16)
        pg.draw.line(self.s, LINE, (16, 419), (184, 419))
        t("Selection", 16, 440, 21)
        o = c.selected_object
        if o:
            t(NAMES[o.object_id].title(), 16, 482, 19, LILAC)
            t(f"X {o.position[0]:.2f}    Y {o.position[1]:.2f}", 16, 522)
            t(f"Z turn  {o.rotation[2]%360:.1f}°", 16, 554)
        if p in ("Playing", "Free Play"):
            for row, step in enumerate((15, 1)):
                for col, sign in enumerate((1, -1)):
                    angle = step * sign
                    b(f"turn:{angle}", f"{angle:+d}°", 16 + col * 88, 584 + row * 46,
                      80, enabled=o is not None and not g.i.active)
        b("reset", "Reset object", 16, 676, 168, False, edit and o is not None)
        t(cam.title, right, 76, 21, width=180 if cam.state == ACTIVE else 246)
        if a.diagram and a.cursor and a.landmarks:
            pts = [(x, y) for x, y, z in a.landmarks]
            left, top = map(min, zip(*pts))
            scale = 55 / max(0.01, max(max(x - left, y - top) for x, y in pts))
            joints = [(right + 191 + (x - left) * scale, 80 + (y - top) * scale) for x, y in pts]
            for start in (1, 5, 9, 13, 17):
                pg.draw.lines(self.s, WHITE, False, [joints[0]] + joints[start : start + 4], 2)
            for point in joints:
                pg.draw.circle(self.s, LILAC, point, 2)
        t(
            (
                ("Hand detected" if a.cursor else "No hand detected")
                if cam.state == ACTIVE
                else (
                    "Camera error  /  " + str(cam.error_kind)
                    if cam.state == ERROR
                    else cam.detail if cam.state == STARTING else "Mouse controls available"
                )
            ),
            right,
            110,
            17,
            LINE,
            width=246,
        )
        b(
            "camera",
            (
                "Stop camera"
                if cam.state in (ACTIVE, STARTING)
                else "Retry camera" if cam.state == ERROR else "Start camera"
            ),
            right,
            147,
            246,
        )
        pg.draw.line(self.s, LINE, (right, 206), (right + 246, 206))
        t(p, right, 221, 25)
        if p in ("Playing", "Paused", "Preview", "Results", "Completion"):
            t(f"{g.index+1}   /   " + g.level.title, right, 262, 19, LILAC, width=246)
            t(f"Within {g.level.distance:.2f} units and {g.level.angle}°", right, 296, 17)
            if g.index == 0:
                b(
                    "outline",
                    "Target outlines   " + ("ON" if g.outlines else "OFF"),
                    right,
                    339,
                    246,
                    g.outlines,
                    p != "Paused",
                )
            elif p == "Preview":
                t("Remember the positions", right, 339, 18, CYAN)
                t("and angles of all 3 props.", right, 369, 18, CYAN)
            else:
                t("Rebuild from memory", right, 339, 20, CYAN)
            if p != "Preview":
                t(duration(g.elapsed(now)) + "    elapsed", right, 395, 22)
            if p == "Playing":
                e = next((e for e in a.errors if e.key == c.selected_id), None)
                if e:
                    t(
                        (
                            "✓  Aligned"
                            if e.aligned and g.outlines
                            else "Placement guide" if g.outlines else "Memory mode"
                        ),
                        right,
                        449,
                        21,
                        CYAN,
                    )
                    if g.outlines:
                        for j, line in enumerate(guidance(e)):
                            t(line, right, 485 + j * 27)
                label = f"Submit ({a.live_accuracy:.2f}%)" if g.outlines else "Submit"
                b("submit", label, right, 566, 246, True, h=49)
                b("pause", "Pause", right, 626, 246)
                b("retry", "Restart round", right, 675, 246)
            elif p == "Preview" and g.index > 0:
                t("Starts automatically", right, 441, 19)
                t("No outlines or hints.", right, 481, 18)
                t("Submit when ready.", right, 511, 18)
                x = VIEW.centerx - 192
                self.box((x, 77, 384, 70), INK)
                t("Memorize the scene", VIEW.centerx, 82, 23, CYAN, True)
                track = pg.Rect(x + 18, 123, 348, 8)
                pg.draw.rect(self.s, LINE, track, border_radius=4)
                track.width = round(track.width * g.preview_fraction(now))
                pg.draw.rect(self.s, CYAN, track, border_radius=4)
            elif p == "Preview":
                t("Ready to play", right, 408, 22)
                for j, line in enumerate(
                    (
                        "Study the original layout.",
                        "Point and hold to select.",
                        "Turn a closed fist.",
                        "Open between actions.",
                        "Pass at 90% with every",
                        "object within tolerance.",
                    )
                ):
                    t(line, right, 455 + j * 27, 17)
                b("start", "Start Game", right, 645, 246, True, h=55)
            elif p in ("Results", "Completion") and a.inspect:
                b("inspect", "Return to results", right, 510, 246, True)
        else:
            for j, line in enumerate(
                (
                    "Point and hold to select",
                    "Pinch to move",
                    "Turn fist or slide V sideways",
                    "Drag with the left button",
                    "Right drag or scroll to turn",
                    "Arrows move  ·  A / D turn",
                    "Esc cancels an edit",
                )
            ):
                t(line, right, 286 + 36 * j, 17)
            if p != "Tutorial":
                b("learn", "Replay tutorial", right, 641, 246, True)
        if p in ("Playing", "Results", "Free Play", "Preview"):
            self.box((VIEW.x + 12, 76, 218, 72), INK)
            t(
                (
                    "– – –    Target"
                    if g.outlines and p in ("Playing", "Results")
                    else "Perspective  /  XY"
                ),
                VIEW.x + 25,
                82,
                17,
                CYAN,
            )
            pg.draw.line(self.s, LILAC, (VIEW.x + 25, 126), (VIEW.x + 57, 126), 4)
            t("Selected object", VIEW.x + 70, 113, 17, LILAC)
            b("zoom", "View  " + str(round(self.v.zoom * 100)) + "%", VIEW.right - 150, 78, 136)
        if i.active and i.active.kind == "turn":
            x, y = VIEW.centerx, VIEW.bottom - 49
            self.box((x - 290, y - 33, 580, 64), INK)
            angle = radians(o.rotation[2]) if o else 0
            pg.draw.circle(self.s, LINE, (x - 255, y), 19, 2)
            pg.draw.line(
                self.s, LILAC, (x - 255, y), (x - 255 - 17 * sin(angle), y - 17 * cos(angle)), 4
            )
            t(f"Z   {o.rotation[2]%360:.1f}°" if o else "Select object", x - 222, y - 15, 21)
            t(
                (
                    "Slide your V left or right."
                    if g.palm.action == V_TURN
                    else (
                        "Drag horizontally."
                        if i.active.source == "mouse"
                        else "Turn your fist in the image plane."
                    )
                ),
                x - 87,
                y - 26,
                17,
            )
            hint = g.palm.hint
            if i.active and i.active.source == "mouse":
                hint = "Release mouse to finish"
            t(hint, x - 87, y, 16, CYAN, width=366)
        if a.cursor and edit:
            if g.palm.hover and not g.palm.held:
                if g.palm.dwell:
                    pg.draw.arc(
                        self.s,
                        LILAC,
                        pg.Rect(a.cursor[0] - 18, a.cursor[1] - 18, 36, 36),
                        0,
                        6.283 * g.palm.dwell,
                        5,
                    )
                self.tag(
                    "Aim  /  " + NAMES[g.palm.hover].title(),
                    max(VIEW.left + 78, min(VIEW.right - 78, a.cursor[0])),
                    max(160, a.cursor[1] - 48),
                )
            pg.draw.circle(self.s, INK, a.cursor, 11, 5)
            pg.draw.circle(self.s, CYAN if g.palm.held else WHITE, a.cursor, 10, 3)
        t(
            g.notice
            or (
                NAMES.get(c.selected_id, "No object").title()
                + "   /   "
                + g.palm.status
                + ("    ·    " + g.palm.hint if a.cursor else "")
            ),
            20,
            H - 34,
            18,
            width=750,
        )
        t("Tab   Focus         H   Help         Esc   Cancel", W - 426, H - 34, 17)
        if (
            a.dialog
            or p in ("Welcome", "Level Select", "Paused")
            or p in ("Results", "Completion")
            and not a.inspect
        ):
            self.modal(a, now)
        elif p == "Tutorial":
            self.tour(a, now)

    def modal(self, a, now):
        g = a.g
        p = a.dialog or g.phase
        self.buttons.clear()
        shade = pg.Surface(self.s.get_size(), pg.SRCALPHA)
        shade.fill((12, 6, 20, 143))
        self.s.blit(shade, (0, 0))
        cx, cy = self.s.get_rect().center
        if p in ("Results", "Completion") and g.won_at is not None:
            self.confetti(cx, cy, (now - g.won_at) / g.CELEBRATION_SECONDS)
        if p == "Help":
            self.help_book(a, cx, cy)
            return
        if p == "Quit":
            self.box((cx - 355, cy - 132, 710, 264), INK, LINE)
            self.text("Quit GestureQuest 3D?", cx, cy - 104, 29, WHITE, True)
            message = (
                "Your current attempt will end. Completed level progress will be kept."
                if a.quit_saved
                else "Progress could not be saved. Check folder access and retry."
            )
            self.text(message, cx, cy - 37, 18, WHITE, True, 662)
            self.button("keep", "Keep playing", cx - 276, cy + 43, 264, True, h=49)
            self.button(
                "exit",
                "Quit game" if a.quit_saved else "Retry save and quit",
                cx + 12,
                cy + 43,
                264,
                h=49,
            )
            return
        if p == "Paused":
            self.box((cx - 208, cy - 194, 416, 388), INK, LINE)
            self.text("GestureQuest 3D", cx, cy - 175, 16, LILAC, True)
            self.text("Round paused", cx, cy - 145, 28, WHITE, True)
            self.button("pause", "Resume", cx - 176, cy - 85, 352, True, h=51)
            self.button("retry", "Restart round", cx - 176, cy - 20, 352)
            self.button("levels", "Level Select", cx - 176, cy + 32, 352)
            self.button("help", "Help", cx - 176, cy + 94, 352, h=36)
            self.button("quit", "Quit game", cx - 176, cy + 142, 352, h=36)
            return
        if p in ("Consent", "Camera error"):
            ask = p == "Consent"
            title = "Allow camera access?" if ask else a.cam.title
            self.box((cx - 321, cy - 155, 642, 310), INK, LINE)
            self.text(title, cx, cy - 132, 28, WHITE, True, 600)
            if ask:
                lines = (
                    "GestureQuest 3D uses your camera to detect hand gestures.",
                    "Video is processed locally and is not recorded or uploaded.",
                )
            elif a.cam.error_kind in ("open", "no_frames", "lost"):
                lines = (
                    "Check your device and close other camera apps.",
                    "Windows Settings > Privacy & security > Camera",
                    "Check Camera access and Let desktop apps access your camera.",
                )
            else:
                lines = (
                    a.cam.detail[:68],
                    a.cam.detail[68:136],
                    "Check the local hand model and tracking dependencies.",
                )
            for n, msg in enumerate(lines):
                self.text(msg, cx, cy - 65 + 34 * n, 18, WHITE, True, 590)
            self.button(
                "deny" if ask else "close", "Not now" if ask else "Close", cx - 254, cy + 75, 235
            )
            self.button(
                "allow" if ask else "retry_camera",
                "Allow camera" if ask else "Retry",
                cx + 12,
                cy + 75,
                242,
                True,
            )
            return
        self.box((cx - 358, cy - 265, 716, 532), INK, LINE)

        def line(t, y, size=19, color=WHITE):
            self.text(t, cx, cy - 384 + y, size, color, True, 674)

        def action(k, t, y, primary=False, enabled=True):
            self.button(k, t, cx - 230, cy - 384 + y, 460, primary, enabled, 45)

        if p != "Welcome":
            line("GestureQuest 3D", 144, 16, LILAC)
        if p in ("Results", "Completion"):
            r = g.result
            heading = "Level complete" if r.passed else "Your result"
            line(f"{heading}    /    {r.accuracy:.2f}%", 178, 32)
            line(f"Position {r.position:.1f}%     /     Rotation {r.rotation:.1f}%     /     {r.seconds:.1f} s", 233)
            mode = "Guided" if r.assisted else "Memory"
            line(f"Level {g.index + 1}    /    {mode}    /    " +
                 ("Passed" if r.passed else "Keep practising or move on"), 267, 17, LILAC)
            for j, e in enumerate(r.errors):
                line(
                    NAMES[e.key].title() + "    /    "
                    + ("\u2713 Aligned" if e.aligned else "    /    ".join(guidance(e))),
                    310 + 36 * j, 18,
                )
            action("continue", "Next Level", 440, True)
            self.button("retry", "Try Again", cx - 230, cy + 116, 222)
            self.button("levels", "Level Select", cx + 8, cy + 116, 222)
            action("inspect", "Inspect scene", 559)
        elif p == "Welcome":
            line("Welcome to GestureQuest 3D", 195, 36)
            line("Move. Rotate. Match.", 248, 21, LILAC)
            line("Rebuild a still life with your hands or mouse.", 280)
            line("Guided practice followed by memory challenges", 320, 18, CYAN)
            action("learn", "Learn gestures", 405, True)
            action("levels", "Use mouse instead", 463)
            action("free", "Free Play", 521)
            action("sound", a.audio.label, 579, enabled=a.audio.available)
        elif p == "Level Select":
            line("Choose a level", 174, 28)
            first = g.page * g.PAGE_SIZE
            for row in range(g.PAGE_SIZE):
                j = first + row
                if j > g.reached + 1:
                    break
                ok = j <= g.reached
                title = f"{j+1}   {level_at(j).title}"
                action(str(j), title if ok else title + "   /   Locked", 222 + row * 71, j == g.reached, ok)
                line(a.records(j) if ok else f"Submit Level {j} to unlock", 267 + row * 71, 15, LILAC)
            if g.reached >= g.PAGE_SIZE:
                self.button("older", "Previous", cx - 230, cy + 128, 222, enabled=g.page > 0)
                self.button("newer", "More levels", cx + 8, cy + 128, 222,
                            enabled=first + g.PAGE_SIZE <= g.reached)
            for j, (key, title) in enumerate((("free", "Free Play"), ("learn", "Replay tutorial"), ("confirm", "Reset progress"))):
                self.button(key, title, cx - 309 + j * 210, cy + 188, 198)
        elif p == "Reset":
            line("Erase level progress and best results?", 236, 26)
            action("close", "Keep progress", 355, True)
            action("erase", "Erase local progress", 416)

    def confetti(self, cx, cy, t):
        """Two deterministic sprays on the HUD. No simulation or per-frame allocation of surfaces."""
        if not 0 <= t < 1:
            return
        colors = (LILAC, "#ffd66e", WHITE)
        for n in range(96):
            age = (t - 0.002 * (n % 71)) / 0.85
            if not 0 < age < 1:
                continue
            side = 1 if n % 2 else -1
            x = cx + side * (364 + (85 + n * 37 % 320) * age + 12 * sin(n + age * 8))
            y = cy + 116 - (1030 + n * 53 % 860) * age + 1630 * age * age
            radius = (3 + n % 4) * min(1, age * 10, (1 - age) * 5)
            if radius < 1:
                continue
            color = colors[n % 3]
            if n % 4 == 0:
                pg.draw.polygon(
                    self.s,
                    color,
                    [
                        (x, y - radius * 1.6),
                        (x + radius * 0.3, y - radius * 0.3),
                        (x + radius, y),
                        (x + radius * 0.3, y + radius * 0.3),
                        (x, y + radius * 1.6),
                        (x - radius * 0.3, y + radius * 0.3),
                        (x - radius, y),
                        (x - radius * 0.3, y - radius * 0.3),
                    ],
                )
            else:
                dx, dy = radius * cos(n + age * 5), radius * sin(n + age * 5)
                pg.draw.line(self.s, color, (x - dx, y - dy), (x + dx, y + dy), 3)

    def tour(self, a, now):
        j = a.g.step
        key = ("camera", None, None, None, None, None, "undo")[j]
        hole = (
            self.buttons[key]
            if key in self.buttons
            else pg.Rect(VIEW.x + 12, 312, VIEW.w - 24, VIEW.h - 268)
        )
        shade = pg.Surface(self.s.get_size(), pg.SRCALPHA)
        shade.fill((10, 6, 17, 138))
        shade.fill((0, 0, 0, 0), hole.inflate(10, 10))
        self.s.blit(shade, (0, 0))
        pg.draw.rect(self.s, CYAN, hole.inflate(10, 10), 3, 10)
        x = VIEW.right - 675 if j == 0 else VIEW.centerx - 320
        y = 110 if j == 0 else 80
        self.box((x, y, 640, 201), INK, LILAC)
        a.popover = pg.Rect(x, y, 640, 201)
        allowed = {
            "sound",
            "camera",
            "help",
            "undo",
        }
        self.buttons = {k: r for k, r in self.buttons.items() if k in allowed}
        if j == 0:
            tip = hole.midleft
            edge = (x + 640, tip[1])
        elif j == 6 and key in self.buttons:
            tip = hole.midbottom
            edge = (min(x + 630, tip[0]), y)
        else:
            tip = hole.midtop
            edge = (tip[0], y + 201)
        pg.draw.line(self.s, CYAN, edge, tip, 3)
        self.text(f"GestureQuest 3D    /    Step {j+1} of 7", x + 22, y + 15, 21, LILAC)
        self.text(STEPS[j], x + 22, y + 58, 18, width=510)
        self.text(
            (
                "✓  Action detected"
                if a.success
                else (
                    "Or use Next to continue.",
                    "Mouse alternative: click the mug.",
                    "Mouse alternative: left drag.",
                    "Release the left button.",
                    "Touchpad: hold Shift and drag the mug sideways.",
                    "Release the drag, then let go of Shift.",
                    "Ctrl + Z to undo. Level 1: match all three outlines.",
                )[j]
            ),
            x + 22,
            y + 97,
            17,
            CYAN,
        )
        self.hand(x + 570, y + 78, (3, 0, 1, 3, 2, 3, 3)[j], pg.time.get_ticks() / 1000)
        finish = "Return to game" if a.saved_game else "Start Level 1"
        for n, (k, t) in enumerate(
            (("back", "Back"), ("skip", "Skip tutorial"), ("next", finish if j == 6 else "Next"))
        ):
            self.button(k, t, x + 21 + n * 202, y + 143, 190, n == 2, n != 0 or j > 0)

    def hand(self, x, y, kind, time):
        """Local finger segments, flexed for point, pinch, fist or open."""
        wave = sin(time * 2.6)
        tilt = 0.48 * wave if kind == 2 else 0
        if kind == 1:
            x += round(12 * wave)

        def point(u, v):
            return round(x + u * cos(tilt) - v * sin(tilt)), round(
                y + u * sin(tilt) + v * cos(tilt)
            )

        def bone(a, b):
            pg.draw.line(self.s, LILAC, point(*a), point(*b), 8)
            pg.draw.circle(self.s, WHITE, point(*b), 4)

        pg.draw.polygon(
            self.s,
            "#725496",
            [point(*p) for p in ((-21, -7), (22, -7), (20, 18), (9, 28), (-10, 28), (-22, 13))],
        )
        for n in range(4):
            u = -17 + n * 12
            bent = kind == 2 or (kind == 0 and n > 0)
            joint = (u, -19 if bent else -29)
            end = (u, 0) if bent else (u * 1.4, -48 + abs(1 - n) * 5)
            if kind == 1 and n == 0:
                end = (-30, -21)
            bone((u, -6), joint)
            bone(joint, end)
        thumb = (8, 8) if kind == 2 else (-30, -21) if kind == 1 else (-39, -3)
        bone((-17, 16), (-26, 6))
        bone((-26, 6), thumb)

    def help_book(self, a, cx, cy):
        now = pg.time.get_ticks() / 1000
        self.box((cx - 461, cy - 324, 922, 648), INK, LINE)
        self.text("GestureQuest 3D guide", cx - 427, cy - 302, 28)
        self.text("←  →   Switch page", cx + 227, cy - 291, 16, LINE)
        for j, label in enumerate(("Hand gestures", "Mouse & keyboard", "How to play")):
            self.button("page" + str(j), label, cx - 428 + 290 * j, cy - 243, 274, j == a.help_page)
        if a.help_page == 0:
            cards = (
                ("Select", "Point at a prop and", "hold until selected."),
                ("Move", "Pinch and move your hand,", "then release."),
                ("Rotate", "Turn a closed fist in the", "image plane, then open."),
            )
            for j, (title, first, second) in enumerate(cards):
                x = cx + 290 * (j - 1)
                self.box((x - 137, cy - 177, 274, 256), PANEL)
                self.text(title, x, cy - 163, 22, LILAC, True)
                self.hand(x - 42, cy - 66, j, now)
                wave = sin(now * 2.6)
                px = x + 61 + (12 * wave if j == 1 else 0)
                angle = 0.48 * wave if j == 2 else 0

                def pos(u, v):
                    return (
                        px + u * cos(angle) - v * sin(angle),
                        cy - 70 + u * sin(angle) + v * cos(angle),
                    )

                pg.draw.polygon(
                    self.s,
                    "#ffb963",
                    [pos(-21, -9), pos(1, -27), pos(21, -8), pos(21, 18), pos(-21, 18)],
                )
                pg.draw.line(self.s, INK, pos(-7, 18), pos(-7, 0), 8)
                pg.draw.circle(self.s, INK, pos(9, -5), 4)
                if j == 0:
                    pg.draw.arc(
                        self.s, CYAN, (px - 33, cy - 105, 67, 67), 0, 6.28 * min(1, (now % 1.5)), 4
                    )
                self.text(first, x, cy - 6, 17, WHITE, True)
                self.text(second, x, cy + 19, 17, WHITE, True)
            self.text("Tracking tips", cx - 420, cy + 97, 21, CYAN)
            for j, msg in enumerate(
                (
                    "Keep your whole hand in good light. Separate your index finger clearly when pointing.",
                    "Open between actions. For another Z turn, show a two-finger V and slide it sideways.",
                    "No hand detected means tracking lost your hand. Recenter it or stop and restart with C.",
                )
            ):
                self.text(msg, cx - 420, cy + 134 + j * 29, 17, width=840)
        elif a.help_page == 1:
            rows = (
                ("Select an object", "Click a prop or press 1 / 2 / 3"),
                ("Move in XY", "Left drag or arrow keys"),
                ("Rotate", "Tap ±15° or ±1° under Selection, or Shift + drag"),
                ("Undo / redo", "Ctrl + Z   /   Ctrl + Y"),
                ("Reset selected / all", "R   /   T"),
                ("Cancel edit / pause", "Esc"),
                ("Camera / change device", "C   /   K"),
                ("Fullscreen / Help", "F11   /   H"),
                ("Focus / activate", "Tab or Shift + Tab   /   Enter or Space"),
            )
            for j, (name, keys) in enumerate(rows):
                y = cy - 173 + j * 44
                self.box((cx - 425, y, 850, 40), PANEL)
                self.text(name, cx - 404, y + 6, 18, LILAC)
                self.text(keys, cx - 73, y + 6, 18)
        else:
            for j, msg in enumerate(
                (
                    "Learn the gestures or use the mouse.",
                    "Level 1: match each outline and angle.",
                    "Memorize the scene before the line runs out.",
                    "Rebuild it from memory without outlines or hints.",
                    "Adjust your placement, then choose Submit when ready.",
                    "Each new memory level gives you less time to study.",
                )
            ):
                y = cy - 170 + j * 50
                pg.draw.circle(self.s, LILAC, (cx - 390, y + 13), 17)
                self.text(str(j + 1), cx - 390, y + 1, 17, INK, True)
                self.text(msg, cx - 350, y, 19)
            for j, msg in enumerate(
                (
                    "Position and angle count equally. Pass at 90% with every prop within tolerance.",
                    "Elapsed time is separate. Help and Pause stop the timer.",
                    "Showing outlines during play records an assisted result, even if you hide them later.",
                )
            ):
                self.text(msg, cx - 406, cy + 141 + j * 28, 17, CYAN if j == 0 else WHITE)
        self.button("learn", "Replay tutorial", cx - 422, cy + 249, 241)
        self.button("close", "Close   Esc", cx + 203, cy + 249, 220, True)
