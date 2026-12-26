import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from field_match import Match, validate


class LiveWorkload(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name)/"town.empire-lab"
        self.path.write_bytes(b"one image")
        self.options = SimpleNamespace(case="match", motion="pan", checkpoint=str(self.path), seat=2, focus="45,52")
        self.row = dict(unixUs=0, mapId="four-players", seed=1221, viewPlayerId=2, tick=26800,
                        observing=True, speed=1, paused=True, matchEnded=False, seats=4, aiSeats=4, teams=[1,1,2,2])

    def test_resume_once_and_start_relative_to_real_tick(self):
        env, presses = [], []
        match = Match(self.options, self.path, env)
        self.assertIn("EMPIRE_LAB_PLAYER=2", env)
        for second in range(6):
            target = match.sample(dict(self.row, unixUs=second*1_000_000), lambda: presses.append(second))
            self.assertEqual(target, 26940)
        self.assertEqual(presses, [4])
        log = "EMPIRE_LAB_READY tick=26800 hash=491"
        self.assertEqual(match.receipt([self.row], log)["imageState"], 491)
        with self.assertRaises(ValueError):
            match.receipt([self.row], log.replace("26800", "0"))
        self.path.write_bytes(b"replaced")
        with self.assertRaises(ValueError):
            match.receipt([self.row], log)

    def test_cannot_turn_an_observer_into_a_player(self):
        self.options.motion = "orders"
        with self.assertRaises(ValueError):
            validate(self.options)
        self.options.motion = "still"
        validate(self.options)
        for change in (dict(paused=False), dict(aiSeats=3), dict(speed=2), dict(viewPlayerId=1)):
            with self.assertRaises(ValueError):
                Match(self.options, self.path, []).sample({**self.row, **change}, self.fail)

    def test_opening_rejects_missing_ai(self):
        self.options.checkpoint = self.options.seat = None
        env = []
        match = Match(self.options, self.path, env)
        self.assertIn("EMPIRE_AI=on", env)
        opening = dict(self.row, map="blackwood_pass", aiSeats=1, seats=2,
                       viewPlayerId=0, tick=100, observing=False, paused=False)
        self.assertEqual(match.sample(opening, self.fail), 140)
        with self.assertRaises(ValueError):
            match.sample(dict(opening, aiSeats=0), self.fail)


if __name__ == "__main__":
    unittest.main()
