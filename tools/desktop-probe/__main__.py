"""python tools/desktop-probe launch | --run ID shot NAME | stable | close"""
import argparse
from collections import deque
import json
import math
import os
import re
import sys
import time

# Keep transient bytecode out of the tools tree even on standalone invocations.
sys.dont_write_bytecode = True
from runtime import RUNS, close_game, launch, process_path, release_binaries
from retire import mark_failed


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise ValueError(message)


def size(value):
    match = re.fullmatch(r"([1-9]\d*)[xX]([1-9]\d*)", value)
    if not match:
        raise argparse.ArgumentTypeError("size must be WxH in physical pixels")
    return tuple(map(int, match.groups()))


def crop(value):
    try:
        rect = tuple(map(int, value.split(",")))
    except ValueError as exc:
        raise argparse.ArgumentTypeError("crop must be x,y,w,h") from exc
    if len(rect) != 4 or min(rect[:2]) < 0 or min(rect[2:]) <= 0:
        raise argparse.ArgumentTypeError("crop must be x,y,w,h")
    return rect


def positive(value):
    parsed = int(value)
    if parsed <= 0:
        raise argparse.ArgumentTypeError("expected a positive integer")
    return parsed


def threshold(value):
    number = float(value)
    if not math.isfinite(number) or number < 0:
        raise argparse.ArgumentTypeError("expected a finite non-negative threshold")
    return number


def hit_regions(value):
    rects = json.loads(value)
    if not isinstance(rects, list) or not all(
            isinstance(rect, list) and len(rect) == 4 and all(type(v) is int for v in rect)
            and rect[0] < rect[2] and rect[1] < rect[3] for rect in rects):
        raise argparse.ArgumentTypeError("expected HUD rectangles [[left,top,right,bottom], ...]")
    return rects


def arguments(argv=None):
    parser = Parser(description=__doc__)
    parser.add_argument("--run", default=os.environ.get("EMPIRE_PROBE_RUN"),
                        help="run ID from launch; optional when exactly one run is alive")
    cmds = parser.add_subparsers(dest="command", required=True)
    cmd = cmds.add_parser("launch")
    cmd.add_argument("--size", type=size)
    cmd.add_argument("--scale", type=float)
    cmd.add_argument("--env", action="append", nargs="+", default=[],
                     help="pass K=V to the game; EMPIRE_PROBE_INPUT=1 allows background input")
    cmd.add_argument("--timeout", type=positive, default=60)
    cmd = cmds.add_parser("shot")
    cmd.add_argument("name")
    cmd.add_argument("--crop", type=crop)
    cmd.add_argument("--zoom", type=positive, default=1)
    for name, coords in (("hover", ("x", "y")), ("click", ("x", "y")), ("drag", ("x1", "y1", "x2", "y2"))):
        cmd = cmds.add_parser(name)
        for coord in coords:
            cmd.add_argument(coord, type=int)
        if name != "hover":
            cmd.add_argument("--button", choices=("left", "right"), default="left")
    cmd = cmds.add_parser("feedback", help="native input edges; launch with --env EMPIRE_PROBE_TRACE=1")
    cmd.add_argument("--last", type=positive, default=8)
    cmd = cmds.add_parser("wheel", help="scroll at a point in physical client pixels")
    cmd.add_argument("x", type=int)
    cmd.add_argument("y", type=int)
    cmd.add_argument("steps", type=int, help="signed wheel notches (positive scrolls up)")
    cmd = cmds.add_parser("key")
    cmd.add_argument("name")
    cmd.add_argument("--hold-ms", type=positive, default=75, metavar="MS",
                     help="hold the key for MS milliseconds (default: 75)")
    cmds.add_parser("resize").add_argument("size", type=size)
    for name in ("burst", "stable"):
        cmd = cmds.add_parser(name)
        if name == "burst":
            cmd.add_argument("count", type=positive)
        else:
            cmd.add_argument("--frames", type=positive, default=8, dest="count")
            cmd.add_argument("--evidence-at", type=threshold, metavar="DELTA",
                             help="save the worst adjacent pair and heatmap at or above DELTA; 0 always saves")
            cmd.add_argument("--hit-regions", type=hit_regions, default=[], metavar="JSON",
                             help="optional HUD hit rectangles [[left,top,right,bottom], ...] for diagnostics")
        cmd.add_argument("--every", type=positive, default=60, metavar="MS")
    cmds.add_parser("close")
    cmds.add_parser("control", help="read QA capture commands as JSON lines for one explicit --run")
    return parser.parse_args(argv)


def live_run(identifier, win32):
    if identifier and not re.fullmatch(r"[0-9a-f]{32}", identifier):
        raise ValueError("invalid run ID")
    files = [(RUNS / identifier / "run.json")] if identifier else RUNS.glob("*/run.json")
    active = []
    for file in files:
        if not file.is_file():
            continue
        data = json.loads(file.read_text(encoding="utf8"))
        if (process_path(data["pid"]) == file.parent / "empire-client.exe"
                and win32.pid_of(data["hwnd"]) == data["pid"]):
            active.append((file.parent, data))
    if len(active) != 1:
        raise ValueError(f"{len(active)} matching live runs; specify --run ID from launch")
    return active[0]


