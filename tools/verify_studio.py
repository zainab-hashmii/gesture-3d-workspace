"""Exercise real OpenGL and mouse controls without touching player progress."""

import sys
import time
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pygame as pg
from unittest.mock import Mock
from src.camera_controller import ACTIVE, CameraFrame
from src.gesture_recognition import Gesture, GestureRecognizer, Hand
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tests"))
from test_hand_tracking import pose
from OpenGL.GLU import gluProject
from src.studio_view import VIEW
from demo_gesture_workspace import Studio, Game, parse_args


def verify():
    with tempfile.TemporaryDirectory() as temp:
        g = Game(Path(temp) / "qa.json")
        a = Studio(parse_args(["--no-camera"]), g, (1366, 768))

        def draw(name=None):
            pg.event.pump()
            if name:
                a.shot = Path("screenshots") / ("studio-" + name + ".png")
            a.draw(time.monotonic())

        def mouse(kind, pos, button=1):
            xy = tuple(round(n * a.v.k + o) for n, o in zip(pos, a.v.offset))
            a.event(pg.event.Event(kind, pos=xy, button=button), time.monotonic())

        def click(k):
            pt = a.ui.buttons[k].center
            mouse(pg.MOUSEBUTTONDOWN, pt)
            mouse(pg.MOUSEBUTTONUP, pt)
            draw()

        def center(o):
            x, y, _ = gluProject(*o.position)
            xy = a.v.logical((x, pg.display.get_window_size()[1] - y))
            assert a.v.pick(xy, g.c) == o.object_id
            return xy

        def synthetic():
            real = a.cam
            a.cam = Mock(state=ACTIVE, title="Simulated input")
            a.focused = True
            tracker = GestureRecognizer(
                stable_frames=3, pinch_enter=0.38, pinch_exit=0.66, screen_pinch=True
            )
            now = time.monotonic()

            def show(gesture, n=5, turn=0, dx=0):
                nonlocal now
                for _ in range(n):
                    now += 0.04
                    pts = np.array(
                        pose(gesture, size=0.065, turn=np.pi + np.radians(turn)).landmarks
                    )
                    if gesture == Gesture.POINT:
                        x, y = center(g.c.objects[1])
                        pts[:, :2] += [(x - VIEW.x) / VIEW.w, (y - VIEW.y) / VIEW.h] - pts[8, :2]
                    pts[:, 0] += dx
                    result = tracker.update(
                        (Hand(tuple(map(tuple, pts)), "Right"),), int(now * 1000)
                    )
                    a.cam.poll.return_value = [CameraFrame(result, None)]
                    a.tracking(now)

            try:
                show(Gesture.SPREAD)
                show(Gesture.POINT, 17)
                assert g.c.selected_id == "sphere-1"
                o = g.c.selected_object
                show(Gesture.SPREAD, 7)
                show(Gesture.PINCH)
                show(Gesture.PINCH, dx=0.07)
                assert o.position[0] > 0.5 and o.rotation[2] == 0
                show(Gesture.SPREAD, dx=0.07)
                pos = o.position.copy()
                show(Gesture.FIST)
                for angle in (15, 30, 10, -10, -30):
                    show(Gesture.FIST, turn=angle)
                    assert (pos == o.position).all()
                    assert abs((o.rotation[2] - angle + 180) % 360 - 180) < 2
                show(Gesture.SPREAD)
                assert g.history.counts() == (2, 0)
                show(Gesture.RESET)
                show(Gesture.RESET, dx=0.08)
                assert g.palm.filtered < -15 and (pos == o.position).all()
                show(Gesture.SPREAD)
                assert g.history.counts() == (3, 0)
                print("Synthetic dwell, move, fist reversal and V turn passed")
            finally:
                a.cam = real
                a.cursor = None
                a.landmarks = None
                a.cancel(now)

        try:
            assert pg.display.get_caption()[0] == "GestureQuest 3D"
            draw("welcome")
            click("learn")
            click("camera")
            assert a.dialog == "Consent" and not a.cam.worker_alive
            draw("consent")
            click("deny")
            assert not a.cam.worker_alive and a.cam.state == "off"
            click("next")
            draw("tutorial")
            for step in range(2, 7):
                click("next")
                assert a.g.step == step
                assert pg.Rect(0, 0, 1366, 768).contains(a.popover)
                assert not any(a.popover.colliderect(a.ui.buttons[k]) for k in ("camera",))
            click("back")
            click("next")
            click("next")
            assert g.phase == "Preview" and g.elapsed(time.monotonic()) == 0
            click("levels")
            click("learn")
            click("skip")
            click("0")
            for j in range(2):
                assert g.phase == "Preview"
                draw("preview" + str(j + 1))
                click("start")
                assert g.phase == "Playing"
                assert "Move" not in a.ui.buttons and "Rotate" not in a.ui.buttons
                draw("level" + str(j + 1))
                click("quit")
                assert a.dialog == "Quit" and a.ui.focus == "keep"
                assert set(a.ui.buttons) == {"keep", "exit"}
                draw("quit" + str(j + 1))
                frozen = g.elapsed(time.monotonic())
                original = g.c.selected_id
                pt = center(g.c.objects[1])
                mouse(pg.MOUSEBUTTONDOWN, pt)
                mouse(pg.MOUSEBUTTONUP, pt)
                assert g.c.selected_id == original and g.i.active is None
                assert g.elapsed(time.monotonic()) == frozen
                click("keep")
                assert g.phase == "Playing" and a.running
                a.event(pg.event.Event(pg.QUIT), time.monotonic())
                draw()
                assert a.dialog == "Quit"
                a.key(pg.event.Event(pg.KEYDOWN, key=pg.K_ESCAPE, mod=0), time.monotonic())
                draw()
                assert g.phase == "Playing" and a.running
                click("help")
                frozen = g.elapsed(time.monotonic())
                assert g.phase == "Paused"
                for tab in range(3):
                    click("page" + str(tab))
                    if j == 0:
                        draw("help" + str(tab))
                assert frozen == g.elapsed(time.monotonic())
                click("close")
                assert g.phase == "Playing"
                size = a.window.size
                for _ in range(2):
                    a.key(pg.event.Event(pg.KEYDOWN, key=pg.K_F11, mod=0), time.monotonic())
                    draw()
                    if a.fullscreen and j == 0:
                        draw("fullscreen")
                    for o in g.c.objects:
                        center(o)
                assert size == a.window.size
                mouse(pg.MOUSEBUTTONDOWN, (20, 445))
                mouse(pg.MOUSEBUTTONUP, (20, 445))
                assert g.i.active is None
                a.key(pg.event.Event(pg.KEYDOWN, key=pg.K_d, mod=0), time.monotonic())
                assert g.c.selected_object.rotation[2] != 0
                draw()
                click("undo")
                assert g.c.selected_object.rotation[2] == 0
                click("redo")
                assert g.c.selected_object.rotation[2] != 0
                click("undo")
                click("pause")
                assert g.phase == "Paused"
                if j == 0:
                    draw("paused")
                click("quit")
                click("keep")
                assert g.phase == "Paused" and a.dialog is None
                click("help")
                click("learn")
                assert a.g is not g
                click("skip")
                assert a.g is g and g.phase == "Paused"
                click("pause")
                assert g.phase == "Playing"
                for p in g.level.poses:
                    assert (
                        a.v.pick(
                            a.v.logical(
                                (
                                    gluProject(*p.model().position)[0],
                                    pg.display.get_window_size()[1]
                                    - gluProject(*p.model().position)[1],
                                )
                            ),
                            g.c,
                        )
                        is None
                    )
                click("zoom")
                for o in g.c.objects:
                    center(o)
                click("zoom")
                for p, o in zip(g.level.poses, g.c.objects):
                    x, y = center(o)
                    mouse(pg.MOUSEBUTTONDOWN, (x, y), 3)
                    end = (x - 2 * p.z_angle, y)
                    mouse(pg.MOUSEMOTION, end)
                    if not j and o == g.c.objects[0]:
                        assert g.i.active.kind == "turn" and o.rotation[2] == 15
                        draw("rotation")
                    mouse(pg.MOUSEBUTTONUP, end, 3)
                    x, y = center(o)
                    mouse(pg.MOUSEBUTTONDOWN, (x, y))
                    end = (
                        x + (p.x - o.position[0]) * VIEW.height * a.v.scale / 8,
                        y - (p.y - o.position[1]) * VIEW.height * a.v.scale / 8.4,
                    )
                    mouse(pg.MOUSEMOTION, end)
                    mouse(pg.MOUSEBUTTONUP, end)
                    draw()
                draw("aligned" + str(j + 1))
                deadline = time.monotonic() + 3
                while g.phase == "Playing" and time.monotonic() < deadline:
                    draw()
                    pg.time.wait(10)
                assert g.result and g.won_at is not None and not a.editable
                assert ("retry" if j else "continue") in a.ui.buttons
                assert "levels" in a.ui.buttons
                while time.monotonic() - g.won_at < 0.95:
                    draw()
                    pg.time.wait(12)
                draw("celebration" + str(j + 1))
                frozen = g.elapsed(time.monotonic())
                while time.monotonic() - g.won_at < g.CELEBRATION_SECONDS:
                    draw()
                    pg.time.wait(15)
                assert frozen == g.elapsed(time.monotonic())
                print(g.result, flush=True)
                assert g.result.passed
                draw("results" + str(j + 1))
                click("inspect")
                assert a.inspect
                click("inspect")
                if j == 0:
                    pg.display.set_mode((1920, 1080), pg.DOUBLEBUF | pg.OPENGL | pg.RESIZABLE)
                    a.v.resize()
                    click("continue")
            assert g.phase == "Completion"
            draw("completion")
            click("retry")
            assert g.phase == "Preview" and g.index == 1 and g.won_at is None
            click("levels")
            click("confirm")
            click("close")
            assert g.unlocked
            click("confirm")
            click("erase")
            assert not g.unlocked and not Game(g.path).unlocked
            click("free")
            synthetic()
            click("learn")
            click("skip")
            assert a.g.phase == "Free Play"
            click("levels")
            click("0")
            click("start")
            click("pause")
            click("quit")
            click("exit")
            assert not a.running and g.result is None
        finally:
            a.close()


if __name__ == "__main__":
    verify()
