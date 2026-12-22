"""An earlier, known-good F5 file as an independent installed-game exercise.

The source is only ever opened for reading; the package sees a new profile,
not a link, a path to the original, or a copy of any other personal file.
"""
import hashlib
import re

from portable_game import client, clock, fingerprint, read_only
from receipts import read_snapshot, saved_state


def facts(data):
    snapshot = read_snapshot(data)
    if not snapshot:
        raise ValueError("Expected an F5 (quick) file for seat 0")
    header, image = snapshot
    engine = image["engine"]
    config = engine["config"]
    world = engine["world"]
    if not world["tick"] or world["game_over"] is not None:
        raise ValueError("Use a saved match in progress")
    # A rules update may change a state digest. Compare what must be
    # preserved at the boundary, then require exact hashes within the build.
    actors = tuple((e["id"], e["owner_id"], e["def_id"], e["x"], e["y"], e["hp"])
                   for e in world["entities"]["slots"] if e and e["hp"] > 0)
    key = (world["tick"], config["seed"], config["map"]["name"],
           world["players"][0]["resources"], actors)
    return key, dict(simulation=header["simulationVersion"], revision=image.get("rule_revision"),
                     state=saved_state(engine), living=len(actors))


def copied_slot(profile, source, name):
    # The previous file can have a human-readable backup name. Resolve
    # the actual quick key from this package's own first-launch exercise.
    if not re.fullmatch(r"[a-f0-9]{64}\.empiresave", name):
        raise ValueError("Expected this package's fresh quick slot")
    content = source.read_bytes()
    before = facts(content)
    digest = hashlib.sha256(content).hexdigest()
    saves = profile / "roaming/ProjectEmpire/saves"
    saves.mkdir(parents=True, exist_ok=True)
    slot = saves / name
    with slot.open("xb") as file:
        file.write(content)
    if fingerprint(slot) != digest:
        raise RuntimeError("The staged save differs from the test input")
    return slot, before, digest


def upgrade(profile, install, run, environment, stop, source, name):
    slot, (key, old), digest = copied_slot(profile, source, name)
    tick, seed = key[:2]
    env = environment(profile)
    env.pop("EMPIRE_FREEZE_AT")
    env.update(EMPIRE_PROBE_UI="1", EMPIRE_PROBE_INPUT="1")
    with read_only(install, run.name) as denied:
        with client(profile, install, run, "upgrade", env, stop) as game:
            game.ui(lambda d: d.get("tick") and d.get("tps")
                    and (d["tick"] > tick or d["tick"] + d["tps"] < tick), "No independent pre-load state")
            game.press("match/pause")
            game.ui(lambda d: d["paused"] and d.get("tick") != tick, "No independent pause")
            game.w.key(game.owned(), "F8")
            loaded = game.ui(lambda d: d["paused"] and d.get("tick") == tick, "F8 did not load previous tick", 24)
            tps = loaded["tps"]
            if not tps or loaded.get("clockSeconds") != tick // tps or clock(loaded) != tick // tps:
                raise RuntimeError("Clock does not represent the loaded time")
            if fingerprint(slot) != digest:
                raise RuntimeError("Loading rewrote the previous save without an explicit F5")
            game.grab(run / "upgraded.png")
            path, state = game.save()
            current, new = facts(path.read_bytes())
            if path != slot or key != current or state != new["state"]:
                raise RuntimeError("World, owned stores, or living positions changed at the load boundary")
            game.press("match/pause")
            game.ui(lambda d: (d.get("tick") or 0) >= tick + 2*tps, "Loaded game did not progress")
            game.press("match/pause")
            advanced = game.ui(lambda d: d["paused"] and d["tick"] >= tick + 2*tps, "No later pause")
            _, after = game.save()
            if advanced["tick"] != after[0]:
                raise RuntimeError("The second F5 did not preserve the advanced game")
            game.press("match/pause")
            game.ui(lambda d: (d.get("tick") or 0) > after[0] + tps, "Game did not move beyond the second F5")
            game.press("match/pause")
            game.ui(lambda d: d["paused"] and d["tick"] > after[0], "No distinct rewind point")
            game.w.key(game.owned(), "F8")
            game.ui(lambda d: d["paused"] and d.get("tick") == after[0], "No fresh reload")
            _, again = game.save()
            if after != again:
                raise RuntimeError("Converted save did not round-trip")
    if fingerprint(source) != digest:
        raise RuntimeError("The original save changed during the upgrade exercise")
    print(f"[release] Previous F5: {old['revision']} → {new['revision']}, tick {tick} → {after[0]}", flush=True)
    return dict(sourceSha256=digest, sourceUnchanged=True, privateProfile=True,
                old=old, migrated=new, advanced=after, advancedTick=after[0],
                tick=tick, tps=tps, seat=0, seed=seed, worldPreserved=True,
                accessDenied=denied, upgradedReload=True)
