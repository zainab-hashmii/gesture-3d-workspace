"""Undo/redo, precision, snapping, cancel, and hand-gesture reliability rules.
Gesture tests use synthetic tracker results: they check the rules, not how
well a real hand is tracked."""
import unittest

import numpy as np

from src.filters import OneEuroFilter
from src.gesture_control import DWELL_FRAMES, RELEASE_FRAMES, GestureControl
from src.gesture_mapper import GestureMapper
from src.gesture_recognition import Gesture, GestureResult, Hand
from src.hand_gesture_adapter import HandGestureAdapter
from src.history import MERGE_WINDOW, History
from src.interaction import GRID, PRECISION_FACTOR, WORLD_PER_PX, Interaction
from src.layout import Letterbox
from src.memory_game import MemoryGame
from src.object_manipulation import ObjectManipulator
from src.scene_object import SceneObject


def scene():
    controls = ObjectManipulator([
        SceneObject("cube-1", "cube", position=(-2.65, 0, 0), scale=1.65),
        SceneObject("sphere-1", "sphere", position=(0, 0, 0), scale=1.65),
        SceneObject("pyramid-1", "pyramid", position=(2.65, 0, 0), scale=1.65),
    ])
    history = History(controls)
    return controls, history, Interaction(controls, history)


class HistoryTests(unittest.TestCase):
    def test_one_continuous_drag_is_one_entry_and_undo_redo(self):
        controls, history, tool = scene()
        controls.select("cube-1")
        start = controls.selected_object.position.copy()
        self.assertTrue(tool.begin_drag("mouse", (100, 100)))
        for x in range(101, 200, 3):          # 33 motion events
            tool.drag_to((x, 100))
        tool.end(now=1)
        self.assertEqual(history.counts(), (1, 0))
        moved = controls.selected_object.position.copy()
        self.assertEqual(history.undo(), "Move mug")
        np.testing.assert_allclose(controls.selected_object.position, start)
        self.assertEqual(history.redo(), "Move mug")
        np.testing.assert_allclose(controls.selected_object.position, moved)

    def test_new_action_after_undo_clears_redo(self):
        controls, history, tool = scene()
        controls.select("cube-1")
        tool.begin_drag("mouse", (0, 0)); tool.drag_to((50, 0)); tool.end(1)
        history.undo()
        self.assertTrue(history.can_redo)
        tool.key("up", now=5)
        self.assertFalse(history.can_redo)

    def test_unchanged_action_is_not_recorded(self):
        controls, history, tool = scene()
        controls.select("cube-1")
        tool.begin_drag("mouse", (10, 10)); tool.drag_to((10, 10)); tool.end(1)
        self.assertEqual(history.counts(), (0, 0))

    def test_key_presses_merge_within_window_only(self):
        controls, history, tool = scene()
        controls.select("cube-1")
        for t in (0.0, 0.3, 0.6, 0.9):
            tool.key("right", now=t)
        self.assertEqual(history.counts(), (1, 0))      # one burst = one step
        tool.key("right", now=0.9 + MERGE_WINDOW + 0.1)
        self.assertEqual(history.counts(), (2, 0))      # a pause starts a new step
        tool.key("up", now=10)
        tool.key("down", now=10.2)                       # same kind: still merges
        self.assertEqual(history.counts(), (3, 0))
        controls.select("sphere-1")
        tool.key("up", now=10.4)                          # other object: new step
        self.assertEqual(history.counts(), (4, 0))

    def test_reset_is_undoable(self):
        controls, history, tool = scene()
        controls.select("cube-1")
        tool.key("right", now=0)
        tool.key("r", now=5)
        np.testing.assert_allclose(controls.selected_object.position, (-2.65, 0, 0))
        self.assertEqual(history.undo(), "Reset")
        self.assertAlmostEqual(controls.selected_object.position[0], -2.45)

    def test_keys_during_drag_do_not_split_it(self):
        controls, history, tool = scene()
        controls.select("cube-1")
        tool.begin_drag("mouse", (0, 0))
        tool.drag_to((70, 0))
        self.assertIsNone(tool.key("up", now=0))
        tool.drag_to((140, 0))
        tool.end(1)
        self.assertEqual(history.counts(), (1, 0))

    def test_cancel_restores_start_and_records_nothing(self):
        controls, history, tool = scene()
        controls.select("sphere-1")
        tool.begin_turn("mouse", (0, 0))
        tool.mouse_turn_to((-80, 0))
        self.assertNotEqual(controls.selected_object.rotation[2], 0)
        self.assertTrue(tool.cancel())
        np.testing.assert_allclose(controls.selected_object.rotation, (0, 0, 0))
        self.assertEqual(history.counts(), (0, 0))


