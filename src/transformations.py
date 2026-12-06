"""4x4 transforms for homogeneous column vectors in a right-handed scene."""

import numpy as np
from numpy.typing import ArrayLike, NDArray


def vector3(values: ArrayLike) -> NDArray[np.float64]:
    """Return an independent, finite XYZ vector."""
    vector = np.array(values, dtype=float, copy=True)
    if vector.shape != (3,) or not np.all(np.isfinite(vector)):
        raise ValueError("Expected three finite XYZ components.")
    return vector


def translation_matrix(position: ArrayLike) -> NDArray[np.float64]:
    """Place the XYZ offset in the last column."""
    matrix = np.eye(4)
    matrix[:3, 3] = vector3(position)
    return matrix


def rotation_x(degrees: float) -> NDArray[np.float64]:
    """Rotate the YZ plane around X."""
    c, s = np.cos(np.deg2rad(degrees)), np.sin(np.deg2rad(degrees))
    return np.array([[1, 0, 0, 0], [0, c, -s, 0], [0, s, c, 0], [0, 0, 0, 1]])


def rotation_y(degrees: float) -> NDArray[np.float64]:
    """Rotate the XZ plane around Y."""
    c, s = np.cos(np.deg2rad(degrees)), np.sin(np.deg2rad(degrees))
    return np.array([[c, 0, s, 0], [0, 1, 0, 0], [-s, 0, c, 0], [0, 0, 0, 1]])


def rotation_z(degrees: float) -> NDArray[np.float64]:
    """Rotate the XY plane around Z."""
    c, s = np.cos(np.deg2rad(degrees)), np.sin(np.deg2rad(degrees))
    return np.array([[c, -s, 0, 0], [s, c, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]])


def scaling_matrix(scale: float) -> NDArray[np.float64]:
    """Apply the same positive scale to each spatial axis."""
    if not np.isfinite(scale) or scale <= 0:
        raise ValueError("Scale must be positive and finite.")
    return np.diag([scale, scale, scale, 1.0])


def homogeneous(xyz: ArrayLike, *, direction: bool = False) -> NDArray[np.float64]:
    """Append w=1 for a point or w=0 for a direction."""
    return np.append(vector3(xyz), 0.0 if direction else 1.0)


def model_matrix(position: ArrayLike, rotation: ArrayLike, scale: float) -> NDArray[np.float64]:
    """Scale, then rotate around X, Y and Z, then translate."""
    x, y, z = vector3(rotation)
    return translation_matrix(position) @ rotation_z(z) @ rotation_y(y) @ rotation_x(x) @ scaling_matrix(scale)
