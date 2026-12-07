from OpenGL.GL import *

from src.graphics.shapes import (
    draw_cube,
    draw_sphere,
    draw_pyramid
)


def render_scene(controls):
    shapes = {
        "cube-1": draw_cube,
        "sphere-1": draw_sphere,
        "pyramid-1": draw_pyramid
    }

    colors = {
        "cube-1": (0.2, 0.5, 1.0),
        "sphere-1": (0.2, 0.8, 0.3),
        "pyramid-1": (1.0, 0.6, 0.1)
    }

    for obj in controls.objects:
        glPushMatrix()

        # Apply position, rotation and scale
        glMultMatrixf(obj.opengl_matrix())

        # Set object color
        glColor3f(*colors[obj.object_id])

        # Draw corresponding shape
        shapes[obj.object_id]()

        glPopMatrix()