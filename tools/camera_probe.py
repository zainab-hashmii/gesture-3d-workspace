"""Standalone webcam diagnostic. Frames are read in memory only; nothing is saved.

Usage (from the project folder):
    .venv\\Scripts\\python.exe tools\\camera_probe.py            # indices 0-2, all backends
    .venv\\Scripts\\python.exe tools\\camera_probe.py --index 1  # one index

Each (index, backend) pair is opened, asked for a few frames, and released
before the next pair, so the probe never holds two handles at once.
Close the Lakeside app first: Windows lets only one process use a webcam.
"""

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import cv2  # noqa: E402

from src.camera_capture import BACKENDS, probe  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--index", type=int, action="append",
                        help="camera index to test (repeatable); default 0, 1, 2")
    parser.add_argument("--frames", type=int, default=5, help="frames to read per attempt")
    args = parser.parse_args()
    indices = args.index or [0, 1, 2]

    print(f"Python      : {sys.executable}")
    print(f"OpenCV      : {cv2.__version__}")
    working = []
    for index in indices:
        for name in BACKENDS:
            started = time.monotonic()
            report = probe(index, name, frames=args.frames)
            took = time.monotonic() - started
            print(f"index {index}  {name:<5} -> {report.summary()}  ({took:.1f}s)")
            if report.ok:
                working.append((index, name))
    if working:
        index, name = working[0]
        print(f"\nRESULT: camera works. Suggested launch: --camera {index} --backend {name.lower()}")
        return 0
    print("\nRESULT: no camera delivered valid frames. See README 'Camera troubleshooting'.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
