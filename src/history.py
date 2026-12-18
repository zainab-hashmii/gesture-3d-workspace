"""Undo/redo by snapshots of every object's transform.

Why snapshots instead of inverse commands: three objects x (position,
rotation, scale) is tiny, and restoring a snapshot can never drift or
disagree with how the edit was applied (gesture, mouse, keyboard, reset,
load all work the same way).

History rules (also in README):
* begin() ... commit() wraps ONE user action. A whole pinch drag, mouse drag
  or fist turn is one begin/commit pair, so it is one undo step.
* An action that changed nothing is not recorded.
* Repeated key presses with the same merge_key (same kind of nudge on the
  same object) within MERGE_WINDOW seconds join one entry.
* Any new action clears the redo list.
* cancel() restores the begin() snapshot and records nothing.
* clear() is called when the scene changes meaning (new round, retry,
  switching between free play and the challenge).
"""

from dataclasses import dataclass

import numpy as np

MERGE_WINDOW = 1.0


def snapshot(controls) -> dict:
    return {obj.object_id: (tuple(map(float, obj.position)), tuple(map(float, obj.rotation)),
                            float(obj.scale)) for obj in controls.objects}


def restore(controls, snap: dict) -> None:
    for obj in controls.objects:
        if obj.object_id in snap:
            position, rotation, scale = snap[obj.object_id]
            obj.position = np.array(position, dtype=float)
            obj.rotation = np.array(rotation, dtype=float)
            obj.scale = scale


def _same(a: dict, b: dict) -> bool:
    return a.keys() == b.keys() and all(
        np.allclose(a[k][0], b[k][0], atol=1e-9) and np.allclose(a[k][1], b[k][1], atol=1e-9)
        and abs(a[k][2] - b[k][2]) <= 1e-9 for k in a)


@dataclass
class Entry:
    label: str
    before: dict
    after: dict
    merge_key: object = None
    time: float = 0.0


class History:
    def __init__(self, controls, limit: int = 100) -> None:
        self.controls = controls
        self.limit = limit
        self._undo: list[Entry] = []
        self._redo: list[Entry] = []
        self._pending: Entry | None = None

    @property
    def active(self) -> bool:
        return self._pending is not None

    @property
    def can_undo(self) -> bool:
        return bool(self._undo)

    @property
    def can_redo(self) -> bool:
        return bool(self._redo)

    def counts(self) -> tuple[int, int]:
        return len(self._undo), len(self._redo)

    def begin(self, label: str, merge_key=None) -> None:
        if self._pending is not None:
            self.commit()
        snap = snapshot(self.controls)
        self._pending = Entry(label, snap, snap, merge_key)

    def commit(self, now: float = 0.0) -> bool:
        """Close the pending action. Returns True if an entry was recorded."""
        entry, self._pending = self._pending, None
        if entry is None:
            return False
        entry.after, entry.time = snapshot(self.controls), now
        if _same(entry.before, entry.after):
            return False
        last = self._undo[-1] if self._undo else None
        if (entry.merge_key is not None and last is not None and not self._redo
                and last.merge_key == entry.merge_key and now - last.time <= MERGE_WINDOW):
            last.after, last.time = entry.after, now
            return True
        self._undo.append(entry)
        del self._undo[:-self.limit]
        self._redo.clear()
        return True

    def cancel(self) -> bool:
        entry, self._pending = self._pending, None
        if entry is None:
            return False
        restore(self.controls, entry.before)
        return True

    def record(self, label: str, action, *, merge_key=None, now: float = 0.0):
        """Run a discrete action as one history entry; returns the action's result."""
        self.begin(label, merge_key)
        result = action()
        self.commit(now)
        return result

    def undo(self) -> str | None:
        if self._pending is not None:
            self.cancel()
            return "current action"
        if not self._undo:
            return None
        entry = self._undo.pop()
        restore(self.controls, entry.before)
        self._redo.append(entry)
        return entry.label

    def redo(self) -> str | None:
        if self._pending is not None or not self._redo:
            return None
        entry = self._redo.pop()
        restore(self.controls, entry.after)
        self._undo.append(entry)
        entry.merge_key = None  # a redone step never absorbs later key presses
        return entry.label

    def clear(self) -> None:
        self._undo.clear()
        self._redo.clear()
        self._pending = None
