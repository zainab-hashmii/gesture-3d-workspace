from OpenGL.GL import *
from OpenGL.GLU import *


def draw_cube():
    vertices = [
        (-0.5, -0.5, -0.5),
        (0.5, -0.5, -0.5),
        (0.5, 0.5, -0.5),
        (-0.5, 0.5, -0.5),
        (-0.5, -0.5, 0.5),
        (0.5, -0.5, 0.5),
        (0.5, 0.5, 0.5),
        (-0.5, 0.5, 0.5)
    ]

    faces = [
        (0, 3, 2, 1),
        (4, 5, 6, 7),
        (0, 4, 7, 3),
        (1, 2, 6, 5),
        (0, 1, 5, 4),
        (3, 7, 6, 2)
    ]

    glBegin(GL_QUADS)

    for face in faces:
        for vertex in face:
            glVertex3fv(vertices[vertex])

    glEnd()


def draw_sphere():
    quadric = gluNewQuadric()

    gluSphere(
        quadric,
        0.5,     # radius
        32,      # divisions around the sphere
        32       # divisions from top to bottom
    )

    gluDeleteQuadric(quadric)


def draw_pyramid():
    vertices = [
        (-0.5, -0.5, -0.5),
        (0.5, -0.5, -0.5),
        (0.5, -0.5, 0.5),
        (-0.5, -0.5, 0.5),
        (0.0, 0.5, 0.0)
    ]

    faces = [
        (0, 4, 1),
        (1, 4, 2),
        (2, 4, 3),
        (3, 4, 0)
    ]

    # Draw the four triangular sides
    glBegin(GL_TRIANGLES)

    for face in faces:
        for vertex in face:
            glVertex3fv(vertices[vertex])

    glEnd()

    # Draw the square base
    glBegin(GL_QUADS)

    for vertex in (0, 1, 2, 3):
        glVertex3fv(vertices[vertex])

    glEnd()