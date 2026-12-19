"""Hand this run's known temporary copies to a short-lived, hidden PowerShell 7 worker."""
import json
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[2]
RUNS = ROOT / "tmp" / "desktop-runs"
_copies = {}


def remember_copy(file):
    # Do not re-read the entire Bevy DLL on every test. Capture NTFS timestamps
    # immediately after copy2; a replacement or edit invalidates the receipt.
    st = file.stat()
    epoch = 621355968000000000  # Unix epoch in DateTime ticks
    _copies.setdefault(file.parent, {})[file.name] = {
        "created": epoch + getattr(st, "st_birthtime_ns", st.st_ctime_ns) // 100,
        "modified": epoch + st.st_mtime_ns // 100,
        "bytes": st.st_size,
    }


def stage_receipt(run):
    return _copies.get(run, {})


def verify_run(run):
    if (run.parent != RUNS or not re.fullmatch(r"(?:qa-input-)?[0-9a-f]{32}", run.name)
            or run.resolve(strict=True) != run):
        raise ValueError("Expected a private desktop-probe run")


def mark_failed(run):
    verify_run(run)
    try:
        (run / "run.failed").open("xb").close()
    except FileExistsError:
        pass


def release_binaries(run, *, closed=False):
    verify_run(run)
    # qa-desktop needs its private input snapshot empty before rmdir(). The
    # normal close path already has a durable receipt and never waits on pwsh.
    snapshot = run.name.startswith("qa-input-")
    if not snapshot and not closed:
        mark_failed(run)
    staged = _copies.pop(run, None)
    if not (run / "run.json").is_file():
        if not staged:
            return None
        with (run / "stage.json").open("x", encoding="utf8") as out:
            json.dump({"run": run.name, "staged": staged}, out)

    command = ["pwsh", "-NoLogo", "-NoProfile", "-NonInteractive", "-File",
               str(Path(__file__).with_suffix(".ps1")), "-RunId", run.name]
    hidden = dict(creationflags=subprocess.CREATE_NO_WINDOW, stdin=subprocess.DEVNULL,
                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if closed:
        return subprocess.Popen([*command, "-Closed"], **hidden).pid
    if subprocess.run(command, **hidden).returncode:
        raise OSError(f"Could not release staged probe binaries in {run}")
    return None
