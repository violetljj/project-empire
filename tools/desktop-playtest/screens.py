"""Physical clicks at non-integer DPI. No global scaling change or external input."""
import json
from receipts import commands_since, require, saved_state
from session import Session

# Physical startup, WebView and Winit raster scale, resize in battle, HUD magnification.
WINDOWS = (
    ((1600, 900), 1.25, (1024, 640), 140),
    ((1920, 810), 1.5, (1366, 768), 100),
    ((1280, 720), 1.5, (1920, 1080), 80),
)


def inspect(game, case, row):
    size, scale, resized, zoom = case
    game.launch(size=size, scale=scale)
    game.start("blackwood_pass", 1000)
    game.pause(True)
    before = game.save()
    row["buttons"] = []
    row["viewports"] = []

    def verify_viewport():
        def ready(f):
            w, h, s = f["viewport"]
            return abs(w-size[0]) <= 2 and abs(h-size[1]) <= 2 and abs(s-scale) < .01 and f["exposed"]
        proof = game.ui(ready, "Wrong physical bounds or stale raster scale")
        row["viewports"].append(proof["viewport"])

    def click(name):
        proof = game.press(name)
        x, y, enabled = proof["at"][name]
        require(enabled and 0 < x < size[0] and 0 < y < size[1], name)
        row["buttons"].append([name, x, y])

    verify_viewport()
    click("btn-game-menu")
    click("menu/settings")
    ruler = game.ui(lambda f: f["ruler"] and f["ruler"][0] == 100 and f["at"]["level/hudScale"][2])
    if zoom != 100:
        x, y = ruler["at"]["level/hudScale"][:2]
        edge = ruler["ruler"][1]//2 - 3
        game.send("click", x + (edge if zoom == 140 else -edge), y)
        game.ui(lambda f: f["ruler"] and f["ruler"][0] == zoom, "Slider missed physical endpoint")
        prefs = game.profile/"ProjectEmpire"/"player-settings.json"

        def persisted():
            try:
                return json.loads(prefs.read_text(encoding="utf8"))["hudScale"] == zoom
            except (OSError, ValueError, KeyError):
                return False
        game.wait("HUD zoom not committed", persisted)
    game.screenshot("settings")
    game.send("key", "ESC")
    click("menu/resume")
    click("hegemony-chip")
    click("ledger/explain")
    game.ui(lambda f: f["pages"]["rules"], "Victory conditions missing")
    game.screenshot("ledger")
    # Resize keeping the ledger open, reacquire the hitboxes and click its new close button.
    size = resized
    game.send("resize", *size)
    verify_viewport()
    click("ledger/close")
    game.ui(lambda f: "hegemony-ledger" not in f["at"], "Stale ledger hitbox")
    click("civ-crest-btn")
    click("book/sites")
    game.ui(lambda f: "book-facilities" in f["at"], "Missed the site filter")
    game.screenshot("atlas")
    game.send("key", "ESC")
    click("book/close")
    click("realms-chip")
    click("embassy/peace")
    game.ui(lambda f: "peace-draft" in f["at"])
    game.screenshot("peace")
    click("embassy/cancel")
    click("embassy/close")
    game.ui(lambda f: "realms-sheet" not in f["at"] and f["paused"], "Ledger stole pause")
    after = game.save()
    require(not commands_since(before, after), "A UI click also issued an order")
    require(saved_state(before) == saved_state(after), "Navigation changed the world")
    game.screenshot("field")
    game.pause(False)
    row["passed"] = True


def verify_screens(folder, report):
    rows = report["cases"] = []
    for i, case in enumerate(WINDOWS):
        child = folder / f"screen-{i}"
        child.mkdir()
        row = {"passed": False, "size": case[0], "scale": case[1], "resized": case[2],
               "hudScale": case[3], "identity": report["identity"]}
        rows.append(row)
        game = Session(child, row, "layers")
        try:
            inspect(game, case, row)
        except Exception as error:
            row["error"] = str(error)
            if game.game:
                try:
                    game.screenshot("failure")
                except (AssertionError, RuntimeError, OSError) as capture_error:
                    row["captureError"] = str(capture_error)
        finally:
            game.close()
            print("[screens]", case, row.get("error", "OK")[:220], flush=True)
    require(all(r["passed"] for r in rows), "Display cases failed")
