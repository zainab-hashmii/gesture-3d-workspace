from src.memory_game import MemoryGame
from dataclasses import replace
from src.graphics.tabletop import compile_scene, render_table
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
    apply_lighting,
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
            stable_frames=2, pinch_enter=0.38, pinch_exit=0.56, screen_pinch=True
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

                    preview = cv2.resize(output.frame, (192, 144))
                    hand = output.result.hand
                    if hand:
                        pts = [(int(x*192), int(y*144)) for x,y,_ in hand.landmarks]
                        for start in (1,5,9,13,17):
                            for i in range(start,start+4):
                                cv2.line(preview,pts[0 if i==start else i-1],pts[i],(90,255,145),1)
                        for tip in (4,8):
                            cv2.circle(preview,pts[tip],4,(0,210,255),-1)
                    results.put(("preview",preview))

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
        "Lakeside Memory | Hand Tracking"
    )

    initialize_graphics()
    setup_projection(width, height)
    lists = compile_scene()

    # Create scene objects
    cube = SceneObject(
        "cube-1", "cube",
        position=(-2.65, 0, 0),
        scale=1.65
    )

    sphere = SceneObject(
        "sphere-1", "sphere",
        position=(0, 0, 0), scale=1.65, rotation=(0,-12,0)
    )

    pyramid = SceneObject(
        "pyramid-1", "pyramid",
        position=(2.65, 0, 0), scale=1.65
    )

    controls = ObjectManipulator([
        cube,
        sphere,
        pyramid
    ])

    controls.tabletop = True
    # Connect gesture recognition to object manipulation
    gestures = GestureMapper(controls, smoothing=0.32, translation_gain=5.2, rotation_gain=110, scale_gain=1.8, confirmation_frames=1)

    adapter = HandGestureAdapter(
        gestures,
        pick=lambda xy: pick_at_preview_xy(
            xy, controls
        )
    )

    # Part 4 interface pieces
    hud = Hud()
    game = MemoryGame(controls)
    hud.game = game
    feedback = FeedbackLog()
    panel = SensitivityPanel(controls)
    show_help = False

    # Communication between camera and graphics
    results, stop_event, camera_thread = start_camera()
    camera_status = CAMERA_ON
    last_result_time = time.monotonic()

    clock = pygame.time.Clock()
    dragging = False
    running = True

    pointer_xy = None
    seen = set()
    while running:
        now = time.monotonic()

        game.tick(now)
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False

            elif ((event.type == pygame.MOUSEBUTTONDOWN and event.button == 1
                   and game.phase == "ready" and hud.start_button.collidepoint(event.pos))
                  or (event.type == pygame.KEYDOWN and (
                      (event.key == pygame.K_SPACE and game.phase in ("ready","result","free"))
                      or (event.key == pygame.K_RETURN and game.phase == "ready")))):
                game.start(now)
                lists = compile_scene(game.colors, lists)
                game.deadline = time.monotonic() + game.seconds
                show_help = dragging = False
                adapter.clear()
                panel.mouse_up()
            elif event.type == pygame.KEYDOWN:
                key = pygame.key.name(event.key)

                if event.key == pygame.K_ESCAPE:
                    running = False

                elif key == "h" and game.phase not in ("ready","study","shuffle"):
                    show_help = not show_help

                elif key == "c":
                    # Privacy control: really stop / restart the webcam
                    if camera_status == CAMERA_ON:
                        game.finish_turn()
                        stop_camera(stop_event, camera_thread)
                        adapter.clear()
                        hud.preview = None
                        hud.gesture = "none"
                        pointer_xy = None
                        camera_status = CAMERA_OFF
                        feedback.say("Camera turned off. Use keyboard and mouse.", "applied", now)
                    else:
                        hud.preview = None
                        hud.gesture = "none"
                        results, stop_event, camera_thread = start_camera()
                        last_result_time = now
                        camera_status = CAMERA_ON
                        feedback.say("Starting camera...", "applied", now)

                elif game.phase in ("ready","study","shuffle"):
                    continue
                elif key == "f":
                    game.finish_turn()
                    game.phase = "free"
                    controls.reset_all()
                    adapter.clear()
                    dragging = False
                elif game.phase == "result" and key == "tab":
                    game.compare = not game.compare
                elif game.phase not in ("play", "free"):
                    continue
                elif game.phase == "play" and key in ("return", "enter"):
                    game.submit()
                    dragging = show_help = False
                    adapter.clear()
                elif game.phase == "play" and key in ("r","t"):
                    game.finish_turn()
                    game.reset_layout(selected_only=key=="r")
                    adapter.clear()
                elif game.phase == "play" and key in ("a","d"):
                    controls.rotate((0,0, 10 if key == "a" else -10))
                elif game.phase == "play" and key not in ("1","2","3","left","right","up","down","r","t"):
                    continue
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

            elif game.phase not in ("play","free"):
                continue
            elif event.type == pygame.MOUSEWHEEL and game.phase == "play":
                controls.rotate((0,0,10*event.y))
            elif event.type == pygame.MOUSEBUTTONDOWN and (event.button == 1 or
                    (game.phase == "play" and event.button == 3)):
                mouse_x, mouse_y = event.pos

                # A click on a slider must not pick an object
                if game.phase == "play" or not panel.mouse_down(mouse_x, mouse_y):
                    # Ensure the camera matrix is current
                    apply_camera()

                    picked_id = pick_at_screen_xy(
                        mouse_x,
                        mouse_y,
                        controls
                    )

                    feedback.record(controls.select(picked_id), now)
                    dragging = picked_id is not None

            elif event.type == pygame.MOUSEMOTION:
                if dragging and game.phase == "play" and event.buttons[2]:
                    controls.rotate((0,0,-event.rel[0]*.5))
                elif dragging and event.buttons[0]:
                    dx, dy = event.rel
                    controls.translate((dx * 8 / height, -dy * 8.4 / height, 0))
                else:
                    panel.mouse_move(event.pos[0])

            elif event.type == pygame.MOUSEBUTTONUP and event.button in (1,3):
                dragging = False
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
                hud.gesture = data.gesture.value
                if data.hand and data.gesture not in seen:
                    print("Tracker detected:", data.gesture.value, flush=True)
                    seen.add(data.gesture)
                if hud.gesture == "none":
                    hud.gesture = "show hand"
                elif hud.gesture == "unknown":
                    hud.gesture = "tracking"
                pointer_xy = data.hand.landmarks[8][:2] if data.hand else None
                if game.phase not in ("play","free"):
                    pointer_xy = None
                    continue
                if game.phase == "play":
                    if game.track_turn(data, last_result_time):
                        adapter.clear()
                        hud.gesture = "rotating" if game.fist is not None else "select first"
                        pointer_xy = None
                        continue
                    if data.gesture in ("spread", "reset"):
                        adapter.clear()
                        continue
                if data.gesture == "pinch" and pointer_xy is not None:
                    if data.activated:
                        target = pick_at_preview_xy(pointer_xy, controls)
                        if target is not None:
                            controls.select(target)
                    x, y = pointer_xy
                    data = replace(data, hand_xyz=(x * width / height, (1-y)*1.05, 0.0))
                elif data.hand and (data.gesture == "point" or
                                    (controls.selected_id is None and data.gesture == "unknown")):
                    # Only deliberate pointing can switch an existing selection.
                    adapter.clear()
                    target = pick_at_preview_xy(pointer_xy, controls)
                    if target is not None and target != controls.selected_id:
                        feedback.record(controls.select(target), now)
                    continue
                result = adapter.update(data)
                if result.action == "translate" and result.status == "applied" and "moved" not in seen:
                    print("Pinch moved an object", flush=True)
                    seen.add("moved")
                feedback.record(result, now)

            elif message_type == "preview":
                hud.preview = data

            elif message_type in ("error", "stopped"):
                if message_type == "error":
                    print("Camera error:", data)
                adapter.clear()
                game.fist = None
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
                game.fist = None
                pointer_xy = None

        # Render updated objects
        apply_lighting()
        game.tick(time.monotonic())
        if game.phase == "result" and not game.compare:
            # Same aspect ratio, camera and lighting as the memorization view.
            # Neither panel includes the webcam, cursor or selection marker.
            for x, scene in ((15, game.target), (505, controls)):
                glViewport(x, height-96-336, 480, 336)
                render_table(scene, lists)
            glViewport(0, 0, width, height)
        else:
            render_table(game.scene, lists)
        if game.phase in ("play","free"):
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
        if not getattr(hud, "ready", False):
            print("Scene rendered", flush=True)
            hud.ready = True

        clock.tick(60)

    stop_camera(stop_event, camera_thread)
    adapter.clear()
    pygame.quit()


if __name__ == "__main__":
    main()
