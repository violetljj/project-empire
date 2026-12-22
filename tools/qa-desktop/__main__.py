"""Run the ten desktop picture checks. All commands address their own background window."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
import statistics
import subprocess
import sys
import threading
import time
from uuid import uuid4

sys.dont_write_bytecode = True
from case import FREEZE_AT, HERE, MAX_DIFF, PRESENT_WINDOWS, PROBE, WARMUP_SECONDS, foreground_coverage, run_scene
from provenance import capture, reconcile, sha
from selection import OUT, selection

BUDGET_SECONDS = 120


def write_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf8")


def publish(folder, report):
    # Every latest report also names its immutable run directory, including the
    # matching image. Readers can continue to use that pair while another QA runs.
    import msvcrt
    with (OUT / ".publish.lock").open("a+b") as lock:
        lock.seek(0)
        msvcrt.locking(lock.fileno(), msvcrt.LK_LOCK, 1)
        try:
            focused = report["scope"] == "focused"
            for name, alias in (("overview.png", "focused.png" if focused else "overview.png"),
                                ("report.json", "focused.json" if focused else "report.json")):
                source = folder / name
                if source.is_file():
                    pending = OUT / f".{folder.name}-{name}"
                    shutil.copyfile(source, pending)
                    os.replace(pending, OUT / alias)
                elif name == "overview.png":
                    (OUT / alias).unlink(missing_ok=True)
        finally:
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)
    print(json.dumps({"ok": report["passed"], "scope": report["scope"], "seconds": report["seconds"],
                      "passed": report["summary"]["passed"], "total": report["summary"]["total"],
                      "report": str(folder / "report.json"), "overview": str(folder / "overview.png")},
                     separators=(",", ":")), flush=True)


def montage(log, report):
    try:
        subprocess.run(["pwsh.exe", "-NoLogo", "-NoProfile", "-NonInteractive",
                        "-ExecutionPolicy", "RemoteSigned", "-File", str(HERE / "overview.ps1"), str(log)],
                       check=True, capture_output=True, encoding="utf8", errors="replace",
                       creationflags=subprocess.CREATE_NO_WINDOW, timeout=15)
    except (OSError, subprocess.SubprocessError) as exc:
        report["montageError"] = str(getattr(exc, "stderr", None) or exc)


def main():
    args, plan = selection()
    if args.plan:
        print(json.dumps({"scope": args.scope, "minimumFps": args.min_fps, "retryOf": args.retry_of,
                          "cases": [{"scene": scene, "size": size} for scene in plan for size in plan[scene]]}))
        return 0
    if os.name != "nt":
        sys.exit("desktop QA requires Windows")
    sys.path.insert(0, str(PROBE))
    import win32
    from runtime import RUNS, asset_root, primary_checkout, release_binaries, stage

    start = time.monotonic()
    folder = OUT / uuid4().hex
    folder.mkdir(parents=True)
    env = {k: v for k, v in os.environ.items() if not k.startswith("EMPIRE_") or k == "EMPIRE_PROBE_EXE"}
    primary = primary_checkout()
    source = (args.exe or Path(env.get("EMPIRE_PROBE_EXE", primary / "target/debug/empire-client.exe"))).resolve()
    assets = asset_root(primary, env)
    env["BEVY_ASSET_ROOT"] = str(assets)
    snapshot = RUNS / ("qa-input-" + folder.name)
    snapshot.mkdir(parents=True)
    report = {"schemaVersion": 2, "scope": args.scope, "retryOf": args.retry_of,
              "passed": False, "artifactsDirectory": folder.name, "freezeAt": FREEZE_AT, "ai": "off",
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
            files = {file.name: sha(file) for file in snapshot.iterdir()}
            report["runtimeFilesSha256"] = files
            report["binarySha256"] = files["empire-client.exe"]
            env["EMPIRE_PROBE_EXE"] = str(snapshot / "empire-client.exe")
        except (OSError, ValueError, RuntimeError) as exc:
            stage_error = str(exc)
        report["provenance"] = capture(assets, snapshot / "empire-client.exe")
        from provenance import identity
        report["identity"] = identity(report["provenance"], "frozen-desktop-live",
                                      {"scenes": plan, "freezeAt": FREEZE_AT, "ai": "off",
                                       "minimumFps": args.min_fps})
        for scene, sizes in plan.items():
            # On a stalled machine, record all remaining combinations as unmeasured.
            if stage_error or time.monotonic() - start >= BUDGET_SECONDS:
                session = {"scene": scene, "probe": [], "checks": [
                    {"scene": scene, "size": list(size), "passed": False, "failures": [stage_error or "time budget exhausted"]}
                    for size in sizes]}
            else:
                try:
                    session = run_scene(scene, folder, env, args.min_fps, foreground, start + BUDGET_SECONDS, sizes)
                except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired) as exc:
                    session = {"scene": scene, "probe": [], "checks": [
                        {"scene": scene, "size": list(size), "passed": False, "failures": [str(exc)]}
                        for size in sizes]}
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
    # Overlap the second inventory with overview encoding, not with FPS sampling.
    with ThreadPoolExecutor(max_workers=1) as pool:
        end = pool.submit(capture, assets, source) if not stage_error else None
        montage(log, report)
        if end:
            reconcile(report["provenance"], end.result())
    report["seconds"] = round(time.monotonic() - start, 3)
    report["finishedAt"] = datetime.now(timezone.utc).isoformat()
    report["overBudget"] = report["seconds"] >= BUDGET_SECONDS
    report["passed"] = (all(r["passed"] for r in rows) and not report["overBudget"]
                        and "montageError" not in report and "runtimeCleanupError" not in report)
    write_json(log, report)
    publish(folder, report)
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
