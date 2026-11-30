"""Run a Windows benchmark and record machine-wide CPU load and available RAM."""
import ctypes
from ctypes import wintypes
import json
from pathlib import Path
import subprocess
import sys
import time


class MemoryStatus(ctypes.Structure):
    _fields_ = [("length", wintypes.DWORD), ("load", wintypes.DWORD)] + [
        (name, ctypes.c_ulonglong)
        for name in ("total", "available", "pageTotal", "pageAvailable", "virtualTotal",
                     "virtualAvailable", "extended")
    ]


kernel = ctypes.WinDLL("kernel32", use_last_error=True)


def counters():
    fields = [wintypes.FILETIME() for _ in range(3)]
    if not kernel.GetSystemTimes(*(ctypes.byref(field) for field in fields)):
        raise ctypes.WinError(ctypes.get_last_error())
    return [field.dwHighDateTime << 32 | field.dwLowDateTime for field in fields]


def available():
    status = MemoryStatus()
    status.length = ctypes.sizeof(status)
    if not kernel.GlobalMemoryStatusEx(ctypes.byref(status)):
        raise ctypes.WinError(ctypes.get_last_error())
    return status.available / (1024 * 1024)


def main():
    folder = Path(sys.argv[1])
    started = time.monotonic()
    previous = counters()
    samples = []
    with subprocess.Popen(sys.argv[2:]) as child:
        while child.poll() is None:
            try:
                child.wait(timeout=1)
            except subprocess.TimeoutExpired:
                pass
            current = counters()
            idle, system, user = (new - old for new, old in zip(current, previous))
            if system + user > 0:
                samples.append({"wallSeconds": round(time.monotonic() - started, 3),
                                "cpuPercent": round(100 * (1 - idle / (system + user)), 2),
                                "availableMiB": round(available(), 1)})
            previous = current
    if child.returncode:
        return child.returncode
    run = json.loads((folder / "run.json").read_bytes())
    # The native clock records first presentation relative to app entry. The nearest
    # whole-second host samples approximate its timed window, excluding screenshots.
    start = run["coldStartMs"] / 1000 + run["warmupSeconds"]
    timed = [s for s in samples if start + 1 <= s["wallSeconds"] <= start + run["seconds"]]
    report = {"scope": "whole machine; one-second intervals, aligned approximately to first presentation plus warmup",
              "timedCpuPercent": round(sum(s["cpuPercent"] for s in timed) / len(timed), 2) if timed else None,
              "minimumTimedAvailableMiB": min((s["availableMiB"] for s in timed), default=None),
              "samples": samples}
    (folder / "system-load.json").write_text(json.dumps(report), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
