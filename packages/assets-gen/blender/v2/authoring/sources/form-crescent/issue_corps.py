"""python -B issue_corps.py Hilal Naqa --batch. Review before repeating with --steps issue."""

import argparse
import importlib.util
import os
import subprocess
import sys
from time import perf_counter

from diwan import AT, HERE, ROOT, TABLE

QA = HERE.parent / "form-porphyry"
sys.path.insert(1, str(QA))
spec = importlib.util.spec_from_file_location("porphyry_lane", QA / "issue_corps.py")
lane = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lane)
lane.HERE, lane.AT = HERE, AT


def generate(r, steps):
    assert (AT / (r.code + "Design.svg")).exists()
    stage = ROOT / "tmp" / HERE.name / "_scratch" / r.code
    stage.mkdir(parents=True, exist_ok=True)
    bl = [
        lane.blender,
        "-b",
        "-t",
        "3",
        "--factory-startup",
        "--python-exit-code",
        "1",
        "-P",
    ]
    uv = [
        "uv",
        "run",
        "--offline",
        "--python",
        "3.12",
        *[v for d in lane.deps for v in ["--with", d]],
        "python",
        "-B",
    ]
    for op in steps:
        start = perf_counter()
        if op == "issue":
            lane.issue(r, stage)
            continue
        if op == "cull":
            cmd = ["node", HERE / "culling.mjs", AT, r.code]
        elif op == "verify":
            cmd = ["node", QA / "gate.mjs", stage, r.asset, AT]
        else:
            numeric = op in ["atlas", "outline"] or (
                op == "audit" and (r.mounted or r.node in ["Arbalest", "Skirmisher"])
            )
            cmd = [
                *(uv if numeric else bl),
                HERE / "deliver.py",
                "--",
                r.code,
                stage,
                op,
            ]
        subprocess.run(cmd, cwd=ROOT, check=True)
        print(r.code, op, round(perf_counter() - start, 2), flush=True)


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("codes", choices=TABLE, nargs="+")
    a.add_argument("--batch", action="store_true")
    a.add_argument(
        "--steps",
        nargs="+",
        default=[
            "dress",
            "proof",
            "atlas",
            "bake",
            "outline",
            "audit",
            "verify",
            "cull",
        ],
    )
    a.add_argument("--at", action="append", default=[])
    args = a.parse_args()
    if len(args.codes) > 5 or len(args.codes) > 1 and not args.batch:
        a.error("Use --batch to group up to five.")
    custom = {}
    for clause in args.at:
        code, _, ops = clause.partition("=")
        if code not in args.codes or not ops:
            a.error("Use --at CODE=dress,proof,...")
        custom[code] = ops.split(",")
    job = "crescent-" + "-".join(args.codes)
    if os.getenv("CRESCENT_LANE") == job or args.steps == ["issue"] and not custom:
        failed = []
        for key in args.codes:
            try:
                generate(TABLE[key], custom.get(key, args.steps))
            except subprocess.CalledProcessError as ex:
                print("FAILED", key, ex, flush=True)
                failed.append(key)
        if failed:
            sys.exit(", ".join(failed))
    else:
        env = dict(
            os.environ,
            CRESCENT_LANE=job,
            OPENBLAS_NUM_THREADS="1",
            MKL_NUM_THREADS="1",
            OMP_NUM_THREADS="2",
            RAYON_NUM_THREADS="3",
            PYTHONDONTWRITEBYTECODE="1",
            PYTHONUTF8="1",
        )
        sys.exit(
            subprocess.call(
                [
                    "node",
                    "tools/job-lock/cli.mjs",
                    "run",
                    "--name",
                    job,
                    "--output",
                    str(ROOT / "tmp" / HERE.name / "_scratch"),
                    "--resource",
                    "light",
                    "--threads",
                    "3",
                    "--",
                    sys.executable,
                    "-B",
                    *sys.argv,
                ],
                cwd=ROOT,
                env=env,
            )
        )
