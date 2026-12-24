"""python -B atelier.py Falcon [Lark ...] --steps dress atlas bake recut proof"""

import json
import os
import subprocess
import sys
import time
from argparse import ArgumentParser

from ordos import HERD, HERE, HOME

sys.path.insert(0, str(HERE.parent / "form-jade"))
from shuo_build import blender, deps


def work(unit, steps):
    base = HOME / "tmp/steeds50"
    stage = base / "_scratch" / unit.code
    stage.mkdir(parents=True, exist_ok=True)
    env = dict(
        os.environ,
        OMP_NUM_THREADS="3",
        OPENBLAS_NUM_THREADS="1",
        MKL_NUM_THREADS="2",
        NUMEXPR_MAX_THREADS="2",
        PYTHONUTF8="1",
        PYTHONDONTWRITEBYTECODE="1",
    )
    for action in steps:
        script = HERE / (
            "rider.py" if action in ("dress", "proof") else "stage_ordos.py"
        )
        if action in ("dress", "proof", "bake"):
            cmd = [
                blender,
                "-b",
                "-t",
                "3",
                "--factory-startup",
                "--python-exit-code",
                "1",
                "-P",
                script,
                "--",
            ]
        else:
            cmd = [
                "uv",
                "run",
                "--offline",
                "--python",
                "3.12",
                *[s for d in deps for s in ("--with", d)],
                "python",
                "-B",
                script,
            ]
        command = [
            *cmd,
            stage,
            action,
            unit.code,
        ]
        t = time.perf_counter()
        subprocess.run(command, env=env, cwd=HOME, check=True)
        with (base / "elapsed.jsonl").open("a", encoding="utf8") as fp:
            print(
                json.dumps([unit.code, action, round(time.perf_counter() - t, 3)]),
                file=fp,
            )
        print("DONE", unit.code, action, flush=True)


if __name__ == "__main__":
    p = ArgumentParser()
    p.add_argument("codes", nargs="+")
    p.add_argument(
        "--steps", nargs="+", default=["dress", "atlas", "bake", "recut", "proof"]
    )
    args = p.parse_args()
    # The five sequential steps are one issue. Take the lane once per
    # unit; release it between units so other runs can interleave.
    for code in args.codes:
        if os.environ.get("ORDOS_LANE") == code:
            work(next(o for o in HERD if o.code == code), args.steps)
            continue
        subprocess.run(
            [
                "node",
                "tools/job-lock/cli.mjs",
                "run",
                "--resource",
                "light",
                "--name",
                "steeds-" + code,
                "--",
                sys.executable,
                "-B",
                __file__,
                code,
                "--steps",
                *args.steps,
            ],
            cwd=HOME,
            env=dict(os.environ, ORDOS_LANE=code),
            check=True,
        )
