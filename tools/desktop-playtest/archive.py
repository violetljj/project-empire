"""Reversible F8 and a real branch. Only the Session's new profile is used."""
import hashlib
import json
import time
import zlib

from receipts import check_trade, entities, read_quick, require, saved_state


def _stored(game, slot):
    for path in (game.profile / "ProjectEmpire" / "saves").glob("*.empiresave"):
        data = path.read_bytes()
        image = read_quick(data, slot)
        if image:
            return {"sha256": hashlib.sha256(data).hexdigest(), "state": saved_state(image)}


def _selection(game):
    # Input probes are change-only. A periodic match sample read can drain a
    # selection change on the way to the first sample from the restored world.
    prefix = b"EMPIRE_INPUT_FRAME "
    with (game.run/"game.log").open("rb") as source:
        for line in reversed(source.readlines()):
            if line.endswith(b"\n") and line.startswith(prefix):
                return json.loads(line[len(prefix):])
    return {}


def _same_view(game, wanted, label):
    view = game.sample(lambda v: v["paused"] and v["tick"] == wanted["tick"], label)
    # stateHash here is a rolling checkpoint. Verify the full world via F5 too.
    keys = ("stateHash", "map", "seed", "viewPlayerId", "entities", "matchEnded", "outcome", "speed")
    require(all(view[key] == wanted[key] for key in keys), f"{label}: {view} vs {wanted}")


def _load_page(game):
    game.press("btn-game-menu")
    game.press("menu/load")


def _advance(game, tick):
    game.pause(False)
    game.sample(lambda f: f["tick"] >= tick+6, "Simulation did not advance")
    return game.pause(True)


def _confirm_return(game):
    _load_page(game)
    game.press("archive/return")
    game.ui(lambda f: f["at"].get("archive/confirm-cancel", [0, 0, False])[2], "No cancel button")
    game.press("archive/confirm-undo")


def _return_from_practice(game, source):
    game.press("film/undo")
    time.sleep(.65)  # two separate activations, not a double click
    game.press("film/undo")
    _same_view(game, source, "The film bar did not restore the original match")
    game.ui(lambda f: "film/undo" not in f["at"] and "film/play" not in f["at"], "Practice overlay survived")


def _resign_record(data, end):
    """Check the persisted timeline, independently of the live defeat dialog."""
    try:
        import msgpack
    except ImportError:
        from pip._vendor import msgpack
    require(data[:8] == b"EMPFILM1", "Unknown film format")
    recording = msgpack.unpackb(zlib.decompress(data[8:]), raw=False, strict_map_key=False, use_list=False)
    film = recording["film"]
    require(film["end_tick"] == end["tick"], "Saved battle ended on another tick")
    resignations = [(c["playerId"], f["tick"]) for f in film["inputs"]
                    for c in f["commands"] if c["type"] == "resign"]
    require(resignations == [(0, end["tick"] - 1)], f"Wrong resignation recorded: {resignations}")
    tick = resignations[0][1]
    # No fighting in this market drill; stripping the losing seat of its
    # assets must not invent a lost cart or a destroyed market in the review.
    losses = [m for m in recording["journal"] if m["tick"] >= tick and m["kind"] in {"loss", "cart"}]
    require(not losses, f"Resignation invented losses in the saved journal: {losses}")
    return {"resignedAt": tick, "lossesAfterResignation": len(losses), "endHash": film["end_hash"]}


def _revisit_defeat(game):
    """Use the real battle report, not just the in-game archive button."""
    film = game.profile / "ProjectEmpire" / "saves" / "last-battle.empirereview"
    require(not film.exists(), "Unexpected earlier recording in the new profile")
    game.press("btn-game-menu")
    game.press("menu/ask-surrender")
    game.press("menu/surrender")
    end = game.sample(lambda f: f["matchEnded"] and f["paused"], "No final tick after resigning")
    game.ui(lambda f: f["result"] == "败北", "Not a defeat")
    game.wait("Original battle film missing", film.is_file)
    data = film.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    game.screenshot("archive-defeat")
    persisted = _resign_record(data, end)
    game.press("film/open")
    game.press("film/view")
    start = game.sample(lambda f: f["paused"] and f["tick"] < end["tick"] and not f["matchEnded"],
                        "Cannot revisit the start of the battle")
    require(start["viewPlayerId"] == end["viewPlayerId"], "Viewpoint changed")
    game.press("film/play")
    replay = game.sample(lambda f: f["matchEnded"] and f["paused"], "Film did not reach the defeat", timeout=12)
    require(replay == end, "Read-only playback changed the result")
    game.ui(lambda f: "film/undo" in f["at"] and "film/branch" not in f["at"] and "match-end" not in f["at"],
            "Final frame cannot return or accepts branching")
    game.press("film/undo")
    _same_view(game, end, "Failed to return from read-only playback")
    game.press("film/open")
    game.press("film/view")
    _same_view(game, start, "Unexpected earlier point on the second viewing")
    game.press("film/branch")
    game.ui(lambda f: "film/play" in f["at"] and "film/branch" not in f["at"], "Film did not branch")
    game.press("film/play")
    later = game.sample(lambda f: not f["matchEnded"] and not f["paused"] and f["tick"] > end["tick"],
                        "Original defeat repeated in practice", timeout=12)
    game.screenshot("archive-second-chance")
    _return_from_practice(game, end)
    game.ui(lambda f: f["result"] == "败北", "The original defeat disappeared")
    require(hashlib.sha256(film.read_bytes()).hexdigest() == digest, "Practice changed the original film")
    return {"start": start["tick"], "end": end["tick"], "practiceContinuedTo": later["tick"],
            "sha256": digest, **persisted}


