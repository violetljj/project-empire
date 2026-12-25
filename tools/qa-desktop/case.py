"""Exercise both viewports of one frozen scene with the desktop-probe CLI."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
PROBE = HERE.parent / "desktop-probe"
FREEZE_AT = 20
MAX_DIFF = .3
FPS_WINDOW = 5.0
WARMUP_SECONDS = 3
PRESENT_WINDOWS = 2
SIZES = ((1280, 720), (1920, 1080))
REGIONS = re.compile(r"WebView2 HUD physical hit regions: (\[.*\])")
FREEZE = re.compile(r"^EMPIRE_FROZEN tick=(\d+) checkpoint_hash=(\d+)$", re.M)
FRAMES = re.compile(
    r"empire_client::render::diagnostics: frames: (\d+) · (\d+) fps · mean ([\d.]+) ms"
    r" · p50 ([\d.]+) · p99 ([\d.]+) · max ([\d.]+)")
PRESENT = re.compile(
    r"^EMPIRE_FRAME_SAMPLE source=primary_swapchain_present width=(\d+) height=(\d+) "
    r"frames=(\d+) elapsed_ms=([\d.]+) fps=([\d.]+)$", re.M)


def telemetry(log):
    freeze = FREEZE.search(log)
    regions = []
    for match in REGIONS.finditer(log):
        regions = json.loads(match[1])
    valid = [rect for rect in regions if len(rect) == 4 and rect[0] < rect[2] and rect[1] < rect[3]]
    return {
        "ready": "EMPIRE_READY" in log.splitlines(),
        "frozenTick": int(freeze[1]) if freeze else None,
        "checkpointHash": freeze[2] if freeze else None,
        "hitRegions": valid,
        "hitRegionCount": len(valid),
        "errors": [line for line in log.splitlines() if re.search(r"\bERROR\s", line)],
    }


def fps_sample(log, after, offset, size):
    samples = [m for m in PRESENT.finditer(log, offset)
               if (int(m[1]), int(m[2])) == size and float(m[4]) >= 1000]
    # Discard the interval crossing the warm-up boundary, then weight the first
    # complete consecutive windows by their actual durations, including slow ones.
    if len(samples) >= 1 + PRESENT_WINDOWS:
        windows = samples[1:1 + PRESENT_WINDOWS]
        frames = sum(int(match[3]) for match in windows)
        elapsed = sum(float(match[4]) for match in windows)
        return {"source": "primary_swapchain_present", "frames": frames, "elapsedMs": elapsed,
                "fps": frames * 1000 / elapsed, "logLines": [match[0] for match in windows]}
    if PRESENT.search(log):
        return None
    for line in reversed(log.splitlines()):
        match = FRAMES.search(line)
        if not match:
            continue
        # The client prints this after accumulating a complete 5-second frame window.
        end = datetime.fromisoformat(line.split()[0].replace("Z", "+00:00")).timestamp()
        if end < after + FPS_WINDOW:
            continue
        mean_ms = float(match[3])
        if mean_ms <= 0:
            continue
        return {"source": "empire_client::render::diagnostics", "frames": int(match[1]),
                "fps": 1000 / mean_ms, "meanMs": mean_ms, "p50Ms": float(match[4]),
                "p99Ms": float(match[5]), "maxMs": float(match[6]), "logLine": line}
    return None


class CaptureProcess:
    """Amortize Python/Win32 startup across a scene. Only one command can be outstanding."""
    def __init__(self):
        self.proc = None
        self.reader = None

    def stop(self):
        if self.proc is None:
            return
        p, self.proc = self.proc, None
        try:
            try:
                p.stdin.close()
            except BrokenPipeError:
                pass  # The worker can exit first; still reap it and its reader.
            try:
                p.wait(timeout=1)
            except subprocess.TimeoutExpired:
                p.kill()
                p.wait()
        finally:
            self.reader.shutdown(wait=True)
            p.stdout.close()

    def call(self, args, env, timeout):
        if self.proc is None:
            self.proc = subprocess.Popen(
                [sys.executable, "-B", str(PROBE), *args[:2], "control"], env=env,
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf8",
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
            self.reader = ThreadPoolExecutor(max_workers=1)
        try:
            self.proc.stdin.write(json.dumps(args[2:]) + "\n")
            self.proc.stdin.flush()
            line = self.reader.submit(self.proc.stdout.readline).result(timeout=timeout)
            if not line:
                raise RuntimeError("capture worker exited before reporting")
            return subprocess.CompletedProcess(args, 0, line, "")
        except TimeoutError as error:
            self.stop()
            raise subprocess.TimeoutExpired(args, timeout) from error
        except Exception:
            self.stop()
            raise


def probe(args, transcript, env, timeout, capture=None):
    if capture is None:
        p = subprocess.run([sys.executable, "-B", str(PROBE), *args], capture_output=True, text=True,
                           encoding="utf8", env=env, timeout=timeout, creationflags=subprocess.CREATE_NO_WINDOW)
    else:
        p = capture.call(args, env, timeout)
    try:
        data = json.loads(p.stdout)
    except ValueError:
        raise RuntimeError((p.stderr or p.stdout or "probe produced no JSON").strip())
    transcript.append(data)
    if p.returncode or not data.get("ok"):
        raise RuntimeError(data.get("error", f"probe exited {p.returncode}"))
    return data


def check_viewport(scene, size, log_file, command, folder, min_fps, row, run_deadline):
    width, height = size
    deadline = min(run_deadline, time.monotonic() + 19)
    while True:
        log = log_file.read_text(encoding="utf8", errors="replace")
        state = telemetry(log)
        # The top bar spans the physical client width. Waiting for its published
        # rectangle also waits for the actual WebView layout after a resize.
        full_width = any(abs(rect[0]) <= 1 and abs(rect[2] - width) <= 1 for rect in state["hitRegions"])
        if (state["ready"] and state["frozenTick"] == FREEZE_AT and full_width
                and f"EMPIRE_SCENARIO name={scene} " in log):
            break
        if time.monotonic() >= deadline:
            raise TimeoutError("missing scenario, exact freeze tick, readiness or HUD regions at the requested size")
        time.sleep(.06)
    row.update(state)
    samples = [line.split(" ", 1)[1] for line in log.splitlines() if line.startswith("EMPIRE_MATCH_SAMPLE ")]
    if samples:
        sample = json.loads(samples[-1])
        row["match"] = {key: sample.get(key) for key in ("map", "seed", "seats", "viewPlayerId", "observing")}
    # The scene can reach the HUD/freeze gates before its visible meshes finish
    # streaming. Apply the same warm-up at both sizes and in every scene.
    time.sleep(WARMUP_SECONDS)
    gate_time = time.time()
    offset = len(log_file.read_text(encoding="utf8", errors="replace"))
    while True:
        log = log_file.read_text(encoding="utf8", errors="replace")
        perf = fps_sample(log, gate_time, offset, size)
        if perf:
            row["performance"] = perf
            if perf["fps"] < min_fps:
                row["failures"].append(f"FPS below {min_fps:g}")
            break
        if time.monotonic() >= deadline:
            row["failures"].append("missing a complete FPS sample at this size after freeze and HUD publication")
            break
        time.sleep(.07)
    # HUD publication and swapchain presents can both precede the first
    # battlefield frame. Do not mistake the dark loading gradient for a
    # frozen scene. Never resample the stability test or discard FPS data.
    while True:
        shot = command("shot", f"{scene}-{width}")
        if shot["centreRange"] >= 12:
            break
        row["emptyFrames"] = row.get("emptyFrames", 0) + 1
        if time.monotonic() >= deadline:
            row["failures"].append("no visible scene before capture deadline")
            break
        time.sleep(.15)
    if shot["size"] != list(size):
        row["failures"].append(f"unexpected capture size {shot['size']}")
    path = folder / f"{scene}-{width}x{height}.png"
    shutil.copyfile(shot["path"], path)
    row["screenshot"] = path.name
    # A failure must retain the exact pair that produced it, not a later recapture.
    at_capture = telemetry(log_file.read_text(encoding="utf8", errors="replace"))
    failed = row["failures"] or at_capture["errors"]
    stable = command("stable", "--frames", "6", "--every", "60",
                     "--evidence-at", str(0 if failed else MAX_DIFF),
                     "--hit-regions", json.dumps(at_capture["hitRegions"], separators=(",", ":")))
    row["maxDifference"] = {band: max(pair[band] for pair in stable["diff"])
                            for band in ("left", "mid", "right")}
    if any(value >= MAX_DIFF for value in row["maxDifference"].values()):
        row["failures"].append(f"frame difference >= {MAX_DIFF}")
    if "evidence" in stable:
        evidence = dict(stable["evidence"])
        for name in ("before", "after", "heatmap"):
            dest = folder / f"{scene}-{width}x{height}-{name}.png"
            shutil.copyfile(evidence[name], dest)
            evidence[name] = dest.name
        row["evidence"] = evidence
    row.update(telemetry(log_file.read_text(encoding="utf8", errors="replace")))
    if not any(abs(rect[0]) <= 1 and abs(rect[2] - width) <= 1 for rect in row["hitRegions"]):
        row["failures"].append("HUD did not retain its physical hit regions at capture size")
    if row["errors"]:
        row["failures"].append(f"{len(row['errors'])} ERROR log records")


def terminate_owned_game(game):
    """After WM_CLOSE fails, use one process handle for both ownership and termination."""
    import ctypes as c
    from ctypes import wintypes as w
    kernel = c.WinDLL("kernel32", use_last_error=True)
    kernel.OpenProcess.argtypes = (w.DWORD, w.BOOL, w.DWORD)
    kernel.OpenProcess.restype = w.HANDLE
    kernel.QueryFullProcessImageNameW.argtypes = (w.HANDLE, w.DWORD, w.LPWSTR, c.POINTER(w.DWORD))
    kernel.TerminateProcess.argtypes = (w.HANDLE, w.UINT)
    kernel.WaitForSingleObject.argtypes = (w.HANDLE, w.DWORD)
    kernel.CloseHandle.argtypes = (w.HANDLE,)
    handle = kernel.OpenProcess(0x100000 | 0x1000 | 0x0001, False, game["pid"])
    if not handle:
        return
    try:
        path = c.create_unicode_buffer(32768)
        length = w.DWORD(len(path))
        if not kernel.QueryFullProcessImageNameW(handle, 0, path, c.byref(length)):
            raise c.WinError(c.get_last_error())
        if Path(path.value) == Path(game["log"]).parent / "empire-client.exe":
            if not kernel.TerminateProcess(handle, 1):
                raise c.WinError(c.get_last_error())
            if kernel.WaitForSingleObject(handle, 3000) != 0:
                raise TimeoutError("owned game did not terminate")
            from runtime import release_binaries
            release_binaries(Path(game["log"]).parent)
    finally:
        kernel.CloseHandle(handle)


def foreground_coverage(samples):
    nonzero = sum(bool(hwnd) for hwnd in samples)
    return {"status": "sampled" if nonzero else "unobservable", "observations": len(samples),
            "nonzeroObservations": nonzero}


def run_scene(scene, folder, env, min_fps, foreground, run_deadline, sizes=SIZES):
    transcript = []
    rows = [{"scene": scene, "size": list(size), "failures": []} for size in sizes]
    session = {"scene": scene, "probe": transcript, "checks": rows}
    start = time.monotonic()
    start_sample = len(foreground)
    errors = []
    game = None
    try:
        ready_timeout = max(1, min(22, int(run_deadline - start)))
        # Only consume messages posted to this probe. The desktop cursor can
        # otherwise edge-pan a frozen scene between consecutive samples.
        game = probe(["launch", "--size", "1280x720", "--timeout", str(ready_timeout), "--env",
                      f"EMPIRE_SCENARIO={scene}", "EMPIRE_AI=off", f"EMPIRE_FREEZE_AT={FREEZE_AT}",
                      "EMPIRE_MATCH_PROBE=1", "EMPIRE_PROBE_FPS=1", "EMPIRE_PROBE_INPUT=1"], transcript, env, 40)

        capture = CaptureProcess()

        def command(*args):
            return probe(["--run", game["run"], *args], transcript, env, 15, capture)

        for index, (size, row) in enumerate(zip(sizes, rows)):
            try:
                if index or size != SIZES[0]:
                    command("resize", f"{size[0]}x{size[1]}")
                check_viewport(scene, size, Path(game["log"]), command, folder, min_fps, row, run_deadline)
            except (OSError, RuntimeError, ValueError, subprocess.TimeoutExpired) as exc:
                row["failures"].append(str(exc))
    except (OSError, RuntimeError, ValueError, subprocess.TimeoutExpired) as exc:
        errors.append(str(exc))
    finally:
        if game:
            try:
                command("close")
            except (OSError, RuntimeError, ValueError, subprocess.TimeoutExpired) as exc:
                errors.append(f"close: {exc}")
                try:
                    terminate_owned_game(game)
                except OSError as cleanup:
                    errors.append(f"cleanup: {cleanup}")
            finally:
                capture.stop()
            log_file = Path(game["log"])
            if log_file.is_file():
                shutil.copyfile(log_file, folder / f"{scene}.log")
                session["log"] = f"{scene}.log"
                session["errors"] = telemetry(log_file.read_text(encoding="utf8", errors="replace"))["errors"]
                if session["errors"]:
                    errors.append("game log contains ERROR records")
            samples = foreground[start_sample:]
            coverage = foreground_coverage(samples)
            session["foregroundObservation"] = coverage
            session["wasForeground"] = (game["hwnd"] in samples) if coverage["nonzeroObservations"] else None
            if session["wasForeground"]:
                errors.append("game took foreground")
    session["seconds"] = round(time.monotonic() - start, 3)
    for row in rows:
        row["failures"].extend(errors)
        row["passed"] = not row["failures"] and "performance" in row
    return session
