"""Paired Windows arena benchmark. Every run plays all games, including replay checks."""
import argparse
import ctypes
import gzip
import hashlib
import json
import math
import os
import statistics
import subprocess
import sys
import time
from ctypes import wintypes
from pathlib import Path


class Counters(ctypes.Structure):
    # PROCESS_MEMORY_COUNTERS: two DWORDs followed by eight SIZE_Ts.
    _fields_ = [("cb", wintypes.DWORD), ("faults", wintypes.DWORD),
                ("peak", ctypes.c_size_t), ("rest", ctypes.c_size_t * 7)]


def resources(process):
    # Keep the CPython Popen handle alive until both queries have completed.
    # Reopening the PID after exit would race PID reuse, especially on tiny jobs.
    handle = wintypes.HANDLE(int(process._handle))
    memory = Counters(cb=ctypes.sizeof(Counters))
    if not ctypes.windll.psapi.GetProcessMemoryInfo(handle, ctypes.byref(memory), memory.cb):
        raise ctypes.WinError()
    times = [ctypes.c_ulonglong() for _ in range(4)]
    if not ctypes.windll.kernel32.GetProcessTimes(handle, *(ctypes.byref(t) for t in times)):
        raise ctypes.WinError()
    return (times[2].value + times[3].value) / 10000, memory.peak


def digest(path):
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def completed_batch(info, totals, directory, require_finished):
    if (not totals["games"] or info["resumedGames"] or info.get("reusedGames", 0)
            or info["completedThisRun"] != totals["games"]
            or info["ticksThisRun"] != totals["totalTicks"]):
        raise ValueError(f"Not a fresh complete run in {directory}")
    result = {"workers": info["workers"], "games": totals["games"], "ticks": totals["totalTicks"]}
    if require_finished:
        if totals["timeouts"] or totals["decisiveGames"] + totals["draws"] != totals["games"]:
            raise ValueError(f"Expected natural endings, got {totals['timeouts']} timeouts in {directory}")
        result.update(decisive=totals["decisiveGames"], draws=totals["draws"], timeouts=0)
    return result


def run(exe, args, directory, require_finished=False):
    start = time.perf_counter()
    with subprocess.Popen([exe, *args, "--out", directory]) as process:
        if process.wait():
            raise RuntimeError(f"{exe} failed ({process.returncode}) in {directory}")
        wall = (time.perf_counter() - start) * 1000
        cpu, peak = resources(process)
    timing = directory / "timing.json"
    info = json.loads(timing.read_bytes())
    summary = directory / "summary.json"
    totals = json.loads(summary.read_bytes())["totals"]
    identity = completed_batch(info, totals, directory, require_finished)
    ext = ".gz" if "--compact" in args else ""
    games = directory / ("games.json" + ext)
    journal = directory / ("checkpoint.jsonl" + ext)
    identity.update(gamesSha256=digest(games), summarySha256=digest(summary))
    metrics = {"wallMs": wall, "cpuMs": cpu, "peakWorkingSetBytes": peak,
               "reportBytes": sum(f.stat().st_size for f in (timing, games, journal, summary))}
    return identity, metrics


def positive(value):
    n = float(value)
    if not math.isfinite(n) or n <= 0:
        raise argparse.ArgumentTypeError("expected a finite positive ratio")
    return n


def budgets(table, speedup, options):
    checks = {}
    if options.min_speedup is not None:
        checks["wallSpeedup"] = {"min": options.min_speedup, "actual": speedup,
                                 "pass": speedup >= options.min_speedup}
    if options.max_seconds is not None:
        seconds = table["wallMs"]["after"] / 1000
        checks["wallSeconds"] = {"max": options.max_seconds, "actual": seconds,
                                 "pass": seconds <= options.max_seconds}
    for key, limit in [("cpuMs", options.max_cpu), ("peakWorkingSetBytes", options.max_memory),
                       ("reportBytes", options.max_bytes)]:
        if limit is None:
            continue
        before, after = table[key]["before"], table[key]["after"]
        # Windows process CPU can be below clock resolution on very short runs.
        # Neither a zero numerator nor a zero baseline is evidence of savings.
        ratio = after / before if before and after else None
        checks[key] = {"maxRatio": limit, "actual": ratio, "pass": ratio is not None and ratio <= limit}
    return checks


