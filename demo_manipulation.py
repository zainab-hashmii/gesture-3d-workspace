"""Run a simulated gesture session from the terminal."""

import numpy as np

from src.gesture_mapper import GestureMapper, GestureSample
from src.object_manipulation import ActionResult, ObjectManipulator
from src.scene_object import SceneObject


def main() -> None:
    cube = SceneObject("cube-1", "cube", position=(-2, 0, 0))
    sphere = SceneObject("sphere-1", "sphere")
    pyramid = SceneObject("pyramid-1", "pyramid", position=(2, 0, 0))
    controls = ObjectManipulator([cube, sphere, pyramid])
    gestures = GestureMapper(controls)

    def show(result: ActionResult) -> None:
        obj = controls.selected_object
        print(f"{result.action:15} {result.status:8} {result.message}")
        if obj is not None:
            print(f"  {obj.object_id} | XYZ {np.round(obj.position, 2)}"
                  f" | degrees {np.round(obj.rotation, 2)} | scale {obj.scale:.2f}")

    def start(sample: GestureSample) -> None:
        show(gestures.update(sample))
        show(gestures.update(sample))

    start(GestureSample("point", picked_id=cube.object_id))
    start(GestureSample("pinch", (0.3, 0.4, 0)))
    show(gestures.update(GestureSample("pinch", (0.5, 0.6, 0.1))))
    start(GestureSample("fist", (0.1, 0.2, 0)))
    show(gestures.update(GestureSample("fist", (0.2, 0.1, 0.05))))
    start(GestureSample("spread", distance=0.1))
    show(gestures.update(GestureSample("spread", distance=0.3)))
    show(gestures.update(GestureSample("spread", distance=0.05)))
    show(gestures.update(GestureSample()))
    print("\nCube model matrix before reset")
    print(np.round(cube.model_matrix(), 3))
    show(controls.reset_selected())

    start(GestureSample("point", picked_id=sphere.object_id))
    show(controls.translate((0, 1, 0)))
    start(GestureSample("point", picked_id=pyramid.object_id))
    show(controls.scale(0.5))
    show(controls.reset_all())
    for obj in controls.objects:
        print(f"  {obj.object_id} | XYZ {obj.position} | scale {obj.scale:.2f}")
    start(GestureSample("point"))


if __name__ == "__main__":
    main()
