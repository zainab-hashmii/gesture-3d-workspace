"""Launch GestureQuest 3D."""

import argparse
from math import hypot
from pathlib import Path
import time

import pygame as pg
from OpenGL.GL import glReadPixels, GL_RGB, GL_UNSIGNED_BYTE

from src.camera_controller import CameraController, ACTIVE, STARTING, ERROR
from src.gesture_recognition import GestureRecognizer, Gesture
from src.hand_tracking import DEFAULT_MODEL, HandTrackingSession
from src.history import restore
from pygame._sdl2 import Window
from src.scene_io import DEFAULT_PATH, SceneFileError, load_scene, save_scene
from src.studio_game import V_TURN, Game, START, NAMES
from src.studio_ui import Interface
from src.studio_audio import StudioAudio
from src.studio_view import View, VIEW, W, H


def parse_args(argv=None):
    p = argparse.ArgumentParser(description="GestureQuest 3D")
    p.add_argument("--camera", type=int, default=0)
    p.add_argument("--backend", choices=("auto", "dshow", "msmf", "any"), default="auto")
    for flag in ("no-camera", "no-preview", "no-download", "no-audio"):
        p.add_argument("--" + flag, action="store_true")
    p.add_argument("--model", type=Path, default=DEFAULT_MODEL)
    p.add_argument("--quit-after", type=float)
    return p.parse_args(argv)


