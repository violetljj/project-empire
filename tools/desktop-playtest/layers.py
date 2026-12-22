"""A real background duel, not a scripted WebView: nested field UI and pacing."""
import statistics
import time

from preferences import frame_windows
from receipts import commands_since, require, saved_state


def exercise(game):
    game.launch()
    game.start("blackwood_pass", 1000)
    game.pause(True)
    start = game.save()
    history = []

    def visible(label, *yes, no=(), check=lambda f: True):
        def match(f):
            if not (f["paused"] and all(k in f["at"] for k in yes) and check(f)):
                return False
            return not any(k in f["at"] for k in no)
        frame = game.ui(match, label)
        history.append(dict(page=label, **frame["pages"]))
        return frame

    def escape():
        game.lines()
        game.send("key", "ESC")

    # Start from a manual pause. Nothing in this entire sequence may
    # resume the simulation for a tick, dismiss the layers below or send terms.
    game.send("key", "T")
    visible("T opens research", "tech-index")
    game.press("book/sites")
    visible("Facility filter", "tech-index", "book-facilities")
    game.screenshot("layers-filter")
    escape()
    visible("Escape folded filter only", "tech-index", no=("book-facilities", "game-menu"))
    escape()
    visible("Escape left atlas", "civ-crest-btn", no=("tech-index", "game-menu"))
    game.press("civ-crest-btn")
    game.press("book/close")
    game.press("hegemony-chip")
    game.press("ledger/explain")
    visible("Victory rules", "hegemony-ledger", check=lambda f:f["pages"]["rules"])
    escape()
    visible("Fold rules first", "hegemony-ledger", no=("game-menu",), check=lambda f:not f["pages"]["rules"])
    game.press("ledger/close")
    game.press("realms-chip")
    game.press("embassy/peace")
    visible("Read terms", "realms-sheet", "peace-draft", "embassy/cancel")
    game.screenshot("layers-proposal")
    escape()
    visible("Escape cancels draft", "realms-sheet", "embassy/peace", no=("game-menu","peace-draft"))
    game.press("embassy/peace")
    game.press("embassy/cancel")
    visible("Pointer cancels draft", "realms-sheet", "embassy/peace", no=("peace-draft",))
    escape()
    visible("Close foreign affairs", "realms-chip", no=("game-menu","realms-sheet"))
    escape()
    visible("Escape opens local menu", "menu/resume", check=lambda f: f["pages"]["focus"]=="resume")
    game.press("menu/ask-surrender")
    visible("Safe default on resign", "menu/back", check=lambda f:f["pages"]["focus"]=="back")
    escape()
    visible("Resign cancelled", "menu/resume", check=lambda f:f["pages"]["focus"]=="ask-surrender")
    game.press("menu/ask-quit")
    game.press("menu/back")
    visible("Quit cancelled", "menu/resume", check=lambda f:f["pages"]["focus"]=="ask-quit")
    game.press("menu/help")
    game.press("help-book")
    escape()
    visible("Glossary returns to help", "hotkey-help", no=("help-lexicon",))
    escape()
    visible("Help returns focus", "menu/help", no=("hotkey-help",), check=lambda f:f["pages"]["focus"]=="help")
    game.press("menu/settings")
    game.press("frameLimit/30")
    game.press("toggle/powerSaver")
    game.press("menu/back")
    game.press("menu/resume")
    visible("Preserve manual pause", "btn-game-menu", no=("game-menu",))
    end = game.save()
    require(saved_state(start) == saved_state(end) and not commands_since(start, end),
            "Cancelling a layer moved the game world or sent a command")
    game.pause(False)

    def measure(active):
        # Private activation edge consumed only by this run's probe window.
        # Does not switch the user's foreground, keyboard or system cursor.
        game.send("_message", 0x001C, int(active), -1)
        game.sample(lambda f:f["active"] is active, "Missing activation edge", frame=True)
        if not active:
            game.send("key", "P")  # a stale pause key must not interrupt play
        live = game.sample(lambda f:not f["paused"], "Unexpected pause")
        begin = time.time_ns() // 1000
        final = game.sample(lambda f:f["tick"] >= live["tick"] + 80, "Progression stalled", timeout=10)
        stop = time.time_ns() // 1000
        windows = frame_windows((game.run / "game.log").read_text(encoding="utf8", errors="replace"))
        intervals = [us for t, batch in windows if t-sum(batch) >= begin and t <= stop for us in batch]
        require(len(intervals) >= 20, "Not enough full frame intervals after mode switch")
        fps = round(1e6 / statistics.median(intervals), 2)
        span = stop - begin
        rate = round((final["tick"]-live["tick"])*1e6/span, 2)
        require(18 < rate < 22, f"Rendering changed tick rate: {rate}, active={active}")
        require(fps <= (31.5 if active else 16.5), f"Cap not applied: {fps}, active={active}")
        return dict(medianFps=fps, tps=rate, spanUs=span, frames=len(intervals), end=final["tick"])

    saver = measure(False)
    foreground = measure(True)
    require(foreground["medianFps"] > saver["medianFps"]*1.25,
            f"Foreground budget did not return: {saver} → {foreground}")
    game.press("btn-game-menu")
    game.press("menu/resume")
    after = game.sample(lambda f:not f["paused"] and f["tick"] > foreground["end"], "Did not auto-resume")
    return dict(detail=f"Nested pages at tick {start['world']['tick']}, "
                       f"saver {saver['medianFps']} → {foreground['medianFps']} FPS, "
                       f"{saver['tps']} → {foreground['tps']} TPS",
                receipt=dict(history=history, paused=saved_state(start), **saver,
                             foreground=foreground, resumed=after["tick"]))
