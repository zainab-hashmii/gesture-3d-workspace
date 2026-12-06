import importlib.util
import unittest
from unittest.mock import patch

import numpy as np

from src.gesture_recognition import Gesture, GestureResult, Hand
from src.hand_tracking import TrackingFrame


@unittest.skipUnless(importlib.util.find_spec("cv2"), "Optional webcam dependencies are not installed")
class DashboardTests(unittest.TestCase):
    def test_preview_fits_4_by_3_and_16_by_9_and_keeps_input_pristine(self):
        from src.hand_tracking_dashboard import VIDEO, VIDEO_BACKGROUND, preview_rect, render_dashboard

        for height, width in ((480, 640), (720, 1280)):
            with self.subTest(height=height, width=width):
                frame = np.full((height, width, 3), (31, 53, 95), dtype=np.uint8)
                original = frame.copy()
                result = GestureResult(0)
                display = render_dashboard(TrackingFrame(frame, result), None, synthetic=True)
                x, y, fitted_width, fitted_height = preview_rect(frame.shape)
                self.assertEqual(display.shape, (720, 1100, 3))
                self.assertAlmostEqual(fitted_width / fitted_height, width / height, places=2)
                region = display[y:y + fitted_height, x:x + fitted_width]
                np.testing.assert_array_equal(region, np.broadcast_to(frame[0, 0], region.shape))
                np.testing.assert_array_equal(display[VIDEO[1], VIDEO[0]], VIDEO_BACKGROUND)
                np.testing.assert_array_equal(frame, original)

                hand = Hand(tuple((0.2 + i * 0.022, 0.45, 0.0) for i in range(21)), "Right")
                active = GestureResult(1, hand, Gesture.POINT)
                annotated = render_dashboard(TrackingFrame(frame, active), 25, synthetic=True)
                self.assertTrue(np.any(annotated[y:y + fitted_height, x:x + fitted_width] != region))
                np.testing.assert_array_equal(frame, original)

    def test_status_text_is_measured_and_drawn_once_for_each_state(self):
        import cv2

        from src.hand_tracking_dashboard import render_dashboard

        frame = np.zeros((48, 64, 3), dtype=np.uint8)
        hand = Hand(((0.5, 0.5, 0.0),) * 21)
        states = (
            (TrackingFrame(None, GestureResult(0), "camera error"), "Tracking unavailable", "Unavailable"),
            (TrackingFrame(frame, GestureResult(1)), "No hand detected", "None"),
            (TrackingFrame(frame, GestureResult(2, hand, Gesture.UNKNOWN, confirming=True)),
             "Hand detected", "Confirming gesture"),
            (TrackingFrame(frame, GestureResult(3, hand, Gesture.UNKNOWN)), "Hand detected", "Unknown pose"),
            (TrackingFrame(frame, GestureResult(4, hand, Gesture.PINCH)), "Hand detected", "Pinch"),
        )
        for output, tracking, gesture in states:
            with self.subTest(gesture=gesture), patch.object(cv2, "putText", wraps=cv2.putText) as draw:
                render_dashboard(output, 31.2, synthetic=True)
                drawn = []
                for _, text, (x, baseline), font, scale, _, thickness, _ in (
                    call.args for call in draw.call_args_list
                ):
                    (width, height), descent = cv2.getTextSize(text, font, scale, thickness)
                    self.assertGreaterEqual(x, 24)
                    self.assertLessEqual(x + width, 1076)
                    self.assertGreater(baseline - height, 0)
                    self.assertLess(baseline + descent, 720)
                    drawn.append((text, x, baseline))
                self.assertEqual(len(drawn), len(set(drawn)))
                self.assertIn((tracking, 766, 155), drawn)
                self.assertIn((gesture, 766, 220), drawn)
