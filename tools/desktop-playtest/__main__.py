"""Fast live play checks. Exercise real window actions and read the resulting simulation state."""
import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import json
import sys
import time
from uuid import uuid4

from receipts import check_build, check_mixed, check_redirect, check_trade, entities, require, saved_state
from session import LOBBY, FIELD_LOBBY, ROOT, Session
from field_actions import field
from lesson import lesson
from expedition import escort, treaty
from preferences import settings
from provenance import capture, identity, reconcile

LOBBY_STEPS = ["lobby", "mixed-selection", "move-redirect", "build-charge", "save-load"]
MARKET_STEPS = ["market"]
FIELD_STEPS = ["field-deploy"]
BORDER_ENV = ("EMPIRE_GRAPHICS=high", "EMPIRE_LAB_ZOOM=17", "EMPIRE_LAB_FOCUS=23,20")


def now():
    return datetime.now(timezone.utc).isoformat()


def elapsed(start):
    return round((time.monotonic() - start) * 1000)


@contextmanager
def step(report, name):
    row = {"id": name, "status": "FAIL"}
    report["steps"].append(row)
    start = time.monotonic()
    try:
        yield row
        row["status"] = "PASS"
    except BaseException as exc:
        row["detail"] = str(exc) or type(exc).__name__
        raise
    finally:
        row["ms"] = elapsed(start)
        print(f"[play] {name}: {row['status']} {row['ms']}ms {row.get('detail', '')}", flush=True)


def lobby(game):
    with step(game.report, "lobby") as row:
        game.launch()
        sample = game.start("blackwood_pass", 1000)
        row["detail"] = f"blackwood_pass #1000 · tick {sample['tick']}"
        require(sample["seats"] == 2, "Expected a duel")

    with step(game.report, "mixed-selection") as row:
        initial = game.save()
        # The second box fully contains the first plus the military unit.
        workers = (472, 287, 626, 369)
        villagers = game.drag(workers)
        expected = [key for key, unit in entities(initial).items() if unit["def_id"] == "villager"]
        require(sorted(villagers) == sorted(expected), f"Unexpected workers {villagers}, expected {expected}")
        selected = game.drag((413, 214, 915, 465))
        military = check_mixed(initial, selected)
        row["detail"] = f"villagers: {villagers} · mixed box: {military}"
        game.screenshot("mixed")

    with step(game.report, "move-redirect") as row:
        require(sorted(game.drag(workers)) == sorted(villagers), "Could not reselect workers")
        first = game.move(761, 347)
        moved = game.save()
        second = game.move(689, 457)
        redirected = game.save()
        row["targets"] = check_redirect(initial, moved, redirected, villagers)
        row["feedbackMs"] = [first, second]
        row["detail"] = f"moved + redirected: {villagers} · input feedback {first:.1f}/{second:.1f}ms"

    with step(game.report, "build-charge") as row:
        game.send("click", 569, 652)
        game.sample(lambda frame: frame["build"] == "house", "No house tool", frame=True)
        game.send("hover", 812, 292)
        site = game.sample(lambda frame: frame["legal"] and frame["build"] == "house",
                           "No valid foundation", frame=True)
        game.send("click", 812, 292)
        game.sample(lambda frame: (frame["echo"] or {}).get("kind") == "Build", "No build echo", frame=True)
        game.sample(lambda v: v["entities"] > sample["entities"], "No new entity")
        game.pause(True)
        built = game.save()
        row["receipt"] = check_build(redirected, built, villagers, site["tile"])
        row["detail"] = str(row["receipt"])
        game.screenshot("foundation")

    with step(game.report, "save-load") as row:
        tick, state, checkpoint = saved_state(built)
        game.pause(False)
        advanced = game.sample(lambda v: v["tick"] > tick + 5, "Time did not advance")
        game.pause(True)
        game.send("key", "F8")
        game.sample(lambda v: v["paused"] and v["tick"] == tick, f"Failed to restore tick {tick}")
        restored = game.save()
        require(saved_state(restored) == saved_state(built), f"Save changed: {saved_state(restored)}")
        row["detail"] = f"{tick} → {advanced['tick']} → {tick} · hash {state}, checkpoint {checkpoint}"


def market(game):
    with step(game.report, "market") as row:
        game.launch()
        game.start("market_street", 813)
        game.send("click", 632, 305)
        selected = game.sample(lambda v: v["selected"], "Market not selected", frame=True)["selected"]
        before = game.save()
        require(len(selected) == 1 and entities(before)[selected[0]]["def_id"] == "market", "Wrong selection")
        game.send("click", 599, 648)
        game.sample(lambda v: v["tick"] > saved_state(before)[0]+2, "Trade did not advance")
        row["receipt"] = check_trade(before, game.save())
        row["detail"] = str(row["receipt"])
        game.screenshot("market")


