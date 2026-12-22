"""Input routes use a fake worker. No camera or GL context is opened here."""

from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock
import pygame as pg
from demo_gesture_workspace import Game, Studio
from src.camera_controller import ACTIVE, STARTING, OFF
from src.gesture_recognition import Gesture, GestureResult, Hand


class SessionTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.a = a = Studio.__new__(Studio)
        a.g = Game(Path(tmp.name) / "progress.json")
        a.cam = Mock(state=OFF, index=0)
        a.audio = Mock()
        a.inspect = False
        a.ui = Mock(buttons={}, press=None)
        a.no_camera = a.consent = a.resume_after_dialog = False
        a.saved_game = a.mouse = a.dialog = a.pending_index = None
        a.focused = True
        a.running = True
        a.g.preview(0)
        a.g.start(5)

    def key(self, k):
        self.a.key(pg.event.Event(pg.KEYDOWN, key=k, mod=0), 10)

    def test_tutorial_launches_scored_level(self):
        a = self.a
        a.g.tutorial()
        for n in range(7):
            a.act("next", 10 + n)
        g = a.g
        self.assertEqual((g.phase, g.index, g.elapsed(17)), ("Playing", 0, 1))
        self.assertTrue(g.outlines)
        self.assertEqual(len(g.c.objects), 3)
        self.assertFalse(g.unlocked)
        for obj, target in zip(g.c.objects, g.level.poses):
            obj.position[:] = target.x, target.y, 0
            obj.rotation[2] = target.z_angle
        g.update(18)
        a.act("submit", 19)
        a.audio.celebrate.assert_called_once_with(0)
        self.assertEqual(a.ui.focus, "continue")
        self.assertTrue(g.result.passed)
        self.assertTrue(g.unlocked)
        a.ui.buttons["continue"] = True
        self.key(pg.K_RETURN)
        self.assertEqual((g.phase, g.index), ("Preview", 1))

    def test_no_celebration_on_miss_and_mute_shortcut(self):
        self.a.act("submit", 10)
        self.a.audio.celebrate.assert_not_called()
        self.key(pg.K_m)
        self.a.audio.toggle.assert_called_once()

    def test_all_start_routes(self):
        a = self.a
        for route in (
            lambda: a.act("camera", 10),
            lambda: self.key(pg.K_c),
            lambda: self.key(pg.K_k),
            lambda: a.act("learn", 10),
        ):
            route()
            self.assertEqual(a.dialog, "Consent")
            self.assertFalse(a.cam.mock_calls)
            self.key(pg.K_c)
            self.key(pg.K_k)
            self.key(pg.K_ESCAPE)
            self.assertFalse(a.cam.mock_calls)
            self.assertFalse(a.consent)

    def test_deny_resume_without_capture(self):
        a = self.a
        a.act("camera", 10)
        self.assertEqual(a.g.phase, "Paused")
        a.act("deny", 50)
        self.assertEqual(a.g.elapsed(55), 10)
        self.assertFalse(a.cam.mock_calls)
        self.assertTrue(a.editable)

    def test_grant_once_and_stop(self):
        a = self.a
        self.key(pg.K_k)
        a.act("allow", 11)
        a.cam.start.assert_called_once_with(1)
        a.cam.state = STARTING
        a.request_camera(12)
        a.cam.start.assert_called_once()
        a.cam.state = ACTIVE
        a.act("camera", 13)
        a.cam.stop.assert_called_once()
        a.cam.state = OFF
        a.act("camera", 14)
        self.assertIsNone(a.dialog)
        self.assertEqual(a.cam.start.call_count, 2)
        a.close()
        a.cam.shutdown.assert_called_once()

    def test_pause_blocks_shortcuts_and_disarms(self):
        a = self.a
        a.g.palm.armed = True
        a.act("pause", 10)
        for k in (pg.K_c, pg.K_k, pg.K_d, pg.K_RIGHT, pg.K_2, pg.K_v):
            self.key(k)
        self.assertFalse(a.cam.mock_calls)
        self.assertEqual(a.g.history.counts(), (0, 0))
        self.assertEqual(a.g.elapsed(99), 5)
        a.act("pause", 99)
        self.assertFalse(a.g.palm.armed)

    def test_no_hidden_settings(self):
        a = self.a
        a.act("free", 10)
        i = a.g.i
        i.snap_position = i.snap_rotation = i.precision = True
        for key in "pglzxbn":
            self.key(ord(key))
        self.assertFalse(i.snap_position or i.snap_rotation or i.precision)
        i.begin_turn("mouse", (0, 0))
        i.turn_by(11)
        self.assertEqual(a.g.c.selected_object.rotation[2], 11)

    def test_skipped_tutorial_rotation(self):
        a = self.a
        a.no_camera = True
        a.act("learn", 10)
        for _ in range(4):
            a.act("next", 11)
        g = a.g
        self.assertEqual(g.c.selected_id, "cube-1")
        g.c.selected_object.rotation[2] = 37
        for j, angle in enumerate([None, None, 179, -171, -165, -160, None, None]):
            r = GestureResult(
                j,
                Hand(((0.5, 0.5, 0),) * 21),
                Gesture.POINT if angle is None else Gesture.FIST,
                palm_angle=angle,
            )
            g.palm.feed(r, j, lambda xy: None)
            if j == 2:
                self.assertEqual(g.c.selected_object.rotation[2], 37)
        self.assertGreater(g.c.selected_object.rotation[2], 45)
        self.assertEqual(g.history.counts(), (1, 0))
        g.history.undo()
        self.assertEqual(g.c.selected_object.rotation[2], 37)
        g.history.redo()
        self.assertGreater(g.c.selected_object.rotation[2], 45)
        self.assertEqual(g.elapsed(100), 0)

    def test_hold_through_brief_sensor_noise(self):
        g = self.a.g

        def feed(angle=None, pose=Gesture.FIST, uncertain=False):
            result = GestureResult(
                100,
                Hand(((0.5, 0.5, 0),) * 21),
                pose,
                palm_angle=angle,
                palm_uncertain=uncertain,
                candidate=pose,
            )
            g.palm.feed(result, 1, lambda xy: None)

        for _ in range(3):
            feed(pose=Gesture.POINT)
        feed(0)
        feed(15)
        before = g.c.selected_object.rotation[2]
        feed(uncertain=True)
        feed(uncertain=True)
        feed(-40)
        self.assertEqual(before, g.c.selected_object.rotation[2])
        feed(pose=Gesture.UNKNOWN)
        feed(pose=Gesture.UNKNOWN)
        feed(-30)
        self.assertTrue(g.palm.held)
        self.assertGreater(g.c.selected_object.rotation[2], before)
        for _ in range(3):
            feed(pose=Gesture.POINT)
        self.assertFalse(g.palm.held)
        self.assertEqual(g.history.counts(), (1, 0))
        feed(20)
        for _ in range(3):
            feed(uncertain=True)
        self.assertFalse(g.palm.held)
        feed(30)
        self.assertFalse(g.palm.held)

    def test_full_tracking_route_and_modal_block(self):
        a = self.a
        a.cam.state = ACTIVE
        a.no_camera = True
        a.act("learn", 0)
        for _ in range(4):
            a.act("next", 1)
        a.last = 1
        a.ui.hit.return_value = None
        a.popover = None
        a.v = Mock()
        a.v.pick.return_value = None
        g = a.g

        def feed(angle):
            pose = Gesture.POINT if angle is None else Gesture.FIST
            result = GestureResult(10, Hand(((0.5, 0.5, 0),) * 21), pose, palm_angle=angle)
            a.cam.poll.return_value = [Mock(result=result)]
            a.tracking(1)

        for angle in (None, None, 17, 18, 19, 18):
            feed(angle)
        self.assertFalse(a.success)
        for angle in (27, 33, 37, 38, 39, 40):
            feed(angle)
        self.assertEqual(g.step, 5)
        a.act("help", 1)
        rotation = g.c.selected_object.rotation.copy()
        for angle in (None, None, 20, 30, 40):
            feed(angle)
        self.assertTrue((rotation == g.c.selected_object.rotation).all())
        self.assertIsNone(g.i.active)

    def test_help_restores_original_state(self):
        a = self.a
        a.act("help", 10)
        self.assertEqual(a.g.elapsed(99), 5)
        self.assertFalse(a.editable)
        a.act("close", 100)
        self.assertEqual(a.g.elapsed(103), 8)
        a.act("pause", 105)
        a.act("help", 108)
        a.act("close", 115)
        self.assertEqual(a.g.phase, "Paused")
        self.assertEqual(a.g.elapsed(120), 10)

    def test_selection_and_locked_actions(self):
        g = self.a.g

        def send(t, pose, x=0.5, a=0):
            r = GestureResult(t, Hand(((x, 0.5, 0),) * 21), pose, palm_angle=a)
            g.palm.feed(r, t, lambda xy: "sphere-1")

        for t in (0, 0.1, 0.2):
            send(t, Gesture.POINT)
        self.assertEqual(g.c.selected_id, "cube-1")
        send(0.6, Gesture.POINT)
        self.assertEqual(g.c.selected_id, "sphere-1")
        o = g.c.selected_object
        send(1, Gesture.PINCH)
        send(2, Gesture.PINCH, 0.55)
        self.assertGreater(o.position[0], 0)
        before = o.position.copy()
        for t in range(3, 9):
            send(t, Gesture.FIST, 0.9, 30)
        self.assertEqual(g.i.active.kind, "drag")
        self.assertEqual(o.rotation[2], 0)
        send(9, Gesture.SPREAD)
        send(10, Gesture.SPREAD)
        send(11, Gesture.FIST, a=10)
        send(12, Gesture.PINCH, 0.9)
        send(13, Gesture.FIST, 0.8, 30)
        self.assertTrue((o.position == before).all())
        self.assertGreater(o.rotation[2], 0)
        send(14, Gesture.SPREAD)
        send(15, Gesture.SPREAD)
        self.assertEqual(g.history.counts(), (2, 0))
        self.assertFalse(g.palm.held)

    def test_level_models_and_migration(self):
        from src.graphics.miniatures import PARTS

        g = self.a.g
        g.path.write_text('{"version":1,"best":{"0A":[95,10],"1A":[100,5]}}')
        g = Game(g.path)
        self.assertTrue(g.unlocked)
        self.assertNotIn("1A", g.best)
        g.preview(0)
        g.start(10)
        g.i.key("left", 12)
        old = g.palm
        g.preview(1)
        self.assertIsNone(g.c.selected_id)
        self.assertIsNot(old, g.palm)
        self.assertEqual(g.history.counts(), (0, 0))
        self.assertEqual(g.elapsed(100), 0)
        self.assertEqual(set(PARTS), {o.object_id for o in g.c.objects})
        g.advance_preview(95)
        g.advance_preview(100)
        self.assertEqual(set(PARTS), {p.key for p in g.level.poses})
        self.assertFalse(g.assisted)
        for o, p in zip(g.c.objects, g.level.poses):
            self.assertEqual(o.object_id, p.key)
            o.position[:] = p.x, p.y, 0
            o.rotation[2] = p.z_angle
        g.update(104)
        g.submit(105)
        self.assertEqual(g.result.accuracy, 100)
        self.assertEqual(set(PARTS), {e.key for e in g.result.errors})

    def test_two_finger_turn_uses_wrist_x_only(self):
        g = self.a.g
        start = g.c.selected_object.position.copy()
        for j, (pose, x) in enumerate(
            [(Gesture.SPREAD, 0.5)] * 2
            + [(Gesture.RESET, 0.5), (Gesture.RESET, 0.4), (Gesture.RESET, 0.65)]
            + [(Gesture.SPREAD, 0.5)] * 2
        ):
            result = GestureResult(j, Hand(((x, 0.55, 0),) * 21), pose)
            g.palm.feed(result, j, lambda xy: None)
            if j == 3:
                self.assertGreater(g.palm.filtered, 10)
            if j == 4:
                self.assertLess(g.palm.filtered, -10)
        self.assertTrue((start == g.c.selected_object.position).all())
        self.assertEqual(g.history.counts(), (1, 0))

    def test_quit_while_playing_cancel_and_rearm(self):
        a = self.a
        g = a.g
        g.palm.armed = True
        pinch = GestureResult(100, Hand(((0.5, 0.5, 0),) * 21), Gesture.PINCH)
        g.palm.feed(pinch, 7, lambda xy: None)
        self.assertTrue(g.palm.held)
        a.act("quit", 10)
        self.assertFalse(a.editable)
        self.assertEqual(a.ui.focus, "keep")
        self.assertIsNone(g.i.active)
        self.assertFalse(g.palm.held)
        frozen = g.c.selected_object.position.copy()
        self.key(pg.K_RIGHT)
        a.act("submit", 17)
        self.assertTrue((frozen == g.c.selected_object.position).all())
        self.assertIsNone(g.result)
        self.assertEqual(g.elapsed(25), 5)
        a.act("keep", 30)
        self.assertTrue(a.running)
        self.assertEqual(g.phase, "Playing")
        self.assertEqual(g.elapsed(31), 6)
        g.palm.feed(pinch, 31, lambda xy: None)
        self.assertFalse(g.palm.held)

    def test_quit_while_paused_escape_is_safe_even_with_exit_focused(self):
        a = self.a
        a.act("pause", 8)
        a.act("quit", 9)
        a.ui.focus = "exit"
        self.key(pg.K_ESCAPE)
        self.assertTrue(a.running)
        self.assertIsNone(a.dialog)
        self.assertEqual(a.g.phase, "Paused")
        self.assertEqual(a.g.elapsed(42), 3)

    def test_window_close_is_idempotent_and_preserves_saved_results(self):
        a = self.a
        g = a.g
        for obj, target in zip(g.c.objects, g.level.poses):
            obj.position[:] = target.x, target.y, 0
            obj.rotation[2] = target.z_angle
        g.update(6)
        g.submit(7)
        g.preview(1)
        g.advance_preview(8)
        g.advance_preview(13)
        for event in (pg.WINDOWCLOSE, pg.QUIT):
            a.event(pg.event.Event(event), 14)
            self.assertTrue(a.running)
            self.assertEqual(a.dialog, "Quit")
        a.act("close", 16)
        self.assertEqual(g.phase, "Playing")
        self.assertEqual(g.elapsed(17), 2)
        a.event(pg.event.Event(pg.QUIT), 18)
        a.act("exit", 19)
        self.assertFalse(a.running)
        self.assertIsNone(g.result)
        self.assertEqual(Game(g.path).best, {"0A": [100, 2]})

    def test_quit_retries_failed_progress_save(self):
        a = self.a
        g = a.g
        g.best = {"0A": [96, 12]}
        path = g.path
        g.path = path.parent / "missing" / "file.json"
        a.act("quit", 10)
        self.assertFalse(a.quit_saved)
        a.act("exit", 11)
        self.assertTrue(a.running)
        g.path = path
        a.act("exit", 12)
        self.assertFalse(a.running)
        self.assertEqual(Game(path).best, g.best)
