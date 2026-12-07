import pygame
from pygame.locals import DOUBLEBUF, OPENGL

from OpenGL.GL import *
from OpenGL.GLU import *

from src.scene_object import SceneObject
from src.object_manipulation import ObjectManipulator

from src.graphics.renderer import render_scene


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

    cube = SceneObject(
        "cube-1", "cube", position=(-2, 0, 0)
    )

    sphere = SceneObject(
        "sphere-1", "sphere", position=(0, 0, 0)
    )

    pyramid = SceneObject(
        "pyramid-1", "pyramid", position=(2, 0, 0)
    )

    controls = ObjectManipulator([
        cube,
        sphere,
        pyramid
    ])

    # Main render loop
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False

            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False

                # Object selection
                elif event.key == pygame.K_1:
                    controls.select("cube-1")

                elif event.key == pygame.K_2:
                    controls.select("sphere-1")

                elif event.key == pygame.K_3:
                    controls.select("pyramid-1")

                # Translation
                elif event.key == pygame.K_LEFT:
                    controls.translate((-0.2, 0, 0))

                elif event.key == pygame.K_RIGHT:
                    controls.translate((0.2, 0, 0))

                elif event.key == pygame.K_UP:
                    controls.translate((0, 0.2, 0))

                elif event.key == pygame.K_DOWN:
                    controls.translate((0, -0.2, 0))

                # Rotation
                elif event.key == pygame.K_a:
                    controls.rotate((0, -10, 0))

                elif event.key == pygame.K_d:
                    controls.rotate((0, 10, 0))

                elif event.key == pygame.K_w:
                    controls.rotate((10, 0, 0))

                elif event.key == pygame.K_s:
                    controls.rotate((-10, 0, 0))

                # Scaling
                elif event.key == pygame.K_EQUALS:
                    controls.scale(0.1)

                elif event.key == pygame.K_MINUS:
                    controls.scale(-0.1)

                # Reset
                elif event.key == pygame.K_r:
                    controls.reset_selected()

                elif event.key == pygame.K_t:
                    controls.reset_all()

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

        render_scene(controls)

        # Display the frame
        pygame.display.flip()

        # Limit to 60 FPS
        clock.tick(60)

    pygame.quit()


if __name__ == "__main__":
    main()