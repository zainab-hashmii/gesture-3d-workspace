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

See [Hand Tracking & Gesture Recognition](#hand-tracking--gesture-recognition)
for the webcam implementation and adapter.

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

## Hand Tracking & Gesture Recognition

Muskan Ejaz · CMS 522695

### Windows PowerShell setup

Run from the project root with 64-bit Python 3.12 on PATH. Check that `python --version`
reports 3.12 before creating the environment.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-tracking.txt
.\.venv\Scripts\python.exe -c "from urllib.request import urlretrieve; from src.hand_tracking import DEFAULT_MODEL, MODEL_URL; DEFAULT_MODEL.parent.mkdir(exist_ok=True); urlretrieve(MODEL_URL, DEFAULT_MODEL)"
.\.venv\Scripts\python.exe demo_hand_tracking.py --camera 0
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Press **Q** or **Esc**, or close the preview window to exit. `--camera 1` selects
another device, `--stable-frames 4` requires a longer hold, and `--model PATH`
chooses a different local model path. The dashboard keeps the mirrored feed
at its original aspect ratio and shows landmarks in the video. Its sidebar shows
tracking status, whether a pose is still being confirmed, handedness, the
gesture guide, and smoothed processing/display FPS. This standalone demo
reports gestures without connecting to the 3D scene.

The webcam dependencies are optional for the manipulation demo and the automated
tests, which still run with `requirements.txt`. The camera session uses
[MediaPipe Tasks Hand Landmarker](https://developers.google.com/edge/mediapipe/solutions/vision/hand_landmarker?tab=Python)
in VIDEO mode with the official float16 task bundle. Setup downloads the model
explicitly. Startup checks the local file. OpenCV flips and processes frames in memory
on the local machine, without recording, uploading or saving footage.

### Gesture rules

Keep the full hand visible and roughly facing the camera. Roll in the image plane
and either handedness are supported by the geometric rules. Edge-on poses,
foreshortened fingers, poor lighting, partial occlusion, and very rapid motion
can cause missed or mistaken classification. MediaPipe may still estimate
landmarks for an occluded hand, so an occlusion may not always cause tracking loss.

| Gesture | Pose | Output |
| --- | --- | --- |
| `point` | Index straight and the other three fingers curled | Index tip `pointer_xy`. One scene pick per hold. |
| `pinch` | Thumb and index tips close with index PIP bend at most 80° | Wrist `hand_xyz` every active frame for translation. |
| `fist` | All four fingers curled | Wrist `hand_xyz` every active frame for rotation. |
| `spread` | All four fingers straight, thumb separated from index | Thumb–index `distance` every active frame for scaling. |
| `reset` | Index and middle straight and separated, ring and pinky curled | One activation edge calls `reset_selected()`. |
| `unknown` | A valid but unrecognized or still-confirming pose | Neutral sample. |
| `none` | No valid controlling hand | Neutral sample and immediate release of any active gesture. |

Straight fingers bend at most 30° at PIP and 35° at DIP. Curled fingers
bend at least 65° at PIP. These are changes in bone direction, with 0° for
a straight joint. Distances use aspect-corrected MediaPipe landmark coordinates
divided by wrist-to-middle-knuckle length. Pinch enters at 0.28 palm lengths
and stays eligible to 0.42 palm lengths. Both are configurable on
`GestureRecognizer`. Spread requires 0.55 palm lengths between thumb and index,
and reset requires 0.35 between the index and middle fingertips. Pinch wins
over other eligible poses. The remaining checks run in fist, point, reset,
then spread order.

The recognizer confirms a pose after three consecutive frames by default.
The first mismatch releases the prior action, so there is no movement
while a replacement pose is being confirmed. The first hand is the one with
the largest estimated palm, with coordinate and handedness tie-breaks.
Subsequent frames prefer the nearest matching wrist within 1.5 previous palm
lengths in the image plane. When both handedness labels are available they must
agree. If the match is lost, the recognizer emits a neutral frame before a
new hand takes control. Hands that cross or are mislabelled can still interrupt
tracking or confuse their identity.

### Output and scene connection

- `HandTrackingSession.read()` returns a `TrackingFrame` containing a mirrored
  BGR preview, an immutable `GestureResult`, and an optional error. A failed
  read or inference returns an invalid result and closes the session.
- `timestamp_ms` is strictly increasing monotonic milliseconds within the
  session. `tracking_valid` indicates that a usable hand is present, and
  `hand` contains the MediaPipe handedness label and 21 landmarks in model
  order. There is no gesture confidence field.
- `landmarks` and `pointer_xy` use the mirrored frame, with X right and Y down.
  X and Y are fractions of width and height, respectively, and predictions
  near the edge can extend beyond the frame. Landmark Z is MediaPipe's
  wrist-relative depth in image-width-like units, with smaller values closer
  to the camera. For geometry, Y is multiplied by height divided by width.
- `hand_xyz` is the mirrored wrist position in workspace input axes
  `(x, 1 - y, 0)`. This prototype supports planar movement and two rotation
  axes. A single wrist-relative landmark Z does not provide stable absolute
  depth motion. `distance` is a dimensionless thumb–index separation in palm
  lengths. Unused measurements are `None`.
- `activated` is true on the first frame of any confirmed action. `released`
  gives the previous action when it ends. A valid hand can return `unknown`
  with no active measurements. `confirming` distinguishes a recognized pose
  awaiting consecutive frames from an unrecognized pose.

Keep one `HandGestureAdapter(gestures, pick=pick_at_preview_xy)` beside the
existing `GestureMapper`. Call `adapter.update(result)` on the input thread
once for each fresh result in order. The pick callback receives mirrored
normalized image coordinates and returns a registered scene object ID or
`None` for a real miss. The renderer owns projection and picking. The adapter
latches the picked target at point activation and forwards it for the mapper's
normal confirmation, so moving the pointer during a hold does not cause a
second selection. Without a callback, a point is neutral. The mapper
still handles continuous confirmation, smoothing and fresh anchors, and
the existing controller still computes and bounds every transformation.
Reset uses the selected object's original pose and preserves selection.

For OpenGL integration, own a single `HandTrackingSession` on a capture worker
and forward results in order to the main input loop. Only the standalone preview
owns an OpenCV window. Forward a terminal invalid result before handling a read
error, and call `adapter.clear()` if the worker exits, tracking is disabled or
results stop arriving. Do not reuse the last result on each render tick.
This checkout has the terminal manipulation demo and the webcam preview.
A renderer and final UI can consume the same result without changing either demo.

### Troubleshooting and manual checks

- If the camera will not open, allow desktop apps to access the camera in Windows,
  close other camera apps, and try another index. A disconnected camera should
  report an error and release the session.
- For a missing, empty or unreadable model, repeat the download command or pass
  `--model`. If OpenCV cannot create a preview, use a desktop session with the
  GUI-capable dependency from `requirements-tracking.txt` and avoid mixing
  headless or other OpenCV wheel variants in the same environment.
- On each hand, hold every pose close to and farther from the camera. Verify the
  reported side, visible landmarks and gesture, and check that an in-between
  pose shows `unknown`.
- Remove the hand completely and try partial occlusion. Confirm that loss shows
  `none` and reacquisition requires a fresh hold. With two visible hands,
  verify control stays with the first tracked hand until it is lost.
- Switch directly from pinch to fist and from spread to reset. Check that the
  sidebar shows confirmation before highlighting the new gesture. In the
  integrated scene, check that reacquisition does not jump the object.
- Try an unavailable camera index, then repeat with a working one. Exit with
  Q, Esc, and the window close button in separate runs. Confirm the camera
  can be reopened immediately.
