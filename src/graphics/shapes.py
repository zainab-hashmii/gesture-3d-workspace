import numpy as np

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

    normals = [
        (0, 0, -1),
        (0, 0, 1),
        (-1, 0, 0),
        (1, 0, 0),
        (0, -1, 0),
        (0, 1, 0)
    ]

    glBegin(GL_QUADS)

    for face, normal in zip(faces, normals):
        glNormal3fv(normal)
        for vertex in face:
            glVertex3fv(vertices[vertex])

    glEnd()


def draw_sphere():
    quadric = gluNewQuadric()

    gluQuadricNormals(quadric, GLU_SMOOTH)

    gluSphere(quadric, 0.5, 32, 32)

    gluDeleteQuadric(quadric)


def calculate_normal(v1, v2, v3):
    a = np.array(v2) - np.array(v1)
    b = np.array(v3) - np.array(v1)

    normal = np.cross(a, b)

    return normal / np.linalg.norm(normal)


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

    glBegin(GL_TRIANGLES)

    for face in faces:
        normal = calculate_normal(
            vertices[face[0]],
            vertices[face[1]],
            vertices[face[2]]
        )

        glNormal3fv(normal)

        for vertex in face:
            glVertex3fv(vertices[vertex])

    glEnd()

    # Square base
    glBegin(GL_QUADS)

    glNormal3f(0, -1, 0)

    for vertex in (0, 1, 2, 3):
        glVertex3fv(vertices[vertex])

    glEnd()