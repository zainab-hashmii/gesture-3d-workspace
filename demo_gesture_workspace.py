import traceback
import cv2
import threading
import queue
import time

from src.gesture_recognition import GestureRecognizer
from src.hand_tracking import DEFAULT_MODEL

from src.hand_tracking import HandTrackingSession
from src.hand_gesture_adapter import HandGestureAdapter

from src.gesture_mapper import GestureMapper

from src.graphics.picking import pick_at_preview_xy
import pygame

from pygame.locals import DOUBLEBUF, OPENGL
from OpenGL.GL import *

from src.scene_object import SceneObject
from src.object_manipulation import ObjectManipulator

from src.graphics.picking import pick_at_screen_xy

from src.graphics.renderer import (
    initialize_graphics,
    render_scene,
    draw_pointer
)

from src.graphics.camera import (
    setup_projection,
    apply_camera
)


def camera_worker(results, stop_event):
    try:
        print("Starting camera...", flush=True)
        recognizer = GestureRecognizer(
            stable_frames=3
        )

        with HandTrackingSession(
            0, DEFAULT_MODEL, recognizer
        ) as session:
            print("Camera session started.", flush=True)

            first_frame = True

            while not stop_event.is_set():
                output = session.read()
                
                if output.frame is not None:
                    if first_frame:
                        print("First camera frame received.", flush=True)
                        first_frame = False

                    results.put(
                        ("preview", output.frame)
                    )

                results.put(
                    ("gesture", output.result)
                )

                if output.error:
                    results.put(
                        ("error", output.error)
                    )
                    break

    except Exception as error:
        traceback.print_exc()

        results.put(("error", str(error)))

    finally:
        print("Camera worker stopped.", flush=True)

        results.put(("stopped", None))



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

    cv2.namedWindow(
        "Hand Tracking Preview",
        cv2.WINDOW_NORMAL
    )

    cv2.resizeWindow(
        "Hand Tracking Preview",
        640, 480
    )

    cv2.moveWindow(
        "Hand Tracking Preview",
        50, 50
    )    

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

    # Connect gesture recognition to object manipulation
    gestures = GestureMapper(controls)

    adapter = HandGestureAdapter(
        gestures,
        pick=lambda xy: pick_at_preview_xy(
            xy, controls
        )
    )

    # Communication between camera and graphics
    results = queue.Queue()
    stop_event = threading.Event()

    camera_thread = threading.Thread(
        target=camera_worker,
        args=(results, stop_event),
        daemon=True
    )

    camera_thread.start()

    last_result_time = time.monotonic()
    camera_active = True


    clock = pygame.time.Clock()
    running = True

    pointer_xy = None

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

        # Process fresh hand tracking results
        while True:
            try:
                message_type, data = results.get_nowait()
            except queue.Empty:
                break

            if message_type == "gesture":
                last_result_time = time.monotonic()
                pointer_xy = data.pointer_xy
                adapter.update(data)

            elif message_type == "preview":
                cv2.imshow("Hand Tracking Preview", data)

            elif message_type == "error":
                print("Camera error:", data)
                adapter.clear()
                camera_active = False
                pointer_xy = None

            elif message_type == "stopped":
                adapter.clear()
                camera_active = False
                pointer_xy = None

        # Clear pending gestures if tracking stops
        if camera_active:
            if time.monotonic() - last_result_time > 0.5:
                adapter.clear()
                pointer_xy = None

        # Render updated objects
        render_scene(controls)
        draw_pointer(pointer_xy, width, height)
        pygame.display.flip()
        cv2.waitKey(1)
        clock.tick(60)

    stop_event.set()
    camera_thread.join(timeout=3)
    adapter.clear()

    cv2.destroyAllWindows()

    pygame.quit()


if __name__ == "__main__":
    main()