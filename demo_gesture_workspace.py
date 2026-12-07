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

# Part 4: HCI (feedback, sliders, keyboard fallback, privacy indicator)
from src.hci_logic import (
    CAMERA_OFF, CAMERA_ON, CAMERA_UNAVAILABLE,
    FeedbackLog, SensitivityPanel, SLIDER_KEYS, keyboard_action
)
from src.hci_ui import Hud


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



PREVIEW_WINDOW = "Hand Tracking Preview"


def open_preview_window():
    cv2.namedWindow(PREVIEW_WINDOW, cv2.WINDOW_NORMAL)
    cv2.resizeWindow(PREVIEW_WINDOW, 640, 480)
    cv2.moveWindow(PREVIEW_WINDOW, 50, 50)


def close_preview_window():
    try:
        cv2.destroyWindow(PREVIEW_WINDOW)
    except cv2.error:
        pass


def start_camera():
    """Start a fresh camera thread with its own queue and stop flag."""
    results = queue.Queue()
    stop_event = threading.Event()
    thread = threading.Thread(
        target=camera_worker,
        args=(results, stop_event),
        daemon=True
    )
    thread.start()
    return results, stop_event, thread


def stop_camera(stop_event, thread):
    """Release the webcam (this is what makes 'camera off' real)."""
    stop_event.set()
    thread.join(timeout=3)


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
    open_preview_window()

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

    # Part 4 interface pieces
    hud = Hud()
    feedback = FeedbackLog()
    panel = SensitivityPanel(controls)
    show_help = True

    # Communication between camera and graphics
    results, stop_event, camera_thread = start_camera()
    camera_status = CAMERA_ON
    last_result_time = time.monotonic()

    clock = pygame.time.Clock()
    running = True

    pointer_xy = None

    while running:
        now = time.monotonic()

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False

            elif event.type == pygame.KEYDOWN:
                key = pygame.key.name(event.key)

                if event.key == pygame.K_ESCAPE:
                    running = False

                elif key == "h":
                    show_help = not show_help

                elif key == "c":
                    # Privacy control: really stop / restart the webcam
                    if camera_status == CAMERA_ON:
                        stop_camera(stop_event, camera_thread)
                        adapter.clear()
                        close_preview_window()
                        pointer_xy = None
                        camera_status = CAMERA_OFF
                        feedback.say("Camera turned off. Use keyboard and mouse.", "applied", now)
                    else:
                        open_preview_window()
                        results, stop_event, camera_thread = start_camera()
                        last_result_time = now
                        camera_status = CAMERA_ON
                        feedback.say("Starting camera...", "applied", now)

                elif key in SLIDER_KEYS:
                    index, step = SLIDER_KEYS[key]
                    panel.nudge(index, step)
                    value = panel.sliders[index].value
                    feedback.say(
                        f"{panel.sliders[index].name.capitalize()} sensitivity x{value:.2f}",
                        "applied", now
                    )

                else:
                    # Keyboard fallback (select, move, rotate, scale, reset)
                    feedback.record(keyboard_action(key, controls), now)

            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                mouse_x, mouse_y = event.pos

                # A click on a slider must not pick an object
                if not panel.mouse_down(mouse_x, mouse_y):
                    # Ensure the camera matrix is current
                    apply_camera()

                    picked_id = pick_at_screen_xy(
                        mouse_x,
                        mouse_y,
                        controls
                    )

                    feedback.record(controls.select(picked_id), now)

            elif event.type == pygame.MOUSEMOTION:
                panel.mouse_move(event.pos[0])

            elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                panel.mouse_up()

        if not running:
            break

        glClear(
            GL_COLOR_BUFFER_BIT |
            GL_DEPTH_BUFFER_BIT
        )

        apply_camera()

        # Process fresh hand tracking results
        while camera_status == CAMERA_ON:
            try:
                message_type, data = results.get_nowait()
            except queue.Empty:
                break

            if message_type == "gesture":
                last_result_time = time.monotonic()
                pointer_xy = data.pointer_xy
                feedback.record(adapter.update(data), now)

            elif message_type == "preview":
                cv2.imshow(PREVIEW_WINDOW, data)

            elif message_type in ("error", "stopped"):
                if message_type == "error":
                    print("Camera error:", data)
                adapter.clear()
                pointer_xy = None
                camera_status = CAMERA_UNAVAILABLE
                feedback.say(
                    "Camera unavailable. Keyboard and mouse still work.",
                    "limited", now
                )

        # Clear pending gestures if tracking stops
        if camera_status == CAMERA_ON:
            if time.monotonic() - last_result_time > 0.5:
                adapter.clear()
                pointer_xy = None

        # Render updated objects
        render_scene(controls)
        draw_pointer(pointer_xy, width, height)
        hud.draw(
            width, height,
            camera_status=camera_status,
            selected_id=controls.selected_id,
            panel=panel,
            message=feedback.current(now),
            show_help=show_help
        )
        pygame.display.flip()
        cv2.waitKey(1)
        clock.tick(60)

    stop_camera(stop_event, camera_thread)
    adapter.clear()

    cv2.destroyAllWindows()

    pygame.quit()


if __name__ == "__main__":
    main()
