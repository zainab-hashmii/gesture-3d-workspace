"""Camera state machine with fake sessions. These prove the state logic and
cleanup only; they do not show that a real webcam works."""
import io
import threading
import time
import unittest
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from src.camera_capture import CameraError, backend_order
from src.camera_controller import ACTIVE, ERROR, OFF, STARTING, CameraController
from src.gesture_recognition import GestureResult
from src.model_download import download_model


class FakeSession:
    def __init__(self, enter_error=None, read_error_after=None, slow_enter=0.0):
        self.enter_error = enter_error
        self.read_error_after = read_error_after
        self.slow_enter = slow_enter
        self.entered = self.closed = False
        self.reads = 0

    def describe(self):
        return "Camera 0 via FAKE"

    def __enter__(self):
        time.sleep(self.slow_enter)
        if self.enter_error:
            raise self.enter_error
        self.entered = True
        return self

    def read(self):
        time.sleep(0.005)
        self.reads += 1
        if self.read_error_after is not None and self.reads > self.read_error_after:
            return SimpleNamespace(frame=None, result=GestureResult(self.reads),
                                   error="Camera 0 stopped delivering frames.", error_kind="lost")
        return SimpleNamespace(frame=None, result=GestureResult(self.reads), error=None, error_kind=None)

    def __exit__(self, *exc):
        self.closed = True


def make(**session_kwargs):
    sessions = []

    def factory(index, backend, progress):
        progress("Opening camera")
        session = FakeSession(**session_kwargs)
        sessions.append(session)
        return session

    return CameraController(factory, join_timeout=2.0), sessions


def poll_until(controller, predicate, timeout=2.0):
    frames = []
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        frames += controller.poll()
        if predicate(controller):
            return frames
        time.sleep(0.01)
    raise AssertionError(f"timed out in state {controller.state}: {controller.detail}")


