"""Check the game's five preview routes in the real paused settings window.

Run under job-lock --resource gpu. Records only the game's stereo mix.
Use --audit instead of --out to recheck the recorded take without an app.
"""
import argparse
from array import array
from contextlib import suppress
from datetime import datetime
import hashlib
import json
import math
from pathlib import Path
import re
import sys
import time
import wave

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools" / name) for name in ("desktop-playtest", "desktop-probe", "qa-desktop")]
from receipts import require
from session import Session

BUSES = ("voice", "music", "sfx", "ambience", "ui")
DEFAULTS = dict.fromkeys(("master", "effects", *BUSES), 1)
RATE = 48000
SECONDS = 99


def fingerprints():
    audio = ROOT / "crates/empire-client/assets/audio"
    web = ROOT / "crates/empire-hud/src/webview/web"
    files = (audio / "manifest.json", audio / "music/cues.json", web / "preferences.js", web / "soundscape.js")
    return {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in files}


def plan():
    for bus in BUSES:
        yield "reference", bus, None
    for muted in BUSES:
        yield "muted", muted, muted
        for bus in BUSES:
            if bus != muted:
                yield "sibling", bus, muted
        yield "restored", muted, None
    for parent in ("effects", "master"):
        for bus in BUSES:
            yield parent, bus, parent
    for bus in BUSES:
        yield "final", bus, None
    yield "rapid-first", "voice", None
    yield "intervening", "ui", None
    yield "rapid-second", "voice", None
    yield "half", "voice", None


def perform(game):
    report = game.report
    audio = game.folder / "mix.wav"
    prefs = game.profile / "ProjectEmpire/player-settings.json"

    def read():
        try:
            values = json.loads(prefs.read_text("utf8")) if prefs.exists() else {}
        except (ValueError, OSError):  # an atomic rewrite may still be in flight
            return None
        return {key: values.get(key, 1) for key in DEFAULTS}

    def clock():
        # 20 ms blocks, not the wall clock: the device clock drifts independently.
        return round((audio.stat().st_size - 44) / (4 * RATE), 4) if audio.exists() else -1

    def click(label):
        game.lines()
        view = game.ui(lambda frame: frame["at"].get(label, [0, 0, False])[2], "No live " + label)
        x, y = view["at"][label][:2]
        event = dict(button=label, x=x, y=y, clock=clock(), stamp=time.time())
        game.send("click", x, y)
        report["buttons"].append(event)
        return event

    def set_level(name, value, toggle=True):
        event = click(("mute/" if toggle else "level/") + name)
        event["state"] = game.wait(f"Save {name}={value}", lambda: v if (v := read()) and v[name] == value else None)
        time.sleep(.19)

    game.launch(extra_env=(
        "EMPIRE_AUDIO=1", f"EMPIRE_AUDIO_SETTINGS={game.folder / 'private-legacy.json'}",
        f"EMPIRE_MIX_CAPTURE={audio}", f"EMPIRE_MIX_SECONDS={SECONDS}",
        "RUST_LOG=info,empire_client::hud=debug,wgpu=warn,naga=warn,empire_audio::playback=trace",
    ))
    game.start("market_street", 813)
    for control in ("btn-game-menu", "menu/settings", "menu/tab-sound"):
        game.press(control)
    game.ui(lambda f: all(f["at"].get("preview/" + bus, [0, 0, False])[2] for bus in BUSES), "No preview buttons")
    game.wait("No game mix", lambda: clock() > .1)
    game.screenshot("initial")
    require(read() == DEFAULTS, "Not a fresh settings profile")
    previous = off = None
    for step, bus, muted in plan():
        if off != muted:
            if off:
                set_level(off, 1)
            if muted:
                set_level(muted, 0)
            off = muted
        if previous == bus:
            click("preview/" + bus)  # clicking the active row once just stops its solo
            time.sleep(.18)
        if step == "half":
            set_level("voice", .5, toggle=False)
            set_level("voice", 0)
            set_level("voice", .5)
        previous = bus
        event = click("preview/" + bus)
        event.update(step=step, bus=bus, muted=muted, state=read())
        report["events"].append(event)
        if step in ("muted", "rapid-first", "rapid-second", "half") or (step in ("effects", "master") and bus in ("voice", "music")):
            time.sleep(.24)
            game.screenshot(step + "-" + bus)
        duration = {"music": 1.25, "ambience": 1.22, "voice": 1.18}.get(bus, .96)
        time.sleep(max(0, event["clock"] + duration - clock()))
        event["until"] = clock()
        require(event["until"] < SECONDS - .5, "Device tap ended before the last operation")
    click("preview/voice")
    click("reset")
    game.wait("Restore audio defaults", lambda: read() == DEFAULTS)
    game.screenshot("reset")
    game.wait("Incomplete output capture", lambda: any("EMPIRE_MIX_END " in line for line in game.lines()),
              timeout=SECONDS - clock() + 6)


