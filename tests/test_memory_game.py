from random import Random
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
        self.assertIs(self.game.scene,self.controls)
        self.assertEqual(self.game.phase,"play")
        self.assertTrue(all(o.rotation[2]==0 for o in self.controls.objects))

    def test_score_and_compare(self):
        self.game.tick(15)
        for obj,target in zip(self.controls.objects,self.game.target.objects):
            obj.position[:] = target.position
            obj.rotation[2] = target.rotation[2]+360
        self.game.submit()
        self.assertEqual(self.game.score,100)
        self.game.compare = True
        self.assertIs(self.game.scene,self.game.target)
        colors = self.game.colors
        self.game.start(20)
        self.assertTrue(all(a!=b for a,b in zip(colors,self.game.colors)))
        self.assertEqual(len(set(self.game.colors)),3)
        self.assertEqual(self.game.best,100)

    def test_fist_and_partial_credit(self):
        self.game.tick(15)
        self.controls.select("0")
        self.game.turn_hand(.5)
        self.game.turn_hand(.25)
        self.assertEqual(self.controls.objects[0].rotation[2],90)
        self.game.submit()
        self.assertTrue(0 < self.game.score < 100)
