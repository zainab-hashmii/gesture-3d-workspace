"""Preview real webcam landmarks and stabilized gestures."""

import argparse
from pathlib import Path
from time import perf_counter

from src.gesture_recognition import GestureRecognizer
from src.hand_tracking import DEFAULT_MODEL, HandTrackingSession

WINDOW = "Hand Tracking"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--camera", type=int, default=0)
    parser.add_argument("--model", type=Path, default=DEFAULT_MODEL)
    parser.add_argument("--stable-frames", type=int, default=3)
    args = parser.parse_args()
    owns_window = False
    try:
        recognizer = GestureRecognizer(stable_frames=args.stable_frames)
        with HandTrackingSession(args.camera, args.model, recognizer) as session:
            import cv2

            from src.hand_tracking_dashboard import HEIGHT, WIDTH, render_dashboard

            cv2.namedWindow(WINDOW, cv2.WINDOW_NORMAL | cv2.WINDOW_KEEPRATIO)
            owns_window = True
            cv2.resizeWindow(WINDOW, WIDTH, HEIGHT)
            smoothed_period = None
            while True:
                started = perf_counter()
                output = session.read()
                fps = 1 / smoothed_period if smoothed_period else None
                cv2.imshow(WINDOW, render_dashboard(output, fps))
                if output.error is not None:
                    print(f"Camera inactive. {output.error}", flush=True)
                    # The session has released the camera. Keep the error visible until exit.
                    while not _exit_requested(cv2, delay=30):
                        pass
                    return 1
                if _exit_requested(cv2, delay=1):
                    return 0
                elapsed = perf_counter() - started
                smoothed_period = (
                    elapsed if smoothed_period is None else 0.85 * smoothed_period + 0.15 * elapsed
                )
    except KeyboardInterrupt:
        return 0
    except (RuntimeError, ValueError) as exc:
        print(f"Hand tracking could not continue. {exc}")
        return 1
    finally:
        if owns_window:
            try:
                cv2.destroyWindow(WINDOW)
            except cv2.error:
                pass  # The user may already have closed this window.


def _exit_requested(cv2, delay: int) -> bool:
    key = cv2.waitKey(delay) & 0xFF
    if key in (27, ord("q"), ord("Q")):
        return True
    try:
        return cv2.getWindowProperty(WINDOW, cv2.WND_PROP_VISIBLE) < 1
    except cv2.error as exc:
        if exc.code != cv2.Error.StsNullPtr:
            raise
        # Some HighGUI backends destroy the window before the visibility query.
        return True


if __name__ == "__main__":
    raise SystemExit(main())
