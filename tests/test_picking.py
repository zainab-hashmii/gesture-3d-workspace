import unittest
import numpy as np

from src.graphics.picking import (
    intersect_cube,
    intersect_sphere,
    intersect_pyramid,
    pick_ray
)

from src.scene_object import SceneObject
from src.object_manipulation import ObjectManipulator

class PickingTests(unittest.TestCase):
    def setUp(self):
        self.origin = np.array(
            [0.0, 0.0, 3.0]
        )

        self.direction = np.array(
            [0.0, 0.0, -6.0]
        )

    def test_cube_intersection(self):
        result = intersect_cube(
            self.origin,
            self.direction
        )

        self.assertIsNotNone(result)

        self.assertAlmostEqual(
            result, 2.5 / 6
        )

    def test_sphere_intersection(self):
        result = intersect_sphere(
            self.origin,
            self.direction
        )

        self.assertAlmostEqual(
            result, 2.5 / 6
        )

    def test_pyramid_intersection(self):
        result = intersect_pyramid(
            self.origin,
            self.direction
        )

        self.assertAlmostEqual(
            result, 2.75 / 6
        )

    def test_ray_misses_shapes(self):
        origin = np.array(
            [3.0, 3.0, 3.0]
        )

        for intersect in (
            intersect_cube,
            intersect_sphere,
            intersect_pyramid
        ):

            self.assertIsNone(
                intersect(
                    origin,
                    self.direction
                )
            )

    def test_translated_object(self):
        cube = SceneObject(
            "cube-1",
            "cube",
            position=(2, 0, 0)
        )

        controls = ObjectManipulator([cube])

        result = pick_ray(
            (2, 0, 5),
            (2, 0, -5),
            controls
        )

        self.assertEqual(
            result, "cube-1"
        )

    def test_nearest_object_selected(self):
        cube = SceneObject(
            "cube-1",
            "cube",
            position=(0, 0, 0)
        )

        sphere = SceneObject(
            "sphere-1",
            "sphere",
            position=(0, 0, 2)
        )

        controls = ObjectManipulator(
            [cube, sphere]
        )

        result = pick_ray(
            (0, 0, 5),
            (0, 0, -5),
            controls
        )

        self.assertEqual(
            result, "sphere-1"
        )


if __name__ == "__main__":
    unittest.main()