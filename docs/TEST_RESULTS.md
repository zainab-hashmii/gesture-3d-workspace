# Verification on Windows · 22 December 2026

Python 3.12.7, pygame 2.6.1, SDL 2.28.4, OpenCV 5.1.0, desktop OpenGL. All commands run from the repository root using the existing environment.

~~~powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests
.\.venv\Scripts\python.exe demo_gesture_workspace.py --no-camera --quit-after 2
.\.venv\Scripts\python.exe tools\verify_studio.py
~~~

The baseline passed 129 tests. The revised suite passed 139. The desktop harness uses a temporary progress file and projects editable model centers into an actual OpenGL window. It sends mouse and keyboard events and runs a separate synthetic landmark sequence through the recognizer. Scores and elapsed times from that harness describe automated input.

| Check | Result | Evidence |
| --- | --- | --- |
| Unit tests | PASS | 139 tests, zero failures |
| Launch and shutdown | PASS | Timed launch of the root application |
| Automatic controls | PASS | No transform tool buttons or tool selection state. Left drag moves and right drag turns |
| Selection, movement, turn and release with synthetic landmarks | PASS | Projected point dwell selected the camera, pinch moved it, fist swept through +30° and −30°, and V slide turned with fixed position |
| Pinch and fist precedence | PASS | Extended index contact with curled other fingers stays a pinch. Tucked fingertips overlapping inside a fist stay a fist |
| Pose locking and loss | PASS | Synthetic cross-action noise, deliberate neutral transition, angle wrap, first frame anchoring, disarm on loss and one history entry per edit |
| Mouse and keyboard fallback | PASS | Both levels solved by dragging. Keyboard rotation, Undo, Redo and Undo verified in the window |
| Help and pause | PASS | All three pages opened during play, timer frozen. Closing returned to play. Tests also checked already-paused return and gesture isolation |
| Tutorial | PASS | Manual Next, Back, Skip and Replay exercised in the app. Synthetic hand turns and sandbox isolation exercised by tests |
| Window sizes, F11 and picking | PASS | 1366 × 768 and 1920 × 1080. F11 toggled and restored both sizes. Projected editable centers picked correctly after transitions |
| New models and scoring | PASS | Independent airplane, house and lamp part sets. Level 1 scored 99.98% and Level 2 scored 99.95% in automated runs. Empty outline centers were unselectable |
| Progress | PASS | Legacy Foundations unlock retained. Old Level 2 performances excluded. Confirmation and reset tested on a temporary file |
| Consent and release | PASS | Not now left the worker off. Authorized Allow started camera 0 via DirectShow. Worker exited at the end |
| Live hand detection and pinch displacement | PASS | Tracker received a hand and pinch movement reached 1.29 workspace units |
| Live pointing dwell | NOT VERIFIED | No completed dwell in the live run |
| Live fist rotation in both directions | FAIL | Observed offsets ranged from 0° to +4.69°. No translation during the detected turn. The run did not establish reliable two-way turns |
| Live revised classifier and V slide | NOT VERIFIED | Added after the live check. Synthetic input passed. No second live run |
| Hands-only challenge completion | NOT VERIFIED | Both levels were completed with mouse input |

## Live findings

The first approved live check reached Active after 3.4 seconds. Six pinch releases and two rotation releases were observed. The trace measures app output, with no independent measurement of the user's wrist angle. A separate regression exposed folded index and thumb tips overlapping in projection. The classifier now compares the tip reach with the index joint before allowing an apparent pinch on a tucked hand. A distinct two-finger V and horizontal wrist slide offers another turn that does not depend on palm angle. The synthetic sweep confirms the math and routing only.

The camera was released. No webcam footage was saved or uploaded. The PNG files are application framebuffers from camera-off runs.

## Previous build only ? automatic completion (superseded by manual submission)

PASS — Partial alignment, interrupted alignment, preview, tutorial and pause did not win. One sustained pass froze the timer and edit, saved once, and stayed frozen across repeated checks. Replay and level changes cleared the hold and animation. The camera-off desktop harness completed both levels with mouse input, waited through the overlay, inspected each scene and exercised Continue and Replay.

[Foundations celebration](screenshots/studio-celebration1.png) · [Final celebration](screenshots/studio-celebration2.png)

## Captures

[Gesture cards](screenshots/studio-help0.png) · [Mouse and keyboard](screenshots/studio-help1.png) · [How to play](screenshots/studio-help2.png) · [Tutorial](screenshots/studio-tutorial.png)

[Fullscreen](screenshots/studio-fullscreen.png) · [Consent](screenshots/studio-consent.png) · [Pause](screenshots/studio-paused.png) · [Mouse rotation](screenshots/studio-rotation.png)

[Foundations](screenshots/studio-level1.png) · [Level 1 results](screenshots/studio-results1.png) · [Level 2 preview](screenshots/studio-preview2.png) · [Level 2 targets](screenshots/studio-level2.png) · [Aligned models](screenshots/studio-aligned2.png) · [Completion](screenshots/studio-completion.png)
