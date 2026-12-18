"""Read local webcam frames and detect hands with MediaPipe Tasks.

Start-up order matters for diagnosis:
1. model file present (optionally downloaded)  -> kind "model_missing"/"model_download"
2. OpenCV + MediaPipe import                   -> kind "dependency"
3. hand landmarker created from the model      -> kind "tracker"
4. camera opened AND valid frames received     -> kind "open"/"no_frames"
The camera is opened last, so a model problem never holds the webcam.
"""

from dataclasses import dataclass
from pathlib import Path
import time
from time import monotonic_ns

import numpy as np

from .camera_capture import CameraError, backend_order, open_first_working
from .gesture_recognition import GestureRecognizer, GestureResult, Hand
from .model_download import MODEL_URL, download_model

DEFAULT_MODEL = Path(__file__).resolve().parents[1] / "models" / "hand_landmarker.task"
__all__ = ["DEFAULT_MODEL", "MODEL_URL", "HandTrackingSession", "TrackingFrame"]


@dataclass(frozen=True)
class TrackingFrame:
    frame: np.ndarray | None
    result: GestureResult
    error: str | None = None
    error_kind: str | None = None


class HandTrackingSession:
    """Own one webcam and one landmarker for a context-managed session."""

    def __init__(
        self, camera_index: int = 0, model_path: Path = DEFAULT_MODEL,
        recognizer: GestureRecognizer | None = None, *, backend: str = "auto",
        download: bool = False, progress=None, max_failed_reads: int = 5,
        warmup_frames: int = 2, open_timeout: float = 4.0,
    ) -> None:
        backend_order(backend)  # validate early
        self.camera_index = camera_index
        self.model_path = Path(model_path)
        self.recognizer = recognizer if recognizer is not None else GestureRecognizer()
        self.backend = backend
        self.backend_used: str | None = None
        self.download = download
        self.progress = progress or (lambda text: None)
        self.max_failed_reads = max_failed_reads
        self.warmup_frames = warmup_frames
        self.open_timeout = open_timeout
        self._camera = self._landmarker = None
        self._timestamp_ms = -1

    def describe(self) -> str:
        return f"Camera {self.camera_index} via {self.backend_used or self.backend.upper()}"

    def _ensure_model(self) -> None:
        if self.model_path.is_file() and self.model_path.stat().st_size > 0:
            return
        if not self.download:
            raise CameraError(
                "model_missing",
                f"Hand Landmarker model missing or empty at {self.model_path}. "
                f"Download {MODEL_URL} and save it there, or start the app without "
                "--no-download so it can fetch it once.")

        def report(done, total):
            if total:
                self.progress(f"Downloading hand model {100 * done // total}%")
            else:
                self.progress(f"Downloading hand model {done // 1024} KB")

        self.progress("Downloading hand model (about 7.8 MB, one time)")
        download_model(self.model_path, progress=report)

    def __enter__(self) -> "HandTrackingSession":
        if self._camera is not None:
            raise RuntimeError("This tracking session is already open.")
        self._ensure_model()
        try:
            import cv2
            import mediapipe as mp
            base_options = mp.tasks.BaseOptions
            vision = mp.tasks.vision
        except (ImportError, OSError, AttributeError) as exc:
            raise CameraError(
                "dependency",
                "Install the webcam dependencies with pip install -r requirements-tracking.txt. "
                f"Import failed: {exc}") from exc

        self._cv2, self._mp = cv2, mp
        try:
            self.progress("Loading hand tracker")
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
                raise CameraError(
                    "tracker", f"Cannot load {self.model_path}. Check the model file: {exc}"
                ) from exc
            self.progress(f"Opening camera {self.camera_index}")
            self._camera, _, self.backend_used = open_first_working(
                cv2, self.camera_index, self.backend,
                warmup_frames=self.warmup_frames, timeout=self.open_timeout)
        except BaseException:
            self.close()
            raise
        return self

    def _next_timestamp(self) -> int:
        self._timestamp_ms = max(self._timestamp_ms + 1, monotonic_ns() // 1_000_000)
        return self._timestamp_ms

    def _read_frame(self):
        """Tolerate a few dropped frames; a longer outage ends the session."""
        for attempt in range(self.max_failed_reads):
            ok, frame = self._camera.read()
            if ok and frame is not None and getattr(frame, "size", 0) > 0:
                return frame
            if attempt + 1 < self.max_failed_reads:
                time.sleep(0.03)
        raise CameraError(
            "lost",
            f"Camera {self.camera_index} stopped delivering frames. "
            "Check the connection and whether another app took the camera, then retry.")

    def read(self) -> TrackingFrame:
        """Read and process one frame. An error ends the session."""
        if self._camera is None:
            raise RuntimeError("Open a HandTrackingSession before reading frames.")

        try:
            frame = self._read_frame()
            # Mirror so the preview and pointer move like a mirror image.
            frame = self._cv2.flip(frame, 1)
            timestamp = self._next_timestamp()
            rgb = self._cv2.cvtColor(frame, self._cv2.COLOR_BGR2RGB)
            image = self._mp.Image(image_format=self._mp.ImageFormat.SRGB, data=rgb)
            try:
                detected = self._landmarker.detect_for_video(image, timestamp)
            except Exception as exc:
                raise CameraError("inference", str(exc) or type(exc).__name__) from exc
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
            kind = exc.kind if isinstance(exc, CameraError) else "inference"
            return TrackingFrame(None, result, str(exc) or type(exc).__name__, kind)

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
