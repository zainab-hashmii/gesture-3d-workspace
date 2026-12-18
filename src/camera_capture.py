"""Open a webcam with an explicit backend and prove it delivers frames.

`cv2.VideoCapture(...).isOpened()` can be True even when Windows will never
send a frame (camera privacy block, device held by another app, wrong
backend). So a camera only counts as working after `warmup_frames`
consecutive valid frames have been read. Frames stay in memory only.
"""

from dataclasses import dataclass
import sys
import time

# Ordered by how they are tried in "auto" mode. Names are looked up on the
# cv2 module at runtime, so tests can pass a mocked cv2.
BACKENDS = {"DSHOW": "CAP_DSHOW", "MSMF": "CAP_MSMF", "ANY": "CAP_ANY"}
AUTO_ORDER = ("DSHOW", "MSMF") if sys.platform == "win32" else ("ANY",)


class CameraError(RuntimeError):
    """A camera or tracker problem with a short machine-readable kind.

    Kinds: model_missing, model_download, dependency, tracker,
    open, no_frames, lost, inference.
    """

    TITLES = {
        "model_missing": "Hand model missing",
        "model_download": "Model download failed",
        "dependency": "Tracking libraries missing",
        "tracker": "Hand tracker failed to start",
        "open": "Camera could not be opened",
        "no_frames": "Camera sent no frames",
        "lost": "Camera stopped sending frames",
        "inference": "Hand tracking failed",
    }

    def __init__(self, kind: str, message: str) -> None:
        super().__init__(message)
        self.kind = kind

    @property
    def title(self) -> str:
        return self.TITLES.get(self.kind, "Camera error")


def valid_frame(ok, frame) -> bool:
    return bool(ok) and frame is not None and getattr(frame, "size", 0) > 0 \
        and getattr(frame, "ndim", 0) == 3


def backend_order(backend: str) -> tuple[str, ...]:
    name = backend.upper()
    if name == "AUTO":
        return AUTO_ORDER
    if name not in BACKENDS:
        raise ValueError(f"Unknown camera backend {backend!r}. Use auto, dshow, msmf or any.")
    return (name,)


def open_capture(cv2, index: int, backend: str, *, warmup_frames: int = 3,
                 timeout: float = 4.0, clock=time.monotonic):
    """Return (capture, last_frame) after warm-up, or raise CameraError.

    The capture is always released before an exception leaves this function.
    """
    capture = cv2.VideoCapture(index, getattr(cv2, BACKENDS[backend]))
    try:
        if not capture.isOpened():
            raise CameraError("open", f"Cannot open camera {index} with {backend}.")
        good, frame, deadline = 0, None, clock() + timeout
        while good < warmup_frames:
            if clock() > deadline:
                raise CameraError(
                    "no_frames",
                    f"Camera {index} opened with {backend} but sent no valid frames "
                    f"within {timeout:.0f} s.")
            try:
                ok, candidate = capture.read()
            except (TypeError, ValueError):
                ok, candidate = False, None
            if valid_frame(ok, candidate):
                good, frame = good + 1, candidate
            else:
                good = 0
                time.sleep(0.02)
        return capture, frame
    except BaseException:
        capture.release()
        raise


def open_first_working(cv2, index: int, backend: str = "auto", **kwargs):
    """Try each backend in order. Return (capture, frame, backend_name)."""
    errors = []
    for name in backend_order(backend):
        try:
            capture, frame = open_capture(cv2, index, name, **kwargs)
            return capture, frame, name
        except CameraError as exc:
            errors.append(exc)
    # Prefer "opened but no frames" over "could not open": it is more specific.
    kind = "no_frames" if any(e.kind == "no_frames" for e in errors) else "open"
    tried = ", ".join(backend_order(backend))
    if kind == "no_frames":
        raise CameraError(kind, (
            f"Cannot open camera {index}: it opened but sent no valid frames (tried {tried}). "
            "Another app (Teams, Zoom, Camera, a browser tab) may be using it, or Windows "
            "Settings > Privacy & security > Camera may block desktop apps."))
    raise CameraError(kind, (
        f"Cannot open camera {index}: no device answered (tried {tried}). Check that a "
        "webcam is connected and enabled, or press K to try another camera index."))


@dataclass
class ProbeReport:
    index: int
    backend: str
    opened: bool = False
    frames: int = 0
    shape: tuple | None = None
    mean_brightness: float | None = None
    error: str | None = None

    @property
    def ok(self) -> bool:
        return self.frames > 0

    def summary(self) -> str:
        if self.ok:
            dark = "  (very dark: lens cover or privacy shutter?)" \
                if self.mean_brightness is not None and self.mean_brightness < 3 else ""
            return (f"OK  {self.frames} frames  {self.shape[1]}x{self.shape[0]}  "
                    f"mean brightness {self.mean_brightness:.0f}{dark}")
        return f"FAIL  {'opened, ' if self.opened else ''}{self.error}"


def probe(index: int, backend: str, *, frames: int = 5, cv2=None) -> ProbeReport:
    """Diagnostic for tools/camera_probe.py. Never saves a frame."""
    if cv2 is None:
        import cv2
    report = ProbeReport(index, backend)
    try:
        capture, frame = open_capture(cv2, index, backend, warmup_frames=1, timeout=4.0)
    except CameraError as exc:
        report.opened = exc.kind == "no_frames"
        report.error = str(exc)
        return report
    report.opened = True
    try:
        report.frames, report.shape = 1, frame.shape
        brightness = [float(frame.mean())]
        for _ in range(frames - 1):
            ok, frame = capture.read()
            if valid_frame(ok, frame):
                report.frames += 1
                brightness.append(float(frame.mean()))
        report.mean_brightness = sum(brightness) / len(brightness)
    finally:
        capture.release()
    return report
