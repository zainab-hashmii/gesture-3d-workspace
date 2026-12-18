import json
import os
import unittest
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory

import numpy as np

from src.history import restore, snapshot
from src.memory_game import MemoryGame
from src.object_manipulation import ObjectManipulator
from src.scene_io import SceneFileError, load_scene, save_scene, scene_to_dict
from src.scene_object import SceneObject
from src.scoring import (POSITION_ZERO, score_arrangement, score_object,
                         signed_angle_difference, suggest)


def props():
    return ObjectManipulator([
        SceneObject("cube-1", "cube", position=(-2.65, 0, 0), scale=1.65),
        SceneObject("sphere-1", "sphere", position=(0, 0, 0), scale=1.65, rotation=(0, -12, 0)),
        SceneObject("pyramid-1", "pyramid", position=(2.65, 0, 0), scale=1.65),
    ])


class ScoringTests(unittest.TestCase):
    def test_angle_difference_wraps_and_symmetry(self):
        self.assertAlmostEqual(signed_angle_difference(350, 10), -20)
        self.assertAlmostEqual(signed_angle_difference(10, 350), 20)
        self.assertAlmostEqual(signed_angle_difference(-90, 270), 0)
        self.assertAlmostEqual(signed_angle_difference(190, 10, symmetry=2), 0)
        self.assertAlmostEqual(abs(signed_angle_difference(180, 0)), 180)

    def test_exact_reconstruction_scores_100_and_errors_score_lower(self):
        target = {"cube-1": ((1.0, -0.98, 0), 60.0), "sphere-1": ((-2.6, 0.86, 0), -30.0)}
        exact = {"cube-1": ((1.0, -0.98, 0), 420.0), "sphere-1": ((-2.6, 0.86, 0), 330.0)}
        self.assertEqual(score_arrangement(exact, target)[0], 100)
        slightly = {"cube-1": ((1.4, -0.98, 0), 60.0), "sphere-1": ((-2.6, 0.86, 0), -10.0)}
        far = {"cube-1": ((-2.6, 0.86, 0), 240.0), "sphere-1": ((1.0, -0.98, 0), 150.0)}
        s_slight, s_far = score_arrangement(slightly, target)[0], score_arrangement(far, target)[0]
        self.assertTrue(0 <= s_far < s_slight < 100)
        self.assertEqual(s_far, 0)                       # clamped, never negative

    def test_wrong_column_gets_no_position_credit(self):
        r = score_object("cube-1", (2.65, 0, 0), 0, (0, 0, 0), 0)
        self.assertGreater(2.65, POSITION_ZERO)
        self.assertEqual((r.position_points, r.angle_points), (0, 40))

    def test_suggestions_use_the_users_view(self):
        # Object right of and above the target, turned anticlockwise too far.
        tips = suggest("mug", dx=0.4, dy=0.3, angle_error=25)
        self.assertEqual(tips[0], "Move the mug slightly left and down")
        self.assertEqual(tips[1], "Rotate the mug clockwise about 25\u00b0")
        tips = suggest("cactus", dx=-2.0, dy=0.0, angle_error=-40)
        self.assertEqual(tips, ["Move the cactus a long way right",
                                "Rotate the cactus anticlockwise about 40\u00b0"])
        self.assertEqual(suggest("camera", 0.05, -0.1, 2), ["The camera is in place"])


