# Intelligent 3D Workspace Using Hand Gestures

CS-337 HCI & Computer Graphics · Part 3, Object Manipulation & Transformations · Zainab Hashmi (CMS 501868)

Select and transform cubes, spheres, and pyramids through one controller shared by gesture and manual inputs. The standalone terminal demo plays a simulated gesture session and prints feedback, object poses, and a model matrix. It runs with Python 3.12 and NumPy.

## Lakeside Memory app (main demo)

`demo_gesture_workspace.py` (window title "Lakeside Memory | Hand Tracking") shows a
lakeside scene with a mug, a camera and a cactus. It has a **free-play** sandbox and a
**memory challenge**. Hand gestures, mouse and keyboard all drive the same objects, and
mouse/keyboard work at all times, with or without a camera.

### Install (Windows, verified on this machine with Python 3.12.7)

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-graphics.txt -r requirements-tracking.txt
```

The hand model (`models/hand_landmarker.task`, about 7.8 MB, from Google's official
MediaPipe bucket) is **not** in Git. The first time the camera starts, the app downloads it
once, shows progress in the camera panel, and saves it atomically. If the download fails it is
not retried automatically; press **C** to try again. To fetch it in advance instead:

```powershell
.\.venv\Scripts\python.exe -c "from src.hand_tracking import DEFAULT_MODEL; from src.model_download import download_model; download_model(DEFAULT_MODEL)"
```

### Launch

Double-click `Start Lakeside Studio.cmd`, or from PowerShell in the project folder:

```powershell
& '.\Start Lakeside Studio.cmd'
```

The launcher always uses `.venv\Scripts\python.exe` and forwards options:

| Option | Effect |
| --- | --- |
| `--camera N` | Webcam index (default 0). **K** also cycles 0-3 in the app. |
| `--backend auto\|dshow\|msmf\|any` | OpenCV backend. `auto` tries DirectShow, then Media Foundation. |
| `--no-camera` | Start with the camera off (mouse/keyboard only). |
| `--no-preview` | Hide the small webcam preview (**I** toggles it). |
| `--no-download` | Never download the model; report "Hand model missing" instead. |
| `--model PATH` | Use another `hand_landmarker.task`. |

### Camera states

The top-left badge always shows a text label next to its colour:

| Badge | Meaning |
| --- | --- |
| CAMERA OFF | Camera released. Press **C** or click **Start**. |
| STARTING CAMERA | Worker is downloading/loading the model or opening the camera. The window stays responsive; **C** cancels. |
| HAND TRACKED | Valid frames are arriving and a hand is detected. |
| NO HAND DETECTED | Camera works, but no hand is in view. |
| CAMERA ERROR | The camera panel names the cause: *Hand model missing*, *Model download failed*, *Hand tracker failed to start*, *Camera could not be opened*, *Camera sent no frames*, *Camera stopped sending frames*. **C**/**Retry** tries again; **K** switches camera. |

A camera only counts as connected after it delivers valid frames, not just when it "opens".
There is at most one camera worker and one capture handle. Stop, retry, camera switching and
closing the window all release the camera (checked by opening the camera from another process
while the app showed Camera off).

### Controls

| Input | Free play | Challenge (reconstruct) |
| --- | --- | --- |
| Point (index finger) | Select object under fingertip | same |
| Pinch + move, open to drop | Drag (anchored at pinch start) | same |
| Fist (hold ~0.3 s) | Tilt in 3D | Turn: twist the fist, or slide left = anticlockwise, right = clockwise |
| Spread (hold ~0.3 s) / V sign | Resize / reset object | - |
| Left-drag / right-drag / wheel | Move / turn / turn | same |
| 1 2 3 | Select mug / camera / cactus | same |
| Arrows, Q/E | Move X/Y, depth | Arrows move |
| W/S, A/D | Tilt, spin | A/D turn (A = anticlockwise) |
| + / - | Resize | - |
| R / T | Reset selected / all (to defaults) | Reset selected / all (to the scrambled start) |
| Ctrl+Z, Ctrl+Y (or Ctrl+Shift+Z) | Undo, redo | same |
| P | Precision mode (x0.3 motion, 0.05 / 2 deg key steps) | same |
| G / L | Grid snap (0.25 units) / angle snap (15 deg) | same |
| Esc | Cancel the drag/turn in progress (restores its start); if nothing is active, quit | same |
| Ctrl+S / Ctrl+O | Save / load `saves/free_play_scene.json` | - |
| Z/X, V/B, N/M or sliders | Move/rotate/resize sensitivity | - |
| Enter | - | Preview: start now. Reconstruct: submit |
| Space / F / H / C / K / I / F12 | New challenge / free play / help / camera on-off / next camera / preview on-off / save a screenshot to `screenshots/` | |

**Key conflicts resolved:** Esc used to quit immediately. It now cancels an active
manipulation first and quits only when nothing is active. A/D turn the on-screen lean in the
challenge, but spin around the vertical axis in free play (unchanged from before). The help
panel (**H**) is generated from the same tables as this list.

### Undo/redo rules

- One continuous pinch drag, mouse drag, fist turn, tilt or resize = **one** undo step.
- Repeated key presses or wheel clicks of the same kind on the same object within 1 s merge
  into one step.
- Reset (R/T, V sign) and loading a scene are single undoable steps.
- Any new action clears redo. Actions that change nothing are not recorded.
- Ctrl+Z during a drag cancels that drag (same as Esc).
- Mode toggles (P/G/L) are not undoable; they never move objects.
- History is cleared when a new round, a retry or free play starts, so undo never crosses
  between the challenge and free play.

### Memory challenge

1. **Preview**: the target arrangement with a 5 s countdown (Enter starts early).
2. **Shuffle**: the props animate to a scrambled start. Every prop changes column, so the
   start can never already score above 40.
3. **Reconstruct**: the timer starts here. Move and turn the props.
4. **Submit** with Enter. The timer stops.
5. **Results**: target and your arrangement side by side, accuracy, time, best accuracy, and
   per-object feedback. **R** retries the same target (preview shown again, attempt number
   goes up), **Space** starts a new round, **Tab** enlarges the target.

Scoring uses scene data, not pixels (`src/scoring.py`). Only X/Y position and the Z-axis
lean can be changed in the challenge, so only those are scored.

- Position error = X/Y distance in world units. Full credit within 0.15; zero at 2.0
  (75% of the 2.65-unit spacing between target columns); linear in between. 60 points.
- Angle error = shortest signed difference (350 deg vs 10 deg = 20 deg). Full credit within
  5 deg, zero at 90 deg. 40 points. None of the props look the same when rotated, so each has
  one correct angle (the scorer supports a symmetry order for future props).
- Accuracy = mean of the three object scores, clamped to 0-100. An exact answer scores 100.
  Time is reported separately and never affects accuracy.
- Suggestions use the user's view: +X is screen right, +Y is up, and a positive angle
  is anticlockwise (e.g. "Move the mug slightly left", "Rotate the camera clockwise about 20 deg").

The game is a reconstruction task. No claim is made that it improves memory or spatial
reasoning; that would need a user study.

### Save and load (free play)

Ctrl+S writes `saves/free_play_scene.json` (schema `lakeside-scene`, version 1,
kind `free_play`, with each object's id, type, position, rotation and scale) through a
temporary file and an atomic rename. Ctrl+O validates everything (schema, version, kind,
known ids and matching types, finite numbers, workspace bounds, scale limits, no
duplicates or missing objects) before changing anything. A bad file leaves the scene untouched.
Challenge targets and results are never saved in this format.

### Camera troubleshooting

1. Read the camera panel title. *Hand model missing / download failed* is not a camera
   problem: check the internet connection or download the model as shown above.
2. Close the app and run the diagnostic. It tests indices 0-2 on DirectShow, Media
   Foundation and the default backend, and requires real frames. Frames are never saved.
   ```powershell
   .\.venv\Scripts\python.exe tools\camera_probe.py
   ```
3. *Camera could not be opened*: wrong index or no device. Press **K**, or use the index the
   probe reports with `--camera N`.
4. *Camera sent no frames*: another app (Teams, Zoom, Camera, a browser tab) may hold the
   camera; close its video. Or Windows may be blocking access: open **Settings > Privacy &
   security > Camera** and turn on **Camera access**, **Let apps access your camera** and
   **Let desktop apps access your camera**. The app never changes these settings itself.
5. Very dark frames in the probe usually mean a closed lens cover or privacy shutter.
6. If one backend misbehaves, force the other: `--backend msmf` or `--backend dshow`.

### Known limitations

- Webcam landmarks give no metric depth. Pinch moves objects in the screen plane only, and
  depth uses Q/E. "Hand tracked" means MediaPipe found a hand; it is not a calibrated
  confidence.
- Gesture timing constants (One Euro filter, 3-frame release grace, ~0.3 s fist/spread
  hold) were chosen for the ~17 fps measured on this laptop and are not user-tested.
- A hand resting in view can still point-select objects, and a pinch needs no hold time.
  Undo exists for exactly these accidents, and the camera can be turned off with **C**.
- Window resizing letterboxes the fixed 1000x700 artwork, so text is magnified, not re-laid out.
- The F12 screenshot includes the webcam preview if it is visible. Press **I** first to hide it.

See `docs/TEST_RESULTS.md` for what has and has not been verified on real hardware.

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


---

## 3D Workspace & Graphics

Juwairiya Haroon · CMS 505494

### Overview

The graphics module provides a real-time 3D workspace using OpenGL and Pygame. It displays three basic 3D objects: a cube, sphere and pyramid.

The module uses the existing object manipulation system to render translation, rotation and scaling. Users can select objects through keyboard, mouse or hand gestures in the integration demo.

### Setup

Use Python 3.12. From the repository root, run:

```powershell
python -m pip install -r requirements-graphics.txt
```

Run the standalone graphics demo:

```powershell
python demo_workspace.py
```

This demo does not require a webcam.

### Implemented Features

- OpenGL workspace and real-time rendering
- Cube, sphere and pyramid geometry
- Perspective projection
- Front-facing camera
- Ambient and diffuse lighting
- Surface normals and smooth shading
- Depth testing and double buffering
- Ground grid and coordinate orientation indicator
- Selected object highlighting
- Ray casting-based object picking
- Integration with the existing transformation module
- Keyboard and mouse controls

### Module Structure

| File | Purpose |
|---|---|
| src/graphics/shapes.py | Shape geometry and surface normals |
| src/graphics/camera.py | Camera positioning and perspective projection |
| src/graphics/renderer.py | Rendering, lighting, grid, axes, highlighting and virtual pointer |
| src/graphics/picking.py | Ray casting and object intersection calculations |
| demo_workspace.py | Standalone graphics demo |
| demo_gesture_workspace.py | Experimental hand gesture integration demo |
| requirements-graphics.txt | Graphics dependencies |
| tests/test_picking.py | Automated object picking tests |

### Keyboard and Mouse Controls

| Input | Action |
|---|---|
| 1 | Select cube |
| 2 | Select sphere |
| 3 | Select pyramid |
| Left mouse click | Select object |
| Click empty space | Clear selection |
| Arrow keys | Move selected object |
| W / S | Rotate around X-axis |
| A / D | Rotate around Y-axis |
| = | Increase size |
| - | Decrease size |
| R | Reset selected object |
| T | Reset all objects |
| Esc | Exit application |

### Computer Graphics Concepts

The cube and pyramid are constructed using manually defined vertices and faces. The sphere is generated using GLU.

Surface normals are used to calculate lighting. Cube normals are defined manually, pyramid normals are calculated using cross products, and sphere normals are generated using GLU.

Perspective projection provides a realistic view of the 3D scene. Depth testing ensures that objects closer to the camera correctly hide objects behind them.

The grid provides a spatial reference, while the coordinate indicator shows the orientation of the X, Y and Z axes.

### Transformation Integration

The renderer uses the existing SceneObject and ObjectManipulator classes.

Each object's model matrix is applied using:

```python
glMultMatrixf(obj.opengl_matrix())
```

The renderer does not maintain separate transformation values. It displays the latest object position, rotation and scale calculated by the manipulation module.

Selected objects are identified using controls.selected_id and highlighted with a yellow bounding box.

### Object Picking

Object picking is implemented using ray casting.

Screen coordinates are converted into a 3D ray using gluUnProject. The ray is transformed into each object's local coordinate system using its inverse model matrix.

Intersection calculations determine whether the ray hits a cube, sphere or pyramid. If multiple objects are intersected, the nearest object is selected.

The picking functions return an object ID or None when no object is intersected.

Available functions:

```python
pick_at_screen_xy(x, y, controls)