def exclusive_lease():
    lease = json.loads(os.environ.get("EMPIRE_JOB_LOCK_LEASE", "null"))
    if not isinstance(lease, dict) or lease.get("exclusive") is not True:
        raise ValueError("use pnpm sim:bench for an exclusive job queue lease")
    return lease


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--before", required=True, type=Path)
    parser.add_argument("--after", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path, help="New output directory")
    parser.add_argument("--rounds", type=int, default=3)
    parser.add_argument("--workers", type=int, choices=range(1, 9), default=2)
    parser.add_argument("--compact-after", action="store_true")
    parser.add_argument("--min-speedup", type=positive, help="Minimum wall speedup, e.g. 1.2")
    parser.add_argument("--max-seconds", type=positive, help="Maximum median after wall time, including launch and output")
    parser.add_argument("--require-finished", action="store_true", help="Reject any run containing a timeout")
    parser.add_argument("--max-cpu", type=positive, help="Maximum CPU time relative to baseline (0.5 = half)")
    parser.add_argument("--max-memory", type=positive, help="Maximum peak working set relative to baseline")
    parser.add_argument("--max-bytes", type=positive, help="Maximum report bytes relative to baseline")
    parser.add_argument("arena", nargs=argparse.REMAINDER, help="-- followed by common arena flags")
    options = parser.parse_args()
    if sys.platform != "win32" or sys.implementation.name != "cpython" or sys.version_info < (3, 11):
        parser.error("requires CPython 3.11+ on Windows")
    try:
        lease = exclusive_lease()
    except ValueError as error:
        parser.error(str(error))
    if options.rounds < 1:
        parser.error("--rounds must be positive")
    args = options.arena
    if args[:1] == ["--"]:
        args = args[1:]
    reserved = {"--out", "--workers", "--resume", "--extend-from", "--reuse-from", "--encounters",
                "--profile", "--compare", "--help", "-h"}
    if any(arg.partition("=")[0] in reserved for arg in args):
        parser.error("pass --workers and --out to the benchmark; only fresh, unprofiled games can be measured")
    args = ["--workers", str(options.workers), *args]
    after = args + (["--compact"] if options.compact_after and "--compact" not in args else [])
    group = {"before": (options.before.resolve(strict=True), args),
             "after": (options.after.resolve(strict=True), after)}
    for exe, _ in group.values():
        if exe.suffix.lower() != ".exe" or not exe.is_file():
            parser.error(f"expected an arena executable: {exe}")
    options.out.mkdir(parents=True, exist_ok=False)
    samples = {side: [] for side in group}
    builds = {side: {"sha256": digest(exe), "args": flags} for side, (exe, flags) in group.items()}
    reference = None
    for n in range(options.rounds):
        for side in (group if n % 2 == 0 else reversed(group)):
            exe, flags = group[side]
            directory = options.out / f"{side}-{n + 1}"
            if digest(exe) != builds[side]["sha256"]:
                raise RuntimeError(f"Executable changed: {exe}")
            identity, metrics = run(exe, flags, directory, options.require_finished)
            if reference is None:
                reference = identity
            elif reference != identity:
                raise RuntimeError(f"Unpaired results or worker count. Inspect: pnpm sim:diff "
                                   f'"{options.out / "before-1"}" "{directory}"')
            samples[side].append(metrics)

    table = {}
    for key in samples["before"][0]:
        a, b = [statistics.median(row[key] for row in rows) for rows in samples.values()]
        table[key] = {"before": a, "after": b, "changePercent": 100 * (b / a - 1) if a else None}
        print(f"{key:22} {a:14.2f} -> {b:14.2f}   " + (f"{100 * (b / a - 1):+.2f}%" if a else "n/a"))
    speedup = table["wallMs"]["before"] / table["wallMs"]["after"]
    checks = budgets(table, speedup, options)
    report = {"paired": reference, "builds": builds, "samples": samples, "budgets": checks,
              "queueMs": lease.get("waitMs"), "requireFinished": options.require_finished,
              "medians": table, "wallSpeedup": speedup}
    (options.out / "bench.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")
    print(f"Wall speedup: {speedup:.2f}x. Matched games + summaries: {options.out / 'bench.json'}")
    for metric, check in checks.items():
        print(f"{'PASS' if check['pass'] else 'FAIL'} {metric}: {check}")
    if any(not check["pass"] for check in checks.values()):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
