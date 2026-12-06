import unittest

import numpy as np

from src.scene_object import SceneObject
from src.transformations import (
    homogeneous, model_matrix, rotation_x, rotation_y, rotation_z,
    scaling_matrix, translation_matrix,
)


class TransformationTests(unittest.TestCase):
    def test_translation_moves_points_only(self):
        matrix = translation_matrix((2, 3, 4))
        np.testing.assert_allclose(matrix @ homogeneous((1, 1, 1)), [3, 4, 5, 1])
        np.testing.assert_allclose(matrix @ homogeneous((1, 1, 1), direction=True), [1, 1, 1, 0])

    def test_right_handed_rotation_axes(self):
        for matrix, point, expected in (
            (rotation_x(90), (0, 1, 0), (0, 0, 1)),
            (rotation_y(90), (0, 0, 1), (1, 0, 0)),
            (rotation_z(90), (1, 0, 0), (0, 1, 0)),
        ):
            np.testing.assert_allclose(matrix @ homogeneous(point), homogeneous(expected), atol=1e-12)

    def test_uniform_scaling(self):
        np.testing.assert_allclose(scaling_matrix(2) @ homogeneous((1, 2, -3)), [2, 4, -6, 1])
        for scale in (0, -1, np.nan, np.inf):
            with self.subTest(scale=scale), self.assertRaises(ValueError):
                scaling_matrix(scale)

    def test_model_order_and_pivot(self):
        matrix = model_matrix((2, 3, 4), (90, 90, 90), 2)
        np.testing.assert_allclose(matrix @ homogeneous((0, 1, 0)), [2, 5, 4, 1], atol=1e-12)
        np.testing.assert_allclose(matrix @ homogeneous((0, 0, 0)), [2, 3, 4, 1])

    def test_opengl_column_major_buffer(self):
        obj = SceneObject("a", "cube", (2, 3, 4), (20, 30, 40), 1.5)
        buffer = obj.opengl_matrix()
        self.assertEqual(buffer.shape, (16,))
        self.assertEqual(buffer.dtype, np.float32)
        np.testing.assert_allclose(buffer.reshape(4, 4, order="F"), obj.model_matrix())
