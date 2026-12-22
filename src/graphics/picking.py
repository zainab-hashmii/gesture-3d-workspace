import numpy as np
from . import miniatures

from OpenGL.GL import *
from OpenGL.GLU import gluUnProject


EPSILON = 1e-8


def intersect_planes(origin, direction, planes):
    """
    Find where a ray segment enters a convex object.

    Each plane is represented by:
        normal . point <= limit
    """

    t_enter = 0.0
    t_exit = 1.0

    for normal, limit in planes:
        normal = np.asarray(normal, dtype=float)

        denominator = np.dot(normal, direction)

        numerator = limit - np.dot(normal, origin)

        # Ray is parallel to the plane
        if abs(denominator) < EPSILON:

            if numerator < 0:
                return None

            continue

        t = numerator / denominator

        if denominator < 0:
            t_enter = max(t_enter, t)

        else:
            t_exit = min(t_exit, t)

        if t_enter > t_exit:
            return None

    return t_enter


def intersect_cube(origin, direction):
    planes = [
        ((1, 0, 0), 0.5),
        ((-1, 0, 0), 0.5),
        ((0, 1, 0), 0.5),
        ((0, -1, 0), 0.5),
        ((0, 0, 1), 0.5),
        ((0, 0, -1), 0.5)
    ]

    return intersect_planes(
        origin, direction, planes
    )


def intersect_sphere(origin, direction):
    radius = 0.5

    a = np.dot(direction, direction)
    b = 2 * np.dot(origin, direction)
    c = np.dot(origin, origin) - radius ** 2

    if a < EPSILON:
        return None

    # Segment starts inside the sphere
    if c <= 0:
        return 0.0

    discriminant = b ** 2 - 4 * a * c

    if discriminant < 0:
        return None

    root = np.sqrt(discriminant)

    t1 = (-b - root) / (2 * a)
    t2 = (-b + root) / (2 * a)

    valid = [
        t for t in (t1, t2)
        if 0.0 <= t <= 1.0
    ]

    return min(valid) if valid else None


def intersect_pyramid(origin, direction):
    planes = [
        ((0, -1, 0), 0.5),

        ((1, 0.5, 0), 0.25),
        ((-1, 0.5, 0), 0.25),

        ((0, 0.5, 1), 0.25),
        ((0, 0.5, -1), 0.25)
    ]

    return intersect_planes(
        origin, direction, planes
    )


def pick_ray(near, far, controls):
    intersections = {
        "cube-1": intersect_cube,
        "sphere-1": intersect_sphere,
        "pyramid-1": intersect_pyramid
    }

    nearest_t = float("inf")
    picked_id = None

    for obj in controls.objects:
        intersection = intersections.get(
            obj.object_id
        )

        if intersection is None and obj.object_id not in miniatures.PARTS:
            continue

        # Convert the ray into local coordinates
        inverse_model = np.linalg.inv(
            obj.model_matrix()
        )

        local_near = inverse_model @ np.array(
            [*near, 1.0]
        )

        local_far = inverse_model @ np.array(
            [*far, 1.0]
        )

        origin = local_near[:3]

        direction = (
            local_far[:3] - local_near[:3]
        )

        if obj.object_id in miniatures.PARTS:
            distance = miniatures.hit(obj.object_id,origin,direction,intersect_cube)
            if distance is not None and distance < nearest_t:
                nearest_t,picked_id = distance,obj.object_id
            continue

        # Broad bounds for the tabletop props, including handles and leaves.
        if getattr(controls, "tabletop", False):
            origin = (origin - [0,.08,0]) / [1.23,1.32,1.05]
            direction = direction / [1.23,1.32,1.05]
            intersection = intersect_cube
        distance = intersection(
            origin, direction
        )

        # Choose the nearest intersected object
        if distance is not None:
            if distance < nearest_t:

                nearest_t = distance
                picked_id = obj.object_id

    return picked_id


def pick_at_screen_xy(x, y, controls):
    # Retrieve current camera matrices
    modelview = glGetDoublev(
        GL_MODELVIEW_MATRIX
    )

    projection = glGetDoublev(
        GL_PROJECTION_MATRIX
    )

    viewport = glGetIntegerv(
        GL_VIEWPORT
    )

    vx, vy, width, height = viewport

    if not (0 <= x < width and 0 <= y < height):
        return None

    # Convert top-left screen coordinates
    # into bottom-left OpenGL coordinates
    screen_x = vx + x + 0.5
    screen_y = vy + height - y - 0.5

    # Convert the screen position into
    # two points in the 3D world
    near = gluUnProject(
        screen_x,
        screen_y,
        0.0,
        modelview,
        projection,
        viewport
    )

    far = gluUnProject(
        screen_x,
        screen_y,
        1.0,
        modelview,
        projection,
        viewport
    )

    return pick_ray(near, far, controls)


def pick_at_preview_xy(pointer_xy, controls):
    if pointer_xy is None:
        return None

    x, y = pointer_xy

    if not (0 <= x < 1 and 0 <= y < 1):
        return None

    viewport = glGetIntegerv(GL_VIEWPORT)

    width = viewport[2]
    height = viewport[3]

    return pick_at_screen_xy(
        int(x * width),
        int(y * height),
        controls
    )