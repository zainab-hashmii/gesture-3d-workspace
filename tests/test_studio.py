import tempfile
import unittest
from dataclasses import FrozenInstanceError
from pathlib import Path
from src.studio_game import Game, LEVELS, STEPS, START, evaluate, arrangement, delta
from src.gesture_recognition import Gesture, GestureResult, Hand
from src.studio_view import WHITE, LINE, PANEL, INK, LILAC, CYAN


class StudioTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "progress.json"
        self.g = Game(self.path)

    def play(self):
        self.g.preview(0)
        self.g.start(10)
        return self.g

    def solve(self, g):
        for o, p in zip(g.c.objects, g.level.poses):
            o.position[:] = p.x, p.y, 0
            o.rotation[2] = p.z_angle

    def test_sandbox(self):
        g = self.g
        g.tutorial()
        self.assertEqual(len(g.c.objects), 1)
        for n in range(len(STEPS)):
            self.assertEqual(g.step, n)
            self.assertEqual(g.elapsed(300), 0)
            g.next_step()
        self.assertEqual(g.phase, "Level Select")
        g.tutorial()
        g.menu()
        self.assertEqual(len(g.c.objects), 3)
        self.assertEqual(g.elapsed(500), 0)

    def test_explicit_start(self):
        g = self.g
        g.start(1)
        self.assertEqual(g.phase, "Welcome")
        g.preview(0)
        self.assertEqual(g.elapsed(999), 0)
        self.assertTrue(evaluate(g.level, g.c, 0, True).passed)
        g.start(10)
        self.assertTrue(all(not e.position_ok for e in evaluate(g.level, g.c, 0, True).errors))
        g.start(12)
        self.assertEqual(g.elapsed(14), 4)

    def test_clock(self):
        g = self.play()
        g.pause(15)
        self.assertEqual(g.elapsed(90), 5)
        g.submit(90)
        self.assertIsNone(g.result)
        g.pause(100)
        g.submit(102)
        self.assertEqual(g.result.seconds, 7)
        self.assertEqual(g.elapsed(999), 7)

    def test_targets(self):
        g = self.play()
        p = g.level.poses[0]
        with self.assertRaises(FrozenInstanceError):
            p.x = 0
        copy = p.model()
        copy.position[0] = 500
        g.i.key("left", 1)
        r = evaluate(g.level, g.c, 0, True)
        g.toggle()
        self.assertEqual(len(g.c.objects), 3)
        self.assertEqual(r, evaluate(g.level, g.c, 0, True))
        self.assertEqual(p.x, -2.5)

    def test_assistance_sticky(self):
        g = self.g
        g.preview(0)
        g.toggle()
        g.start(0)
        self.assertFalse(g.assisted)
        g.toggle()
        g.toggle()
        g.submit(5)
        self.assertTrue(g.result.assisted)

    def test_unlock_and_save_once(self):
        g = self.play()
        g.submit(12)
        self.assertTrue(g.unlocked)
        self.assertFalse(g.best)
        g.preview(1)
        self.assertEqual(g.phase, "Preview")
        self.play()
        self.solve(g)
        g.update(19)
        g.submit(20)
        r = g.result
        self.assertTrue(r.passed)
        g.submit(30)
        self.assertIs(g.result, r)
        new = Game(self.path)
        self.assertTrue(new.unlocked)
        self.assertEqual(new.best, {"0A": [100, 10]})
        new.preview(1)
        self.assertEqual(new.index, 1)

    def test_corrupt_progress(self):
        for data in ("{", "[]", '{"version":1,"best":{"0A":[NaN,2]}}'):
            self.path.write_text(data)
            self.assertFalse(Game(self.path).unlocked)

    def test_authored(self):
        for level in LEVELS:
            for p, s in zip(level.poses, level.start):
                self.assertEqual(p.model().position[2], 0)
                self.assertGreater(abs(p.y - s.y), level.distance)
                self.assertEqual(p.z_angle % 15, 0)
        with self.assertRaises(ValueError):
            arrangement((5, 0, 0), (0, 0, 0), (1, 0, 0))

    def test_scoring(self):
        g = self.play()
        self.solve(g)

        def score():
            return evaluate(g.level, g.c, 0, False)

        self.assertEqual(score().accuracy, 100)
        o = g.c.selected_object
        o.rotation[2] += 360
        self.assertEqual(score().accuracy, 100)
        o.position[0] += 0.4
        self.assertGreater(score().accuracy, 90)
        self.assertFalse(score().passed)
        self.assertLess(score().position, 100)
        self.assertEqual(score().rotation, 100)
        o.position[0] -= 0.4
        o.rotation[2] += 15
        self.assertLess(score().rotation, 100)
        self.assertFalse(score().passed)

    def feed(self, angle=None, pose=Gesture.FIST, x=0.5, opened=False):
        r = GestureResult(
            10,
            Hand(((x, 0.5, 0),) * 21),
            Gesture.POINT if opened else pose,
            palm_angle=angle,
        )
        self.g.palm.feed(r, 1, lambda xy: "cube-1")

    def release(self):
        for _ in range(2):
            self.feed(opened=True)

    def test_pinch_selects_once_and_keeps_drag_on_that_prop(self):
        g = self.play()
        self.release()
        second = g.c.objects[1]
        before = second.position.copy()
        for x, key in ((0.5, second.object_id), (0.55, "cube-1")):
            frame = GestureResult(10, Hand(((x, 0.5, 0),) * 21), Gesture.PINCH)
            g.palm.feed(frame, 11, lambda xy: key)
            self.assertIs(g.c.selected_object, second)
        self.assertGreater(second.position[0], before[0])

    def test_wheel_hover_fine_and_drag_lock(self):
        g = self.play()
        first, second, _ = g.c.objects
        g.i.wheel_turn(second.object_id, -1, 11)
        self.assertIs(g.c.selected_object, second)
        self.assertEqual(delta(second.rotation[2], 0), -15)
        g.i.wheel_turn(None, 1, 12, fine=True)
        self.assertEqual(delta(second.rotation[2], 0), -14)
        g.i.begin_turn("mouse", (100, 80))
        g.i.wheel_turn(first.object_id, 1, 13)
        self.assertIs(g.c.selected_object, second)
        g.i.mouse_turn_to((55, 80))
        self.assertEqual(delta(second.rotation[2], 0), 31)
        g.i.mouse_turn_to((145, 80))
        self.assertEqual(delta(second.rotation[2], 0), -59)
        g.i.cancel()
        self.assertEqual(delta(second.rotation[2], 0), -14)
        self.assertEqual(first.rotation[2], 0)

    def test_turn_wrap_and_undo(self):
        g = self.play()
        self.assertEqual(delta(-179, 179), 2)
        for sign in (1, -1):
            self.release()
            self.feed(175 * sign)
            self.assertEqual(g.c.selected_object.rotation[2], 0)
            for _ in range(12):
                self.feed(-165 * sign)
            self.release()
            self.assertAlmostEqual(delta(g.c.selected_object.rotation[2], 0), 20 * sign, delta=0.2)
            self.assertEqual(g.history.counts()[0], 1)
            g.history.undo()

    def test_loss_and_invalid(self):
        for bad in (None, 120):
            g = self.play()
            self.release()
            self.feed(10)
            self.feed(bad)
            self.feed(40)
            self.assertIsNone(g.i.active)
            self.release()
            self.feed(20)
            self.assertIsNotNone(g.i.active)
            g.palm.lost(5)
            self.feed(30)
            self.assertIsNone(g.i.active)

    def test_drag(self):
        g = self.play()
        self.release()
        for x in (0.5, 0.6, 0.65):
            self.feed(pose=Gesture.PINCH, x=x)
        self.release()
        self.assertEqual(g.history.counts(), (1, 0))
        g.history.undo()
        self.assertEqual(g.c.selected_object.position[0], START[0].x)

    def test_contrast(self):
        def lum(hexcode):
            rgb = (c / 255 for c in bytes.fromhex(hexcode[1:]))
            return sum(
                w * (v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4)
                for w, v in zip((0.2126, 0.7152, 0.0722), rgb)
            )

        for fg, bg, minimum in (
            (WHITE, PANEL, 4.5),
            (LINE, INK, 4.5),
            (LILAC, INK, 4.5),
            (CYAN, INK, 4.5),
            (WHITE, "#493659", 4.5),
            (LINE, PANEL, 3),
            (LINE, "#493659", 3),
        ):
            ratio = (lum(fg) + 0.05) / (lum(bg) + 0.05)
            print(f"{fg} / {bg} = {ratio:.2f}")
            self.assertGreaterEqual(ratio, minimum)

    def test_passing_alignment_stays_editable_until_submission(self):
        g = self.play()
        self.solve(g)
        g.c.objects[0].position[0] += 0.15
        self.assertTrue(g.update(11).passed)
        self.assertLess(g.update(100).accuracy, 100)
        self.assertEqual(g.phase, "Playing")
        self.assertIsNone(g.result)
        self.assertIsNone(g.won_at)
        self.assertFalse(g.unlocked)
        self.assertFalse(self.path.exists())
        self.solve(g)
        self.assertEqual(g.submit(101).accuracy, 100)
        self.assertEqual(g.result.seconds, 91)

    def test_one_win_and_frozen_edit(self):
        from unittest.mock import patch

        g = self.play()
        self.solve(g)
        g.c.selected_object.position[0] += 0.15
        g.i.begin_drag("mouse", (10, 10))
        with patch.object(g, "save", wraps=g.save) as save:
            g.update(11)
            g.submit(11.7)
            result = g.result
            self.assertTrue(result.passed)
            self.assertLess(result.accuracy, 100)
            self.assertEqual(g.won_at, 11.7)
            self.assertAlmostEqual(result.seconds, 1.7)
            self.assertIsNone(g.i.active)
            g.update(13)
            g.submit(18)
            self.assertIs(g.result, result)
            self.assertEqual(g.elapsed(99), result.seconds)
            save.assert_called_once()
            self.assertEqual(g.won_at, 11.7)

    def test_nonplaying_and_manual_submission(self):
        g = self.g
        g.tutorial()
        self.assertIsNone(g.update(1))
        g.preview(0)
        g.update(2)
        g.update(5)
        self.assertIsNone(g.won_at)
        g.start(6)
        self.solve(g)
        g.update(7)
        g.pause(7.5)
        g.update(12)
        self.assertIsNone(g.result)
        g.pause(13)
        g.update(14)
        self.assertIsNone(g.result)
        g.submit(14.8)
        for index in (0, 1):
            g.preview(index)
            self.assertIsNone(g.won_at)
            self.assertIsNone(g.result)
            if index:
                g.advance_preview(11)
                g.advance_preview(16)
            else:
                g.start(16)
            self.solve(g)
            g.update(17)
            g.submit(18)
            self.assertEqual(g.phase, "Results")

    def test_memory_preview_and_replay(self):
        g = self.play()
        self.solve(g)
        g.submit(12)
        for now in (13, 50):
            g.preview(1)
            g.advance_preview(now)
            g.start(now + 1)
            g.advance_preview(now + 4.99)
            self.assertEqual(g.phase, "Preview")
            self.assertEqual(g.elapsed(now + 4.99), 0)
            self.assertTrue(evaluate(g.level, g.c, 0, False).passed)
            g.advance_preview(now + 5)
            self.assertEqual(g.phase, "Playing")
            self.assertEqual(g.elapsed(now + 6), 1)
            self.assertFalse(g.update(now + 6).passed)
            g.toggle()
            self.assertFalse(g.outlines or g.assisted)
            self.solve(g)
            self.assertTrue(g.update(now + 12).passed)
            self.assertIsNone(g.result)
            self.assertFalse(g.submit(now + 13).assisted)
            self.assertEqual(g.best["1M"], [100, 8])

    def test_progressive_memory_after_misses(self):
        g = self.play()
        g.submit(11)
        durations = []
        for index in range(1, 9):
            g = Game(self.path)
            g.preview(index)
            self.assertEqual(g.index, index)
            g.advance_preview(0)
            duration = g.memory_seconds
            durations.append(duration)
            self.assertAlmostEqual(g.preview_fraction(duration / 2), 0.5)
            self.assertEqual(g.level.start[0].key, g.c.objects[0].object_id)
            g.advance_preview(duration)
            self.assertEqual(g.phase, "Playing")
            self.assertFalse(g.outlines)
            self.assertFalse(g.submit(10).passed)
            self.assertFalse(g.best)
        self.assertEqual(durations[:4], [5, 4, 3, 2])
        self.assertTrue(all(a > b > 1 for a, b in zip(durations, durations[1:])))
        g.menu()
        self.assertEqual(g.page, 2)
