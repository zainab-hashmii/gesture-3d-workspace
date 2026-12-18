"""One-shot download of the official MediaPipe Hand Landmarker model.

The file is streamed to `<name>.part` and only renamed into place after it
passes basic checks, so an interrupted download never leaves a broken model
that would fail later with a confusing error. Nothing retries automatically:
the caller decides when (the app only downloads when the user starts the
camera, and shows progress while it does).
"""

import os
from pathlib import Path
import urllib.request
import zipfile

MODEL_URL = (
    "https://storage.googleapis.com/mediapipe-models/hand_landmarker/"
    "hand_landmarker/float16/1/hand_landmarker.task"
)
# The official float16 bundle is about 7.8 MB. Anything far smaller is an
# error page or a truncated transfer.
MIN_MODEL_BYTES = 1_000_000


def model_looks_valid(path: Path) -> bool:
    """A .task bundle is a zip archive of TFLite models."""
    path = Path(path)
    return path.is_file() and path.stat().st_size >= MIN_MODEL_BYTES and zipfile.is_zipfile(path)


def download_model(dest: Path, *, url: str = MODEL_URL, progress=None, timeout: float = 20.0,
                   opener=urllib.request.urlopen) -> Path:
    """Download to dest atomically. progress(done_bytes, total_bytes_or_None)."""
    # Imported here to avoid a circular import with camera_capture users.
    from .camera_capture import CameraError

    dest = Path(dest)
    part = dest.with_name(dest.name + ".part")
    try:
        dest.parent.mkdir(parents=True, exist_ok=True)
        with opener(url, timeout=timeout) as response, open(part, "wb") as out:
            total = response.headers.get("Content-Length")
            total = int(total) if total and total.isdigit() else None
            done = 0
            while True:
                chunk = response.read(64 * 1024)
                if not chunk:
                    break
                out.write(chunk)
                done += len(chunk)
                if progress is not None:
                    progress(done, total)
        if total is not None and done != total:
            raise OSError(f"received {done} of {total} bytes")
        if not model_looks_valid(part):
            raise OSError("the downloaded file is not a valid .task model bundle")
        os.replace(part, dest)
        return dest
    except Exception as exc:
        try:
            part.unlink(missing_ok=True)
        except OSError:
            pass
        raise CameraError(
            "model_download",
            f"Could not download the hand model from {url}: {exc}. Check the internet "
            f"connection, or download it manually and save it as {dest}.") from exc
