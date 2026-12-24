"""From repo root: python <this file> tmp/jade-nu/_scratch/leaf [--proof].

Writes the V2 master and design to EMPIRE_ATELIER/Jade, plus a local 'issued'
candidate and decoded motion audit under the stage. No deploy or publication.
"""

import argparse
import os
import subprocess
import sys
from pathlib import Path

here = Path(__file__).resolve().parent
root = here.parents[6]
atelier = Path(os.getenv("EMPIRE_ATELIER", "F:/Atelier")).resolve() / "Jade"
blender = Path(os.getenv("BLENDER", "F:/SteamLibrary/steamapps/common/Blender/blender.exe"))
packages = [
    "embreex==4.4.0.post1",
    "xatlas==0.0.11",
    "numpy==2.3.5",
    "scipy==1.18.1",
    "pillow==12.2.0",
    "meshoptimizer==0.2.30a0",
    "fast-simplification==0.2.0",
]


def build(folder, proof):
    folder.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ)
    env.update(OMP_NUM_THREADS="2", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="2")

    def job(name, *cmd):
        subprocess.run(
            [
                "node",
                "tools/job-lock/cli.mjs",
                "run",
                "--name",
                "nu-" + name,
                "--resource",
                "light",
                "--",
                *cmd,
            ],
            cwd=root,
            env=env,
            check=True,
        )

    def model(name, *args):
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
            here / (name + ".py"),
            "--",
            *args,
        )

    job("design", sys.executable, here / "nu_design.py")
    model("nu_model", folder)
    deps = [part for pkg in packages for part in ("--with", pkg)]
    job(
        "tailoring",
        "uv",
        "run",
        "--offline",
        "--python",
        "3.12",
        *deps,
        "python",
        "-B",
        here / "nu_stage.py",
        folder,
    )

    model("nu_issue", folder)
    job(
        "audit",
        "uv",
        "run",
        "--offline",
        "--python",
        "3.12",
        *deps,
        "python",
        "-B",
        here / "nu_check.py",
        folder,
    )
    if proof:
        model("nu_review", folder)
        model("nu_model", atelier, "1460", "8", "-32", "142")


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("stage", type=Path)
    args.add_argument("--proof", action="store_true")
    options = args.parse_args()
    build(options.stage.resolve(), options.proof)
