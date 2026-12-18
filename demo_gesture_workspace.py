"""Lakeside Memory | Hand Tracking.

A gesture-controlled 3D memory challenge plus a free-play sandbox. Hand
tracking runs on a background thread (src/camera_controller.py); every
scene change happens here, on the render thread. Mouse and keyboard work
at all times, with or without a camera.

    .venv\\Scripts\\python.exe demo_gesture_workspace.py [--camera N] [--backend auto|dshow|msmf|any]
                                                  [--no-camera] [--no-preview] [--no-download]
"""

import argparse
from datetime import datetime
from pathlib import Path
import time
import traceback

import pygame
from pygame.locals import DOUBLEBUF, OPENGL, RESIZABLE
from OpenGL.GL import *

from src.camera_controller import ACTIVE, ERROR, OFF, CameraController
from src.gesture_control import GestureControl
from src.gesture_mapper import GestureMapper
from src.gesture_recognition import GestureRecognizer
from src.graphics.camera import apply_camera, setup_projection
from src.graphics.picking import pick_at_preview_xy
from src.graphics.renderer import apply_lighting, draw_pointer, initialize_graphics
from src.graphics.tabletop import compile_scene, render_table
from src.hand_gesture_adapter import HandGestureAdapter
from src.hand_tracking import DEFAULT_MODEL, HandTrackingSession
from src.hci_logic import SLIDER_KEYS, FeedbackLog, SensitivityPanel
from src.hci_ui import Hud
from src.history import History, restore
from src.interaction import ANGLE_STEP, Interaction
from src.layout import VIRTUAL_H, VIRTUAL_W, Letterbox
from src.memory_game import MemoryGame
from src.object_manipulation import ObjectManipulator
from src.scene_io import DEFAULT_PATH as SCENE_PATH, SceneFileError, load_scene, save_scene
from src.scene_object import SceneObject

ROOT = Path(__file__).resolve().parent
MAX_CAMERA_INDEX = 3          # K cycles 0..3
STALE_RESULT_SECONDS = 0.5    # no tracking result for this long = tracking lost
TILT_GAIN, RESIZE_GAIN = 110, 1.8


def parse_args(argv=None):
    p = argparse.ArgumentParser(description="Lakeside Memory | Hand Tracking")
    p.add_argument("--camera", type=int, default=0, metavar="N", help="webcam index (default 0)")
    p.add_argument("--backend", choices=("auto", "dshow", "msmf", "any"), default="auto",
                   help="OpenCV capture backend; auto tries DirectShow then Media Foundation")
    p.add_argument("--no-camera", action="store_true", help="start with the camera off")
    p.add_argument("--no-preview", action="store_true", help="hide the small webcam preview")
    p.add_argument("--no-download", action="store_true",
                   help="never download the hand model (show an error if it is missing)")
    p.add_argument("--model", type=Path, default=DEFAULT_MODEL, help="hand_landmarker.task path")
    p.add_argument("--quit-after", type=float, default=None, help=argparse.SUPPRESS)
    return p.parse_args(argv)


def make_preview(frame, result):
    """Small mirrored preview with the tracked skeleton. Memory only."""
    import cv2
    preview = cv2.resize(frame, (192, 144))
    hand = result.hand
    if hand:
        pts = [(int(x * 192), int(y * 144)) for x, y, _ in hand.landmarks]
        for start in (1, 5, 9, 13, 17):
            for i in range(start, start + 4):
                cv2.line(preview, pts[0 if i == start else i - 1], pts[i], (90, 255, 145), 1)
        for tip in (4, 8):
            cv2.circle(preview, pts[tip], 4, (0, 210, 255), -1)
    return preview


