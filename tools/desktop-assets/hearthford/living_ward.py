"""Build the four playable Hearthford starts without copying game assets.

python -B tools/desktop-assets/hearthford/living_ward.py [--check]
node tools/job-lock/cli.mjs run --exclusive --name hearthford -- python -B tools/desktop-assets/hearthford/living_ward.py --smoke
Double-click Convoy, Crossing, Oaths or Wharf.cmd in dist/hearthford/LivingWard.
"""
import argparse
from copy import deepcopy
import json
import os
import struct
import subprocess
import tempfile
from pathlib import Path
import runpy

from reach import OUT, ROOT
from wards import start

DEST = OUT / "LivingWard"
HERE = Path(__file__).resolve().parent
STARTS = {"Crossing": (1920, 1080), "Wharf": (1280, 800), "Oaths": (1024, 768),
          "Convoy": (1600, 900)}


def wharf():
    match = start("row")
    field = match["map"]
    field.update(id="hearthford_wharf", name="风磨渡 · 补齐仓街")
    field["playerStarts"][0]["tileY"] = 40
    # Leave exactly two open plots in the chain. Move the nearest doorways
    # off the town centre, keeping the busy side of the crossing passable.
    remove = {("granary", 41, 48), ("granary", 45, 48), ("house", 43, 35)}
    field["placements"] = [
        p for p in field["placements"] if (p["defId"], p["tileX"], p["tileY"]) not in remove
    ]
    for p in field["placements"]:
        if p["defId"] == "house" and p["tileX"] in (42, 44) and p["tileY"] == 38:
            p["tileY"] = 36
    return match


def oaths(base):
    match = deepcopy(base)
    match["startingAge"] = "feudal"  # offer the choice, don't pre-assign a branch
    match["map"].update(id="hearthford_oaths", name="风磨渡 · 钟下立誓")
    return match


def region(key, name, x, y):
    tile = dict(x=x, y=y)
    return dict(id=key, name=name, captureTile=tile, values=[dict(kind="strategic_pass", tile=tile)])


