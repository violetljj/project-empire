"""N01, M07, R07: persist settings on a private profile, then relaunch the same build."""
import json
import re
import statistics
import time
from receipts import require


def frame_windows(log):
    rows=[]
    for line in log.splitlines():
        if line.startswith("EMPIRE_FRAME_US "):
            stamp=re.search(r"end_unix_us=(\d+)",line)
            intervals=re.search(r"intervals=(\[.*?\])",line)
            if stamp and intervals:
                rows.append((int(stamp[1]),json.loads(intervals[1])))
    return rows


def settings(game):
    game.launch()
    game.start("market_street",813)
    prefs=game.profile/"ProjectEmpire"/"player-settings.json"
    def persisted(test):
        def read():
            try:
                data=json.loads(prefs.read_text(encoding="utf8"))
            except (OSError,ValueError):
                return
            return data if test(data) else None
        return game.wait("Player settings not persisted", read)

    game.press("btn-game-menu")
    game.press("menu/help")
    game.ui(lambda f:"hotkey-help" in f["at"], "No help sheet")
    game.press("help-book")
    game.ui(lambda f:"help-lexicon" in f["at"], "No glossary")
    game.screenshot("glossary")
    game.send("key","ESC")
    game.ui(lambda f:"hotkey-help" in f["at"] and "help-lexicon" not in f["at"],"Escape closed both help pages")
    game.send("key","ESC")
    game.ui(lambda f:f["pages"]["pause"]=="main" and "hotkey-help" not in f["at"],"Escape punched through help")
    game.press("menu/settings")
    game.press("menu/diagnostics")
    game.ui(lambda f:f["support"] and all(f["support"].values()), "Missing safe diagnosis evidence")
    game.screenshot("diagnostics")
    game.send("key","ESC")
    game.ui(lambda f:f["pages"]["pause"]=="settings","Diagnostics did not return to settings")
    game.press("frameLimit/30")
    game.press("level/hudScale")
    game.ui(lambda f:"menu/tab-camera" in f["at"])
    game.press("menu/tab-camera")
    game.press("toggle/highContrast")
    game.press("toggle/edgePan")
    game.press("toggle/reducedEffects")
    game.press("level/cameraSpeed")
    game.screenshot("settings-camera")
    game.press("menu/tab-sound")
    game.press("mute/ambience")
    game.press("mute/voice")
    game.press("level/ui")
    game.screenshot("settings-mix")
    game.press("menu/tab-keys")
    game.press("key/pause")
    game.press("spare/KeyK")
    game.ui(lambda f:f.get("key")=="K","Pause rebind not acknowledged in the menu")
    game.screenshot("settings-keys")
    changed=persisted(lambda p:p["shortcuts"]["pause"]=="KeyK")
    target={"frameLimit":30, "hudScale":110, "cameraSpeed":125, "edgePan":False, "highContrast":True,
            "reducedEffects":True,"voice":0,"ambience":0,"ui":.5,"effects":1,"sfx":1,"music":1}
    require(all(changed.get(k)==v for k,v in target.items()),f"Unexpected settings: {changed}")
    game.send("key","ESC")
    game.press("menu/resume")
    game.sample(lambda f:not f["paused"] and f["tick"]>0,"Did not leave the menu")
    game.close()
    game.launch(second=True)
    game.start("market_street",813)
    game.send("key","K")
    stopped=game.sample(lambda f:f["paused"],"New pause key did not survive restart")
    game.send("key","P")
    unchanged=game.sample(lambda f:f["paused"],"Old key still active")
    require(stopped["tick"]==unchanged["tick"], "Pause did not freeze the simulation")
    game.send("key","K")
    live=game.sample(lambda f:not f["paused"],"Pause key did not resume")
    began=time.time_ns()//1000
    last=game.sample(lambda f:f["tick"]>=live["tick"]+65,"Capped graphics blocked simulation",timeout=8)
    windows=frame_windows((game.run/"game.log").read_text(encoding="utf8",errors="replace"))
    intervals=[t for end,values in windows if end-sum(values)>=began for t in values]
    require(len(intervals)>20,f"No full frame sample after resume: {len(intervals)}")
    fps=round(1e6/statistics.median(intervals),2)
    require(fps<=31.5,f"30 FPS cap not applied after restart: {fps}")
    game.press("btn-game-menu")
    game.press("menu/settings")
    for tab in ("display","keys","sound","camera"):
        game.press("menu/tab-"+tab)
        game.press("reset")
        time.sleep(.2)
    clean=persisted(lambda p:p["shortcuts"]["pause"]=="KeyP" and p["cameraSpeed"]==100)
    for k,v in dict(frameLimit=0,edgePan=True,hudScale=100,ui=1,ambience=1,voice=1,highContrast=False,
                    reducedEffects=False).items():
        require(clean.get(k)==v,f"Default {k} not restored: {clean}")
    game.press("menu/back")
    game.press("menu/resume")
    return dict(detail=f"restart, K paused, 30 FPS cap: median {fps} FPS, restored",
                receipt=dict(settings=changed, intervals=len(intervals), medianFps=fps, liveTicks=last["tick"]-live["tick"]))
