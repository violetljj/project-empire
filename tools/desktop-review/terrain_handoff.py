"""Inject real skipped draws before handoff and during the first surface bake.

Use a current debug client via job-lock's gpu lane; no release hooks.
node tools/job-lock/cli.mjs run --resource gpu --name terrain-retry -- python tools/desktop-review/terrain_handoff.py --out tmp/terrain-retry
"""
import argparse
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools" / "desktop-playtest")]
from receipts import require
from session import DIRECT, Session

TRACE = ("RUST_LOG=info,wgpu=warn,naga=warn,empire_client::hud=debug,"
         "empire_render::grove=debug,empire_render::grove::receipt=trace")
RECEIPT = re.compile(r"EMPIRE_DRAW_RECEIPT phase=(\S+) issued=(\d+) expected=(\d+)")
FAULT = re.compile(r"EMPIRE_TEST_SKIP_GROUND phase=(\S+) bake=(true|false)")
CAMERA = ("EMPIRE_LAB_ZOOM=17", "EMPIRE_LAB_FOCUS=23,20")
CASES = {
    "normal": ("border", "high", CAMERA, False),
    "high": ("border", "high", CAMERA, True),
    "low": ("border", "low", CAMERA, True),
    "direct": ("border", "high", CAMERA + ("EMPIRE_GROVE=0",), True),
    "street": ("street_story", "high", (), True),
}


def checks(log, case, injection):
    # A concurrent stderr trace must not split the long timing array.
    batches = re.findall(r"^EMPIRE_FRAME_US end_unix_us=\d+ intervals=(\[.*?\])$", log, re.M)
    require(batches and len(batches) == log.count("EMPIRE_FRAME_US "), "Spliced timing log")
    counts = [len(json.loads(batch)) for batch in batches]
    before, separator, _ = log.partition("Battlefield handoff after ")
    require(separator and "timed out;" not in log, "No real render handoff")
    require("HUD did not acknowledge" not in log and "panicked" not in log, "Handoff failed")
    faults = []
    for fault in FAULT.finditer(log):
        phase = fault[1]
        draws = [(int(got), int(needed)) for kind, got, needed in RECEIPT.findall(log[fault.end():])
                 if kind == phase]
        bake = fault[2] == "true"
        faults.append(dict(phase=phase.split("::")[-1], bake=bake, attempts=draws[:3]))
        require(draws and draws[0][0] < draws[0][1], "Skip was counted as a complete draw")
        require(len(draws) > 1 and draws[1][0] == draws[1][1] > 0, "No successful retry")
        if not bake:
            ready = [int(got) == int(needed) > 0 for kind, got, needed
                     in RECEIPT.findall(before[fault.end():]) if phase == kind]
            require(len(ready) >= 3 and ready[-2:] == [True, True], "Handoff before two real draws")
    require(sum(not f["bake"] for f in faults) == int(injection), "Direct draw gate not exercised")
    if case == "high":
        require({f["phase"] for f in faults if f["bake"]} == {"Opaque3d", "AlphaMask3dPrepass"},
                "Both caches must retry")
    if case == "direct":
        require(not any(f["bake"] for f in faults), "Disabled surface cache still running")
    reuse = {kind: [(int(h), int(m)) for h, m in re.findall(
        rf"{kind}: (?:trees=\d+ )?reuse=(\d+) raster=(\d+)", log)] for kind in ("ground", "grove")}
    if case in ("normal", "high"):
        for kind, samples in reuse.items():
            require(any(h > 0 and m >= 1 + int(injection) for h, m in samples),
                    f"No reuse after {kind} capture: {samples}")
    # Cached crowns switch from the leaf vertex shader to a fullscreen triangle.
    # Keep the validation result visible separately from successful draw receipts.
    warnings = sum("without the @invariant" in line and "pipeline with Equal" in line
                   for line in log.splitlines())
    return dict(faults=faults, reuse=reuse, frameBatches=counts, depthWarnings=warnings)


def run(folder, case, report):
    scene, grade, setup, inject = CASES[case]
    game = Session(folder, report, scene)
    env = (TRACE, f"EMPIRE_GRAPHICS={grade}", f"EMPIRE_TEST_SKIP_GROUND={int(inject)}",
           "EMPIRE_PIPELINE_PROBE=1", "EMPIRE_PROBE_FPS=1", "EMPIRE_FRAME_US=1", *setup)
    report.update(case=case, env=env)
    try:
        game.launch(extra_env=env)
        first = game.start(DIRECT[scene], 1000)
        # Surface stats are emitted every 600 static frames. Wait for an
        # actual reuse report, not a wall clock, on the cache test pair.
        for step, stage in ((2, "early"), (8, "settled")):
            sample = game.sample(lambda f: f["tick"] >= first["tick"] + step, "Simulation stuck")
            game.battlefield(sample, stage)
        if case in ("normal", "high"):
            def reused():
                log = (game.run / "game.log").read_text(encoding="utf8", errors="replace")
                return all(re.search(rf"{kind}: (?:trees=\d+ )?reuse=[1-9]", log)
                           for kind in ("ground", "grove"))
            game.wait("Static surface never reused", reused, timeout=20)
            game.battlefield(game.sample(lambda f: not f["paused"], "Simulation stuck"), "reuse")
        game.send("key", "RIGHT", 430)
        game.battlefield(game.sample(lambda f: not f["paused"], "No pan"), "pan")
    finally:
        game.close()
    log = (game.run / "game.log").read_text(encoding="utf8", errors="replace")
    report.update(checks(log, case, inject))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--cases", nargs="+", choices=CASES, default=list(CASES))
    args = parser.parse_args()
    DIRECT.setdefault("street_story", "street_story")
    binary = None
    for case in args.cases:
        folder = (args.out / case).resolve()
        folder.mkdir(parents=True, exist_ok=False)
        report = {}
        try:
            run(folder, case, report)
            binary = binary or report["binarySha256"]
            require(binary == report["binarySha256"], "Executable changed between tests")
            print(case, report["faults"], report["reuse"], f"depthWarnings={report['depthWarnings']}",
                  [(v["tick"], v["lit"], v["detailedTiles"]) for v in report["fieldViews"]], flush=True)
        finally:
            (folder / "report.json").write_text(json.dumps(report, indent=2), encoding="utf8")


if __name__ == "__main__":
    main()
