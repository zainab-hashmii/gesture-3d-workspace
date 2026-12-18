# 3-minute demo script

Before the demo: close Teams/Zoom video, sit about 50-70 cm from the webcam in even light,
and run `tools\camera_probe.py` once if the camera has not been used today.

| Time | Do | Say |
| --- | --- | --- |
| 0:00 | Double-click `Start Lakeside Studio.cmd`. Point at the badge as it goes STARTING CAMERA -> NO HAND DETECTED -> HAND TRACKED when you raise your hand. | "The camera starts in the background, so the window never freezes. The badge always says in words what the camera is doing. Video stays on this computer." |
| 0:20 | Press **C** (CAMERA OFF), then **C** again. | "Turning the camera off really releases it. If something fails, the panel names the cause, like a missing model or no frames, instead of a vague 'unavailable'." |
| 0:35 | Press **F** (free play). Point at the mug, pinch, move, open your fingers. | "Point to select, pinch to grab. The drag is anchored where the pinch started, and the cursor is smoothed with a One Euro filter." |
| 0:55 | Make a fist and hold it briefly, then tilt it. Open your hand. Press **Ctrl+Z**, then **Ctrl+Y**. | "A fist has to be held for a moment, so a resting hand doesn't move things. One continuous gesture is exactly one undo step." |
| 1:15 | Press **P**, **G**, **L**, then nudge with the arrows. Start a mouse drag; press **Esc** before releasing. | "Precision mode slows everything to 30%. The grid and angle snaps are shown in the status panel. Esc puts the object back where the drag started." |
| 1:35 | Press **Space**. During PREVIEW, press **Enter**. | "Preview the target, then start reconstructing. The timer only starts now." |
| 1:50 | Rebuild with gestures (or the mouse); turn with a fist slide or **A/D**. Press **Enter**. | "The score comes from scene data: X/Y distance and the shortest signed angle, so 350 deg and 10 deg are 20 deg apart." |
| 2:20 | Point at the results: accuracy, time, per-object cards. | "Accuracy and time are separate. Each object gets position and angle points and a tip in screen directions, like 'Move the mug slightly left'." |
| 2:40 | Press **R** (retry), then **Esc** to quit. | "Retry previews the same target again. Undo history never crosses rounds. On exit the camera is released." |

Fallback if the camera misbehaves on the day: press **C** to stop it and run the same steps
with the mouse (left-drag move, right-drag or wheel turn) and keyboard. Every feature works
without the camera.

Do not claim that the game improves memory, or that gesture accuracy has been measured; no
study has been done.
