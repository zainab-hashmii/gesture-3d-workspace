"""Camera state machine: one background worker, one capture handle, at most.

States (shown to the user):
    off       -> camera released, mouse/keyboard only
    starting  -> worker is downloading/loading the model or opening the camera
    active    -> valid frames are arriving (the HUD adds "no hand detected")
    error     -> start-up or capture failed; `title`/`detail` say why

The render loop calls `poll()` once per frame. It never blocks on the
camera, so the window stays responsive while the worker starts or fails.
Each worker gets a generation number; messages from an older worker (for
example one still closing after Stop) are ignored.
"""

from dataclasses import dataclass
import queue
import threading
import traceback

from .camera_capture import CameraError

OFF, STARTING, ACTIVE, ERROR = "off", "starting", "active", "error"
MAX_QUEUED_FRAMES = 8  # drop frames, never status messages, if the UI stalls


@dataclass(frozen=True)
class CameraFrame:
    """One processed frame handed to the render loop."""
    result: object               # GestureResult
    preview: object | None       # small BGR image, or None when preview is off


class CameraController:
    def __init__(self, session_factory, *, index: int = 0, backend: str = "auto",
                 make_preview=None, join_timeout: float = 3.0) -> None:
        """session_factory(index, backend, progress) -> context manager with read()."""
        self.session_factory = session_factory
        self.index = index
        self.backend = backend
        self.make_preview = make_preview
        self.preview_enabled = True
        self.join_timeout = join_timeout
        self.state = OFF
        self.title = "Camera off"
        self.detail = ""
        self.error_kind: str | None = None
        self._queue: queue.Queue = queue.Queue()
        self._generation = 0
        self._thread: threading.Thread | None = None
        self._stop: threading.Event | None = None

    # ---- control -------------------------------------------------------
    @property
    def worker_alive(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def start(self, index: int | None = None) -> bool:
        """Start one worker. Returns False (and explains) if one is still alive."""
        if index is not None:
            self.index = index
        if self.worker_alive:
            if self.state in (STARTING, ACTIVE):
                return False  # already running: never open a second handle
            self._set(ERROR, "Camera still closing",
                      "The previous camera session has not released yet. Try again in a moment.",
                      "busy")
            return False
        self._generation += 1
        self._stop = threading.Event()
        self._set(STARTING, "Starting camera", f"Opening camera {self.index}")
        self._thread = threading.Thread(
            target=self._run, args=(self._generation, self._stop, self.index, self.backend),
            name=f"camera-worker-{self._generation}", daemon=True)
        self._thread.start()
        return True

    def stop(self) -> None:
        """Ask the worker to release the camera and wait (bounded) for it."""
        self._generation += 1  # ignore anything the old worker still sends
        if self._stop is not None:
            self._stop.set()
        if self._thread is not None:
            self._thread.join(self.join_timeout)
            if not self._thread.is_alive():
                self._thread = None
        self._set(OFF, "Camera off", "")

    def retry(self, index: int | None = None) -> bool:
        self.stop()
        return self.start(index)

    def toggle(self) -> str:
        """C key: running -> stop, otherwise -> (re)start. Returns the action taken."""
        if self.state in (STARTING, ACTIVE):
            self.stop()
            return "stopped"
        self.start()
        return "started"

    def shutdown(self):
        self.stop()
        if self.worker_alive:
            self._thread.join()  # let the in-flight native call return and close its session


    # ---- render-loop side ---------------------------------------------
    def poll(self) -> list[CameraFrame]:
        """Apply queued status changes; return fresh frames in order."""
        frames = []
        while True:
            try:
                generation, kind, payload = self._queue.get_nowait()
            except queue.Empty:
                return frames
            if generation != self._generation:
                continue
            if kind == "progress" and self.state == STARTING:
                self.detail = payload
            elif kind == "active":
                self._set(ACTIVE, "Camera active", payload)
            elif kind == "frame" and self.state == ACTIVE:
                frames.append(payload)
            elif kind == "error":
                error_kind, title, message = payload
                self._set(ERROR, title, message, error_kind)
            elif kind == "stopped" and self.state != ERROR:
                self._set(OFF, "Camera off", "")

    def _set(self, state, title, detail, error_kind=None) -> None:
        self.state, self.title, self.detail, self.error_kind = state, title, detail, error_kind

    # ---- worker thread -------------------------------------------------
    def _run(self, generation, stop, index, backend) -> None:
        def post(kind, payload=None):
            self._queue.put((generation, kind, payload))

        try:
            def progress(text):
                if stop.is_set():
                    raise InterruptedError("Camera startup cancelled")
                post("progress",text)
            if stop.is_set():
                return
            session = self.session_factory(index, backend, progress)
            with session:
                if stop.is_set():
                    return
                describe = getattr(session, "describe", lambda: f"Camera {index}")
                post("active", describe())
                while not stop.is_set():
                    output = session.read()
                    if output.error:
                        kind = getattr(output, "error_kind", None) or "lost"
                        post("error", (kind, CameraError.TITLES.get(kind, "Camera error"),
                                       output.error))
                        return
                    if self._queue.qsize() > MAX_QUEUED_FRAMES:
                        continue  # UI is stalled (e.g. window being dragged)
                    preview = None
                    if self.preview_enabled and self.make_preview and output.frame is not None:
                        preview = self.make_preview(output.frame, output.result)
                    post("frame", CameraFrame(output.result, preview))
        except InterruptedError:
            if not stop.is_set():
                post("error",("open","Camera interrupted","Retry camera"))
        except CameraError as exc:
            post("error", (exc.kind, exc.title, str(exc)))
        except Exception as exc:  # never let the worker die silently
            traceback.print_exc()
            post("error", ("unexpected", "Unexpected camera error", f"{type(exc).__name__}: {exc}"))
        finally:
            post("stopped")
