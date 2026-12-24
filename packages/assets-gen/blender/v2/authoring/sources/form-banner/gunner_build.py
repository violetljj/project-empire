"""From repo root: python <this file> tmp/banner-gunner/_scratch/v2 [--proof].

Writes the V2 master and design to EMPIRE_ATELIER/Banner, plus a local 'issued'
candidate and decoded motion audit under the stage. No deploy or publication.
"""

import argparse
import os
import subprocess
import sys
from pathlib import Path

here = Path(__file__).resolve().parent
root = here.parents[6]
atelier = Path(os.getenv("EMPIRE_ATELIER", "F:/Atelier")).resolve() / "Banner"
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
                "gunner-" + name,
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

    job("design", sys.executable, here / "gunner_design.py")
    model("gunner", folder)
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
        here / "gunner_stage.py",
        folder,
    )
    model("gunner_hand", atelier / "Gunner.blend", folder)
    model("gunner_issue", folder)
    model("gunner_contacts", folder)
    if proof:
        model("gunner", atelier, "1560", "10", "-21", "149")
        model("gunner_review", folder)


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("stage", type=Path)
    args.add_argument("--proof", action="store_true")
    options = args.parse_args()
    build(options.stage.resolve(), options.proof)
