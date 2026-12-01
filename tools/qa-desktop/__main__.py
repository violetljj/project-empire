"""Run the ten desktop picture checks. All commands address their own background window."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import statistics
import subprocess
import sys
import threading
import time
from uuid import uuid4

sys.dont_write_bytecode = True
from case import FREEZE_AT, HERE, MAX_DIFF, PRESENT_WINDOWS, PROBE, SIZES, WARMUP_SECONDS, foreground_coverage, run_scene

SCENES = ("opening", "economy", "battle", "town", "fog")
OUT = HERE / "out"
BUDGET_SECONDS = 120


def write_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf8")


def retire(previous):
    # Only the last *published* batch is eligible. Leave in-progress batches,
    # junctions and directories containing extra user files completely alone.
    if not isinstance(previous, str) or not re.fullmatch(r"[0-9a-f]{32}", previous):
        return
    directory = OUT / previous
    if not directory.is_dir() or directory.resolve() != OUT.resolve() / previous:
        return
    known = {"report.json", "overview.png"} | {
        f"{scene}.log" for scene in SCENES
    } | {f"{scene}-{w}x{h}.png" for scene in SCENES for w, h in SIZES}
    files = list(directory.iterdir())
    if any(not p.is_file() or p.name not in known or p.resolve() != directory.resolve() / p.name
           for p in files):
        return
    try:
        completed = json.loads((directory / "report.json").read_text(encoding="utf8"))
    except (OSError, ValueError):
        return
    if completed.get("artifactsDirectory") == previous and "seconds" in completed:
        for path in files:
            path.unlink()
        directory.rmdir()


def publish(folder, report):
    # Every latest report also names its immutable run directory, including the
    # matching image. Readers can continue to use that pair while another QA runs.
    import msvcrt
    with (OUT / ".publish.lock").open("a+b") as lock:
        lock.seek(0)
        msvcrt.locking(lock.fileno(), msvcrt.LK_LOCK, 1)
        try:
            try:
                previous = json.loads((OUT / "report.json").read_text(encoding="utf8")).get("artifactsDirectory")
            except (OSError, ValueError):
                previous = None
            for name in ("overview.png", "report.json"):
                source = folder / name
                if source.is_file():
                    pending = OUT / f".{folder.name}-{name}"
                    shutil.copyfile(source, pending)
                    os.replace(pending, OUT / name)
                elif name == "overview.png":
                    (OUT / name).unlink(missing_ok=True)
            if previous != folder.name:
                retire(previous)
        finally:
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)
    print(json.dumps({"ok": report["passed"], "seconds": report["seconds"],
                      "passed": report["summary"]["passed"], "total": report["summary"]["total"],
                      "report": str(folder / "report.json"), "overview": str(folder / "overview.png")},
                     separators=(",", ":")), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--min-fps", type=float, default=60, help="minimum FPS for each viewport (default 60)")
    parser.add_argument("--exe", type=Path, help="use a particular compiled debug empire-client.exe")
    args = parser.parse_args()
    if os.name != "nt":
        parser.error("desktop QA requires Windows")
    if not math.isfinite(args.min_fps) or args.min_fps <= 0:
        parser.error("--min-fps must be a finite positive number")
    sys.path.insert(0, str(PROBE))
    import win32
    from runtime import RUNS, primary_checkout, release_binaries, stage

    start = time.monotonic()
    folder = OUT / uuid4().hex
    folder.mkdir(parents=True)
    env = {k: v for k, v in os.environ.items() if not k.startswith("EMPIRE_") or k == "EMPIRE_PROBE_EXE"}
    source = (args.exe or Path(env.get("EMPIRE_PROBE_EXE", primary_checkout() / "target/debug/empire-client.exe"))).resolve()
    snapshot = RUNS / ("qa-input-" + folder.name)
    snapshot.mkdir(parents=True)
    report = {"passed": False, "artifactsDirectory": folder.name, "freezeAt": FREEZE_AT, "ai": "off",
              "performanceSampling": {"warmupSeconds": WARMUP_SECONDS, "consecutivePresentWindows": PRESENT_WINDOWS},
              "limits": {"minimumFps": args.min_fps, "maximumDifferenceExclusive": MAX_DIFF,
                         "budgetSeconds": BUDGET_SECONDS}, "sessions": []}
    foreground = []
    stop = threading.Event()
    def observe_foreground():
        while not stop.is_set():
            foreground.append(win32.foreground())
            stop.wait(.008)
    watcher = threading.Thread(target=observe_foreground)
    watcher.start()
    try:
        stage_error = None
        report["executableSource"] = str(source)
        try:
            if not source.is_file():
                raise FileNotFoundError(f"Build the debug empire-client first: {source}")
            stage(source, snapshot)
            files = {}
            for file in snapshot.iterdir():
                with file.open("rb") as stream:
                    digest = hashlib.sha256()
                    for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                        digest.update(chunk)
                files[file.name] = digest.hexdigest()
            report["runtimeFilesSha256"] = files
            report["binarySha256"] = files["empire-client.exe"]
            env["EMPIRE_PROBE_EXE"] = str(snapshot / "empire-client.exe")
        except (OSError, ValueError, RuntimeError) as exc:
            stage_error = str(exc)
        for scene in SCENES:
            # On a stalled machine, record all remaining combinations as unmeasured.
            if stage_error or time.monotonic() - start >= BUDGET_SECONDS:
                session = {"scene": scene, "probe": [], "checks": [
                    {"scene": scene, "size": list(size), "passed": False, "failures": [stage_error or "time budget exhausted"]}
                    for size in SIZES]}
            else:
                try:
                    session = run_scene(scene, folder, env, args.min_fps, foreground, start + BUDGET_SECONDS)
                except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired) as exc:
                    session = {"scene": scene, "probe": [], "checks": [
                        {"scene": scene, "size": list(size), "passed": False, "failures": [str(exc)]}
                        for size in SIZES]}
            report["sessions"].append(session)
            print(f"{scene}: " + ", ".join("PASS" if r["passed"] else "FAIL " + " / ".join(r["failures"])
                                          for r in session["checks"]), flush=True)
    finally:
        stop.set()
        watcher.join()
        try:
            release_binaries(snapshot)
            snapshot.rmdir()
        except OSError as exc:
            report["runtimeCleanupError"] = str(exc)
    rows = [row for s in report["sessions"] for row in s["checks"]]
    report["foregroundObservation"] = foreground_coverage(foreground)
    rates = [r["performance"]["fps"] for r in rows if "performance" in r]
    report["summary"] = {"passed": sum(r["passed"] for r in rows), "total": len(rows),
                         "minFps": min(rates, default=None), "meanCaseFps": statistics.fmean(rates) if rates else None}
    log = folder / "report.json"
    write_json(log, report)
    try:
        subprocess.run(["powershell.exe", "-NoLogo", "-NoProfile", "-NonInteractive",
                        "-ExecutionPolicy", "RemoteSigned", "-File", str(HERE / "overview.ps1"), str(log)],
                       check=True, capture_output=True, encoding="utf8", errors="replace",
                       creationflags=subprocess.CREATE_NO_WINDOW, timeout=15)
    except (OSError, subprocess.SubprocessError) as exc:
        report["montageError"] = str(getattr(exc, "stderr", None) or exc)
    report["seconds"] = round(time.monotonic() - start, 3)
    report["overBudget"] = report["seconds"] >= BUDGET_SECONDS
    report["passed"] = (all(r["passed"] for r in rows) and not report["overBudget"]
                        and "montageError" not in report and "runtimeCleanupError" not in report)
    write_json(log, report)
    publish(folder, report)
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
