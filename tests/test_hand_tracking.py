import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import Mock, patch

import numpy as np

from src.gesture_mapper import GestureMapper
from src.gesture_recognition import Gesture, GestureRecognizer, Hand
from src.hand_gesture_adapter import HandGestureAdapter
from src.hand_tracking import HandTrackingSession
from src.object_manipulation import ObjectManipulator
from src.scene_object import SceneObject


def pose(label, *, side="Right", size=0.1, x=0.5, gap=None, turn=0.0):
    """Build joint chains in palm units, then project them into image space."""
    patterns = {
        Gesture.POINT: (1, 0, 0, 0),
        Gesture.PINCH: (1, 0, 0, 0),
        Gesture.FIST: (0, 0, 0, 0),
        Gesture.SPREAD: (1, 1, 1, 1),
        Gesture.RESET: (1, 1, 0, 0),
        Gesture.UNKNOWN: (0, 1, 0, 0),
    }
    points = [(0, 0, 0)] * 5
    for index, extended in enumerate(patterns[label]):
        base_x = (index - 1) * 0.4
        if extended:
            points.extend([(base_x, y, 0) for y in (1, 1.5, 1.8, 2)])
        else:
            points.extend([(base_x, 1, 0), (base_x, 1.5, 0),
                           (base_x, 1.5, 0.3), (base_x, 1.3, 0.4)])
    thumb_gap = gap if gap is not None else (0.2 if label == Gesture.PINCH else 0.8)
    tip = points[8]
    points[4] = (tip[0] - thumb_gap, tip[1], tip[2])
    points = np.asarray(points, dtype=float)
    if side == "Left":
        points[:, 0] *= -1
    c, s = np.cos(turn), np.sin(turn)
    points = points @ np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])
    points = points * size + (x, 0.5, 0)
    return Hand(tuple(map(tuple, points)), side)