class PrecisionSnapTests(unittest.TestCase):
    def test_drag_is_anchored_and_precision_scales_it(self):
        controls, _, tool = scene()
        controls.select("sphere-1")
        tool.begin_drag("hand", (500, 350))
        tool.drag_to((600, 350))
        tool.drag_to((550, 350))                      # absolute: no drift from the path
        self.assertAlmostEqual(controls.selected_object.position[0], 50 * WORLD_PER_PX[0])
        tool.end()
        tool.precision = True
        tool.begin_drag("hand", (500, 350))
        tool.drag_to((600, 300))
        x, y, _ = controls.selected_object.position
        self.assertAlmostEqual(x, 50 * WORLD_PER_PX[0] + 100 * WORLD_PER_PX[0] * PRECISION_FACTOR)
        self.assertAlmostEqual(y, 50 * WORLD_PER_PX[1] * PRECISION_FACTOR)

    def test_grid_snap_for_drag_and_keys(self):
        controls, _, tool = scene()
        tool.snap_position = True
        controls.select("sphere-1")
        tool.begin_drag("mouse", (0, 0))
        tool.drag_to((37, -61))
        for value in controls.selected_object.position[:2]:
            self.assertAlmostEqual(value / GRID, round(value / GRID))
        tool.end()
        before = controls.selected_object.position[0]
        tool.key("right", now=0)
        self.assertAlmostEqual(controls.selected_object.position[0] - before, GRID)

    def test_angle_snap_and_wraparound(self):
        controls, _, tool = scene()
        controls.select("cube-1")
        controls.selected_object.rotation[2] = 350
        tool.begin_turn("mouse")
        tool.turn_by(20)                               # 350 + 20 crosses 360
        self.assertAlmostEqual(controls.selected_object.rotation[2], 10)
        tool.turn_by(-30)                              # back across zero
        self.assertAlmostEqual(controls.selected_object.rotation[2], 320)
        tool.end()
        tool.snap_rotation = True
        tool.begin_turn("mouse")
        tool.turn_by(22)
        self.assertAlmostEqual(controls.selected_object.rotation[2] % 15, 0)
        tool.end()

    def test_challenge_a_turns_anticlockwise_and_d_clockwise(self):
        controls, _, tool = scene()
        controls.select("cube-1")
        tool.key("a", now=0, challenge=True)
        self.assertAlmostEqual(controls.selected_object.rotation[2], 10)
        tool.key("d", now=0.1, challenge=True)
        tool.key("d", now=0.2, challenge=True)
        self.assertAlmostEqual(controls.selected_object.rotation[2], 350)
        tool.precision = True
        tool.key("a", now=5, challenge=True)
        self.assertAlmostEqual(controls.selected_object.rotation[2], 352)


def hand_at(x, y):
    return Hand(tuple((x, y, 0.0) for _ in range(21)), "Right")


def result(gesture, x=0.5, y=0.5, *, activated=False, confirming=False, tracked=True):
    if not tracked:
        return GestureResult(0)
    hand = hand_at(x, y)
    xyz = (x, 1 - y, 0.0) if gesture in (Gesture.PINCH, Gesture.FIST) else None
    return GestureResult(0, hand, gesture, activated, None, (x, y), xyz,
                         0.8 if gesture == Gesture.SPREAD else None, confirming)


