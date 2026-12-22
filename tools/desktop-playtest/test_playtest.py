"""Pure receipt regressions. No GUI, user profile, fixtures on disk or Cargo."""
import copy
import unittest
from types import SimpleNamespace
from receipts import covers_lobby, field_picture, rematched, require_field_picture, session_spec

from expedition import verify_escort, verify_exchange
from lesson import verify_lesson
from lesson_trade import verify_delivery

from receipts import check_build, check_mixed, check_redirect, check_trade, read_quick, saved_state, require_market_picture


class ProbeClose(unittest.TestCase):
    def test_clean_window_exit_is_not_a_clean_scenario(self):
        import sys
        from pathlib import Path
        from unittest.mock import Mock, patch
        from session import Session

        game = Session(Path("probe"), {}, "market")
        game.run = game.profile
        game.owned = Mock()
        runtime = Mock()
        runtime.close_game.return_value = 0
        with patch.dict(sys.modules, runtime=runtime, win32=Mock(), case=Mock()):
            game.game = {"pid": 123}
            game.close()
            runtime.release_binaries.assert_called_once_with(game.run, closed=True)
            runtime.release_binaries.reset_mock()
            game.game = {"pid": 456}
            with self.assertRaisesRegex(AssertionError, "missing command"):
                try:
                    raise AssertionError("missing command")
                finally:
                    game.close()
            runtime.release_binaries.assert_called_once_with(game.run, closed=False)
            self.assertIsNone(game.game)


class Viewport(unittest.TestCase):
    def test_full_surface_requires_coverage_without_unexplained_extra_area(self):
        size = (1280, 720)
        valid = "HUD physical hit regions: [[0, 0, 1281, 720]]"
        self.assertTrue(covers_lobby(valid, size, 1.5))
        self.assertFalse(covers_lobby(valid, size, 1.0))
        for wrong in ("1279", "1282"):
            self.assertFalse(covers_lobby(valid.replace("1281", wrong), size, 1.5))
        self.assertFalse(covers_lobby(valid.replace("0, 0", "1, 0"), size, 1.5))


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


class Variations(unittest.TestCase):
    def test_only_the_chosen_dimension_changes(self):
        state = {
            "config": {
                "map": {"templateId": "forest", "id": "forest_999999",
                        "playerStarts": [{"tileX": x, "tileY": x} for x in (1, 2, 17, 18)]},
                "seed": 999999,
                "players": [{"playerId": i, "civId": c, "team": i//2,
                             "aiDifficulty": None if i == 0 else "hard"} for i, c in enumerate("abcd")],
            },
            "desktop_ai": {"seats": {2: {"persona": "sentinel"}}},
        }
        before = session_spec(state)
        self.assertEqual(before["roles"], ["native", "native", "sentinel", "native"])
        starts = before["starts"]
        new = [[1, 2], [4, 5], [6, 7], [1, 9]]
        for action, change in (
            ("again", {}), ("swap", dict(reversed=True, starts=starts[2:]+starts[:2])),
            ("reroll", dict(seed=1, starts=new)), ("civ/x", dict(civs=list("xbcd"))),
            ("map/river", dict(map="river", starts=new)),
        ):
            after = dict(before, **change)
            rematched(before, after, action)
            for bad in (dict(teams=[0, 1, 0, 1]), dict(roles=["native"]*4),
                        dict(levels=[None, "standard", "hard", "hard"]),
                        dict(seed=0), dict(starts=[new[0]]*4), dict(starts=starts[1:]),
                        dict(civs=list("xbcd")[::-1])):
                with self.subTest(action=action, bad=bad), self.assertRaises(AssertionError):
                    rematched(before, dict(after, **bad), action)
        for action in ("swap", "reroll", "civ/a", "map/forest", "other"):
            with self.assertRaises(AssertionError):
                rematched(before, before, action)


class Receipts(unittest.TestCase):
    def test_large_bright_header_and_a_few_isolated_actors_are_not_a_battlefield(self):
        def picture(line):
            return field_picture(SimpleNamespace(width=1280, height=720,
                bgra=bytes([255])*1280*4*140 + line*(720-140)))
        dark = bytes((30, 27, 23, 255))
        light = b"".join(bytes((70, 68+i*16, 120, 255)) for i in range(11))
        with self.assertRaises(AssertionError):
            require_field_picture(picture(light*35 + dark*(1280-385)))
        with self.assertRaises(AssertionError):
            require_field_picture(picture(bytes((140, 140, 140, 255))*1280))
        require_field_picture(picture((light*117)[:1280*4]))

    def test_floating_hud_without_market_or_terrain_is_not_a_playable_frame(self):
        full = {"lit": .91, "tones": 122}
        require_market_picture({"terrain": full, "target": full})
        for key in ("terrain", "target"):
            for missing in ({"lit": 0, "tones": 1}, {"lit": .02, "tones": 9}, {"lit": 1, "tones": 1}):
                with self.assertRaisesRegex(AssertionError, key):
                    require_market_picture({"terrain": full, "target": full, key: missing})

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


