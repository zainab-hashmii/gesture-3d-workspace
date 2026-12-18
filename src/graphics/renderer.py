from OpenGL.GL import *

from src.graphics.shapes import (
    draw_cube,
    draw_sphere,
    draw_pyramid
)


def initialize_graphics():
    glClearColor(0.08, 0.10, 0.15, 1.0)

    glEnable(GL_DEPTH_TEST)

    # Enable lighting
    glEnable(GL_LIGHTING)
    glEnable(GL_LIGHT0)

    # Allow object colors to work with lighting
    glEnable(GL_COLOR_MATERIAL)

    glColorMaterial(
        GL_FRONT_AND_BACK,
        GL_AMBIENT_AND_DIFFUSE
    )

    # Keep normals correct after scaling
    glEnable(GL_NORMALIZE)

    glShadeModel(GL_SMOOTH)

    # General background illumination
    glLightfv(
        GL_LIGHT0,
        GL_AMBIENT,
        (0.12, 0.12, 0.12, 1.0)
    )

    # Main light
    glLightfv(
        GL_LIGHT0,
        GL_DIFFUSE,
        (0.85, 0.85, 0.85, 1.0)
    )


def apply_lighting():
    glLightfv(
        GL_LIGHT0,
        GL_POSITION,
        (-4.0, 7.0, 3.0, 1.0)
    )


def draw_grid(size=6):
    glDisable(GL_LIGHTING)

    glColor3f(0.25, 0.30, 0.38)

    glBegin(GL_LINES)

    for i in range(-size, size + 1):
        # Lines parallel to Z
        glVertex3f(i, -0.51, -size)
        glVertex3f(i, -0.51, size)

        # Lines parallel to X
        glVertex3f(-size, -0.51, i)
        glVertex3f(size, -0.51, i)

    glEnd()

    glEnable(GL_LIGHTING)


def draw_axes():
    glDisable(GL_LIGHTING)
    glPushMatrix()

    # Position away from the objects
    glTranslatef(-3.0, -0.5, 4.0)

    glLineWidth(2.0)

    axis_length = 0.3

    glBegin(GL_LINES)

    # X axis - Red
    glColor3f(1, 0, 0)
    glVertex3f(0, 0, 0)
    glVertex3f(axis_length, 0, 0)

    # Y axis - Green
    glColor3f(0, 1, 0)
    glVertex3f(0, 0, 0)
    glVertex3f(0, axis_length, 0)

    # Z axis - Blue
    glColor3f(0, 0.5, 1)
    glVertex3f(0, 0, 0)
    glVertex3f(0, 0, axis_length)

    glEnd()

    glLineWidth(1.0)

    glPopMatrix()

    glEnable(GL_LIGHTING)


def draw_highlight():
    glDisable(GL_LIGHTING)

    glColor3f(1.0, 1.0, 0.0)
    glLineWidth(2.0)

    vertices = [
        (-0.56, -0.56, -0.56),
        (0.56, -0.56, -0.56),
        (0.56, 0.56, -0.56),
        (-0.56, 0.56, -0.56),
        (-0.56, -0.56, 0.56),
        (0.56, -0.56, 0.56),
        (0.56, 0.56, 0.56),
        (-0.56, 0.56, 0.56)
    ]

    edges = [
        (0, 1), (1, 2),
        (2, 3), (3, 0),

        (4, 5), (5, 6),
        (6, 7), (7, 4),

        (0, 4), (1, 5),
        (2, 6), (3, 7)
    ]

    glBegin(GL_LINES)

    for edge in edges:
        for vertex in edge:
            glVertex3fv(vertices[vertex])

    glEnd()

    glLineWidth(1.0)

    glEnable(GL_LIGHTING)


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

    apply_lighting()

    draw_grid()
    draw_axes()

    for obj in controls.objects:
        glPushMatrix()

        # Apply object transformations
        glMultMatrixf(obj.opengl_matrix())

        glColor3f(*colors[obj.object_id])

        shapes[obj.object_id]()

        # Highlight selected object
        if obj.object_id == controls.selected_id:
            draw_highlight()

        glPopMatrix()


def draw_pointer(pointer_xy, width, height, active=False):
    """Hand cursor: white crosshair, gold crosshair + ring while grabbing."""
    if pointer_xy is None:
        return

    x, y = pointer_xy

    if not (0 <= x < 1 and 0 <= y < 1):
        return

    x = x * width
    y = y * height

    # Save graphics settings
    glPushAttrib(GL_ALL_ATTRIB_BITS)

    glDisable(GL_LIGHTING)
    glDisable(GL_DEPTH_TEST)

    # Switch to 2D projection
    glMatrixMode(GL_PROJECTION)
    glPushMatrix()
    glLoadIdentity()

    glOrtho(0, width, height, 0, -1, 1)

    glMatrixMode(GL_MODELVIEW)
    glPushMatrix()
    glLoadIdentity()

    glColor3f(*((1, .78, .30) if active else (1, 1, 1)))
    glLineWidth(2.0)

    size = 10

    # Draw crosshair
    glBegin(GL_LINES)

    glVertex2f(x - size, y)
    glVertex2f(x + size, y)

    glVertex2f(x, y - size)
    glVertex2f(x, y + size)

    glEnd()

    if active:
        from math import cos, sin, pi
        glBegin(GL_LINE_LOOP)
        for i in range(24):
            glVertex2f(x + 15 * cos(i * pi / 12), y + 15 * sin(i * pi / 12))
        glEnd()

    # Restore original 3D matrices
    glPopMatrix()

    glMatrixMode(GL_PROJECTION)
    glPopMatrix()

    glMatrixMode(GL_MODELVIEW)

    glPopAttrib()