def deploy(game):
    with step(game.report, "field-deploy") as row:
        row.update(field(game))


def interrupt(game):
    from field_actions import interrupt as exercise
    with step(game.report, "focus-recovery") as row:
        result = exercise(game)
        row.update(detail="Interrupted line and box cancelled; fresh orders and camera accepted",
                   receipt=result["receipt"])


def teach(game):
    with step(game.report, "guide-seven") as row:
        row.update(lesson(game))


def first_receipt(game):
    from lesson_trade import lesson_trade
    with step(game.report, "guide-paid-crossing") as row:
        row.update(lesson_trade(game))


def exchange(game):
    with step(game.report, "border-exchange") as row:
        row.update(treaty(game))


def ground(game):
    with step(game.report, "border-ground") as row:
        game.launch(extra_env=BORDER_ENV)
        first = game.start("border_war", 1000)
        game.send("key", "]")
        field = game.sample(lambda f: f["tick"] >= first["tick"]+80, "Battle did not advance")
        game.battlefield(field, "occupation")
        row["detail"] = f"Border War · high · {first['tick']} → {field['tick']}"


def challenge(game):
    with step(game.report, "guarded-route") as row:
        row.update(escort(game))


def controls(game):
    with step(game.report, "settings-restart") as row:
        row.update(settings(game))


def layers(game):
    from layers import exercise
    with step(game.report, "sheets-and-focus") as row:
        row.update(exercise(game))


def branches(game):
    from archive import archive
    with step(game.report, "archive-branches") as row:
        row.update(archive(game))


def main():
    flows = {"lobby": (lobby, LOBBY_STEPS), "market": (market, MARKET_STEPS),
             "field": (deploy, FIELD_STEPS), "lesson": (teach, ["guide-seven"]),
             "interrupt": (interrupt, ["focus-recovery"]),
             "lesson-trade": (first_receipt, ["guide-paid-crossing"]),
             "terms": (exchange, ["border-exchange"]), "challenge": (challenge, ["guarded-route"]),
             "settings": (controls, ["settings-restart"]), "archive": (branches, ["archive-branches"]),
             "border": (ground, ["border-ground"]), "layers": (layers, ["sheets-and-focus"])}
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scene", choices=tuple(flows), help="Check one flow only")
    parser.add_argument("--plan", action="store_true", help="Print intended checks without launching the client")
    args = parser.parse_args()
    scenarios = [args.scene] if args.scene else list(flows)
    expected = [name for flow in scenarios for name in flows[flow][1]]
    if args.plan:
        print(json.dumps({"scenes": scenarios, "steps": expected, "size": [1280, 720]}))
        return 0

    start = time.monotonic()
    report = dict(schema=1, id=uuid4().hex, startedAt=now(), passed=False, steps=[],
                  scope="focused" if args.scene else "full", expected=expected)
    folder = ROOT / "tmp" / "desktop-playtest" / report["id"]
    folder.mkdir(parents=True)
    try:
        import os
        from pathlib import Path
        import runtime
        primary = runtime.primary_checkout()
        assets = runtime.asset_root(primary, os.environ)
        binary = Path(os.environ.get("EMPIRE_PROBE_EXE", primary / "target/debug/empire-client.exe")).resolve()
        provenance = report["provenance"] = capture(assets, binary)
        inputs = {"scenes": expected, "lobby": LOBBY, "field": FIELD_LOBBY,
                  "terms": "border_exchange", "challenge":"hearthford_relief", "lesson":"guided",
                  "lesson-trade": "guided",
                  "direct": "market_street", "archive":"market_street", "size": [1280,720],
                  "border": ["border_war", 1000, *BORDER_ENV], "scale": 1, "ai": "off"}
        report["identity"] = identity(provenance, "live-player-input", inputs)
        report["commit"] = provenance["commit"]
        report["dirty"] = report["identity"]["dirty"]
        for scenario in scenarios:
            game = Session(folder, report, scenario)
            try:
                flows[scenario][0](game)
            except Exception:
                if game.game:
                    try:
                        game.screenshot("failure")
                    except Exception as error:
                        report["captureError"] = str(error)
                raise
            finally:
                game.close()
        reconcile(provenance, capture(assets, binary))
        report["passed"] = [row["id"] for row in report["steps"] if row["status"] == "PASS"] == expected
    except Exception as error:
        report["error"] = str(error) or type(error).__name__
        print(f"[play] {report['error']}", file=sys.stderr)
    finally:
        for name in expected[len(report["steps"]):]:
            report["steps"].append(dict(id=name, status="SKIP", ms=0))
        report.update(finishedAt=now(), elapsedMs=elapsed(start))
        dest = folder / "report.json"
        dest.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf8")
        print("[play]", dest)
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