def capture(folder):
    folder.mkdir(parents=True, exist_ok=False)
    report = dict(inputs=fingerprints(), buttons=[], events=[])
    game = Session(folder, report, "settings")
    try:
        perform(game)
    except Exception:
        if game.game:
            with suppress(Exception):
                game.screenshot("failure")
        raise
    finally:
        try:
            game.close()
        finally:
            log = report.get("logs", {}).get("settings")
            if log:
                lines = Path(log).read_text("utf8", errors="replace").splitlines()
                report["trace"] = [line for line in lines if "EMPIRE_MIX_" in line or "voice started " in line]
            report["inputsAfter"] = fingerprints()
            (folder / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), "utf8")


def check_event(take, event, calls):
    step, bus, off = (event[key] for key in ("step", "bus", "muted"))
    silent = off in (bus, "master") or (off == "effects" and bus != "music")
    state = DEFAULTS.copy()
    if off:
        state[off] = 0
    if step == "half":
        state["voice"] = .5
    ok = state == event["state"]
    # Discard the outgoing solo's release and one buffer on the next edge.
    start, end = event["clock"] + .105, event["until"] - .06
    require(end > start + .5, "Incomplete recording window")
    take.setpos(int(start * RATE))
    samples = array("h", take.readframes(int((end - start) * RATE)))
    if sys.byteorder != "little":
        samples.byteswap()
    peak = max(map(abs, samples)) / 32768
    rms = math.sqrt(sum(v * v for v in samples) / len(samples)) / 32768
    ok = ok and (peak < .0001 if silent else peak > .00075)
    # Music and ambience are persistent streams, the other three are exact
    # single shots. Correlate dispatch in wall time, never the device clock.
    nearby = [call for call in calls if -.02 < call["stamp"] - event["stamp"] < .44]
    cues = [call for call in nearby if call["event"].startswith("ui.preview.") or call["event"] == "ui.click"]
    if bus in ("voice", "sfx", "ui"):
        ok = (ok and len(cues) == 1 and cues[0]["event"] == "ui.preview." + bus
              and cues[0]["bus"] == bus and (cues[0]["gain"] == 0) == silent)
    else:
        ok = ok and not cues
    return dict(step=step, bus=bus, muted=off, expectedSilent=silent, beginSec=round(start, 4), endSec=round(end, 4),
                peak=round(peak, 7), rms=round(rms, 7), cues=cues, ok=ok)


def audit(folder):
    report = json.loads((folder / "report.json").read_text("utf8"))
    require(report["inputsAfter"] == report["inputs"], "Test inputs changed during capture")
    require([(e["step"], e["bus"], e["muted"]) for e in report["events"]] == list(plan()), "Missing or reordered preview")
    endings = [line for line in report["trace"] if line.startswith("EMPIRE_MIX_END ")]
    require(len(endings) == 1 and "clippedSamples=0 complete=true segment=0" in endings[0], "Clipped or interrupted mix")
    calls = []
    for line in report["trace"]:
        if "voice started " in line:
            data = dict(re.findall(r"(\w+)=([^ ]+)", line))
            stamp = datetime.fromisoformat(line.split()[0].replace("Z", "+00:00")).timestamp()
            calls.append(dict(stamp=stamp, event=data["event"], bus=data["bus"], gain=float(data["gain"])))
    with wave.open(str(folder / "mix.wav"), "rb") as take:
        require((take.getframerate(), take.getnchannels(), take.getsampwidth()) == (RATE, 2, 2), "Expected stereo PCM16")
        require(take.getnframes() == SECONDS * RATE, "Wrong mix duration")
        cases = [check_event(take, event, calls) for event in report["events"]]
    first, _, second, half = cases[-4:]
    delay = second["beginSec"] - first["beginSec"]
    ratio = half["peak"] / first["peak"] if first["peak"] else None
    matched = first["peak"] > 0 and math.isclose(second["peak"], first["peak"], rel_tol=.03)
    passed = sum(case["ok"] for case in cases)
    ok = passed == len(cases) and 0 < delay < 4.4 and matched and ratio is not None and .48 < ratio < .52
    return dict(exeSha256=report["binarySha256"], passed=passed, total=len(cases), ok=ok, cases=cases,
                switchSeconds=round(delay, 4), repeatedPeak=matched, halfPeakRatio=ratio)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--out", type=Path, help="Create a new directory and run the native trial")
    mode.add_argument("--audit", type=Path, help="Read only: replay checks from report.json and mix.wav")
    args = parser.parse_args()
    folder = (args.out or args.audit).resolve()
    if args.out:
        capture(folder)
    result = audit(folder)
    if args.out:
        (folder / "channels.json").write_text(json.dumps(result, indent=2), "utf8")
    for case in result["cases"]:
        if not case["ok"]:
            print("FAIL", case)
    print(f'{result["passed"]}/{result["total"]}, voice {result["switchSeconds"]}s apart, '
          f'matched={result["repeatedPeak"]}, half={result["halfPeakRatio"]} · {folder}')
    require(result["ok"], "Preview audit failed")


if __name__ == "__main__":
    main()