class RecognitionTests(unittest.TestCase):
    def test_deliberate_pinch_precedes_fist_with_folded_other_fingers(self):
        tracker=GestureRecognizer(stable_frames=3,screen_pinch=True)
        for n in range(3):
            result=tracker.update((pose(Gesture.PINCH,gap=.1),),n)
            self.assertEqual(result.candidate,Gesture.PINCH)
            self.assertNotEqual(result.gesture,Gesture.FIST)
        self.assertEqual(result.gesture,Gesture.PINCH)

    def test_v_pose_is_distinct_from_point_pinch_and_fist(self):
        # The legacy tracker reports RESET for a separated two-finger V.
        tracker=GestureRecognizer(stable_frames=3,screen_pinch=True,pinch_enter=.38,pinch_exit=.66)
        for label in (Gesture.POINT,Gesture.PINCH,Gesture.SPREAD,Gesture.RESET,Gesture.FIST):
            for i in range(3):
                r=tracker.update((pose(label),),i)
                if i<2:
                    self.assertFalse(r.activated)
            self.assertEqual(r.gesture,label)

    def test_fist_directions_mirrored_and_aspect_corrected(self):
        for side in ("Left","Right"):
            for degrees in (35,-35):
                angles=[]
                for turn in (np.pi,np.pi+np.radians(degrees)):
                    pts=np.array(pose(Gesture.FIST,side=side,turn=turn).landmarks)
                    pts[:,1]=.5+(pts[:,1]-.5)/.5625
                    r=GestureRecognizer(stable_frames=1,screen_pinch=True).update(
                        (Hand(tuple(map(tuple,pts)),side),),1,aspect=.5625)
                    self.assertEqual(r.gesture,Gesture.FIST)
                    angles.append(r.palm_angle)
                self.assertAlmostEqual((angles[1]-angles[0]+180)%360-180,degrees)

    def test_pinch_rotation_sign_on_both_hands(self):
        for side in ("Left", "Right"):
            for degrees in (-30, 30):
                angles = []
                for turn in (np.pi, np.pi + np.radians(degrees)):
                    hand = pose(Gesture.PINCH, side=side, turn=turn)
                    points = np.array(hand.landmarks)
                    points[:, 1] = .5 + (points[:, 1] - .5) / .5625
                    result = GestureRecognizer(stable_frames=1, screen_pinch=True).update(
                        (Hand(tuple(map(tuple, points)), side),), 1, aspect=.5625)
                    self.assertEqual(result.gesture, Gesture.PINCH)
                    angles.append(result.palm_angle)
                self.assertAlmostEqual((angles[1] - angles[0] + 180) % 360 - 180, degrees)

    def test_edge_on_pinch_has_no_angle(self):
        points = np.array(pose(Gesture.PINCH).landmarks)
        points[:, 0] = .5 + (points[:, 0] - .5) * .05
        result = GestureRecognizer(stable_frames=1, screen_pinch=True).update(
            (Hand(tuple(map(tuple, points))),), 1)
        self.assertEqual(result.gesture, Gesture.PINCH)
        self.assertIsNone(result.palm_angle)

    def test_mirrored_anticlockwise_tilt_in_wide_frame(self):
        angles = []
        for turn in (np.pi, np.pi + np.pi/6):
            hand = pose(Gesture.FIST, turn=turn)
            points = np.asarray(hand.landmarks)
            points[:,1] = .5 + (points[:,1]-.5)/.5625
            result = GestureRecognizer(stable_frames=1).update(
                (Hand(tuple(map(tuple,points))),), 1, aspect=.5625)
            angles.append(result.palm_angle)
        self.assertLess(points[9,0], points[0,0])  # Knuckles tilted left
        self.assertAlmostEqual((angles[1]-angles[0])%360,30)

    def test_bent_fist_with_overlapping_tips_is_not_a_pinch(self):
        tracker = GestureRecognizer(stable_frames=1, screen_pinch=True)
        points = np.array(pose(Gesture.FIST).landmarks)
        points[7] = points[6] + (0, .01, .03)
        points[4] = points[8]
        result = tracker.update((Hand(tuple(map(tuple, points))),), 1)
        self.assertEqual(result.gesture, Gesture.FIST)

    def test_screen_pinch_tolerates_depth_error_and_releases(self):
        tracker = GestureRecognizer(stable_frames=2, screen_pinch=True,
                                    pinch_enter=.38, pinch_exit=.56)
        points = list(pose(Gesture.PINCH, gap=.35).landmarks)
        x, y, _ = points[4]
        points[4] = (x, y, .09)
        hand = Hand(tuple(points), "Right")
        self.assertTrue(tracker.update((hand,), 1).confirming)
        self.assertEqual(tracker.update((hand,), 2).gesture, Gesture.PINCH)
        opened = pose(Gesture.POINT)
        self.assertEqual(tracker.update((opened,), 3).released, Gesture.PINCH)
        self.assertEqual(tracker.update((opened,), 4).gesture, Gesture.POINT)

    def test_pose_geometry_on_both_hands_at_different_sizes_and_angles(self):
        for label in (Gesture.POINT, Gesture.PINCH, Gesture.FIST,
                      Gesture.SPREAD, Gesture.RESET, Gesture.UNKNOWN):
            for side in ("Left", "Right"):
                for size in (0.05, 0.16):
                    with self.subTest(label=label, side=side, size=size):
                        recognizer = GestureRecognizer(stable_frames=1)
                        result = recognizer.update((pose(label, side=side, size=size, turn=1.4),), 1)
                        self.assertEqual(result.gesture, label)
                        self.assertEqual(result.hand.handedness, side)
                        if label == Gesture.SPREAD:
                            self.assertAlmostEqual(result.distance, 0.8)
                        if label == Gesture.UNKNOWN:
                            self.assertFalse(result.activated)

    def test_pinch_hysteresis_and_loss_clears_it(self):
        recognizer = GestureRecognizer(stable_frames=1)
        for timestamp, (gap, expected) in enumerate([
            (0.35, Gesture.POINT), (0.24, Gesture.PINCH), (0.35, Gesture.PINCH),
            (0.45, Gesture.POINT), (0.35, Gesture.POINT), (0.24, Gesture.PINCH),
        ]):
            result = recognizer.update((pose(Gesture.PINCH, gap=gap),), timestamp)
            self.assertEqual(result.gesture, expected)
        self.assertEqual(recognizer.update((), 6).released, Gesture.PINCH)
        self.assertEqual(recognizer.update((pose(Gesture.PINCH, gap=0.35),), 7).gesture,
                         Gesture.POINT)

    def test_widescreen_geometry_and_output_coordinate_conventions(self):
        recognizer = GestureRecognizer(stable_frames=1)
        aspect = 9 / 16

        def widescreen(label):
            hand = pose(label, turn=0.8)
            return Hand(tuple((x, y / aspect, z) for x, y, z in hand.landmarks))

        point = widescreen(Gesture.POINT)
        result = recognizer.update((point,), 1, aspect=aspect)
        self.assertEqual(result.pointer_xy, point.landmarks[8][:2])
        pinch = widescreen(Gesture.PINCH)
        result = recognizer.update((pinch,), 2, aspect=aspect)
        x, y, _ = pinch.landmarks[0]
        self.assertEqual(result.hand_xyz, (x, 1 - y, 0))
        result = recognizer.update((widescreen(Gesture.SPREAD),), 3, aspect=aspect)
        self.assertAlmostEqual(result.distance, 0.8)

    def test_confirmation_transition_invalid_tracking_and_reacquisition(self):
        recognizer = GestureRecognizer(stable_frames=2)
        point, fist = pose(Gesture.POINT), pose(Gesture.FIST)
        pending = recognizer.update((point,), 0)
        self.assertEqual(pending.gesture, Gesture.UNKNOWN)
        self.assertTrue(pending.confirming)
        confirmed = recognizer.update((point,), 1)
        self.assertTrue(confirmed.activated)
        self.assertFalse(confirmed.confirming)
        self.assertFalse(recognizer.update((point,), 2).activated)
        transition = recognizer.update((fist,), 3)
        self.assertEqual(transition.released, Gesture.POINT)
        self.assertIsNone(transition.hand_xyz)
        self.assertTrue(recognizer.update((fist,), 4).activated)
        invalid = Hand(((float("nan"), 0, 0),) * 21)
        lost = recognizer.update((invalid,), 5)
        self.assertFalse(lost.tracking_valid)
        self.assertFalse(lost.confirming)
        self.assertEqual(lost.gesture, Gesture.NONE)
        self.assertEqual(lost.released, Gesture.FIST)
        self.assertIsNone(lost.hand_xyz)
        self.assertFalse(recognizer.update((fist,), 6).activated)
        self.assertTrue(recognizer.update((fist,), 7).activated)

    def test_unknown_pose_is_not_a_pending_known_gesture(self):
        result = GestureRecognizer().update((pose(Gesture.UNKNOWN),), 0)
        self.assertTrue(result.tracking_valid)
        self.assertEqual(result.gesture, Gesture.UNKNOWN)
        self.assertFalse(result.confirming)

    def test_two_hands_keep_owner_and_require_neutral_handoff(self):
        large = pose(Gesture.PINCH, size=0.16, side="Left")
        small = pose(Gesture.FIST, size=0.05, side="Right")
        for hands in ((small, large), (large, small)):
            recognizer = GestureRecognizer(stable_frames=1)
            self.assertEqual(recognizer.update(hands, 0).hand, large)
            closer = pose(Gesture.FIST, size=0.20)
            self.assertEqual(recognizer.update((closer, large), 1).hand, large)
            self.assertEqual(recognizer.update((closer,), 2).released, Gesture.PINCH)
            self.assertTrue(recognizer.update((closer,), 3).activated)