def centre_range(frame):
    """Central half of the actual window, away from the HUD and dark borders."""
    samples = []
    for j in range(36):
        y = (37 + 2 * j) * frame.height // 144
        for i in range(64):
            x = (65 + 2 * i) * frame.width // 256
            pos = (y * frame.width + x) * 4
            b, g, r = frame.bgra[pos:pos + 3]
            samples.append((r * 54 + g * 183 + b * 19) >> 8)
    samples.sort()
    return samples[-116] - samples[115]  # 95th minus 5th percentile


def capture_series(args, run, hwnd, win32):
    from frames import difference
    if args.command == "stable" and args.count < 2:
        raise ValueError("stable needs at least two frames")
    # Encode files after acquisition so PNG encoding does not perturb the cadence.
    frames = []
    times = []
    start = time.monotonic()
    for i in range(args.count):
        time.sleep(max(0., start + i * args.every / 1000 - time.monotonic()))
        times.append(round((time.monotonic() - start) * 1000, 1))
        frames.append(win32.capture(hwnd))
    if args.command == "burst":
        paths = []
        for i, frame in enumerate(frames):
            path = run / f"burst-{i:04}.png"
            frame.save(path)
            paths.append(str(path))
        return {"paths": paths, "capture_ms": times}
    diffs = [difference(a, b) for a, b in zip(frames, frames[1:])]
    peak = max(max(row.values()) for row in diffs)
    result = {"diff": diffs, "max": peak, "capture_ms": times}
    if args.evidence_at is not None and peak >= args.evidence_at:
        from evidence import save_worst
        result["evidence"] = save_worst(run, frames, diffs, times, args.hit_regions)
    return result


def execute(args):
    if os.name != "nt":
        raise RuntimeError("desktop-probe requires Windows")
    import win32
    if args.command == "launch":
        if args.scale is not None and not (math.isfinite(args.scale) and args.scale > 0):
            raise ValueError("scale must be finite and positive")
        args.env = [item for group in args.env for item in group]
        return launch(args, win32)
    run, data = live_run(args.run, win32)
    try:
        return operate(args, win32, run, data)
    except BaseException:
        mark_failed(run)
        raise


def operate(args, win32, run, data):
    hwnd = data["hwnd"]
    out = {"run": run.name}
    if args.command == "close":
        code = close_game(data, win32)
        cleanup = release_binaries(run, closed=(code == 0))
        out.update(closed=True, exitCode=code, cleanupPid=cleanup)
    elif args.command == "shot":
        if not re.fullmatch(r"[\w-]+(?:\.png)?", args.name):
            raise ValueError("use a shot name without directory components")
        path = (run / args.name).with_suffix(".png")
        frame = win32.capture(hwnd)
        frame.save(path, crop=args.crop, zoom=args.zoom)
        w, h = args.crop[2:] if args.crop else (frame.width, frame.height)
        out.update(path=str(path), size=[w * args.zoom, h * args.zoom], centreRange=centre_range(frame))
    elif args.command in ("stable", "burst"):
        out.update(capture_series(args, run, hwnd, win32))
    elif args.command == "resize":
        win32.resize(hwnd, *args.size)
        out.update(size=list(win32.client_size(hwnd)))
    elif args.command == "feedback":
        prefix = "EMPIRE_INPUT_FRAME "
        with (run / "game.log").open(encoding="utf8", errors="replace") as log:
            rows = (line[len(prefix):] for line in log if line.startswith(prefix) and line.endswith("\n"))
            out["samples"] = [json.loads(line) for line in deque(rows, maxlen=args.last)]
    elif args.command == "hover":
        out["sentUs"] = time.time_ns() // 1000
        win32.hover(hwnd, args.x, args.y)
    elif args.command == "click":
        out["sentUs"] = win32.click(hwnd, args.x, args.y, button=args.button)
    elif args.command == "drag":
        out["sentUs"] = win32.drag(hwnd, args.x1, args.y1, args.x2, args.y2, button=args.button)
    elif args.command == "wheel":
        win32.wheel(hwnd, args.x, args.y, args.steps)
    elif args.command == "key":
        win32.key(hwnd, args.name, args.hold_ms)
    return out


def control(run, lines):
    """One immutable window selection. execute() rechecks its process and HWND on every command."""
    if not run or not re.fullmatch(r"[0-9a-f]{32}", run):
        raise ValueError("control requires a run ID")
    for line in lines:
        try:
            words = json.loads(line)
            if (not isinstance(words, list) or not words or not all(isinstance(x, str) for x in words)
                    or words[0] not in ("shot", "stable", "resize", "close")):
                raise ValueError("expected a capture command")
            args = arguments(["--run", run, *words])
            if args.run != run or args.command != words[0]:
                raise ValueError("capture target changed")
            reply = {"ok": True, "command": args.command, **execute(args)}
        except Exception as error:
            reply = {"ok": False, "error": str(error)}
        print(json.dumps(reply, ensure_ascii=True, separators=(",", ":")), flush=True)
        if reply.get("command") == "close":
            return


if __name__ == "__main__":
    try:
        args = arguments()
        if args.command == "control":
            control(args.run, sys.stdin)
            sys.exit(0)
        result = {"ok": True, "command": args.command, **execute(args)}
    except Exception as error:
        result = {"ok": False, "error": str(error)}
    print(json.dumps(result, ensure_ascii=True, separators=(",", ":")), flush=True)
    sys.exit(0 if result["ok"] else 1)
