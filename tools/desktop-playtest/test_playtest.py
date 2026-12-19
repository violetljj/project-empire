"""Pure receipt regressions. No GUI, user profile, fixtures on disk or Cargo."""
import copy
import unittest

from receipts import check_build, check_mixed, check_redirect, check_trade, read_quick, saved_state


def snapshot(tick, *orders, x=0, wood=300, gold=200, price=100):
    workers = [dict(id=i, owner_id=0, def_id="villager", x=x, y=i) for i in range(1, 6)]
    scout = dict(id=6, owner_id=0, def_id="eagle_scout", x=0, y=0)
    return {
        "world": {"tick": tick, "entities": {"slots": [*workers, None, scout]},
                  "players": {0: {"resources": {"wood": wood, "gold": gold}}},
                  "market_prices": {"wood": price}},
        "state_hash": 345, "checkpoint": 12,
        "replay": {"commandLog": [{"tick": tick-1, "commands": list(orders)}]},
    }


class Receipts(unittest.TestCase):
    def test_real_mixed_box_respects_military_priority(self):
        self.assertEqual(check_mixed(snapshot(10), [6]), {6: "eagle_scout"})
        with self.assertRaises(AssertionError):
            check_mixed(snapshot(10), [1, 6])

    def test_redirect_needs_new_target_and_actual_motion(self):
        first = dict(type="move", playerId=0, entityIds=[1], target=dict(x=20, y=1))
        second = dict(first, target=dict(x=-20, y=1))
        a = snapshot(0)
        b = snapshot(10, first, x=5)
        c = snapshot(20, second, x=-5)
        self.assertEqual(len(check_redirect(a, b, c, [1])), 2)
        for bad in (snapshot(20, second, x=5), snapshot(20, first, x=10),
                    snapshot(20, second, x=8), snapshot(20, dict(second, playerId=1), x=1)):
            with self.assertRaises(AssertionError):
                check_redirect(a, b, bad, [1])

    def test_foundation_and_cost_are_both_required(self):
        build = dict(type="build", playerId=0, buildingDefId="house", tileX=2, tileY=3, builderIds=[1])
        after = snapshot(20, build, wood=275)
        with self.assertRaises(AssertionError):
            check_build(snapshot(10), after, [1], [2, 3])
        after["world"]["entities"]["slots"].append(
            dict(id=7, owner_id=0, def_id="house", x=3000, y=4000, construction_work_total=2800))
        self.assertEqual(check_build(snapshot(10), after, [1], [2, 3])["house"], 7)
        with self.assertRaises(AssertionError):
            check_build(snapshot(10, wood=275), after, [1], [2, 3])

    def test_trade_needs_command_inventory_gold_and_price(self):
        order = dict(type="market_trade", playerId=0, resource="wood", action="buy", amount=100)
        after = snapshot(20, order, wood=400, gold=104, price=103)
        self.assertEqual(check_trade(snapshot(10), after)["wood"], [300, 400])
        for before in (snapshot(10, gold=104), snapshot(10, price=103), snapshot(10, wood=400), snapshot(21)):
            with self.assertRaises(AssertionError):
                check_trade(before, after)

    def test_read_quick_save_and_detect_same_tick_different_state(self):
        import struct
        import zlib
        try:
            import msgpack
        except ImportError:
            from pip._vendor import msgpack
        engine = snapshot(10)
        header = msgpack.packb({"summary": {"slot": "quick", "tick": 10}})
        payload = zlib.compress(msgpack.packb({"viewer": 0, "engine": engine}))
        data = struct.pack("<8sHI", b"EMPSAVE\0", 1, len(header)) + header + payload
        restored = read_quick(data)
        self.assertEqual(saved_state(restored), saved_state(engine))
        other = copy.copy(engine)
        other["state_hash"] += 1
        self.assertNotEqual(saved_state(restored), saved_state(other))
        with self.assertRaises(AssertionError):
            read_quick(b"B" + data[1:])


if __name__ == "__main__":
    unittest.main()