class Studio:
    def __init__(self, args, game=None, size=None):
        pg.init()
        pg.display.gl_set_attribute(pg.GL_DEPTH_SIZE, 24)
        dw, dh = pg.display.get_desktop_sizes()[0]
        k = min(1, dw / W, (dh - 82) / H)
        pg.display.set_mode(
            size or (round(W * k), round(H * k)), pg.DOUBLEBUF | pg.OPENGL | pg.RESIZABLE
        )
        pg.display.set_caption("GestureQuest 3D")
        self.window = Window.from_display_module()
        self.fullscreen = False
        self.consent = False
        self.pending_index = None
        self.resume_after_dialog = False
        self.focused = True
        if size is None:
            self.window.maximize()
            pg.event.pump()
        self.v = View()
        self.ui = Interface(self.v)
        self.g = game or Game()
        self.popover = self.dialog = self.cursor = self.mouse = None
        self.inspect = self.success = False
        self.help_page = 0
        self.saved_game = None
        self.landmarks = None
        self.diagram = not args.no_preview
        self.last = self.frames = 0
        self.running = True
        self.shot = None
        self.no_camera = args.no_camera

        def session(index, backend, progress):
            recognizer = GestureRecognizer(
                stable_frames=3, pinch_enter=0.38, pinch_exit=0.66, screen_pinch=True
            )
            return HandTrackingSession(
                index,
                args.model,
                recognizer,
                backend=backend,
                download=not args.no_download,
                progress=progress,
            )

        self.cam = CameraController(session, index=args.camera, backend=args.backend)
        self.cam.preview_enabled = False
        self.audio = StudioAudio(enabled=not args.no_audio)

    def toggle_screen(self, now):
        self.cancel(now)
        if self.fullscreen:
            self.window.set_windowed()
            if self.window.size != self.previous_size:
                self.window.size = self.previous_size
        else:
            self.previous_size = self.window.size
            self.window.set_fullscreen(desktop=True)
        self.fullscreen = not self.fullscreen
        pg.event.pump()
        self.v.resize()
        self.ui.buttons.clear()
        self.ui.press = None

    def request_camera(self, now, index=None):
        if self.dialog or self.cam.state == STARTING:
            return
        if not self.consent:
            self.pending_index = index
            self.resume_after_dialog = self.g.phase == "Playing"
            if self.resume_after_dialog:
                self.g.pause(now)
            self.dialog = "Consent"
            self.ui.focus = "deny"
            self.ui.buttons.clear()
            return
        if self.cam.state == ACTIVE:
            if index is not None:
                self.cam.retry(index)
        else:
            self.cam.start(index)

    def records(self, j):
        parts = []
        for code, title in [("A", "Assisted"), ("M", "Memory")]:
            record = self.g.best.get(str(j) + code)
            if record:
                parts.append(f"{title}  {record[0]:.1f}%  /  {record[1]:.1f} s")
        return "     ".join(parts) or "No passing score yet"

    @property
    def editable(self):
        return not self.dialog and self.g.phase in ("Playing", "Free Play", "Tutorial")

    def cancel(self, now):
        self.g.i.cancel()
        self.g.palm.lost(now)
        self.mouse = None

    def request_quit(self, now):
        if self.dialog == "Quit":
            return
        attempt = self.saved_game or self.g
        if attempt.phase not in ("Playing", "Paused"):
            self.running = False
            return
        self.before_quit = self.dialog
        self.quit_resume = self.g.phase == "Playing"
        self.mouse = self.ui.press = None
        self.g.i.end(now)
        self.g.palm.lost(now)
        if self.quit_resume:
            self.g.pause(now)
        self.quit_saved = attempt.ensure_progress_saved()
        self.dialog = "Quit"
        self.ui.buttons.clear()
        self.ui.focus = "keep"

    def quit_action(self, key, now):
        if key == "exit":
            self.quit_saved = (self.saved_game or self.g).ensure_progress_saved()
            if self.quit_saved:
                self.running = False
            else:
                self.ui.focus = "keep"
            return
        if key not in ("close", "keep"):
            return
        self.dialog = self.before_quit
        self.ui.focus = "deny" if self.dialog == "Consent" else None
        self.ui.buttons.clear()
        self.mouse = self.ui.press = None
        self.g.palm.lost(now)
        self.ignore_frames_before = time.monotonic_ns() // 1_000_000
        if self.quit_resume:
            self.g.pause(now)

    def act(self, k, now):
        if k == "sound":
            self.audio.toggle()
            return
        if self.dialog == "Quit":
            self.quit_action(k, now)
            return
        if k == "quit":
            self.request_quit(now)
            return
        g = self.g
        if self.dialog == "Consent" and k not in ("allow", "deny", "close"):
            return
        if not k:
            return
        g.notice = ""
        if g.i.active:
            if k not in (
                "pause",
                "camera",
                "help",
                "levels",
                "free",
                "retry",
                "next",
                "skip",
                "back",
            ):
                return
            g.i.end(now)
            self.mouse = None
        g.palm.lost(now)
        if k.isdigit() or k in ("levels", "learn", "free", "skip", "retry", "continue", "next", "back"):
            self.success = self.inspect = False
            self.frames = 0
            self.dialog = None
        if k in ("allow", "deny", "close") and self.dialog == "Consent":
            self.dialog = None
            if self.resume_after_dialog and self.focused:
                g.pause(now)
            self.resume_after_dialog = False
            if k == "allow":
                self.consent = True
                self.request_camera(now, self.pending_index)
            self.pending_index = None
        elif k in ("levels", "skip"):
            g.menu()
        elif k == "free":
            g.phase = "Free Play"
            g.setup(START)
        elif k == "learn":
            if g.phase in ("Playing", "Paused", "Free Play", "Preview", "Results", "Completion"):
                if g.phase == "Playing":
                    g.pause(now)
                self.saved_game = g
                self.g = g = Game(g.path)
            g.tutorial()
            if not self.no_camera and self.cam.state == "off":
                self.request_camera(now)
        elif k == "next":
            g.next_step()
            if g.phase == "Level Select" and not self.saved_game:
                g.preview(0)
                g.start(now)
        elif k == "back":
            g.step = max(0, g.step - 1)
        elif k.startswith("page"):
            self.help_page = int(k[-1])
            self.ui.focus = k
            return
        elif k == "help":
            self.help_page = 0
            self.resume_after_dialog = g.phase == "Playing"
            if self.resume_after_dialog:
                g.pause(now)
            self.dialog = "Help"
        elif k in ("close", "retry_camera"):
            camera_error = self.dialog in ("Camera error", "Help")
            self.dialog = None
            if camera_error:
                if self.resume_after_dialog and self.focused:
                    g.pause(now)
                self.resume_after_dialog = False
                if k == "retry_camera":
                    self.request_camera(now)
        elif k == "confirm":
            self.dialog = "Reset"
        elif k == "erase":
            g.best.clear()
            g.reached = g.page = 0
            g.rounds.clear()
            g.save()
            self.dialog = None
        elif k in ("older", "newer"):
            g.page = max(0, min(g.reached // g.PAGE_SIZE, g.page + (1 if k == "newer" else -1)))
        elif k.isdigit():
            g.preview(int(k))
        elif k == "start":
            g.start(now)
        elif k == "retry":
            g.preview(g.index)
        elif k == "submit":
            result = g.submit(now)
            if result and result.passed:
                self.audio.celebrate(g.index)
        elif k == "continue" and g.phase == "Results" and g.result:
            g.preview(g.index + 1)
        elif k == "inspect":
            self.inspect = not self.inspect
        elif k == "pause":
            g.pause(now)
        elif k == "outline":
            g.toggle()
        elif k == "camera":
            if self.cam.state in (ACTIVE, STARTING):
                self.cam.stop()
            else:
                self.request_camera(now)
            self.cursor = None
        elif k == "zoom":
            self.v.zoom = 1 if self.v.zoom != 1 else 0.9
            self.v.prepare()
        elif self.editable:
            if k in NAMES:
                g.c.select(k)
            elif k.startswith("turn:"):
                degrees = int(k.split(":")[1])
                g.i.scroll_turn(1, now, degrees=degrees)
            elif k == "undo":
                if g.history.undo() and g.step == 6:
                    self.success = True
            elif k == "redo":
                g.history.redo()
            elif k == "reset":
                g.history.record("Reset", g.c.reset_selected, now=now)
            elif k in ("save", "load") and g.phase == "Free Play":
                try:
                    if k == "save":
                        save_scene(g.c)
                        g.notice = "Scene saved"
                    else:
                        data = load_scene(DEFAULT_PATH, g.c)
                        g.history.record("Load", lambda: restore(g.c, data), now=now)
                        g.notice = "Scene loaded"
                except (OSError, SceneFileError) as exc:
                    g.notice = str(exc)
        if self.saved_game and g.phase == "Level Select":
            self.g, self.saved_game = self.saved_game, None
            if self.resume_after_dialog and self.g.phase == "Paused" and self.focused:
                self.g.pause(now)
            self.resume_after_dialog = False
        self.ui.focus = "deny" if self.dialog == "Consent" else None
        if not self.dialog and g.phase == "Results" and g.result and not self.inspect:
            self.ui.focus = "continue"
        self.ui.buttons.clear()

    def key(self, e, now):
        k = pg.key.name(e.key)
        g, u = self.g, self.ui
        ctrl = e.mod & pg.KMOD_CTRL
        if k == "m" and not ctrl:
            if not getattr(e, "repeat", False):
                self.audio.toggle()
            return
        if k == "f11":
            self.toggle_screen(now)
            return
        if k == "escape":
            if self.dialog:
                self.act("close", now)
            elif g.i.active:
                self.cancel(now)
            elif g.phase in ("Playing", "Paused"):
                self.act("pause", now)
            elif g.phase == "Tutorial":
                self.act("skip", now)
            return
        if self.dialog == "Help" and k in ("left", "right"):
            self.act("page" + str((self.help_page + (1 if k == "right" else -1)) % 3), now)
            return
        if k == "tab" and u.buttons:
            keys = list(u.buttons)
            step = -1 if e.mod & pg.KMOD_SHIFT else 1
            u.focus = keys[(keys.index(u.focus) + step) % len(keys)] if u.focus in keys else keys[0]
            return
        if k in ("return", "space"):
            if u.focus in u.buttons:
                self.act(u.focus, now)
            return
        if k == "f12":
            self.shot = Path("screenshots") / f"gesturequest-{time.time_ns()}.png"
        if self.dialog or (g.phase == "Paused" and k != "h"):
            return
        if k == "h":
            self.act("help", now)
        elif k == "c" and not ctrl:
            self.act("camera", now)
        elif k == "i":
            self.diagram = not self.diagram
        elif k == "k":
            self.cancel(now)
            self.request_camera(now, (self.cam.index + 1) % 4)
        elif self.editable:
            shortcuts = {
                "r": "reset",
                "f": "free",
            }
            if ctrl:
                shortcuts = {
                    "s": "save",
                    "o": "load",
                    "z": "redo" if e.mod & pg.KMOD_SHIFT else "undo",
                    "y": "redo",
                }
            if k in shortcuts:
                if shortcuts[k] in u.buttons:
                    self.act(shortcuts[k], now)
            elif not ctrl and not g.i.active:
                if k == "t":
                    g.history.record("Reset all", g.c.reset_all, now=now)
                elif k in ("1", "2", "3") and int(k) <= len(g.c.objects):
                    self.act(g.c.objects[int(k) - 1].object_id, now)
                elif k in ("up", "down", "left", "right", "a", "d") or (
                    g.phase == "Free Play" and k in ("w", "s", "q", "e", "+", "=", "-", "t")
                ):
                    g.i.key(k, now, challenge=g.phase != "Free Play")

    def event(self, e, now):
        g, u = self.g, self.ui
        if e.type in (pg.QUIT, pg.WINDOWCLOSE):
            self.request_quit(now)
        elif e.type == pg.WINDOWFOCUSGAINED:
            self.focused = True
        elif e.type == pg.WINDOWFOCUSLOST:
            self.focused = False
            self.cancel(now)
            u.press = None
            if g.phase == "Playing":
                self.act("pause", now)
        elif e.type in (pg.VIDEORESIZE, pg.WINDOWSIZECHANGED):
            self.cancel(now)
            self.v.resize()
            u.press = None
            u.buttons.clear()
        elif e.type == pg.KEYDOWN:
            self.key(e, now)
        elif e.type == pg.MOUSEWHEEL and self.editable:
            pt = self.v.logical(pg.mouse.get_pos())
            if VIEW.collidepoint(pt) and not u.hit(pt) and g.phase != "Tutorial":
                g.i.wheel_turn(
                    self.v.pick(pt, g.c), e.y, now,
                    fine=bool(pg.key.get_mods() & pg.KMOD_SHIFT),
                )
        elif e.type in (pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP, pg.MOUSEMOTION):
            pt = self.v.logical(e.pos)
            if e.type == pg.MOUSEBUTTONDOWN:
                u.press = u.hit(pt) if e.button == 1 else None
                if (
                    not self.editable
                    or g.i.active
                    or e.button not in (1, 3)
                    or u.hit(pt)
                    or not VIEW.collidepoint(pt)
                    or self.popover
                    and self.popover.collidepoint(pt)
                ):
                    return
                key = self.v.pick(pt, g.c)
                if key:
                    g.palm.lost(now)
                    g.c.select(key)
                    if g.phase == "Tutorial" and g.step == 1:
                        self.success = True
                    self.mouse = e.button
                    if e.button == 3 or pg.key.get_mods() & pg.KMOD_SHIFT:
                        g.i.begin_turn("mouse", pt)
                    else:
                        g.i.begin_drag("mouse", pt)
            elif e.type == pg.MOUSEMOTION and self.mouse:
                if g.i.active.kind == "turn":
                    g.i.mouse_turn_to(pt)
                else:
                    anchor = g.i.active.anchor
                    gain = 700 / VIEW.height / self.v.scale
                    g.i.drag_to(tuple(b + (n - b) * gain for n, b in zip(pt, anchor)))
            elif e.type == pg.MOUSEBUTTONUP:
                if self.mouse == e.button:
                    turning = g.i.active.kind == "turn"
                    changed = g.i.end(now)
                    if changed and g.phase == "Tutorial":
                        if (not turning and g.step in (2, 3)) or (
                            turning and g.step in (4, 5)
                        ):
                            g.step = 5 if turning else 3
                            self.success = True
                    self.mouse = None
                elif e.button == 1 and u.press and u.press == u.hit(pt):
                    self.act(u.press, now)
                u.press = None

    def tracking(self, now):
        g = self.g

        def point(xy):
            return (VIEW.x + int(VIEW.w * xy[0]), VIEW.y + int(VIEW.h * xy[1]))

        if now - self.last > 0.42:
            self.frames = 0
            g.palm.lost(now)
            self.cursor = None
        previous = self.cam.state
        frames = self.cam.poll()
        if self.cam.state == ERROR and previous != ERROR and self.dialog != "Quit":
            self.cancel(now)
            self.dialog = "Camera error"
            self.resume_after_dialog = g.phase == "Playing"
            if self.resume_after_dialog:
                g.pause(now)
            self.ui.buttons.clear()
            self.ui.focus = None
        for frame in frames:
            r = frame.result
            if r.timestamp_ms <= getattr(self, "ignore_frames_before", -1):
                continue
            self.last = now
            self.landmarks = r.hand.landmarks if r.hand else None
            self.cursor = point(self.landmarks[8]) if self.landmarks else None
            if (
                not self.focused
                or not self.editable
                or self.mouse
                or self.ui.press
                or self.cam.state != ACTIVE
            ):
                self.frames = 0
                g.palm.lost(now)
                continue
            if (
                r.gesture in (Gesture.POINT, Gesture.PINCH)
                and self.cursor
                and (
                    self.ui.hit(self.cursor)
                    or self.popover
                    and self.popover.collidepoint(self.cursor)
                )
                and not g.palm.held
            ):
                g.palm.lost(now)
                continue
            tutorial = g.phase == "Tutorial"
            if tutorial and not g.palm.held:
                if r.gesture == Gesture.PINCH and g.step not in (2, 3):
                    continue
                if r.gesture in (Gesture.FIST, V_TURN) and g.step not in (4, 5):
                    continue
            g.palm.feed(r, now, lambda xy: self.v.pick(point(xy), g.c))
            if tutorial:
                active = g.i.active
                if (g.step, g.palm.event) in ((1, "selected"), (3, "dropped"), (5, "opened")):
                    self.success = True
                deliberate = (
                    g.step == 0
                    and r.gesture == Gesture.SPREAD
                    or g.step == 2
                    and active
                    and active.kind == "drag"
                    and hypot(*(g.c.selected_object.position - active.start_position)[:2]) > 0.18
                    or g.step == 4
                    and active
                    and active.kind == "turn"
                    and abs(g.palm.filtered) > 6
                )
                self.frames = self.frames + 1 if deliberate else 0
                if self.frames >= 3:
                    if g.step in (2, 4):
                        # Continue the same transaction into the release lesson.
                        g.step += 1
                        self.frames = 0
                        self.success = False
                    else:
                        self.success = True
        if self.cam.state != ACTIVE:
            self.cursor = None
            g.palm.lost(now)

    def draw(self, now):
        g = self.g
        if g.phase == "Preview" and g.index > 0:
            g.advance_preview(now)
            if g.phase == "Playing":
                self.ui.press = self.ui.focus = None
                if self.dialog or not self.focused:
                    g.pause(now)
        self.audio.update(g.phase)
        self.errors = ()
        targets = []
        if g.phase == "Playing":
            current = g.update(now)
            self.live_accuracy = current.accuracy
        elif g.phase in ("Results", "Completion"):
            current = g.result
        else:
            current = None
        if current:
            self.errors = current.errors
            if g.outlines:
                targets = [(NAMES[p.key].title(), p.model()) for p in g.level.poses]
        self.v.scene(g.c, targets, {e.key for e in self.errors if e.aligned}, self.ui.tag)
        self.ui.draw(self, now)
        self.v.present()
        if self.shot:
            self.shot.parent.mkdir(exist_ok=True)
            size = pg.display.get_window_size()
            rgb = glReadPixels(0, 0, *size, GL_RGB, GL_UNSIGNED_BYTE)
            pg.image.save(pg.image.fromstring(rgb, size, "RGB", True), self.shot)
            self.shot = None
        pg.display.flip()

    def close(self):
        try:
            self.cam.shutdown()
        finally:
            # Destroying the display releases its OpenGL context and display lists.
            pg.quit()


def main(argv=None):
    args = parse_args(argv)
    app = Studio(args)
    clock = pg.time.Clock()
    start = time.monotonic()
    try:
        while app.running:
            now = time.monotonic()
            for e in pg.event.get():
                app.event(e, now)
                if not app.running:
                    break
            if not app.running:
                break
            app.tracking(now)
            app.draw(now)
            if args.quit_after and now - start >= args.quit_after:
                break
            clock.tick(60)
    finally:
        app.close()


if __name__ == "__main__":
    main()
