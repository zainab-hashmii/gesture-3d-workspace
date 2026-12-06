import unittest

import numpy as np

from src.gesture_mapper import GestureMapper, GestureSample
from src.object_manipulation import ObjectManipulator, Sensitivity
from src.scene_object import SceneObject


class ManipulationTests(unittest.TestCase):
    def setUp(self):
        self.cube = SceneObject(0, "cube", (1, 0, 0), (10, 20, 30), 1.5)
        self.sphere = SceneObject("sphere", "sphere")
        self.pyramid = SceneObject("pyramid", "pyramid")
        self.controls = ObjectManipulator([self.cube, self.sphere, self.pyramid])

    def test_select_each_shape_and_deselect(self):
        for obj in self.controls.objects:
            self.assertEqual(self.controls.select(obj.object_id).selected_id, obj.object_id)
            self.assertIs(self.controls.selected_object, obj)
        self.assertEqual(self.controls.select("unknown").status, "ignored")
        self.assertEqual(self.controls.selected_id, "pyramid")
        self.assertIsNone(self.controls.select(None).selected_id)

    def test_actions_require_selection(self):
        for result in (
            self.controls.translate((1, 1, 1)), self.controls.rotate((1, 1, 1)),
            self.controls.scale(1), self.controls.reset_selected(),
        ):
            self.assertEqual(result.status, "ignored")
        np.testing.assert_array_equal(self.cube.position, [1, 0, 0])

    def test_translation_and_workspace_bounds(self):
        self.controls.select(0)
        self.controls.translate((1, -2, 3))
        np.testing.assert_allclose(self.cube.position, [2, -2, 3])
        self.assertEqual(self.controls.translate((20, -20, 20)).status, "limited")
        np.testing.assert_allclose(self.cube.position, [5, -5, 5])

    def test_rotation_updates_each_axis_and_preserves_center(self):
        self.controls.select(0)
        self.controls.rotate((25, -5, 350))
        np.testing.assert_allclose(self.cube.rotation, [35, 15, 20])
        np.testing.assert_allclose(self.cube.model_matrix()[:3, 3], [1, 0, 0])

    def test_scale_increases_decreases_and_clamps(self):
        self.controls.select(0)
        self.controls.scale(0.5)
        self.assertEqual(self.cube.scale, 2.0)
        self.controls.scale(-0.25)
        self.assertEqual(self.cube.scale, 1.75)
        for delta, expected in ((-100, 0.25), (100, 4.0)):
            self.assertEqual(self.controls.scale(delta).status, "limited")
            self.assertEqual(self.cube.scale, expected)

    def test_sensitivity_and_resets(self):
        self.controls.set_sensitivity(Sensitivity(2, 3, 0.5))
        self.controls.select(0)
        self.controls.translate((1, 1, 1))
        self.controls.rotate((1, 2, 3))
        self.controls.scale(1)
        np.testing.assert_allclose(self.cube.position, [3, 2, 2])
        np.testing.assert_allclose(self.cube.rotation, [13, 26, 39])
        self.assertEqual(self.cube.scale, 2.0)
        self.controls.select("sphere")
        self.controls.scale(1)
        self.controls.reset_selected()
        self.assertEqual(self.sphere.scale, 1.0)
        self.assertEqual(self.cube.scale, 2.0)
        self.controls.reset_all()
        np.testing.assert_allclose(self.cube.position, [1, 0, 0])
        np.testing.assert_allclose(self.cube.rotation, [10, 20, 30])
        self.assertEqual(self.cube.scale, 1.5)
        self.assertEqual(self.controls.selected_id, "sphere")

    def test_gesture_confirmation_smoothing_and_tracking_loss(self):
        mapper = GestureMapper(self.controls, smoothing=0.5, translation_gain=2)
        point = GestureSample("point", picked_id=0)
        self.assertEqual(mapper.update(point).status, "idle")
        self.assertEqual(mapper.update(point).status, "applied")
        self.assertEqual(mapper.update(point).status, "idle")
        mapper.update(GestureSample("pinch", (0, 0, 0)))
        mapper.update(GestureSample("pinch", (0.5, 0.5, 0.5)))
        np.testing.assert_allclose(self.cube.position, [1, 0, 0])
        mapper.update(GestureSample("pinch", (0.7, 0.7, 0.7)))
        np.testing.assert_allclose(self.cube.position, [1.2, 0.2, 0.2])
        mapper.update(GestureSample())
        mapper.update(GestureSample("pinch", (1, 1, 1)))
        mapper.update(GestureSample("pinch", (1, 1, 1)))
        np.testing.assert_allclose(self.cube.position, [1.2, 0.2, 0.2])

    def test_custom_bindings_and_invalid_measurement(self):
        self.controls.select(0)
        mapper = GestureMapper(self.controls, bindings={"grab": "scale", "turn": "rotate"},
                               confirmation_frames=1, smoothing=1, scale_gain=2, rotation_gain=10)
        mapper.update(GestureSample("grab", distance=0.1))
        mapper.update(GestureSample("grab", distance=0.3))
        self.assertAlmostEqual(self.cube.scale, 1.9)
        self.assertEqual(mapper.update(GestureSample("grab", distance=-1)).status, "ignored")
        self.assertEqual(mapper.update(GestureSample("grab", distance=1)).status, "idle")
        mapper.update(GestureSample("turn", (0, 0, 0)))
        mapper.update(GestureSample("turn", (0.1, 0.2, 0.3)))
        np.testing.assert_allclose(self.cube.rotation, [8, 21, 33])

    def test_selection_change_reanchors_held_gesture(self):
        self.controls.select(0)
        mapper = GestureMapper(self.controls, confirmation_frames=1, smoothing=1)
        mapper.update(GestureSample("pinch", (0.1, 0.1, 0.1)))
        self.controls.select("sphere")
        result = mapper.update(GestureSample("pinch", (0.9, 0.9, 0.9)))
        self.assertEqual(result.status, "idle")
        np.testing.assert_allclose(self.sphere.position, [0, 0, 0])