def archive(game):
    receipts = []

    def feedback(expected):
        frame = game.ui(lambda f: f.get("loadFeedback") == expected and f["exposed"],
                        f"No visible {expected} receipt", timeout=4)
        receipts.append(frame["loadFeedback"])

    game.launch()
    game.start("market_street", 813)
    game.send("click", 632, 305)
    selected = game.sample(lambda v: v["selected"], "Market not selected", frame=True)["selected"]
    start = game.pause(True)
    before = game.save()
    require(len(selected) == 1 and entities(before)[selected[0]]["def_id"] == "market", "Wrong selection")
    require((start["tick"], start["stateHash"]) == saved_state(before)[::2], "F5 checkpoint mismatch")
    game.pause(False)
    game.send("click", 599, 648)
    game.sample(lambda f: f["tick"] > start["tick"]+3, "Purchase did not advance")
    spent = game.pause(True)
    prior = _selection(game)
    require(prior.get("selected") == selected, "Selection lost before F8")
    game.send("key", "F8")
    _same_view(game, start, "No F8 rewind")
    feedback("read")
    game.screenshot("archive-rewound")
    cleared = _selection(game)
    require(cleared["frame"] > prior["frame"] and cleared["selected"] == [] and
            not any(cleared.get(k) for k in ("echo", "build", "box")), "Stale input after F8")
    require(saved_state(game.save()) == saved_state(before), "F8 changed actual world state")
    _confirm_return(game)
    _same_view(game, spent, "No return to purchase")
    feedback("return")
    restored = game.save()
    trade = check_trade(before, restored)
    source = _stored(game, "quick")
    require(source["state"] == saved_state(restored), "Quick slot did not update")
    original = _advance(game, spent["tick"])
    _load_page(game)
    game.press("archive/practice")
    game.press("archive/confirm-practice")
    _same_view(game, spent, "Wrong starting point for practice")
    game.ui(lambda f: "film/play" in f["at"] and "film/branch" not in f["at"]
            and not f.get("loadFeedback"), "No practice controls or stale receipt")
    game.screenshot("archive-practice")
    game.press("film/play")
    game.sample(lambda f: f["tick"] > original["tick"]+5 and not f["paused"], "Practice did not resume")
    branched = game.pause(True)
    game.send("key", "F5")
    saved = game.wait("No practice quicksave", lambda: _stored(game, "practice-quick"))
    require(saved["state"][::2] == (branched["tick"], branched["stateHash"]), "Practice saved a wrong tick")
    advanced = _advance(game, max(branched["tick"], original["tick"]))
    game.send("key", "F8")
    _same_view(game, branched, "Practice F8 read the main slot")
    feedback("read")
    _confirm_return(game)
    _same_view(game, advanced, "Practice undo jumped out of the branch")
    feedback("return")
    game.send("key", "F8")
    _same_view(game, branched, "Practice did not reload")
    feedback("read")
    game.send("key", "]")
    game.press("film/play")
    running = game.sample(lambda f: f["speed"] > original["speed"] and not f["paused"]
                          and f["tick"] > branched["tick"], "Could not accelerate practice")
    _return_from_practice(game, original)
    feedback("return")
    game.screenshot("archive-original")
    film = _revisit_defeat(game)
    require(_stored(game, "quick") == source and _stored(game, "practice-quick") == saved,
            "Branching rewrote the original file or returning rewrote the branch")
    return {"detail": f"market #{selected[0]}, buy 100 wood, F8 → undo → practice → revisit and play past defeat",
            "receipt": {"selection": [selected, cleared["selected"]], "before": saved_state(before),
                        "film": film, "loadFeedback": receipts,
                        "trade": trade, "quick": source, "practice": saved, "practiceUndo": advanced["tick"],
                        "speedReturn": [running["speed"], original["speed"]],
                        "original": original["tick"]}}