class ChallengeTests(unittest.TestCase):
    def play(self, seed=3):
        controls = props()
        game = MemoryGame(controls, Random(seed))
        game.start(10)
        return controls, game

    def test_scrambled_start_can_never_win(self):
        for seed in range(60):
            controls, game = self.play(seed)
            game.tick(10 + game.seconds + game.shuffle_seconds)
            accuracy, _ = score_arrangement(game.current_data(), game.target_data)
            self.assertLessEqual(accuracy, 40, f"seed {seed}")

    def test_timer_starts_with_reconstruction_and_stops_on_submit(self):
        controls, game = self.play()
        self.assertIsNone(game.elapsed(12))                 # preview: no timer
        game.begin_reconstruction(11)                        # Enter during preview
        game.tick(11.5)
        self.assertEqual(game.phase, "shuffle")
        self.assertIsNone(game.elapsed(11.5))
        start = 11 + game.shuffle_seconds + 0.01
        game.tick(start)
        self.assertEqual(game.phase, "play")
        self.assertAlmostEqual(game.elapsed(start + 7.25), 7.25)
        game.submit(now=start + 20)
        self.assertAlmostEqual(game.completion_time, 20)
        self.assertAlmostEqual(game.elapsed(start + 999), 20)  # frozen

    def test_exact_answer_scores_100_and_feedback_per_object(self):
        controls, game = self.play()
        game.tick(100)
        for obj in controls.objects:
            position, angle = game.target_data[obj.object_id]
            obj.position[:] = position
            obj.rotation[2] = angle + 360
        game.submit(now=101)
        self.assertEqual(game.score, 100)
        self.assertEqual([r.total for r in game.results], [100, 100, 100])
        self.assertTrue(all("in place" in r.suggestions[0] for r in game.results))

    def test_target_data_is_independent_of_the_drawn_target(self):
        controls, game = self.play()
        frozen = dict(game.target_data)
        game.target.objects[0].position[:] = (9, 9, 9)       # e.g. a stray edit
        self.assertEqual(game.target_data, frozen)

    def test_retry_keeps_target_and_counts_attempts(self):
        controls, game = self.play()
        target = dict(game.target_data)
        game.tick(100)
        game.submit(now=100)
        game.retry(200)
        self.assertEqual((game.phase, game.attempt, game.round), ("study", 2, 1))
        self.assertEqual(game.target_data, target)
        self.assertIsNone(game.completion_time)

    def test_release_does_not_snap_unless_angle_snap_is_on(self):
        controls, game = self.play()
        game.tick(100)
        controls.select("cube-1")
        controls.selected_object.rotation[2] = 0
        game.turn_hand(.5)
        game.turn_hand(.41)                                   # 29.16 deg
        game.finish_turn()
        self.assertAlmostEqual(controls.selected_object.rotation[2], 29.16)


class SceneFileTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "scene.json"
        self.controls = props()

    def test_round_trip_and_atomic_write(self):
        self.controls.objects[0].position[:] = (1.5, -0.5, 0.25)
        self.controls.objects[2].rotation[:] = (10, 20, 300)
        self.controls.objects[1].scale = 2.0
        saved = snapshot(self.controls)
        save_scene(self.controls, self.path)
        self.assertEqual(os.listdir(self.path.parent), ["scene.json"])   # no temp files left
        self.controls.reset_all()
        restore(self.controls, load_scene(self.path, self.controls))
        loaded = snapshot(self.controls)
        for key in saved:
            np.testing.assert_allclose(saved[key][0], loaded[key][0])
            # Angles are stored normalised to 0-360 (-12 deg loads as 348 deg).
            np.testing.assert_allclose((np.subtract(saved[key][1], loaded[key][1]) + 180) % 360 - 180,
                                       0, atol=1e-9)
            self.assertAlmostEqual(saved[key][2], loaded[key][2])

    def test_malformed_files_are_rejected_without_touching_the_scene(self):
        good = scene_to_dict(self.controls)
        before = snapshot(self.controls)

        def variant(change):
            data = json.loads(json.dumps(good))
            change(data)
            return json.dumps(data)

        cases = {
            "not json": "{oops",
            "NaN": json.dumps(good).replace('"scale": 1.65', '"scale": NaN', 1),
            "schema": variant(lambda d: d.update(schema="other")),
            "version": variant(lambda d: d.update(version=99)),
            "challenge kind": variant(lambda d: d.update(kind="challenge_result")),
            "unknown id": variant(lambda d: d["objects"][0].update(id="teapot-1")),
            "wrong type": variant(lambda d: d["objects"][0].update(type="cactus")),
            "missing object": variant(lambda d: d["objects"].pop()),
            "duplicate": variant(lambda d: d["objects"].__setitem__(1, d["objects"][0])),
            "outside workspace": variant(lambda d: d["objects"][0].update(position=[99, 0, 0])),
            "bad scale": variant(lambda d: d["objects"][0].update(scale=-1)),
            "short vector": variant(lambda d: d["objects"][0].update(rotation=[0, 0])),
            "bool number": variant(lambda d: d["objects"][0].update(scale=True)),
        }
        for name, text in cases.items():
            with self.subTest(name=name):
                self.path.write_text(text, encoding="utf-8")
                with self.assertRaises(SceneFileError):
                    load_scene(self.path, self.controls)
                self.assertEqual(snapshot(self.controls), before)
        self.path.unlink()
        with self.assertRaisesRegex(SceneFileError, "No saved scene"):
            load_scene(self.path, self.controls)


if __name__ == "__main__":
    unittest.main()
