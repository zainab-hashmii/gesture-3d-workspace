from random import Random
from src.gesture_recognition import GestureResult, Gesture, Hand
import unittest
from src.memory_game import MemoryGame
from src.object_manipulation import ObjectManipulator
from src.scene_object import SceneObject


class MemoryTests(unittest.TestCase):
    def setUp(self):
        self.controls = ObjectManipulator([SceneObject(str(i),"cube") for i in range(3)])
        self.game = MemoryGame(self.controls,Random(12))
        self.game.start(10)

    def test_countdown_and_reset(self):
        self.game.tick(14.99)
        self.assertEqual(self.game.phase,"study")
        self.game.submit()
        self.assertEqual(self.game.phase,"study")
        self.game.tick(15)
        self.assertEqual(self.game.phase,"shuffle")
        self.game.tick(15.6)
        self.game.submit()
        self.assertEqual(self.game.phase,"shuffle")
        self.game.tick(16.5)
        self.assertIs(self.game.scene,self.controls)
        self.assertEqual(self.game.phase,"play")
        for obj, goal in zip(self.controls.objects,self.game.target.objects):
            self.assertGreater(abs(obj.position[0]-goal.position[0]), 2)
            self.assertNotEqual(obj.rotation[2], goal.rotation[2])

    def test_score_and_compare(self):
        self.game.tick(16.5)
        for obj,target in zip(self.controls.objects,self.game.target.objects):
            obj.position[:] = target.position
            obj.rotation[2] = target.rotation[2]+360
        self.game.submit()
        self.assertEqual(self.game.score,100)
        self.assertEqual(self.game.breakdown, [(60,40)]*3)
        self.game.compare = True
        self.assertIs(self.game.scene,self.game.target)
        colors = self.game.colors
        self.game.start(20)
        self.assertTrue(all(a!=b for a,b in zip(colors,self.game.colors)))
        self.assertEqual(len(set(self.game.colors)),3)
        self.assertEqual(self.game.best,100)

    def test_fist_and_partial_credit(self):
        self.game.tick(16.5)
        self.controls.select("0")
        self.controls.objects[0].rotation[2] = 0
        self.game.turn_hand(.5)
        self.game.turn_hand(.505)
        self.assertEqual(self.controls.objects[0].rotation[2],0)
        self.game.turn_hand(.25)
        self.assertEqual(self.controls.objects[0].rotation[2],81)
        self.game.submit()
        self.assertTrue(0 < self.game.score < 100)
        self.assertEqual([sum(pair) for pair in self.game.breakdown], self.game.scores)

    def test_turn_survives_brief_pinch_then_snaps_on_release(self):
        # Snapping on release is now an explicit user toggle (angle snap, 15 deg).
        self.game.angle_snap = 15
        self.game.tick(17)
        self.controls.select("0")
        obj = self.controls.selected_object
        obj.rotation[2] = 0
        def fist(x):
            return GestureResult(0, Hand(((x,.4,0),)*21), Gesture.FIST)
        self.game.track_turn(fist(.5), 18)
        self.assertTrue(self.game.track_turn(GestureResult(0,gesture=Gesture.PINCH),18.05))
        self.game.track_turn(fist(.40),18.13)
        self.assertAlmostEqual(obj.rotation[2],32.4)
        self.game.track_turn(GestureResult(0,gesture=Gesture.SPREAD),18.18)
        self.assertEqual(obj.rotation[2],30)
        self.game.track_turn(fist(.8),19)
        self.game.track_turn(fist(.1),20)
        self.assertEqual(obj.rotation[2],30)

    def test_small_anticlockwise_turn_survives_release(self):
        self.controls.select("0")
        obj = self.controls.selected_object
        obj.rotation[2] = 0
        self.game.turn_hand(.5)
        self.game.turn_hand(.48)
        self.game.finish_turn()
        self.assertAlmostEqual(obj.rotation[2], 6.48)

    def test_turn_across_zero_and_return_without_drift(self):
        self.controls.select("0")
        obj = self.controls.selected_object
        obj.rotation[2] = 350
        self.game.turn_hand(.5)
        for _ in range(10):
            self.game.turn_hand(.4)
            self.assertAlmostEqual(obj.rotation[2], 22.4)
            self.game.turn_hand(.6)
            self.assertAlmostEqual(obj.rotation[2], 323)
            self.game.turn_hand(.5)
            self.assertAlmostEqual(obj.rotation[2], 350)

    def test_camera_twist_ignores_opposite_horizontal_drift(self):
        camera = SceneObject("sphere-1", "sphere", rotation=(0,-12,350))
        game = MemoryGame(ObjectManipulator([camera]))
        game.controls.select("sphere-1")
        def sample(x, angle, t):
            hand = Hand(((x,.4,0),)*21)
            game.track_turn(GestureResult(0,hand,Gesture.FIST,palm_angle=angle),t)
        sample(.5, 170, 1)
        sample(.51, 178, 1.05)
        sample(.54, -160, 1.10)
        self.assertEqual(game.turn_mode, "twist")
        self.assertAlmostEqual(camera.rotation[2],20)
        self.assertEqual(camera.rotation[1] % 360, (-12) % 360)
        game.finish_turn()
        sample(.7,0,2)
        sample(.6,2,2.1)
        self.assertEqual(game.turn_mode, "slide")
        self.assertAlmostEqual(camera.rotation[2],52.4)