class AdapterTests(unittest.TestCase):
    def test_real_mapper_and_reset_without_repeated_discrete_actions(self):
        cube = SceneObject("cube", "cube")
        controls = ObjectManipulator([cube])
        pick = Mock(return_value="cube")
        adapter = HandGestureAdapter(GestureMapper(controls, smoothing=1), pick)
        recognizer = GestureRecognizer(stable_frames=1)
        timestamp = 0

        def send(hand=None):
            nonlocal timestamp
            timestamp += 1
            return adapter.update(recognizer.update((hand,) if hand else (), timestamp))

        self.assertEqual(send(pose(Gesture.POINT)).status, "idle")
        self.assertEqual(send(pose(Gesture.POINT)).status, "applied")
        self.assertEqual(send(pose(Gesture.POINT, x=0.55)).status, "idle")
        pick.assert_called_once()

        resend = pose(Gesture.PINCH)
        send(resend)
        send(resend)
        self.assertEqual(send(pose(Gesture.PINCH, x=0.55)).action, "translate")
        moved = cube.position.copy()
        send()
        send(pose(Gesture.PINCH, x=0.8))
        send(pose(Gesture.PINCH, x=0.8))
        np.testing.assert_allclose(cube.position, moved)

        for gesture, expected in ((Gesture.FIST, "rotate"), (Gesture.SPREAD, "scale")):
            hand = pose(gesture, x=0.8)
            send(hand)
            send(hand)
            result = send(pose(gesture, x=0.82, gap=1.0))
            self.assertEqual((result.action, result.status), (expected, "applied"))
        self.assertEqual(send(pose(Gesture.RESET, x=0.82)).status, "applied")
        np.testing.assert_allclose(cube.position, [0, 0, 0])
        np.testing.assert_allclose(cube.rotation, [0, 0, 0])
        self.assertEqual(cube.scale, 1)
        controls.translate((0, 1, 0))
        self.assertEqual(send(pose(Gesture.RESET, x=0.82)).status, "idle")
        np.testing.assert_allclose(cube.position, [0, 1, 0])

    def test_known_miss_deselects_but_missing_picker_is_neutral(self):
        cube = SceneObject("cube", "cube")
        controls = ObjectManipulator([cube])
        controls.select("cube")
        mapper = GestureMapper(controls, confirmation_frames=1)
        result = GestureRecognizer(stable_frames=1).update((pose(Gesture.POINT),), 0)
        HandGestureAdapter(mapper).update(result)
        self.assertEqual(controls.selected_id, "cube")
        HandGestureAdapter(mapper, lambda _: None).update(result)
        self.assertIsNone(controls.selected_id)


