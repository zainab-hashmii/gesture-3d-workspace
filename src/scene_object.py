"""Object IDs, primitive types and transforms shared with the renderer."""

from dataclasses import dataclass, field
from typing import Literal

import numpy as np
from numpy.typing import ArrayLike, NDArray

from .transformations import model_matrix, scaling_matrix, vector3

ObjectId = str | int
Shape = Literal["cube", "sphere", "pyramid", "airplane", "house", "lamp"]


@dataclass(eq=False)
class SceneObject:
    """A centered mesh instance with a snapshot of its starting pose."""

    object_id: ObjectId
    shape: Shape
    position: ArrayLike = field(default_factory=lambda: np.zeros(3))
    rotation: ArrayLike = field(default_factory=lambda: np.zeros(3))
    scale: float = 1.0
    _original: tuple[NDArray[np.float64], NDArray[np.float64], float] = field(init=False, repr=False)

    def __post_init__(self) -> None:
        if self.shape not in ("cube", "sphere", "pyramid", "airplane", "house", "lamp"):
            raise ValueError("Unsupported model shape.")
        scaling_matrix(self.scale)
        self.position = vector3(self.position)
        self.rotation = vector3(self.rotation)
        self._original = self.position.copy(), self.rotation.copy(), float(self.scale)

    def reset(self) -> None:
        """Restore the starting pose without sharing its arrays."""
        position, rotation, self.scale = self._original
        self.position, self.rotation = position.copy(), rotation.copy()

    def model_matrix(self) -> NDArray[np.float64]:
        return model_matrix(self.position, self.rotation, self.scale)

    def opengl_matrix(self) -> NDArray[np.float32]:
        """Pack the model matrix as 16 consecutive column-major floats."""
        return self.model_matrix().astype(np.float32).flatten(order="F")
