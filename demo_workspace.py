import pygame

from pygame.locals import DOUBLEBUF, OPENGL
from OpenGL.GL import *

from src.scene_object import SceneObject
from src.object_manipulation import ObjectManipulator

from src.graphics.picking import pick_at_screen_xy

from src.graphics.renderer import (
    initialize_graphics,
    render_scene
)

from src.graphics.camera import (
    setup_projection,
    apply_camera
)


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

    initialize_graphics()
    setup_projection(width, height)

    # Create scene objects
    cube = SceneObject(
        "cube-1", "cube",
        position=(-2, 0, 0),
        rotation=(10, 25, 0)
    )

    sphere = SceneObject(
        "sphere-1", "sphere",
        position=(0, 0, 0)
    )

    pyramid = SceneObject(
        "pyramid-1", "pyramid",
        position=(2, 0, 0)
    )

    controls = ObjectManipulator([
        cube,
        sphere,
        pyramid
    ])

    clock = pygame.time.Clock()
    running = True

    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False

            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False

                # Selection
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

            if event.type == pygame.MOUSEBUTTONDOWN:
                if event.button == 1:
                    mouse_x, mouse_y = event.pos

                    # Ensure the camera matrix is current
                    apply_camera()

                    picked_id = pick_at_screen_xy(
                        mouse_x,
                        mouse_y,
                        controls
                    )

                    controls.select(picked_id)

                    print("Picked:", picked_id)

        if not running:
            break

        glClear(
            GL_COLOR_BUFFER_BIT |
            GL_DEPTH_BUFFER_BIT
        )

        apply_camera()

        render_scene(controls)

        pygame.display.flip()

        clock.tick(60)

    pygame.quit()


if __name__ == "__main__":
    main()