pick_at_preview_xy(pointer_xy, controls)
```

The second function accepts normalized webcam coordinates and allows integration with the hand tracking module.

## Experimental Hand Gesture Integration

> **Historical section.** `demo_gesture_workspace.py` has since become the
> Lakeside Memory app. Its current setup, controls and camera behaviour are
> documented in [Lakeside Memory app](#lakeside-memory-app-main-demo) at the top
> of this README; the notes below describe the earlier integration milestone.

A separate integration demo connects the graphics, hand tracking and object manipulation modules.

This demo is intended to verify compatibility between the three modules before final HCI integration.

### Setup and Execution

Install both graphics and tracking dependencies:

```powershell
python -m pip install -r requirements-graphics.txt
python -m pip install -r requirements-tracking.txt
```

Ensure that the MediaPipe hand tracking model has been downloaded using the instructions in the Hand Tracking section of this README.

Run:

```powershell
python demo_gesture_workspace.py
```

The application opens a 3D workspace and a separate webcam preview.

### Integration Architecture

The integration follows this sequence:

Webcam
-> HandTrackingSession
-> HandGestureAdapter
-> GestureMapper
-> ObjectManipulator
-> OpenGL Renderer

Webcam capture and gesture recognition run on a separate worker thread.

Tracking results are transferred through a queue to the main application thread, where object transformations, picking and rendering are performed.

The webcam session is requested to stop when the application closes.

### Gesture Controls

| Gesture | Action |
|---|---|
| Point | Select object |
| Pinch and move | Translate selected object |
| Fist and move | Rotate selected object |
| Spread | Resize selected object |
| Two extended fingers | Reset selected object |

A virtual crosshair displays the detected pointing position in the 3D workspace.

Keyboard and mouse controls remain available during gesture interaction.

### Current Integration Status

The following features have been manually verified:

- Webcam and graphics workspace operate together.
- Gesture-based translation works.
- Gesture-based rotation works.
- Gesture-based scaling works.
- Gesture-based reset works.
- Gesture-based selection works but requires usability improvements.
- Virtual fingertip cursor assists with object selection.

### Known Limitations

- Pointing currently selects a target when the gesture is activated. Moving the pointer during the same hold does not continuously select new targets.
- Gesture-based selection requires accurate fingertip positioning.
- Webcam preview and 3D workspace are separate windows.
- Gesture translation is limited to horizontal and vertical movement.
- No physics or collision detection is implemented.
- The ground grid is only a visual reference.
- Gesture sensitivity controls are not yet available in the interface.

### Recommendations for Final HCI Integration

- Combine the webcam preview and 3D workspace into a single interface.
- Add real-time gesture recognition feedback.
- Add adjustable gesture sensitivity.
- Improve pointing through dwell-based selection.
- Add hover highlighting and selection confirmation feedback.
- Improve cursor smoothness.
- Provide a visible webcam status indicator and camera controls.
- Perform usability testing after complete integration.

These improvements should be coordinated with the respective module owners during final integration.

### Testing

Run all automated tests:

```powershell
python -m unittest discover -s tests -v
```

The graphics picking tests cover:

- Cube intersection
- Sphere intersection
- Pyramid intersection
- Missed intersections
- Translated object picking
- Nearest-object selection

Manual testing covers graphics rendering, lighting, highlighting, keyboard and mouse controls, transformations and live gesture integration.

### Scope

The graphics module and preliminary gesture integration demo are implemented. Final HCI controls, usability improvements and the integrated user interface are handled in the final integration stage.