class CameraTests(unittest.TestCase):
    def setUp(self):
        model_dir = TemporaryDirectory()
        self.addCleanup(model_dir.cleanup)
        self.model = Path(model_dir.name) / "hand_landmarker.task"
        self.model.write_bytes(b"mock")
        self.camera = Mock()
        self.camera.isOpened.return_value = True
        self.tracker = Mock()
        self.cv2 = Mock()
        self.cv2.VideoCapture.return_value = self.camera
        self.vision = Mock()
        self.vision.HandLandmarker.create_from_options.return_value = self.tracker
        modules = {
            "cv2": self.cv2,
            "mediapipe": Mock(tasks=SimpleNamespace(BaseOptions=Mock(), vision=self.vision)),
        }
        mocked = patch.dict("sys.modules", modules)
        mocked.start()
        self.addCleanup(mocked.stop)

    FRAME = np.zeros((30, 30, 3), dtype=np.uint8)

    def warm(self, *later):
        """Two valid warm-up frames (required before 'connected'), then `later`."""
        self.camera.read.side_effect = [(True, self.FRAME)] * 2 + list(later)

    def test_missing_model_and_camera_open_failure(self):
        with self.assertRaisesRegex(RuntimeError, "Download") as caught:
            with HandTrackingSession(model_path=self.model.with_name("missing.task")):
                self.fail("Opened a session without a model")
        self.assertEqual(caught.exception.kind, "model_missing")
        self.cv2.VideoCapture.assert_not_called()  # a model problem never touches the camera
        self.camera.isOpened.return_value = False
        with self.assertRaisesRegex(RuntimeError, "Cannot open camera 3") as caught:
            with HandTrackingSession(3, self.model, backend="dshow"):
                self.fail("Opened an unavailable camera")
        self.assertEqual(caught.exception.kind, "open")
        self.cv2.VideoCapture.assert_called_once_with(3, self.cv2.CAP_DSHOW)
        self.camera.release.assert_called_once()
        self.tracker.close.assert_called_once()  # tracker made first, closed on failure

    def test_auto_backend_tries_each_backend_and_reports_no_frames(self):
        self.camera.read.return_value = (False, None)
        with self.assertRaises(RuntimeError) as caught:
            with HandTrackingSession(0, self.model, backend="auto", open_timeout=0.05):
                self.fail("A camera without frames must not count as connected")
        self.assertEqual(caught.exception.kind, "no_frames")
        self.assertIn("sent no valid frames", str(caught.exception))
        self.assertEqual(self.cv2.VideoCapture.call_count, 2)       # DSHOW, then MSMF
        self.assertEqual(self.camera.release.call_count, 2)          # each handle released

    def test_tracker_failure_is_distinct_from_camera_failure(self):
        self.vision.HandLandmarker.create_from_options.side_effect = RuntimeError("bad model")
        with self.assertRaises(RuntimeError) as caught:
            with HandTrackingSession(0, self.model):
                self.fail("Opened without a tracker")
        self.assertEqual(caught.exception.kind, "tracker")
        self.cv2.VideoCapture.assert_not_called()

    def test_failed_read_invalidates_and_closes_resources(self):
        frame = self.FRAME
        self.cv2.flip.return_value = frame
        self.warm((True, frame), (False, None))
        hand = pose(Gesture.PINCH)
        self.tracker.detect_for_video.return_value = SimpleNamespace(
            hand_landmarks=[[SimpleNamespace(x=x, y=y, z=z) for x, y, z in hand.landmarks]],
            handedness=[[SimpleNamespace(category_name=hand.handedness)]],
        )
        with HandTrackingSession(0, self.model, GestureRecognizer(stable_frames=1),
                                 backend="dshow", max_failed_reads=1) as session:
            self.assertEqual(session.read().result.gesture, Gesture.PINCH)
            failed = session.read()
            self.assertIsNone(failed.frame)
            self.assertIn("stopped delivering frames", failed.error)
            self.assertEqual(failed.error_kind, "lost")
            self.assertFalse(failed.result.tracking_valid)
            self.assertEqual(failed.result.released, Gesture.PINCH)
        self.cv2.flip.assert_called_once_with(frame, 1)
        self.camera.release.assert_called_once()
        self.tracker.close.assert_called_once()

    def test_brief_dropped_frames_are_tolerated(self):
        self.cv2.flip.return_value = self.FRAME
        self.warm((False, None), (False, None), (True, self.FRAME))
        self.tracker.detect_for_video.return_value = SimpleNamespace(hand_landmarks=[], handedness=[])
        with HandTrackingSession(0, self.model, backend="dshow", max_failed_reads=3) as session:
            output = session.read()
            self.assertIsNone(output.error)
            self.assertIsNotNone(output.frame)

    def test_context_releases_camera_and_tracker_after_exception(self):
        self.camera.read.return_value = (True, self.FRAME)
        with self.assertRaisesRegex(ValueError, "client error"):
            with HandTrackingSession(0, self.model):
                raise ValueError("client error")
        self.camera.release.assert_called_once()
        self.tracker.close.assert_called_once()

    def test_inference_exception_reports_error_and_releases_resources(self):
        frame = np.zeros((30, 40, 3), dtype=np.uint8)
        self.cv2.flip.return_value = frame
        self.camera.read.return_value = True, frame
        self.tracker.detect_for_video.side_effect = RuntimeError("inference failed")
        with HandTrackingSession(0, self.model) as session:
            failed = session.read()
            self.assertEqual(failed.error, "inference failed")
            self.assertEqual(failed.error_kind, "inference")
            self.assertEqual(failed.result.gesture, Gesture.NONE)
        self.camera.release.assert_called_once()
        self.tracker.close.assert_called_once()
