"""python -B <dir>/issue_corps.py Dromas [...]. Publish an approved set with --steps issue."""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
from time import perf_counter

from taxis import AT, HERE, ROOT, TABLE

sys.path.insert(0, str(HERE.parent / "form-jade"))
from shuo_build import blender, deps


def issue(r, stage):
    root = stage / "issued"
    src = HERE.parents[1]
    result = json.loads((stage / "Result.json").read_text(encoding="utf8"))
    assert result["id"] == r.asset
    assert (AT / (r.code + "Front.png")).is_file() and (
        AT / (r.code + ".blend")
    ).is_file()
    for relative, expected in result["files"].items():
        assert hashlib.sha256((root / relative).read_bytes()).hexdigest() == expected
    for relative in result["files"]:
        (src / relative).parent.mkdir(exist_ok=True, parents=True)
        if (
            not (src / relative).exists()
            or (src / relative).read_bytes() != (root / relative).read_bytes()
        ):
            shutil.copyfile(root / relative, src / relative)
        assert (root / relative).read_bytes() == (src / relative).read_bytes()
    for data in stage.glob("*.json"):
        if not data.name.endswith("Source.json"):
            shutil.copyfile(data, AT / (r.code + data.name))
    print("PUBLISHED", r.asset, result["triangles"], flush=True)


def lane(r, steps):
    assert (AT / (r.code + "Design.svg")).is_file()
    stage = ROOT / "tmp" / HERE.name / "_scratch" / r.code
    stage.mkdir(exist_ok=True, parents=True)
    cmd = [HERE / "delivery.py", "--", r.code, stage]
    uv = [
        "uv",
        "run",
        "--offline",
        "--python",
        "3.12",
        *[s for d in deps for s in ("--with", d)],
        "python",
        "-B",
        *cmd,
    ]
    bl = [
        blender,
        "-b",
        "-t",
        "3",
        "--factory-startup",
        "--python-exit-code",
        "1",
        "-P",
        *cmd,
    ]
    for op in steps:
        started = perf_counter()
        if op == "issue":
            issue(r, stage)
            continue
        if op == "verify":
            call = ["node", HERE / "gate.mjs", stage, r.asset, AT]
        else:
            tool = (
                uv
                if op in ("atlas", "outline") or (r.mounted and op == "audit")
                else bl
            )
            call = [*tool, op]
        subprocess.run(call, cwd=ROOT, check=True)
        print(r.code, op, round(perf_counter() - started, 2), flush=True)


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("codes", choices=TABLE, nargs="+")
    a.add_argument(
        "--steps",
        nargs="+",
        default=["dress", "proof", "atlas", "bake", "outline", "audit", "verify"],
    )
    a.add_argument(
        "--batch",
        action="store_true",
        help="Serialize up to five models in a single light reservation.",
    )
    a.add_argument(
        "--at",
        action="append",
        default=[],
        metavar="ROLE=OP,OP",
        help="Reuse an inspected intermediate: --at Dromas=outline,audit,verify",
    )
    args = a.parse_args()
    custom = {}
    for clause in args.at:
        name, key, ops = clause.partition("=")
        if not key or name not in args.codes or not ops:
            a.error(
                "Use one of the requested roles followed by = and comma-separated operations."
            )
        custom[name] = ops.split(",")
    if args.batch and len(args.codes) > 5:
        a.error("Batch is limited to five.")
    groups = [args.codes] if args.batch else [[code] for code in args.codes]
    for group in groups:
        key = "-".join(group)
        if os.getenv("PORPHYRY_JOB") == key:
            failed = []
            for code in group:
                try:
                    lane(TABLE[code], custom.get(code, args.steps))
                except subprocess.CalledProcessError as err:
                    print("FAILED", code, err, flush=True)
                    failed.append(code)
            if failed:
                sys.exit(", ".join(failed))
        elif args.steps == ["issue"]:
            # Issue is a verified file copy only, with no work on the baking lane.
            for code in group:
                lane(TABLE[code], args.steps)
        else:
            env = dict(
                os.environ,
                PORPHYRY_JOB=key,
                OPENBLAS_NUM_THREADS="1",
                OMP_NUM_THREADS="2",
                MKL_NUM_THREADS="1",
                RAYON_NUM_THREADS="3",
                PYTHONDONTWRITEBYTECODE="1",
                PYTHONUTF8="1",
            )
            subprocess.run(
                [
                    "node",
                    "tools/job-lock/cli.mjs",
                    "run",
                    "--name",
                    "porphyry-" + group[0],
                    "--output",
                    str(ROOT / "tmp" / HERE.name / "_scratch"),
                    "--resource",
                    "light",
                    "--threads",
                    "3",
                    "--",
                    sys.executable,
                    "-B",
                    __file__,
                    *group,
                    "--batch",
                    "--steps",
                    *args.steps,
                    *(
                        opt
                        for code in group
                        if code in custom
                        for opt in ("--at", code + "=" + ",".join(custom[code]))
                    ),
                ],
                env=env,
                check=True,
                cwd=ROOT,
            )
