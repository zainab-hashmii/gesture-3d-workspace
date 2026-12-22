# GestureQuest 3D interaction design

## Flow

Welcome opens either a seven-step practice session or Level Select. Practice uses a separate mug, controller and history. Next and Skip work without tracking. Replaying from Help preserves the previous session and pauses active play. Closing Help restores the previous playing or paused state. Start Level 1 at the end of the tutorial enters Foundations directly. Skip opens level selection.

From Level Select, Foundations waits for Start Game. Memory Challenge starts with five seconds of study time and shortens the preview with each new level. A shrinking line shows remaining time. The game automatically begins unassisted play without outlines, hints or live accuracy. Restart and retry return to Preview. Only Playing accumulates monotonic time. Submitting freezes the score and stops input. Inspect scene shows the final arrangement. Alignment alone never submits an attempt. With outlines enabled, the Submit button displays live accuracy. Passing attempts trigger confetti. Next Level has keyboard focus after every submission. Try Again, Level Select and Inspect scene remain available. Scene changes recreate history. Pause preserves it.

## Camera consent

The main app checks session consent before creating a tracking session, opening or cycling a device. The permission dialog pauses play. Escape and Not now dismiss it without capture. Allow camera starts a worker. Windows may still refuse access. Camera errors distinguish model or inference failures from device failures. The app never changes Windows settings. Processing uses a mirrored local frame and the optional diagram uses landmark coordinates.

## Geometry and input

The app starts maximized. F11 switches between the desktop and the previous window size. The canvas dimensions follow the client area. Control density responds to DPI and available height, with the remaining width reserved for the scene. The OpenGL viewport uses the scaled central rectangle. Pointer hit testing maps back to that rectangle before unprojection. The view button changes magnification while preserving the XY plane and Z turn axis.

Each frozen Pose holds a stable ID, XY position, Z rotation and fixed scale 1.55. Depth, X tilt and Y yaw stay zero during the challenge. The renderer reuses the actual display lists and perspective matrices for isolated depth passes. OpenCV traces projected foreground boundaries and holes. Inverse projection isolates the camera lens above local Z 0.30. Cached contours invalidate on matrix, zoom or window changes. Targets remain visible through intervening props by design. Self-occlusion follows the model depth buffer. The selected contour can also show through a foreground prop. Readback and CPU contour drawing can limit frame rate on slower GPUs. Picking uses existing approximate editable prop bounds. Guides have no pick IDs in the editable scene.

A mirrored, aspect-corrected camera image drives both hands identically. The vector from the wrist to the mean of MCPs 5, 9, 13 and 17 gives the palm angle. A short vector or small projected palm area rejects edge-on geometry. The fallback is to stop and wait for release and a fresh gesture. A change over 48° per sample is rejected. The relative turn sums shortest signed angle differences, smooths with factor 0.52, ignores the first 1.2° of jitter and applies the relative offset to the starting Z angle. Leftward from upright means positive, anticlockwise. This measures one projected angle. It cannot recover full 3D orientation.

### Automatic actions

Show an open palm to arm. The index fingertip maps from the camera image into the scene. Hold a point on a prop for 420 ms to select it. The progress arc resets on a miss. A thumb–index pinch moves the selected prop relative to the initial wrist position. A closed fist starts a Z turn. As an alternative, make a V with the index and middle fingers and slide sideways. The V uses horizontal wrist displacement, 270° per full image width, rather than palm orientation. The shared recognizer calls this pose RESET for the older standalone demo. Studio maps it exclusively to a turn. Thumb–index contact is tested first, excluding overlap from fully tucked fingers. The hand tracker confirms three consecutive classifications before activation.

The gesture and selected ID stay fixed throughout a transaction. A mismatching pose freezes updates. Three unclassified observations end a pinch without rearming it. Three mismatches require a release before another action. Open fingers finish the transaction, and losing the hand immediately disarms it. Briefly unreliable orientation pauses integration and the next good sample anchors again. One continuous action gives one undo entry. Help and pause disarm the controller. A mouse edit excludes hand input.

### Level models

The toy airplane has a propeller, wheels and raised tail. The house has an offset chimney, door and window. The lamp has a hinged arm and sloping shade. The OpenGL display lists and part-based ray tests both use src/graphics/miniatures.py. Picking approximates curved parts with oriented bounds. Targets use the same depth pass as Foundations.

## Scoring

| Level | Model target triples (X, Y, degrees) | Position tolerance | Angle tolerance |
| --- | --- | --- | --- |
| Foundations | Mug, camera, cactus · (−2.5, .75, 15), (.25, 1, −15), (2.75, .75, 15) | .32 | 10° |
| Memory Challenge | Toy airplane, small house, desk lamp · (2.75, .8, 45), (−2.75, .8, −30), (0, 1, −45) | .20 | 6° |

Foundations props start at Y −1.75 and zero turn, with X −2.75, 0 and 2.75. Level 2 starts at Y −1.70 with X −2.8, 0 and 2.8 and zero turn. XY bounds are [−3.5, 3.5] and [−2, 1.5]. All six models have asymmetric details, so a full 360° is the only equivalent turn.

For each prop, position accuracy is 100 × max(0, 1 − Euclidean XY distance / 7). Seven units span the editable width. Rotation accuracy is 100 × (1 − absolute shortest angle / 180). Average each component across the three IDs, then weight the components equally. Time has no effect on accuracy. A pass requires at least 90% overall and both tolerances on every prop. The guide reports distance and the largest remaining axis direction. A solid cyan contour and check mark denote alignment.

Version 1 Foundations passes retain their unlock. Old Level 2 records are excluded because the prop set changed. Schema version 2 stores best passing accuracy and elapsed seconds by level and assistance category, breaking equal accuracy by shorter time. The reached field stores the highest available zero-based index independently of passing records. A memory result and an assisted result describe different tasks and are tracked separately.

## Contrast

The automated test linearizes sRGB and compares relative luminance. Off-white #faf6ff on #21192c measures 15.88 to 1, and on hover #493659 it measures 10.07 to 1. Dark #140f1c on lavender #d3a6ff measures 9.57 to 1. Muted #ad99bf on dark measures 7.25 to 1. Cyan #54f6fa on dark measures 14.30 to 1. Control boundaries measure 6.52 to 1 against panels and 4.14 to 1 against hover. Text, check marks, line patterns and focus rings supplement color.
