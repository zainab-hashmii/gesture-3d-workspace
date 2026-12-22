"""Save and load free-play arrangements as JSON.

Format (schema version 1):
{
  "schema": "lakeside-scene", "version": 1, "kind": "free_play",
  "objects": [
    {"id": "cube-1", "type": "mug", "position": [x, y, z],
     "rotation": [x_deg, y_deg, z_deg], "scale": 1.65}, ...
  ]
}
Only free-play scenes are saved; challenge targets and results are never
written to these files, and a file whose kind is not "free_play" is rejected.

Loading validates the whole file first and returns plain data; the caller
applies it only if validation passed, so a bad file never half-changes the
scene. Saving writes a temporary file in the same folder and renames it
over the old one (atomic on Windows and POSIX).
"""

import json
import math
import os
from pathlib import Path
import tempfile

SCHEMA, VERSION, KIND = "lakeside-scene", 1, "free_play"
TYPES = {"cube-1": "mug", "sphere-1": "camera", "pyramid-1": "cactus"}
MAX_BYTES = 64 * 1024
DEFAULT_PATH = Path(__file__).resolve().parents[1] / "saves" / "free_play_scene.json"


class SceneFileError(ValueError):
    pass


def scene_to_dict(controls) -> dict:
    return {
        "schema": SCHEMA, "version": VERSION, "kind": KIND,
        "objects": [{
            "id": obj.object_id, "type": TYPES.get(obj.object_id, obj.shape),
            "position": [round(float(v), 6) for v in obj.position],
            "rotation": [round(float(v), 6) for v in obj.rotation],
            "scale": round(float(obj.scale), 6),
        } for obj in controls.objects],
    }


def save_scene(controls, path: Path = DEFAULT_PATH) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(scene_to_dict(controls), indent=2)
    fd, tmp = tempfile.mkstemp(prefix=".scene-", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as out:
            out.write(text)
            out.flush()
            os.fsync(out.fileno())
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise
    return path


def _vector(value, name, where):
    if (not isinstance(value, list) or len(value) != 3
            or not all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in value)
            or not all(math.isfinite(v) for v in value)):
        raise SceneFileError(f"{where}: '{name}' must be a list of three finite numbers.")
    return tuple(float(v) for v in value)


def validate(data, controls) -> dict:
    """Return {object_id: (position, rotation, scale)} or raise SceneFileError."""
    if not isinstance(data, dict):
        raise SceneFileError("The file must contain a JSON object.")
    if data.get("schema") != SCHEMA:
        raise SceneFileError("This is not a GestureQuest 3D scene file.")
    if data.get("version") != VERSION:
        raise SceneFileError(f"Unsupported scene version {data.get('version')!r} (expected {VERSION}).")
    if data.get("kind") != KIND:
        raise SceneFileError("Only free-play scenes can be loaded.")
    objects = data.get("objects")
    if not isinstance(objects, list):
        raise SceneFileError("'objects' must be a list.")
    low, high = controls.limits
    scale_low, scale_high = controls._scale_limits
    expected = {obj.object_id for obj in controls.objects}
    result = {}
    for i, item in enumerate(objects):
        where = f"object {i + 1}"
        if not isinstance(item, dict):
            raise SceneFileError(f"{where} must be a JSON object.")
        oid = item.get("id")
        if oid not in expected:
            raise SceneFileError(f"{where}: unknown object id {oid!r}.")
        if oid in result:
            raise SceneFileError(f"{where}: duplicate object id {oid!r}.")
        if item.get("type") != TYPES.get(oid):
            raise SceneFileError(f"{where}: type must be {TYPES.get(oid)!r} for {oid}.")
        position = _vector(item.get("position"), "position", where)
        rotation = _vector(item.get("rotation"), "rotation", where)
        scale = item.get("scale")
        if (not isinstance(scale, (int, float)) or isinstance(scale, bool)
                or not math.isfinite(scale) or not scale_low <= scale <= scale_high):
            raise SceneFileError(f"{where}: scale must be between {scale_low} and {scale_high}.")
        if any(p < lo or p > hi for p, lo, hi in zip(position, low, high)):
            raise SceneFileError(f"{where}: position is outside the workspace.")
        result[oid] = (position, tuple(r % 360.0 for r in rotation), float(scale))
    if set(result) != expected:
        missing = ", ".join(sorted(map(str, expected - set(result))))
        raise SceneFileError(f"The file is missing: {missing}.")
    return result


def load_scene(path: Path, controls) -> dict:
    """Read and validate. Does NOT modify the scene."""
    path = Path(path)
    try:
        if path.stat().st_size > MAX_BYTES:
            raise SceneFileError("The file is too large to be a scene.")
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise SceneFileError(f"No saved scene at {path}.") from None
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise SceneFileError(f"Could not read the scene file: {exc}") from None
    return validate(data, controls)