class FieldEvidence(unittest.TestCase):
    def test_exchange_fails_on_one_wrong_label_controller_or_order(self):
        a = snapshot(2)
        b = snapshot(8, dict(type="respond_terms", playerId=0, offerId=1, accept=True))
        rows = [("gain", "我方获得 东岸关口"), ("loss", "我方让出 西岸林地")]
        for data, west in [(a, 0), (b, 1)]:
            data["world"]["territory"] = dict(regions=[
                dict(id="west_bank", controller=1, owner=west),
                dict(id="east_gate", controller=0, owner=1-west)])
        verify_exchange(rows, a, b)
        for wrong in (rows[:1], [rows[0]]*2, [rows[0], ("loss", "我方让出 东岸关口")]):
            with self.assertRaises(AssertionError):
                verify_exchange(wrong, a, b)
        for change in ("controller", "order"):
            bad = copy.deepcopy(b)
            if change == "controller":
                bad["world"]["territory"]["regions"][1]["controller"] = 1
            else:
                bad["replay"]["commandLog"][0]["commands"][0]["offerId"] = 9
            with self.assertRaises(AssertionError):
                verify_exchange(rows, a, bad)

    def test_no_free_escort_time_or_false_coverage(self):
        def session(tick, held, guards):
            data = snapshot(tick, dict(type="trade", playerId=0, entityIds=[7], targetMarketId=50))
            data["world"]["entities"]["slots"].append(dict(id=7, owner_id=0, def_id="trade_cart",
                action="trading", trade_remote_market_id=50))
            data["world"]["territory"] = dict(regions=[dict(id="west", participants=guards)],
                trial=dict(held=held, path="road" if held else "opening"))
            return data
        def check(guards, paused=9, restored=15):
            verify_escort(snapshot(1),session(2,0,[]),session(5,5,guards),session(10,9,[]),
                          session(20,paused,[]),session(30,restored,[1,2]),7,[1,2])
        check([1,2])
        for wrong in (([1,5],), ([1,2],11), ([1,2],9,9)):
            with self.assertRaises(AssertionError):
                check(*wrong)

    def test_teaching_march_requires_real_recruitment_recipients_and_displacement(self):
        a = snapshot(0)
        b = snapshot(2, dict(type="build",playerId=0,buildingDefId="barracks"))
        b["world"]["entities"]["slots"].append(dict(id=7,owner_id=0,def_id="barracks",is_complete=True))
        c = snapshot(4,dict(type="train",playerId=0,buildingId=7,unitDefId="militia"))
        d = snapshot(6,dict(type="move",playerId=0,entityIds=[8],target=dict(x=1000,y=0)))
        for data,x in [(c,0),(d,610)]:
            data["world"]["entities"]["slots"].append(dict(id=8,owner_id=0,def_id="militia",x=x,y=0))
        def check(ids):
            verify_lesson(a,b,c,d,ids,8,dict(barracks=7))
        check([8])
        with self.assertRaises(AssertionError):
            check([6,8])
        d["world"]["entities"]["slots"][-1]["x"] = 0
        with self.assertRaises(AssertionError):
            check([8])
        recruit = d["world"]["entities"]["slots"][-1]
        recruit.update(x=410, y=-205)
        with self.assertRaises(AssertionError):
            check([8])
        recruit.update(x=400, y=-300)
        check([8])  # exactly half a tile, including a diagonal

    def test_first_crossing_requires_loading_then_unloading_on_the_same_route(self):
        def image(tick, cargo=0, paid=0, leg="to_remote", home=7, remote=50):
            data = snapshot(tick, gold=500 + tick)
            data["world"]["analytics"] = {"players": {0: {"tradeGoldEarned": paid}}}
            data["world"]["entities"]["slots"].append(dict(
                id=8, owner_id=0, def_id="trade_cart", hp=70, action="trading",
                trade_home_market_id=home, trade_remote_market_id=remote, trade_leg=leg,
                trade_gold_carried=cargo))
            return data

        start, loaded, paid = image(2), image(5, 63, leg="to_home"), image(9, paid=63)
        def check(*frames):
            return verify_delivery(*frames, cart=8, market=7, station=50)
        self.assertEqual(check(start, loaded, paid)["payment"]["paid"], 63)
        for early, late in (
            (image(5), paid),                             # no cargo
            (image(5, 63), paid),                         # never turned home
            (image(5, 63, 63, "to_home"), paid),          # credited before unloading
            (loaded, image(9, 63, 63, "to_home")),        # not unloaded
            (loaded, image(9, paid=62)),                  # wrong receipt
            (loaded, image(9, paid=63, home=9)),          # wrong market
            (loaded, image(9, paid=63, remote=51)),       # changed destination
            (loaded, image(9)),                           # wallet alone changed
            (loaded, image(4, paid=63)),                  # stale sample
        ):
            with self.assertRaises(AssertionError):
                check(start, early, late)
        for field, wrong in (("owner_id", 1), ("id", 42), ("def_id", "militia"),
                             ("action", "idle"), ("hp", 0)):
            altered = copy.deepcopy(paid)
            altered["world"]["entities"]["slots"][-1][field] = wrong
            with self.assertRaises(AssertionError):
                check(start, loaded, altered)


if __name__ == "__main__":
    unittest.main()
