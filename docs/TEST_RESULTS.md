# Test results

Date: 2026-12-18. Machine: Windows 11 Pro laptop, built-in webcam (index 0), Python 3.12.7
in `.venv`. Branch `feature/camera-reliability-and-precision`.

**PASS** = observed working in this run. **NOT VERIFIED** = not demonstrated on real
hardware (unit tests may still cover the logic). Mocked tests prove state logic and cleanup
only; they do not prove that a real camera or real gestures are reliable.

## Automated tests

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

| Run | Result |
| --- | --- |
| Baseline (`main` @ 241b592) | 59 tests, OK |
| After changes | **106 tests, OK** (1.7 s) |

Four baseline tests were updated because their contract changed on purpose:
- Camera open now passes an explicit backend (`VideoCapture(3, CAP_DSHOW)`), and `auto`
  tries two backends.
- A camera must deliver warm-up frames before it counts as open, so the mocks now
  supply frames.
- A single dropped frame no longer ends a session (`max_failed_reads=1` keeps the
  old test's meaning).
- Snapping a turn on release now happens only when angle snap is switched on
  (`angle_snap = 15`); the old hidden 30 deg snap is gone.

New tests (47):

| File | Covers |
| --- | --- |
| `tests/test_camera_controller.py` | off -> starting -> active -> off; no duplicate workers/handles; model-missing vs tracker vs open vs no-frames errors; lost frames mid-session; unexpected exceptions; retry and index change; cancel during start-up; stale messages ignored; atomic model download, with progress and cleanup on failure |
| `tests/test_hand_tracking.py` (added) | auto backend tries DSHOW then MSMF and releases each; tracker failure never opens the camera; brief dropped frames tolerated |
| `tests/test_interaction.py` | one drag = one history entry; undo/redo; new action clears redo; key bursts merge, pauses split; reset undoable; keys can't split a drag; cancel restores; anchored drag and precision gain; grid and angle snap; 350 + 20 = 10 deg wraparound; A anticlockwise / D clockwise; pinch drag follows the hand; pinch flicker debounced; tracking loss stops at once and needs a fresh grab; cancel disarms; no grabs over the HUD; fist hold time; challenge fist turn in both directions is one entry; One Euro filter jitter/convergence; letterbox mapping |
| `tests/test_challenge_and_scenes.py` | angle wraparound and symmetry; exact answer = 100, small errors < 100, far = 0 (clamped); wrong column = 0 position points; direction wording; scrambled start <= 40 for 60 seeds; timer starts at reconstruction and freezes at submit; target data independent of the drawn target; retry keeps target; no hidden snap; save/load round trip, no temp files left, 13 malformed files rejected without touching the scene |

## Camera diagnosis (real hardware)

| Check | Result | Evidence |
| --- | --- | --- |
| App uses the project venv | PASS | Launcher calls `.venv\Scripts\python.exe`; probe printed that interpreter |
| Original failure reproduced | PASS | Console: `RuntimeError: Hand Landmarker model missing or empty at ...models\hand_landmarker.task` |
| Webcam hardware | PASS | `tools/camera_probe.py`: index 0 gives 5 valid 640x480 frames on DSHOW, MSMF and ANY; indices 1-2 do not exist |
| Model download (official URL) | PASS | 7,819,105 bytes, valid zip bundle, progress 0% -> 100% |
| Full session (model -> tracker -> camera -> frames) | PASS | `Camera 0 via DSHOW`; 51 frames in 3 s (about 17 fps including hand inference) |
| Missing model now named correctly | PASS | `Camera error [model_missing]: Hand Landmarker model missing ...` |

## GUI checks (real app, real webcam)

Screenshots were taken with the webcam preview hidden (`--no-preview` / **I**), so no webcam
image was captured or stored.

| Check | Result | Notes |
| --- | --- | --- |
| Start app from launcher | PASS | `& '.\Start Lakeside Studio.cmd'` (also with `--no-preview` / `--no-camera`) |
| Start camera | PASS | STARTING CAMERA shown while opening, then "Camera active: Camera 0 via DSHOW" |
| Valid camera frames | PASS | Required by code (2 warm-up frames) and seen in probe and session runs |
| Hand detection | PASS (uncontrolled) | HAND TRACKED badge and the hand cursor appeared while a hand was in view; NO HAND DETECTED shown when not. Not a scripted test. |
| Select and move every object with gestures | NOT VERIFIED | Live hand input produced history entries "Move camera" (pinch) and "Tilt Camera" (fist). Mug and cactus were not observed, and these weren't controlled. **Needs the user.** |
| Rotate clockwise and anticlockwise with a fist | NOT VERIFIED | Logic unit-tested both ways. **Needs the user.** Keyboard A (anticlockwise) PASS in the GUI; D unit-tested. |
| Lose and reacquire tracking safely | NOT VERIFIED | Unit-tested (stop at once, fresh grab needed). **Needs the user.** |
| Undo and redo an accidental manipulation | PASS | An accidental live-hand "Tilt Camera" was undone. Mouse drag: undo restored, redo re-applied. |
| One drag = one undo step | PASS | 3 mouse drags -> Undo 3; 6 A presses -> 1 step |
| Toggle precision and snapping | PASS | Status line shows PRECISION / GRID / 15 deg SNAP. Precision drag moved visibly less; grid arrow moves are 0.25-unit steps. |
| Complete a challenge and inspect feedback | PASS | Mouse/keyboard: Accuracy 66/100, Time 24.3 s, per-object points, errors and suggestions; directions checked against the two panels (`docs/screenshots/results-feedback.png`) |
| Retry same layout | PASS | Same target, attempt counter, history cleared |
| Camera stop/restart | PASS | Stop button -> CAMERA OFF. Another process then opened camera 0 and got frames (handle released). K cycled 1, 2, 3 (errors) and back to 0 -> active again. |
| Camera error message | PASS | Index 1: "Camera could not be opened ... no device answered (tried DSHOW, MSMF)" with Retry / Cam K |
| Esc cancel during a live mouse drag | NOT VERIFIED | The automation tool cannot press a key while holding the mouse button; unit-tested |
| Save / load | PASS | Ctrl+S wrote `saves/free_play_scene.json`; T reset; Ctrl+O restored the layout |
| Resize | PASS | Drag-resize and maximize keep the artwork letterboxed; clicking still selects the right object. Once, the first click right after a drag-resize was ignored; the second worked. |
| Close cleanly | PASS | Esc / window close -> `Camera released (worker alive: False)`, no Python process left |
| Fallback without the camera | PASS | `--no-camera`: full challenge with mouse and keyboard |

## Observed usability issue (fixed)

During live testing, a hand resting in view entered a fist pose and tilted the selected object
several times without any intention. Fist and spread now have to be held about 0.3 s
(`DWELL_FRAMES = 5`) before they act. Point-select and pinch still react immediately. This
is a reasoned change, not a user-tested one.

## Not measured

No usability study, completion-time study, accuracy study or frame-time profiling was done.
The 17 fps figure is a single 3-second count on this laptop.