def crossing(base):
    match = deepcopy(base)
    match.update(players=match["players"][:2], victoryMode="standard")
    match["players"][1].update(name="南营", isAI=True, aiDifficulty="standard")
    m = match["map"]
    m.update(id="hearthford_crossing", name="风磨渡 · 争夺南桥头", playerStarts=m["playerStarts"][:2])
    m["playerStarts"][1].update(tileX=46, tileY=82)
    m["territory"] = dict(
        tileRegionIndices=[0 if y < 50 else 1 if y < 67 else 2
                           for y in range(m["height"]) for _ in range(m["width"])],
        regions=[region("north", "风磨渡", 43, 45), region("ford", "南桥头", 46, 61),
                 region("mill", "南营", 46, 77)],
    )
    # A clear approach from the enemy camp is as important as the north road.
    army = m["placements"]
    army[:] = [p for p in army if not (
        p["defId"] == "oak_tree" and 41 <= p["tileX"] <= 50 and 64 <= p["tileY"] <= 75
    )]
    occupied = {(p["tileX"], p["tileY"]) for p in army}

    def post(owner, x, y, kind):
        if (x, y) in occupied or "water" in m["terrain"][y * m["width"] + x]:
            raise ValueError(f"Invalid starting tile: {kind} at ({x},{y})")
        occupied.add((x, y))
        army.append(dict(defId=kind, ownerId=owner, tileX=x, tileY=y,
                         facingMilliDeg=90000 if owner == 0 else 270000))

    for i in range(8):
        post(0, 43 + i % 4, 51 - i // 4, "spearman")
        post(0, 47 + i % 4, 51 - i // 4, "archer")
    for i in range(4):
        post(0, 45 + i, 49, "knight")
    for i in range(8):
        post(1, 41 + i % 4, 71 + i // 4, "spearman")
        post(1, 47 + i % 4, 71 + i // 4, "archer")
    return match


def convoy(battle):
    match = deepcopy(battle)
    match.update(startingAge="feudal", revealMode="explored")
    field = match["map"]
    field.update(id="hearthford_convoy", name="风磨渡 · 护市守渡")
    districts = [
        region("west", "西驿", 28, 39), region("north", "风磨渡", 42, 44),
        region("ford", "南桥头", 46, 61), region("post", "前营", 48, 70),
        region("camp", "南营", 46, 78),
    ]
    districts[0]["values"] = [dict(kind="trade_chokepoint", tile=dict(x=25, y=42))]
    field["territory"] = dict(
        tileRegionIndices=[(0 if x < 31 else 1) if y < 53 else 2 if y < 66 else 3 if y < 75 else 4
                           for y in range(field["height"]) for x in range(field["width"])],
        regions=districts,
    )
    # With two doorsteps facing the store wall the trade cart has to
    # queue in the grain lane. Set the west houses back to free a cartway.
    field["placements"] = [p for p in field["placements"] if not (
        p["defId"] in ("oak_tree", "pine_tree") and 23 <= p["tileX"] <= 33 and 35 <= p["tileY"] <= 44
    )]
    for p in field["placements"]:
        if p["defId"] == "house" and (p["tileX"], p["tileY"]) in ((32, 42), (34, 44)):
            p["tileX"], p["tileY"] = (34, 38) if p["tileX"] == 32 else (36, 36)
    for x in range(26, 36):
        y = 42 if x < 30 else 43
        field["terrain"][y * field["width"] + x] = "dirt"
    # The town's scout can guard the home flag. The two spears at the
    # western post are their own regiment; no bridge guards are pulled away.
    for owner, key, x, y in [
        (-1, "neutral_market", 25, 42), (0, "trade_cart", 30, 41),
        (0, "spearman", 26, 36), (0, "spearman", 25, 36),
        (1, "spearman", 46, 61), (1, "archer", 47, 62),
    ]:
        field["placements"].append(dict(defId=key, ownerId=owner, tileX=x, tileY=y, facingMilliDeg=90000))
    return match


def crossing_registry(template, *, trade=False):
    # Scope the short control race to this launcher. Never edit the global
    # rules, the simulation, or Blackwood's normal victory thresholds.
    catalog = json.loads((ROOT / "crates/empire-client/src/host/registry.generated.json").read_bytes())
    pack = json.loads((ROOT / "packages/data/src/packs/desktop/content.json").read_bytes())
    trigger = next(t for t in pack["triggers"] if t["id"] == "desktop_limited_war")
    rule = next(a["params"] for a in trigger["actions"] if a["type"] == "limited_war")
    rule["maps"][template]["limitedWar"] = dict(
        captureTicks=100, captureRadiusTiles=3, regionLossWeariness=20, tributeGold=30,
        tributeIntervalTicks=400, hegemony=dict(minRegionPermille=600, diplomaticHoldTicks=2400),
    )
    if trade:
        # The western trade road competes with holding three of five flags.
        # An oath is unlocked by prosperity. Paying for its building and
        # troops, however, can push the stockpile below the goal.
        rule["maps"][template]["limitedWar"]["hegemony"] = dict(
            minRegionPermille=600, diplomaticHoldTicks=7800,
            economy=dict(minGuardedTradeRoutes=1, minWealth=4900, holdTicks=2000),
        )
    catalog["triggers"] = [t for t in catalog["triggers"] if t["id"] != trigger["id"]] + [trigger]
    return catalog


def outputs():
    base = wharf()
    battle = crossing(base)
    documents = {
        "wharf": base,
        "oaths": oaths(base),
        "crossing": battle,
        "crossing.registry": crossing_registry(battle["map"]["templateId"]),
        "convoy": convoy(battle),
        "convoy.registry": crossing_registry(battle["map"]["templateId"], trade=True),
    }
    for name, doc in documents.items():
        yield name + ".json", json.dumps(doc, ensure_ascii=False, separators=(",", ":")).encode()
    for mode in STARTS:
        script = (
            "@echo off\nsetlocal\n"
            f'pwsh.exe -NoLogo -NoProfile -File "%~dp0Play.ps1" -Mode {mode}\n'
            "if not errorlevel 1 exit /b 0\n"
            "echo Unable to start the local desktop client.\n"
            "if not defined EMPIRE_WINDOW_BACKGROUND pause\nexit /b 1\n"
        )
        yield mode + ".cmd", script.replace("\n", "\r\n").encode("ascii")
    yield "Play.ps1", (HERE / "start-ward.ps1").read_bytes()


def smoke():
    """Exercise the actual shortcuts offscreen, not a second copy of the player's configuration."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("EMPIRE_")}
    env.setdefault("WGPU_DEBUG", "0")
    env.update(EMPIRE_WINDOW_BACKGROUND="1", EMPIRE_AUDIO="0", EMPIRE_MATCH_PROBE="1",
               EMPIRE_LAB_SECONDS="9", NO_COLOR="1",
               RUST_LOG="warn,empire_client=info,empire_host=info,empire_render=info")
    folder = ROOT / "tmp" / "hearthford"
    folder.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=folder) as temp:
        for name, (w, h) in STARTS.items():
            match = json.loads((DEST / f"{name.lower()}.json").read_bytes())
            shot = Path(temp) / f"{name}.png"
            env.update(EMPIRE_PROBE_SIZE=f"{w}x{h}", EMPIRE_LAB_SHOT=str(shot))
            run = subprocess.run([str(DEST / f"{name}.cmd")], cwd=DEST, env=env,
                                 stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=55,
                                 creationflags=subprocess.CREATE_NO_WINDOW)
            log = run.stdout.decode("utf8", errors="replace")
            samples = [json.loads(line.split(" ", 1)[1]) for line in log.splitlines()
                       if line.startswith("EMPIRE_MATCH_SAMPLE ")]
            markers = ("EMPIRE_READY", "WebView2 HUD attached", match["map"]["name"])
            if (run.returncode or not all(s in log for s in markers) or "panicked" in log
                    or " ERROR " in log or len(samples) < 2 or not shot.is_file()):
                raise RuntimeError(f"{name}: launch or capture failed\n{log[-1600:]}")
            last = samples[-1]
            with shot.open("rb") as image:
                header = image.read(24)
            if (header[:8] != b"\x89PNG\r\n\x1a\n" or struct.unpack(">II", header[16:]) != (w, h)
                    or last["tick"] <= samples[0]["tick"] or last["aiSeats"] != sum(p["isAI"] for p in match["players"])
                    or last["speed"] != 1 or last["seed"] != match["seed"]):
                raise RuntimeError(f"{name}: unexpected capture or simulation: {last}")
            print(f"{name} {w}x{h} HUD, tick {last['tick']}, AI {last['aiSeats']}, exit 0", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="verify without writing any files")
    parser.add_argument("--smoke", action="store_true", help="launch and check the four desktop starts")
    args = parser.parse_args()
    check = args.check
    if not check:
        if not (OUT / "ford.json").exists():
            runpy.run_path(str(HERE / "scene.py"), run_name="__main__")
        DEST.mkdir(parents=True, exist_ok=True)
    stale = []
    for name, data in outputs():
        path = DEST / name
        if path.is_file() and path.read_bytes() == data:
            print("checked", name)
        elif check:
            stale.append(name)
        else:
            path.write_bytes(data)
            print("published", name)
    if stale:
        raise SystemExit(f"Stale previews: {', '.join(stale)}")
    if args.smoke:
        smoke()
