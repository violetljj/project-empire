"""Select a subset without letting partial results stand in for the full matrix."""
import argparse
import json
import math
from pathlib import Path

from case import HERE, SIZES

OUT = HERE / "out"
SCENES = ("opening", "economy", "battle", "town", "fog")


def failed_cases(report):
    sessions = report.get("sessions") if isinstance(report, dict) else None
    if not isinstance(sessions, list) or not sessions:
        raise ValueError("expected a desktop QA report with sessions")
    failed = set()
    for session in sessions:
        if not isinstance(session, dict) or session.get("scene") not in SCENES:
            raise ValueError("unsupported scene in QA report")
        scene = session["scene"]
        checks = session.get("checks")
        if not isinstance(checks, list) or not checks:
            raise ValueError(f"missing viewport checks for {scene}")
        for row in checks:
            if (not isinstance(row, dict) or row.get("scene", scene) != scene
                    or not isinstance(row.get("passed"), bool)
                    or row.get("size") not in [list(size) for size in SIZES]):
                raise ValueError(f"invalid viewport check for {scene}")
            if not row["passed"]:
                failed.add((scene, tuple(row["size"])))
    return failed


def selection(argv=None):
    parser = argparse.ArgumentParser(description="Run all ten desktop picture checks or a focused subset.")
    parser.add_argument("--scene", action="append", choices=SCENES, help="only this scene (repeatable)")
    parser.add_argument("--size", action="append", choices=["%dx%d" % size for size in SIZES],
                        help="only this viewport (repeatable)")
    parser.add_argument("--failed", nargs="?", type=Path, const=OUT / "report.json", metavar="REPORT",
                        help="only failed viewports from REPORT (default: latest full QA)")
    parser.add_argument("--plan", action="store_true", help="list the selected checks without starting the client")
    parser.add_argument("--min-fps", type=float, help="minimum FPS per viewport (default 60, or prior limit on retry)")
    parser.add_argument("--exe", type=Path, help="use a particular compiled debug empire-client.exe")
    args = parser.parse_args(argv)
    failed = None
    args.retry_of = None
    if args.failed:
        try:
            report = json.loads(args.failed.read_text(encoding="utf-8-sig"))
            failed = failed_cases(report)
            args.retry_of = {"path": str(args.failed.resolve()), "artifactsDirectory": report.get("artifactsDirectory")}
            if args.min_fps is None and isinstance(report.get("limits"), dict):
                args.min_fps = report["limits"].get("minimumFps")
        except (OSError, ValueError) as exc:
            parser.error(f"--failed: {exc}")
    if args.min_fps is None:
        args.min_fps = 60
    if (type(args.min_fps) not in (float, int) or not math.isfinite(args.min_fps) or args.min_fps <= 0):
        parser.error("minimum FPS must be a finite positive number")
    plan = {}
    for scene in args.scene or SCENES:
        sizes = [size for size in SIZES if (not args.size or "%dx%d" % size in args.size)
                 and (failed is None or (scene, size) in failed)]
        if sizes:
            plan[scene] = sizes
    if not plan and not args.plan:
        parser.error("no failed viewport checks match; run full QA for a batch-level failure")
    args.scope = "focused" if args.scene or args.size or args.failed else "full"
    return args, plan
