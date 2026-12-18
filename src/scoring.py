"""Score a reconstruction against the target from scene data (not pixels).

Scored transforms, per object: X/Y position and Z rotation (the on-screen
lean). These are the only transforms the challenge lets the user change;
depth (Z position), tilt (X/Y rotation) and scale are fixed, so they are
not scored.

Position: error = straight-line X/Y distance in world units. The scene's
three target columns are COLUMN_SPACING = 2.65 units apart, so the scale is
expressed relative to that spacing:
    <= 0.15 units (6% of a column)       full position credit
    >= 2.00 units (75% of a column)      zero position credit (wrong column)
    linear in between.

Angle: error = shortest signed difference, so 350 deg vs 10 deg is 20 deg,
never 340. An object that looks the same after 360/n degrees can pass
symmetry=n; the mug, camera and cactus all look different upside-down, so
they use symmetry=1 (one correct angle).
    <= 5 deg full angle credit, >= 90 deg zero, linear in between.

Object score = 60 * position credit + 40 * angle credit (0-100).
Round accuracy = mean of the object scores, clamped to 0-100.
Completion time is measured separately and never mixed into accuracy.
"""

from dataclasses import dataclass, field
from math import hypot

COLUMN_SPACING = 2.65
POSITION_TOLERANCE = 0.15
POSITION_ZERO = 0.75 * COLUMN_SPACING
ANGLE_TOLERANCE = 5.0
ANGLE_ZERO = 90.0
POSITION_POINTS, ANGLE_POINTS = 60, 40
NAMES = {"cube-1": "mug", "sphere-1": "camera", "pyramid-1": "cactus"}


def signed_angle_difference(current: float, target: float, symmetry: int = 1) -> float:
    """current - target, wrapped into (-period/2, period/2]. Positive means the
    object is turned anticlockwise (as the user sees it) past the target."""
    period = 360.0 / symmetry
    d = (current - target) % period
    return d - period if d > period / 2 else d


def credit(error: float, tolerance: float, zero: float) -> float:
    return min(1.0, max(0.0, 1.0 - max(0.0, error - tolerance) / (zero - tolerance)))


@dataclass
class ObjectScore:
    object_id: str
    name: str
    dx: float                 # current - target, + means too far right
    dy: float                 # + means too high
    distance: float
    angle_error: float        # signed, + means turned too far anticlockwise
    position_points: int
    angle_points: int
    suggestions: list = field(default_factory=list)

    @property
    def total(self) -> int:
        return self.position_points + self.angle_points


def _amount(distance: float) -> str:
    return "slightly " if distance < 0.6 else "" if distance < 1.5 else "a long way "


def suggest(name: str, dx: float, dy: float, angle_error: float) -> list[str]:
    tips = []
    horizontal = "left" if dx > 0 else "right"
    vertical = "down" if dy > 0 else "up"
    moves = []
    if abs(dx) > POSITION_TOLERANCE:
        moves.append((abs(dx), horizontal))
    if abs(dy) > POSITION_TOLERANCE:
        moves.append((abs(dy), vertical))
    if moves:
        moves.sort(reverse=True)
        words = " and ".join(direction for _, direction in moves)
        tips.append(f"Move the {name} {_amount(moves[0][0])}{words}")
    if abs(angle_error) > ANGLE_TOLERANCE:
        way = "clockwise" if angle_error > 0 else "anticlockwise"
        tips.append(f"Rotate the {name} {way} about {round(abs(angle_error) / 5) * 5:.0f}\u00b0")
    return tips or [f"The {name} is in place"]


def score_object(object_id, current_position, current_angle, target_position, target_angle,
                 symmetry: int = 1) -> ObjectScore:
    dx = float(current_position[0] - target_position[0])
    dy = float(current_position[1] - target_position[1])
    distance = hypot(dx, dy)
    angle_error = signed_angle_difference(current_angle, target_angle, symmetry)
    position_points = round(POSITION_POINTS * credit(distance, POSITION_TOLERANCE, POSITION_ZERO))
    angle_points = round(ANGLE_POINTS * credit(abs(angle_error), ANGLE_TOLERANCE, ANGLE_ZERO))
    name = NAMES.get(object_id, str(object_id))
    return ObjectScore(object_id, name, dx, dy, distance, angle_error, position_points,
                       angle_points, suggest(name, dx, dy, angle_error))


def score_arrangement(current: dict, target: dict, symmetry: dict | None = None):
    """current/target: object_id -> (position xyz, z angle). Returns (accuracy, scores)."""
    symmetry = symmetry or {}
    scores = [score_object(oid, *current[oid], *target[oid], symmetry.get(oid, 1))
              for oid in target]
    accuracy = round(sum(s.total for s in scores) / len(scores)) if scores else 0
    return min(100, max(0, accuracy)), scores
