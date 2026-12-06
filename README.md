# Intelligent 3D Workspace Using Hand Gestures

CS-337 HCI & Computer Graphics · Part 3, Object Manipulation & Transformations · Zainab Hashmi (CMS 501868)

Select and transform cubes, spheres, and pyramids through one controller shared by gesture and manual inputs. The standalone terminal demo plays a simulated gesture session and prints feedback, object poses, and a model matrix. It runs with Python 3.12 and NumPy.

## Run from the repository root

With Python 3.12 available on PATH, use PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe demo_manipulation.py
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

With uv installed, this also works on a machine without a Python installation:

```powershell
uv run --python 3.12 --with-requirements requirements.txt python demo_manipulation.py
uv run --python 3.12 --with-requirements requirements.txt python -m unittest discover -s tests -v
```

## How the transforms work

- **Homogeneous coordinates.** A point is a column vector `[x, y, z, 1]ᵀ`. A direction has `w = 0`, so multiplying it by a translation leaves it unchanged.
- **Translation.** The last column of the matrix contains `[tx, ty, tz, 1]ᵀ`. It adds the position offset to a point. The controller clamps the object's center to the workspace bounds, initially −5 to +5 on each axis.
- **Rotation.** Each axis matrix leaves its named axis fixed and uses sine and cosine to rotate the other two coordinates in a right-handed system. For example, +90° around Z takes +X to +Y. The controller stores Euler angles in degrees.
- **Scaling.** The diagonal `[s, s, s, 1]` multiplies each spatial coordinate by the same factor and preserves proportions. The controller clamps `s` to 0.25–4.0 by default.
- **Composition.** `M = T @ Rz @ Ry @ Rx @ S` acts on a point from right to left. It scales the local mesh, rotates around X, Y and Z, then moves it to its world position. Author each mesh with its desired pivot at local `(0, 0, 0)` so it rotates and scales around its own center. The renderer applies view and projection outside the model transform, giving `P @ V @ M @ point`.

## Integration

Create one `SceneObject` per rendered object and share one `ObjectManipulator` and one `GestureMapper` across the render and input loop. Register the scene once using stable string or integer IDs. Starting poses must fit the configured limits. Each object snapshots its original pose when constructed.

```python
from src.gesture_mapper import GestureMapper, GestureSample
from src.object_manipulation import ObjectManipulator, Sensitivity
from src.scene_object import SceneObject

cube = SceneObject("cube-1", "cube", position=(-2, 0, 0))
controls = ObjectManipulator([cube])
gestures = GestureMapper(controls)
```

### Graphics and picking

For each object in `controls.objects`, compare `obj.object_id == controls.selected_id` to decide whether to highlight it. Use `obj.model_matrix()` for NumPy computations and picking. For a shader uniform, pass `obj.opengl_matrix()` as the data with `GL_FALSE` for the transpose argument of `glUniformMatrix4fv`. For fixed-function OpenGL, apply it with `glMultMatrixf` after the view transform, within the object's push/pop pair. The helper already packs the 16 floats in column-major order.

The graphics or integration code projects the pointing location into the scene and chooses the visible object ID. Feed that ID to the mapper as `picked_id`. A confirmed point at empty space clears selection. Picking can reuse the same ID with `controls.select(picked_id)` for mouse clicks.

### Hand tracking

Send one sample per processed frame. Use consistent, normalized absolute measurements in workspace-oriented axes, with +X right, +Y up, and +Z following the scene's depth direction. Invert image Y if it increases down the frame. Use one consistent depth proxy across frames or use zero if tracking supplies only 2D. For XYZ and distance, keep the measurement source stable throughout the gesture. Send `GestureSample()` when tracking is lost or input is neutral.

| Default label | Fields | Behavior |
| --- | --- | --- |
| `point` | `picked_id` | Select after the same target is seen for two consecutive frames. A stable miss deselects. |
| `pinch` | `hand_xyz` | Translate along XYZ using smoothed position changes. |
| `fist` | `hand_xyz` | Vertical motion changes X angle, horizontal motion changes Y angle, and depth motion changes Z angle. |
| `spread` | `distance` | Feed the measured finger or hand separation while the scaling mode is active. Widen to grow and narrow to shrink. |

Pass `bindings={"index_point": "select", "drag": "translate", "closed_hand": "rotate", "resize_mode": "scale"}` to replace the default label map. `confirmation_frames`, `smoothing`, and the three gains can be tuned when constructing the mapper. Lower smoothing weights give more filtering and more lag. On confirmation, the mapper stores the current measurement as an anchor. Each subsequent frame moves the filtered measurement partway toward the latest one and uses the difference as the action delta. Switching gestures, tracking loss, or changing the selected target during a manipulation resets the anchor.

### UI and alternate input

Feed each returned `ActionResult` to the feedback UI. Its fields are `action`, `status` (`applied`, `idle`, `ignored`, or `limited`), `message`, and `selected_id`. The UI can display meaningful changes and skip repeated idle messages.

- Wire sliders to `controls.set_sensitivity(Sensitivity(translation=1.5, rotation=0.8, scaling=1.0))`. Multipliers default to 1 and apply to both gesture and manual deltas.
- Map mouse or keyboard input to `translate((dx, dy, dz))`, `rotate((dx_deg, dy_deg, dz_deg))`, or `scale(delta)`. Scale deltas add to the uniform scale factor, so `0.2` increases the factor from 1.0 to 1.2 at default sensitivity.
- Connect reset buttons to `controls.reset_selected()` and `controls.reset_all()`. Both preserve selection. Call `gestures.clear()` when resetting or switching input modes to discard pending gesture motion.
- If capture runs on a worker thread, forward samples to the main loop and apply all controller changes there.
