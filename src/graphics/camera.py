from OpenGL.GL import *
from OpenGL.GLU import *

def setup_projection(width, height):
    glViewport(0, 0, width, height)

    glMatrixMode(GL_PROJECTION)
    glLoadIdentity()

    gluPerspective(
        45,
        width / max(height, 1),
        0.1,
        100.0
    )

    glMatrixMode(GL_MODELVIEW)


def apply_camera():
    glMatrixMode(GL_MODELVIEW)
    glLoadIdentity()

    gluLookAt(
        0, 3, 9,
        0, 0, 0,
        0, 1, 0
    )