class GestureControlTests(unittest.TestCase):
    def setUp(self):
        self.controls, self.history, self.tool = scene()
        self.game = MemoryGame(self.controls)
        self.game.phase = "free"
        mapper = GestureMapper(self.controls, smoothing=0.32, confirmation_frames=1)
        self.over_ui = False
        self.target = "sphere-1"
        self.gc = GestureControl(self.controls, self.tool, self.history, self.game,
                                 HandGestureAdapter(mapper), pick=lambda xy: self.target,
                                 over_ui=lambda xy: self.over_ui)
        self.t = 0.0

    def send(self, *args, frames=1, **kwargs):
        for _ in range(frames):
            self.t += 1 / 30
            self.gc.update(result(*args, **kwargs), self.t)

    def grab(self, x=0.5):
        self.send(Gesture.POINT, x)
        self.send(Gesture.PINCH, x, activated=True)

    def test_pinch_drag_follows_hand_and_is_one_history_entry(self):
        self.grab()
        self.assertEqual(self.gc.mode, "drag")
        self.send(Gesture.PINCH, 0.6, frames=40)         # let the filter settle
        expected = 0.1 * 1000 * WORLD_PER_PX[0]
        self.assertAlmostEqual(self.controls.selected_object.position[0], expected, delta=0.03)
        self.send(Gesture.POINT, 0.6, frames=RELEASE_FRAMES)
        self.assertIsNone(self.gc.mode)
        self.assertEqual(self.history.counts(), (1, 0))

    def test_brief_pinch_dropout_is_debounced(self):
        self.grab()
        self.send(Gesture.PINCH, 0.55, frames=10)
        held = self.controls.selected_object.position.copy()
        self.send(Gesture.UNKNOWN, 0.7, frames=RELEASE_FRAMES - 1)   # flicker
        np.testing.assert_allclose(self.controls.selected_object.position, held)  # no motion
        self.assertEqual(self.gc.mode, "drag")
        self.send(Gesture.PINCH, 0.6, frames=10)
        self.send(Gesture.POINT, 0.6, frames=RELEASE_FRAMES)
        self.assertEqual(self.history.counts(), (1, 0))

    def test_tracking_loss_stops_immediately_and_needs_fresh_grab(self):
        self.grab()
        self.send(Gesture.PINCH, 0.6, frames=10)
        self.send(Gesture.NONE, tracked=False)
        self.assertIsNone(self.gc.mode)
        self.assertIsNone(self.gc.cursor)
        self.assertEqual(self.history.counts(), (1, 0))
        dropped = self.controls.selected_object.position.copy()
        # Hand comes back already pinching: must NOT grab by itself.
        self.send(Gesture.PINCH, 0.8, activated=True)
        self.send(Gesture.PINCH, 0.9, frames=10)
        self.assertIsNone(self.gc.mode)
        np.testing.assert_allclose(self.controls.selected_object.position, dropped)
        # A still-confirming pose does not re-arm; a confirmed open/point pose does.
        self.send(Gesture.UNKNOWN, 0.9, confirming=True)
        self.assertFalse(self.gc.armed)
        self.send(Gesture.POINT, 0.9)
        self.send(Gesture.PINCH, 0.9, activated=True)
        self.assertEqual(self.gc.mode, "drag")

    def test_cancel_restores_and_disarms(self):
        start = self.controls.objects[1].position.copy()
        self.grab()
        self.send(Gesture.PINCH, 0.7, frames=20)
        self.assertTrue(self.gc.cancel())
        np.testing.assert_allclose(self.controls.objects[1].position, start)
        self.assertEqual(self.history.counts(), (0, 0))
        self.send(Gesture.PINCH, 0.7, activated=True)
        self.assertIsNone(self.gc.mode)

    def test_no_grab_or_selection_over_ui(self):
        self.over_ui = True
        self.send(Gesture.POINT)
        self.assertIsNone(self.controls.selected_id)
        self.send(Gesture.PINCH, activated=True)
        self.assertIsNone(self.gc.mode)

    def test_fist_must_be_held_before_tilting(self):
        self.controls.select("sphere-1")
        self.send(Gesture.FIST, activated=True)
        self.send(Gesture.FIST, frames=DWELL_FRAMES - 2)
        self.assertIsNone(self.gc.mode)                    # a brief fist does nothing
        self.send(Gesture.POINT)
        self.send(Gesture.FIST, activated=True)
        self.send(Gesture.FIST, frames=DWELL_FRAMES - 1)
        self.assertEqual(self.gc.mode, "tilt")

    def test_challenge_fist_turn_is_one_entry_both_directions(self):
        self.game.phase = "play"
        self.controls.select("cube-1")
        self.send(Gesture.FIST, 0.5, activated=True)
        self.send(Gesture.FIST, 0.5, frames=DWELL_FRAMES - 1)
        self.assertEqual(self.gc.mode, "turn")
        self.send(Gesture.FIST, 0.4, frames=3)              # slide left
        anticlockwise = self.controls.selected_object.rotation[2]
        self.assertTrue(0 < anticlockwise < 180)
        self.send(Gesture.FIST, 0.6, frames=3)              # slide right past start
        self.assertTrue(180 < self.controls.selected_object.rotation[2] < 360)
        self.send(Gesture.POINT)
        self.assertIsNone(self.gc.mode)
        self.assertEqual(self.history.counts(), (1, 0))


class FilterLayoutTests(unittest.TestCase):
    def test_one_euro_reduces_jitter_and_converges(self):
        f = OneEuroFilter()
        rng = np.random.default_rng(1)
        raw = [(0.5 + rng.normal(0, 0.004), 0.5) for _ in range(90)]
        out = [f(p, i / 30)[0] for i, p in enumerate(raw)]
        self.assertLess(np.std(out[30:]), np.std([p[0] for p in raw[30:]]) / 2)
        f.reset()
        for i in range(60):
            value = f((0.8, 0.2), i / 30)
        self.assertAlmostEqual(value[0], 0.8, places=3)

    def test_letterbox_maps_both_ways(self):
        box = Letterbox(1600, 700)            # wide window: bars left and right
        self.assertEqual((box.width, box.height, box.left, box.top), (1000, 700, 300, 0))
        self.assertIsNone(box.to_canvas(100, 300))
        self.assertEqual(box.to_canvas(800, 350), (500, 350))
        box.resize(500, 700)                  # tall window: bars top and bottom
        self.assertEqual((box.width, box.height, box.left, box.top), (500, 350, 0, 175))
        self.assertEqual(box.gl_viewport(), (0, 175, 500, 350))
        self.assertEqual(box.to_canvas(250, 350), (500, 350))


if __name__ == "__main__":
    unittest.main()
