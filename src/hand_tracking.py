"""Read local webcam frames and detect hands with MediaPipe Tasks."""

from dataclasses import dataclass
from pathlib import Path
from time import monotonic_ns

import numpy as np

from .gesture_recognition import GestureRecognizer, GestureResult, Hand

DEFAULT_MODEL = Path(__file__).resolve().parents[1] / "models" / "hand_landmarker.task"
MODEL_URL = (
    "https://storage.googleapis.com/mediapipe-models/hand_landmarker/"
    "hand_landmarker/float16/1/hand_landmarker.task"
)


@dataclass(frozen=True)
class TrackingFrame:
    frame: np.ndarray | None
    result: GestureResult
    error: str | None = None


class HandTrackingSession:
    """Own one webcam and one landmarker for a context-managed session."""

    def __init__(
        self, camera_index: int = 0, model_path: Path = DEFAULT_MODEL,
        recognizer: GestureRecognizer | None = None,
    ) -> None:
        self.camera_index = camera_index
        self.model_path = Path(model_path)
        self.recognizer = recognizer if recognizer is not None else GestureRecognizer()
        self._camera = self._landmarker = None
        self._timestamp_ms = -1

    def __enter__(self) -> "HandTrackingSession":
        if self._camera is not None:
            raise RuntimeError("This tracking session is already open.")
        if not self.model_path.is_file() or self.model_path.stat().st_size == 0:
            raise RuntimeError(
                f"Hand Landmarker model missing or empty at {self.model_path}. "
                f"Download {MODEL_URL} and save it there or pass --model PATH."
            )
        try:
            import cv2
            import mediapipe as mp
            base_options = mp.tasks.BaseOptions
            vision = mp.tasks.vision
        except (ImportError, OSError, AttributeError) as exc:
            raise RuntimeError(
                "Install the webcam dependencies with pip install -r requirements-tracking.txt. "
                f"Import failed: {exc}"
            ) from exc

        self._cv2, self._mp = cv2, mp
        try:
            self._camera = cv2.VideoCapture(self.camera_index)
            if not self._camera.isOpened():
                raise RuntimeError(
                    f"Cannot open camera {self.camera_index}. Check Windows camera permissions, "
                    "close other camera apps, or choose another --camera index."
                )
            try:
                self._landmarker = vision.HandLandmarker.create_from_options(
                    vision.HandLandmarkerOptions(
                        base_options=base_options(model_asset_path=str(self.model_path)),
                        running_mode=vision.RunningMode.VIDEO,
                        num_hands=2,
                        min_hand_detection_confidence=0.35,
                        min_hand_presence_confidence=0.35,
                        min_tracking_confidence=0.4,
                    )
                )
            except (RuntimeError, ValueError, OSError) as exc:
                raise RuntimeError(f"Cannot load {self.model_path}. Check the model file: {exc}") from exc
        except BaseException:
            self.close()
            raise
        return self

    def _next_timestamp(self) -> int:
        self._timestamp_ms = max(self._timestamp_ms + 1, monotonic_ns() // 1_000_000)
        return self._timestamp_ms

    def read(self) -> TrackingFrame:
        """Read and process one frame. An error ends the session."""
        if self._camera is None:
            raise RuntimeError("Open a HandTrackingSession before reading frames.")

        try:
            ok, frame = self._camera.read()
            if not ok or frame is None or frame.size == 0:
                raise RuntimeError(
                    f"Camera {self.camera_index} stopped delivering frames. "
                    "Check the connection and permissions, then restart the session."
                )
            frame = self._cv2.flip(frame, 1)
            timestamp = self._next_timestamp()
            rgb = self._cv2.cvtColor(frame, self._cv2.COLOR_BGR2RGB)
            image = self._mp.Image(image_format=self._mp.ImageFormat.SRGB, data=rgb)
            detected = self._landmarker.detect_for_video(image, timestamp)
            hands = []
            for index, landmarks in enumerate(detected.hand_landmarks):
                categories = detected.handedness[index] if index < len(detected.handedness) else ()
                side = categories[0].category_name if categories else None
                hands.append(Hand(tuple((p.x, p.y, p.z) for p in landmarks), side))
            result = self.recognizer.update(
                tuple(hands), timestamp, aspect=frame.shape[0] / frame.shape[1],
            )
            return TrackingFrame(frame, result)
        except Exception as exc:
            result = self.recognizer.update((), self._next_timestamp())
            self.close()
            return TrackingFrame(None, result, str(exc) or type(exc).__name__)

    def close(self) -> None:
        camera, landmarker = self._camera, self._landmarker
        self._camera = self._landmarker = None
        self.recognizer.update((), self._next_timestamp())
        try:
            if camera is not None:
                camera.release()
        finally:
            if landmarker is not None:
                landmarker.close()

    def __exit__(self, exc_type, exc_value, traceback) -> None:
        self.close()
