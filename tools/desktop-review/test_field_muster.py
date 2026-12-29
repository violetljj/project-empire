"""Mixed-column trial invariants. No game, GPU, or actual content writes."""
from collections import Counter
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import field_muster as muster
from field_trial import fixture


class Columns(unittest.TestCase):
    def test_same_centre_and_facing_at_each_load(self):
        for case in muster.TEAMS:
            for hold in (True, False):
                with self.subTest(case=case, hold=hold):
                    match = muster.arrange(fixture("army"), case, hold)
                    field = match["map"]
                    n = 100 if hold else 64
                    self.assertEqual(len(match["players"]), 2)
                    self.assertEqual(len(field["terrain"]), n*n)
                    self.assertEqual(len(field["elevation"]), n*n)
                    points = field["placements"]
                    self.assertEqual(len(points), 1002)
                    self.assertEqual(len({(p["tileX"], p["tileY"]) for p in points}), 1002)
                    fighters = [p for p in points if p["defId"] != "castle"]
                    self.assertEqual(Counter(p["ownerId"] for p in fighters), {0: 500, 1: 500})
                    self.assertEqual(len({(p["ownerId"], p["defId"]) for p in fighters}), 16)
                    for left in range(0, 1000, 10):
                        a, b = fighters[left+4:left+6]
                        self.assertNotEqual(a["ownerId"], b["ownerId"])
                        self.assertEqual((a["facingMilliDeg"], b["facingMilliDeg"]), (0, 180000))
                    self.assertEqual(any(p["defId"] == "saga_champion" for p in fighters),
                                     case == "sun" and not hold)

    def test_private_registry_and_full_window(self):
        with TemporaryDirectory() as tmp:
            out = Path(tmp)
            registry = out/"stock.json"
            trial = muster.arrange(fixture("army"), "sun", True)
            (out/"scenario.json").write_text(json.dumps(trial), encoding="utf8")
            defs = {p["defId"] for p in trial["map"]["placements"]} | {"villager"}
            stock = {"entities": [{"id": k, "health": {"maxHp": 11}} for k in sorted(defs)]}
            registry.write_text(json.dumps(stock), encoding="utf8")
            private = muster.durable_copy(trial, registry, out)
            self.assertEqual(json.loads(registry.read_bytes()), stock)
            for unit in json.loads(private.read_bytes())["entities"]:
                expected = 11 if unit["id"] in ("castle", "villager") else 440
                self.assertEqual(unit["health"]["maxHp"], expected)

            def row(at, n):
                return dict(unixUs=at, paused=False, matchEnded=False, aiSeats=0, speed=1, entities=n)

            raw = {"boundsUs": [1, 3], "simulation": [row(1, 1002), row(2, 999), row(3, 1002)]}
            (out/"raw.json").write_text(json.dumps(raw), encoding="utf8")
            for hold in (True, False):
                report = {"errors": []}
                muster.check(report, out, private if hold else registry, hold)
                self.assertEqual(bool(report["errors"]), hold)


if __name__ == "__main__":
    unittest.main()
