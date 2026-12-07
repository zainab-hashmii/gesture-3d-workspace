import unittest

import numpy as np

from src.hci_logic import (
    FeedbackLog, SensitivityPanel, SLIDER_MAX, SLIDER_MIN, keyboard_action,
)
from src.object_manipulation import ActionResult, ObjectManipulator
from src.scene_object import SceneObject


def make_controls():
    return ObjectManipulator([
        SceneObject("cube-1", "cube", position=(-2, 0, 0)),
        SceneObject("sphere-1", "sphere"),
        SceneObject("pyramid-1", "pyramid", position=(2, 0, 0)),
    ])


class FeedbackTests(unittest.TestCase):
    def test_idle_results_are_skipped(self):
        log = FeedbackLog()
        log.record(ActionResult("none", "idle", "No active gesture.", None), now=0)
        self.assertIsNone(log.current(0))

    def test_message_shown_then_expires(self):
        log = FeedbackLog(duration=3)
        log.record(ActionResult("translate", "applied", "Object moved.", "cube-1"), now=10)
        self.assertEqual(log.current(11), ("Object moved.", "applied"))
        self.assertIsNone(log.current(14))

    def test_repeat_keeps_message_visible(self):
        log = FeedbackLog(duration=3)
        result = ActionResult("translate", "applied", "Object moved.", "cube-1")
        log.record(result, now=0)
        log.record(result, now=2)
        self.assertIsNotNone(log.current(4))

    def test_say_for_camera_messages(self):
        log = FeedbackLog()
        log.say("Camera unavailable", "limited", now=0)
        self.assertEqual(log.current(1)[0], "Camera unavailable")


class SliderTests(unittest.TestCase):
    def setUp(self):
        self.controls = make_controls()
        self.panel = SensitivityPanel(self.controls, x=0, y=100, width=100)

    def test_defaults_to_one(self):
        self.assertEqual(self.controls.sensitivity.translation, 1.0)

    def test_click_sets_value_and_updates_controller(self):
        slider = self.panel.sliders[0]
        self.assertTrue(self.panel.mouse_down(100, slider.y + 5))
        self.assertEqual(self.controls.sensitivity.translation, SLIDER_MAX)
        self.panel.mouse_up()

    def test_drag_clamps_to_range(self):
        slider = self.panel.sliders[1]
        self.panel.mouse_down(50, slider.y + 5)
        self.panel.mouse_move(-500)
        self.assertEqual(self.controls.sensitivity.rotation, SLIDER_MIN)
        self.panel.mouse_move(5000)
        self.assertEqual(self.controls.sensitivity.rotation, SLIDER_MAX)

    def test_click_elsewhere_not_consumed(self):
        self.assertFalse(self.panel.mouse_down(400, 400))
        self.assertFalse(self.panel.mouse_move(10))

    def test_sensitivity_changes_movement(self):
        self.controls.select("sphere-1")
        self.controls.translate((1, 0, 0))
        base = self.controls.selected_object.position[0]
        self.panel.nudge(0, +1.0)  # translation 2.0
        self.controls.translate((1, 0, 0))
        self.assertAlmostEqual(self.controls.selected_object.position[0] - base, 2.0)

    def test_nudge_clamps(self):
        for _ in range(50):
            self.panel.nudge(2, -0.25)
        self.assertEqual(self.controls.sensitivity.scaling, SLIDER_MIN)


class KeyboardTests(unittest.TestCase):
    def setUp(self):
        self.controls = make_controls()

    def test_number_keys_select(self):
        self.assertEqual(keyboard_action("2", self.controls).selected_id, "sphere-1")

    def test_arrow_moves_selected(self):
        keyboard_action("1", self.controls)
        keyboard_action("right", self.controls)
        np.testing.assert_allclose(self.controls.selected_object.position, [-1.8, 0, 0])

    def test_move_without_selection_gives_message(self):
        result = keyboard_action("left", self.controls)
        self.assertEqual(result.status, "ignored")
        self.assertEqual(result.message, "Select an object first.")

    def test_scale_and_reset(self):
        keyboard_action("2", self.controls)
        keyboard_action("=", self.controls)
        self.assertAlmostEqual(self.controls.selected_object.scale, 1.1)
        keyboard_action("r", self.controls)
        self.assertAlmostEqual(self.controls.selected_object.scale, 1.0)

    def test_unknown_key_returns_none(self):
        self.assertIsNone(keyboard_action("f9", self.controls))


if __name__ == "__main__":
    unittest.main()
