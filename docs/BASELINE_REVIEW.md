# Baseline review (before changes)

Reviewed 2026-12-18 on branch `main` at commit `241b592`
("fix: improve anticlockwise rotation with wrist tilt detection"). The working tree was
clean. All work since then is on the local branch
`feature/camera-reliability-and-precision`.

## Environment

| Item | Observed |
| --- | --- |
| Python | `.venv\Scripts\python.exe`, Python 3.12.7 |
| Key packages | mediapipe 1.4.0, opencv-contrib-python 5.1.0.95, numpy 2.5.5, pygame 2.6.1, PyOpenGL 4.0.0 |
| pytest | not installed; the suite uses `unittest` |
| Launcher | `Start Lakeside Studio.cmd` runs `.venv\Scripts\python.exe demo_gesture_workspace.py` |
| Webcam | index 0 only (indices 1 and 2 do not exist) |
| Other camera users | Microsoft Teams was running; it did not hold the camera (probe got frames) |
| AGENTS.md | none in the repository |
| Windows | Controlled Folder Access is on. Git Bash cannot write under Documents, but the venv's Python can. |

## Architecture (actual entry point)

```
Start Lakeside Studio.cmd -> demo_gesture_workspace.py  (pygame + OpenGL window, render loop)
    camera thread: HandTrackingSession (src/hand_tracking.py)
        cv2.VideoCapture(0) -> flip -> MediaPipe HandLandmarker (VIDEO mode)
        -> GestureRecognizer (src/gesture_recognition.py): point/pinch/fist/spread/reset
    queue -> render loop:
        point  -> pick_at_preview_xy (src/graphics/picking.py) -> select
        pinch  -> HandGestureAdapter -> GestureMapper (incremental smoothed deltas) -> translate
        fist   -> MemoryGame.track_turn (challenge: twist/slide turn) or GestureMapper rotate (free)
    ObjectManipulator (src/object_manipulation.py) owns selection + bounded transforms
    MemoryGame (src/memory_game.py): ready -> study -> shuffle -> play -> result, plus "free"
    Hud (src/hci_ui.py) draws the overlay; tabletop.py draws the lakeside art and props
```

The nested folder `gesture-3d-workspace/` is an **empty gitlink** (mode 160000, commit
`8ac5a8b`, no `.gitmodules`). It is a submodule pointer committed by accident, contains no
files and is not imported by anything. It was left untouched.

## Camera startup: what really happened

The app **did** request capture at startup (`start_camera()` is called in `main()`). The
"C Start camera" text appears in the preview area whenever the state is not "on", so it
does not mean capture was never requested.

Run of the real entry point (console output, abridged):

```
Starting camera...
RuntimeError: Hand Landmarker model missing or empty at ...\models\hand_landmarker.task.
Download https://storage.googleapis.com/.../hand_landmarker.task and save it there ...
Camera worker stopped.
Camera error: Hand Landmarker model missing or empty ...
```

**Root cause:** `models/hand_landmarker.task` did not exist. `models/*.task` is gitignored,
so a fresh clone never has it. `HandTrackingSession.__enter__` checks the model before it
touches the camera, so the webcam was never opened. The UI mapped every worker error and
every "stopped" message to the single label **CAMERA UNAVAILABLE**, which hid the real cause.

Hardware probe (separate process, same venv, frames kept in memory only):

```
index 0  DSHOW -> OK  5 frames  640x480
index 0  MSMF  -> OK  5 frames  640x480
index 0  ANY   -> OK  5 frames  640x480
index 1/2      -> cannot open (no device)
```

The webcam hardware, drivers and Windows privacy settings were fine.

## Other baseline findings

| Area | Finding |
| --- | --- |
| Camera states | Only on/off/unavailable. No starting state; no distinction between model, tracker, open and frame failures. |
| Valid frames | `isOpened()` alone counted as success; no warm-up frames were required. |
| Read failures | One failed `read()` ended the session. |
| Duplicates | `C` could start a new thread while an old one was still closing (join timeout 3 s, then ignored). |
| Drag | Incremental smoothed deltas: the filter lag meant the object moved less than the hand, with no anchor. |
| Pinch release | Released on the first mismatching frame, so a one-frame flicker split a drag. |
| Tracking loss | Cleared after 0.5 s without results, but a hand reappearing mid-pinch could grab again at once. |
| Rotation snap | Hidden auto-snap to 30 deg on release (within 7 deg), not visible and not optional. |
| Undo/redo, precision, cancel | Not present. |
| Challenge | Score 60 position + 40 angle; zero position credit at 3.18 units; no timer; target kept as a mutable deep copy; no per-object directions. |
| Resizing | Fixed 1000x700 window with hard-coded HUD coordinates. |
| Save/load | Not present. |

## Baseline tests

`.\.venv\Scripts\python.exe -m unittest discover -s tests -v` -> **59 tests, OK** (1.6 s).
