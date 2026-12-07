import pygame
from pygame.locals import DOUBLEBUF, OPENGL

from OpenGL.GL import *
from OpenGL.GLU import *


def main():
    pygame.init()

    width, height = 1000, 700

    pygame.display.gl_set_attribute(
        pygame.GL_DEPTH_SIZE, 24
    )

    pygame.display.set_mode(
        (width, height),
        DOUBLEBUF | OPENGL
    )

    pygame.display.set_caption(
        "Intelligent 3D Workspace"
    )

    # Background color
    glClearColor(0.08, 0.10, 0.15, 1.0)

    # Enable depth testing
    glEnable(GL_DEPTH_TEST)

    # Configure viewport
    glViewport(0, 0, width, height)

    # Configure perspective projection
    glMatrixMode(GL_PROJECTION)
    glLoadIdentity()
    gluPerspective(45, width / height, 0.1, 100.0)

    glMatrixMode(GL_MODELVIEW)

    clock = pygame.time.Clock()
    running = True

    # Main render loop
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False

            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False

        # Clear previous frame
        glClear(
            GL_COLOR_BUFFER_BIT |
            GL_DEPTH_BUFFER_BIT
        )

        glLoadIdentity()

        # Position the camera
        gluLookAt(
            0, 4, 13,  # camera position
            0, 0, 0,   # point the camera looks at
            0, 1, 0    # up direction
        )

        # Display the frame
        pygame.display.flip()

        # Limit to 60 FPS
        clock.tick(60)

    pygame.quit()


if __name__ == "__main__":
    main()