def main(argv=None):
    args = parse_args(argv)
    pygame.init()
    pygame.display.gl_set_attribute(pygame.GL_DEPTH_SIZE, 24)
    pygame.display.set_mode((VIRTUAL_W, VIRTUAL_H), DOUBLEBUF | OPENGL | RESIZABLE)
    pygame.display.set_caption("Lakeside Memory | Hand Tracking")
    box = Letterbox(*pygame.display.get_window_size())

    initialize_graphics()
    setup_projection(VIRTUAL_W, VIRTUAL_H)   # fixed 10:7 aspect; the letterbox keeps it
    lists = compile_scene()

    controls = ObjectManipulator([
        SceneObject("cube-1", "cube", position=(-2.65, 0, 0), scale=1.65),
        SceneObject("sphere-1", "sphere", position=(0, 0, 0), scale=1.65, rotation=(0, -12, 0)),
        SceneObject("pyramid-1", "pyramid", position=(2.65, 0, 0), scale=1.65),
    ])
    controls.tabletop = True
    history = History(controls)
    interaction = Interaction(controls, history)
    mapper = GestureMapper(controls, smoothing=0.32, translation_gain=5.2, rotation_gain=TILT_GAIN,
                           scale_gain=RESIZE_GAIN, confirmation_frames=1)
    adapter = HandGestureAdapter(mapper)
    hud = Hud()
    game = MemoryGame(controls)
    hud.game = game
    feedback = FeedbackLog(duration=3.5)
    panel = SensitivityPanel(controls, y=140)
    gestures = GestureControl(controls, interaction, history, game, adapter,
                              pick=lambda xy: pick_at_preview_xy(xy, controls),
                              over_ui=hud.over_ui)

    def session_factory(index, backend, progress):
        recognizer = GestureRecognizer(stable_frames=2, pinch_enter=0.38, pinch_exit=0.56,
                                       screen_pinch=True)
        return HandTrackingSession(index, args.model, recognizer, backend=backend,
                                   download=not args.no_download, progress=progress)

    camera = CameraController(session_factory, index=args.camera, backend=args.backend,
                              make_preview=make_preview)
    camera.preview_enabled = not args.no_preview
    if not args.no_camera:
        camera.start()

    state = {"running": True, "help": False, "mouse": None, "hand": False,
             "last_result": time.monotonic(), "camera_state": camera.state, "lists": lists}
    started = time.monotonic()
    clock = pygame.time.Clock()

    # ---- helpers ---------------------------------------------------------------
    def say(text, status="applied"):
        feedback.say(text, status, time.monotonic())

    def drop_all_input():
        """Mode/round change: no half-finished manipulation may leak across."""
        gestures.mode = None
        gestures.armed = False
        interaction.active = None
        state["mouse"] = None
        adapter.clear()
        panel.mouse_up()
        game.fist = game.turn_mode = None
        history.clear()

    def new_round(now):
        drop_all_input()
        game.start(now)
        state["lists"] = compile_scene(game.colors, state["lists"])
        state["help"] = False

    def camera_toggle():
        action = camera.toggle()
        if action == "stopped":
            gestures.lost(time.monotonic(), "Camera stopped: manipulation stopped")
            hud.preview = None
            say("Camera off. Mouse and keyboard still work.")

    def next_camera():
        index = (camera.index + 1) % (MAX_CAMERA_INDEX + 1)
        if camera.state in (OFF,):
            camera.index = index
            say(f"Camera index {index} selected. Press C to start it.")
        else:
            gestures.lost(time.monotonic())
            hud.preview = None
            camera.retry(index)
            say(f"Switching to camera {index}...")

    def busy() -> bool:
        return gestures.mode is not None or interaction.active is not None

    def cancel_manipulation() -> bool:
        if gestures.cancel() or interaction.cancel():
            state["mouse"] = None
            say("Cancelled: object returned to where it started.", "limited")
            return True
        return False

    def capture_screenshot():
        out = ROOT / "screenshots"
        out.mkdir(exist_ok=True)
        path = out / f"lakeside-{datetime.now():%Y%m%d-%H%M%S}.png"
        w, h = pygame.display.get_window_size()
        data = glReadPixels(0, 0, w, h, GL_RGB, GL_UNSIGNED_BYTE)
        pygame.image.save(pygame.transform.flip(pygame.image.fromstring(data, (w, h), "RGB"), False, True), path)
        say(f"Screenshot saved: screenshots/{path.name}")

    # ---- keyboard --------------------------------------------------------------
    def on_key(event, now):
        key = pygame.key.name(event.key)
        ctrl = bool(event.mod & pygame.KMOD_CTRL)
        shift = bool(event.mod & pygame.KMOD_SHIFT)
        phase = game.phase

        if key == "escape":
            if not cancel_manipulation():
                state["running"] = False
            return
        if key == "f12":
            capture_screenshot()
            return
        if key == "c" and not ctrl:
            camera_toggle()
            return
        if key == "k":
            next_camera()
            return
        if key == "i":
            camera.preview_enabled = not camera.preview_enabled
            hud.preview = None
            say("Webcam preview " + ("shown" if camera.preview_enabled else "hidden"))
            return
        if key == "h" and phase not in ("ready",):
            state["help"] = not state["help"]
            return

        if phase == "ready":
            if key in ("space", "return", "enter"):
                new_round(now)
            elif key == "f":
                drop_all_input()
                game.enter_free_play()
            return
        if phase == "study":
            if key in ("return", "enter"):
                game.begin_reconstruction(now)
            return
        if phase == "shuffle":
            return
        if phase == "result":
            if key == "space":
                new_round(now)
            elif key == "r":
                drop_all_input()
                game.retry(now)
            elif key == "tab":
                game.compare = not game.compare
            elif key == "f":
                drop_all_input()
                game.enter_free_play()
            return

        # ---- play / free ----
        if ctrl and key == "z" and not shift:
            if busy():
                cancel_manipulation()
            else:
                label = history.undo()
                say(f"Undid: {label}" if label else "Nothing to undo.", "applied" if label else "limited")
            return
        if ctrl and (key == "y" or (key == "z" and shift)):
            label = None if busy() else history.redo()
            say(f"Redid: {label}" if label else "Nothing to redo.", "applied" if label else "limited")
            return
        if ctrl and key in ("s", "o"):
            if phase != "free":
                say("Save and load are available in free play (F).", "limited")
            elif busy():
                say("Finish the current move first.", "limited")
            elif key == "s":
                try:
                    path = save_scene(controls, SCENE_PATH)
                    say(f"Scene saved to {path.relative_to(ROOT)}")
                except OSError as exc:
                    say(f"Save failed: {exc}", "ignored")
            else:
                try:
                    data = load_scene(SCENE_PATH, controls)
                except SceneFileError as exc:
                    say(f"Load failed, scene unchanged: {exc}", "ignored")
                else:
                    history.record("Load scene", lambda: restore(controls, data), now=now)
                    say("Scene loaded (Ctrl+Z to undo).")
            return
        if ctrl:
            return
        if key in ("p", "g", "l"):
            name = {"p": "precision", "g": "snap_position", "l": "snap_rotation"}[key]
            interaction.toggle(name)
            label = {"p": "Precision mode", "g": "Grid snap", "l": "Angle snap"}[key]
            say(f"{label} {'on' if getattr(interaction, name) else 'off'}")
            return
        if key == "f" and phase == "play":
            drop_all_input()
            game.enter_free_play()
            return
        if key == "space" and phase == "free":
            new_round(now)
            return
        if phase == "play" and key in ("return", "enter"):
            if busy():
                say("Finish the current move first (or Esc to cancel).", "limited")
                return
            game.submit(now)
            drop_all_input()
            state["help"] = False
            return
        if busy():
            return  # keys never interrupt a drag/turn in progress
        if phase == "play":
            if key in ("r", "t"):
                selected_only = key == "r"
                if selected_only and controls.selected_id is None:
                    say("Select an object to reset it.", "ignored")
                    return
                history.record("Reset", lambda: game.reset_layout(selected_only=selected_only), now=now)
                say("Reset to the start layout (Ctrl+Z to undo).")
            elif key in ("1", "2", "3", "left", "right", "up", "down", "a", "d"):
                feedback.record(interaction.key(key, now, challenge=True), now)
            return
        if key in SLIDER_KEYS:
            index, step = SLIDER_KEYS[key]
            panel.nudge(index, step)
            slider = panel.sliders[index]
            say(f"{slider.name.capitalize()} sensitivity x{slider.value:.2f}")
            return
        feedback.record(interaction.key(key, now), now)

    # ---- mouse -----------------------------------------------------------------
    def canvas_pos(pos, clamp=False):
        if clamp:
            return ((pos[0] - box.left) / box.scale, (pos[1] - box.top) / box.scale)
        return box.to_canvas(*pos)

    def on_mouse_down(event, now):
        xy = canvas_pos(event.pos)
        if xy is None or event.button not in (1, 3):
            return
        button = hud.button_at(xy) if event.button == 1 else None
        if button == "camera":
            camera_toggle()
            return
        if button == "next_camera":
            next_camera()
            return
        if button == "start" and game.phase == "ready":
            new_round(now)
            return
        if game.phase not in ("play", "free"):
            return
        if game.phase == "free" and event.button == 1 and panel.mouse_down(*xy):
            return
        if hud.over_ui(xy) or gestures.mode is not None or interaction.active is not None:
            return
        apply_camera()
        picked = pick_at_preview_xy((xy[0] / VIRTUAL_W, xy[1] / VIRTUAL_H), controls)
        feedback.record(controls.select(picked), now)
        if picked is None:
            return
        if event.button == 1 and interaction.begin_drag("mouse", xy):
            state["mouse"] = "drag"
        elif event.button == 3 and interaction.begin_turn("mouse", xy):
            state["mouse"] = "turn"

    # ---- main loop -------------------------------------------------------------
    try:
        while state["running"]:
            now = time.monotonic()
            if args.quit_after is not None and now - started > args.quit_after:
                break
            # Picking needs the scene's viewport and camera matrices.
            glViewport(*box.gl_viewport())
            apply_camera()
            game.tick(now)

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    state["running"] = False
                elif event.type in (pygame.VIDEORESIZE, pygame.WINDOWSIZECHANGED):
                    box.resize(*pygame.display.get_window_size())
                    glViewport(*box.gl_viewport())
                elif event.type == pygame.WINDOWFOCUSLOST and state["mouse"]:
                    interaction.end(now)          # the button-up may never arrive
                    state["mouse"] = None
                elif event.type == pygame.KEYDOWN:
                    on_key(event, now)
                elif event.type == pygame.MOUSEBUTTONDOWN:
                    on_mouse_down(event, now)
                elif event.type == pygame.MOUSEMOTION:
                    xy = canvas_pos(event.pos, clamp=True)
                    if state["mouse"] == "drag":
                        interaction.drag_to(xy)
                    elif state["mouse"] == "turn":
                        interaction.mouse_turn_to(xy)
                    else:
                        panel.mouse_move(xy[0])
                elif event.type == pygame.MOUSEBUTTONUP and event.button in (1, 3):
                    if state["mouse"]:
                        interaction.end(now)
                        state["mouse"] = None
                    panel.mouse_up()
                elif event.type == pygame.MOUSEWHEEL and game.phase in ("play", "free"):
                    feedback.record(interaction.scroll_turn(event.y, now), now)
            if not state["running"]:
                break

            # Modes feed the challenge's fist turn as well.
            game.turn_scale = interaction.factor * controls.sensitivity.rotation
            game.angle_snap = ANGLE_STEP if interaction.snap_rotation else None
            mapper._rotation_gain = TILT_GAIN * interaction.factor
            mapper._scale_gain = RESIZE_GAIN * interaction.factor

            # ---- camera ----
            frames = camera.poll()
            if camera.state != state["camera_state"]:
                previous, state["camera_state"] = state["camera_state"], camera.state
                if camera.state != ERROR:
                    print(f"Camera: {previous} -> {camera.state}  {camera.detail}", flush=True)
                if camera.state == ACTIVE:
                    state["last_result"] = now
                    say(f"{camera.detail}: show one hand to the camera.")
                elif camera.state == ERROR:
                    print(f"Camera error [{camera.error_kind}]: {camera.detail}", flush=True)
                    say(f"{camera.title}. Mouse and keyboard still work.", "limited")
                if camera.state != ACTIVE:
                    gestures.lost(now, "Camera stopped: manipulation stopped")
                    state["hand"] = False
                    hud.preview = None
            for frame in frames:
                state["last_result"] = now
                if frame.preview is not None:
                    hud.preview = frame.preview
                result = frame.result
                state["hand"] = result.hand is not None
                hud.gesture = {"none": "show hand", "unknown": "tracking"}.get(
                    result.gesture.value, result.gesture.value)
                if game.phase in ("play", "free"):
                    gestures.update(result, now)
                else:
                    gestures.lost(now)
            if camera.state == ACTIVE and now - state["last_result"] > STALE_RESULT_SECONDS:
                gestures.lost(now, "Tracking paused: manipulation stopped")
                state["hand"] = False
            if gestures.message:
                say(gestures.message)
                gestures.message = None

            # ---- render ----
            w, h = box.window
            glViewport(0, 0, w, h)
            glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
            glViewport(*box.gl_viewport())
            apply_camera()
            apply_lighting()
            game.tick(time.monotonic())
            if game.phase == "result" and not game.compare:
                for x, scene in ((15, game.target), (505, controls)):
                    glViewport(*box.gl_viewport(x, 96, 480, 336))
                    render_table(scene, state["lists"])
                glViewport(*box.gl_viewport())
            else:
                render_table(game.scene, state["lists"])
            if game.phase in ("play", "free"):
                draw_pointer(gestures.cursor, VIRTUAL_W, VIRTUAL_H, active=gestures.mode is not None)
            hud.draw(camera=camera, hand_visible=state["hand"], selected_id=controls.selected_id,
                     panel=panel, message=feedback.current(now), show_help=state["help"],
                     interaction=interaction, history=history,
                     action_label=gestures.action_label or (
                         {"drag": "Dragging (mouse)", "turn": "Turning (mouse)"}.get(state["mouse"])),
                     preview_on=camera.preview_enabled, now=now)
            pygame.display.flip()
            if not getattr(hud, "ready", False):
                print("Scene rendered", flush=True)
                hud.ready = True
            clock.tick(60)
    except Exception:
        traceback.print_exc()
        raise
    finally:
        camera.shutdown()
        print(f"Camera released (worker alive: {camera.worker_alive}).", flush=True)
        pygame.quit()


if __name__ == "__main__":
    main()
