"""From repo root: python shuo_build.py tmp/jade-shuo/_scratch/final [--proof].
Writes the design and V2 master to EMPIRE_ATELIER/Jade. Candidate under <stage>/issued.
"""

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from time import perf_counter

here = Path(__file__).resolve().parent
root = here.parents[6]
blender = Path(os.getenv("BLENDER", "F:/SteamLibrary/steamapps/common/Blender/blender.exe"))
atelier = Path(os.getenv("EMPIRE_ATELIER", "F:/Atelier")) / "Jade"
deps = [
    "embreex==4.4.0.post1",
    "xatlas==0.0.11",
    "numpy==2.3.5",
    "scipy==1.18.1",
    "pillow==12.2.0",
    "meshoptimizer==0.2.30a0",
    "fast-simplification==0.2.0",
]


def build(stage, proof):
    stage.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, OMP_NUM_THREADS="2", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="2")
    timings = {}

    def job(name, *cmd):
        start = perf_counter()
        subprocess.run(
            [
                "node",
                "tools/job-lock/cli.mjs",
                "run",
                "--name",
                "shuo-" + name,
                "--resource",
                "light",
                "--",
                *cmd,
            ],
            env=env,
            cwd=root,
            check=True,
        )
        timings[name] = round(perf_counter() - start, 2)
        (stage / "elapsed.json").write_text(json.dumps(timings, indent=2))
        print(name, timings[name], "s including queue", flush=True)

    def model(name, script, *args):
        job(
            name,
            blender,
            "-b",
            "-t",
            "2",
            "--factory-startup",
            "--python-exit-code",
            "1",
            "-P",
            here / ("shuo" + script + ".py"),
            "--",
            stage,
            *args,
        )

    job("design", sys.executable, here / "shuo_design.py")
    model("dress", "")
    job(
        "atlas",
        "uv",
        "run",
        "--offline",
        "--python",
        "3.12",
        *[s for d in deps for s in ("--with", d)],
        "python",
        "-B",
        here / "shuo_stage.py",
        stage,
        "atlas",
    )
    model("bake", "_stage", "bake")
    model("audit", "_audit")
    if proof:
        model("proof", "", "proof", atelier, 1520, 8, -58, "h-17", 131)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", type=Path)
    parser.add_argument("--proof", action="store_true")
    args = parser.parse_args()
    build(args.stage.resolve(), args.proof)