class CameraControllerTests(unittest.TestCase):
    def test_start_active_frames_then_stop_releases(self):
        camera, sessions = make()
        self.assertEqual(camera.state, OFF)
        self.assertTrue(camera.start())
        self.assertEqual(camera.state, STARTING)
        frames = poll_until(camera, lambda c: c.state == ACTIVE)
        frames += poll_until(camera, lambda c: True)
        time.sleep(0.05)
        frames += camera.poll()
        self.assertGreater(len(frames), 0)
        self.assertEqual(camera.detail, "Camera 0 via FAKE")
        camera.stop()
        self.assertEqual(camera.state, OFF)
        self.assertFalse(camera.worker_alive)
        self.assertTrue(sessions[0].closed)

    def test_no_duplicate_workers_or_handles(self):
        camera, sessions = make()
        self.assertTrue(camera.start())
        self.assertFalse(camera.start())          # already starting
        poll_until(camera, lambda c: c.state == ACTIVE)
        self.assertFalse(camera.start())          # already active
        self.assertEqual(len(sessions), 1)
        self.assertEqual(sum(t.name.startswith("camera-worker") for t in threading.enumerate()), 1)
        camera.stop()

    def test_model_missing_is_reported_as_model_error_not_hardware(self):
        camera, sessions = make(enter_error=CameraError("model_missing", "Hand Landmarker model missing"))
        camera.start()
        poll_until(camera, lambda c: c.state == ERROR)
        self.assertEqual(camera.error_kind, "model_missing")
        self.assertEqual(camera.title, "Hand model missing")
        self.assertIn("model missing", camera.detail)
        time.sleep(0.05)
        self.assertFalse(camera.worker_alive)

    def test_tracker_and_capture_failures_have_distinct_titles(self):
        for kind, title in (("tracker", "Hand tracker failed to start"),
                            ("no_frames", "Camera sent no frames"),
                            ("open", "Camera could not be opened")):
            with self.subTest(kind=kind):
                camera, _ = make(enter_error=CameraError(kind, "details"))
                camera.start()
                poll_until(camera, lambda c: c.state == ERROR)
                self.assertEqual((camera.error_kind, camera.title), (kind, title))

    def test_lost_frames_mid_session_become_error_and_close(self):
        camera, sessions = make(read_error_after=3)
        camera.start()
        poll_until(camera, lambda c: c.state == ERROR)
        self.assertEqual(camera.error_kind, "lost")
        time.sleep(0.05)
        self.assertTrue(sessions[0].closed)
        self.assertFalse(camera.worker_alive)

    def test_unexpected_exception_does_not_kill_silently(self):
        camera, _ = make(enter_error=ZeroDivisionError("boom"))
        import contextlib
        with contextlib.redirect_stderr(io.StringIO()):
            camera.start()
            poll_until(camera, lambda c: c.state == ERROR)
        self.assertEqual(camera.error_kind, "unexpected")
        self.assertIn("boom", camera.detail)

    def test_retry_after_error_and_index_change(self):
        camera, sessions = make(enter_error=CameraError("open", "no device"))
        camera.start()
        poll_until(camera, lambda c: c.state == ERROR)
        self.assertTrue(camera.retry(2))
        self.assertEqual(camera.index, 2)
        poll_until(camera, lambda c: c.state == ERROR)
        self.assertEqual(len(sessions), 2)

    def test_toggle_and_stop_during_startup(self):
        camera, sessions = make(slow_enter=0.2)
        self.assertEqual(camera.toggle(), "started")
        self.assertEqual(camera.toggle(), "stopped")   # cancel while still starting
        self.assertEqual(camera.state, OFF)
        time.sleep(0.4)
        self.assertEqual(camera.poll(), [])            # old worker's messages are ignored
        self.assertEqual(camera.state, OFF)
        self.assertTrue(sessions[0].closed)            # it still released its handle

    def test_messages_from_old_generation_are_ignored(self):
        camera, _ = make()
        camera._queue.put((camera._generation - 1, "error", ("lost", "Lost", "old")))
        camera.poll()
        self.assertEqual(camera.state, OFF)


class CaptureHelpersTests(unittest.TestCase):
    def test_backend_order(self):
        self.assertIn(backend_order("auto")[0], ("DSHOW", "ANY"))
        self.assertEqual(backend_order("msmf"), ("MSMF",))
        with self.assertRaises(ValueError):
            backend_order("v4l9")


class FakeResponse(io.BytesIO):
    def __init__(self, data, length=None):
        super().__init__(data)
        self.headers = {"Content-Length": str(len(data) if length is None else length)}

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


class ModelDownloadTests(unittest.TestCase):
    def test_valid_download_is_atomic_with_progress(self):
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as bundle:
            bundle.writestr("hand_landmarks_detector.tflite", b"x" * 1_100_000)
        data = buffer.getvalue()
        seen = []
        with TemporaryDirectory() as folder:
            dest = Path(folder) / "models" / "hand_landmarker.task"
            download_model(dest, opener=lambda url, timeout: FakeResponse(data),
                           progress=lambda done, total: seen.append((done, total)))
            self.assertEqual(dest.read_bytes(), data)
            self.assertFalse(dest.with_name(dest.name + ".part").exists())
        self.assertEqual(seen[-1], (len(data), len(data)))

    def test_bad_download_leaves_nothing_behind(self):
        with TemporaryDirectory() as folder:
            dest = Path(folder) / "hand_landmarker.task"
            for response in (FakeResponse(b"<html>error</html>"),
                             FakeResponse(b"abc", length=999)):
                with self.assertRaises(CameraError) as caught:
                    download_model(dest, opener=lambda url, timeout, r=response: r)
                self.assertEqual(caught.exception.kind, "model_download")
                self.assertFalse(dest.exists())
                self.assertFalse(dest.with_name(dest.name + ".part").exists())


if __name__ == "__main__":
    unittest.main()
