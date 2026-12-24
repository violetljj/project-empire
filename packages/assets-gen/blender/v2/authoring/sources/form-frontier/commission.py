"""python commission.py Long [Yu Yi ...] [--steps model,atlas,bake,rank,proof,issue]"""

import argparse
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

from patterns import CATALOG, here, out, uid

root = here.parents[6]
blender = Path(os.getenv("BLENDER", "F:/SteamLibrary/steamapps/common/Blender/blender.exe"))
uv = ["uv", "run", "--offline", "--python", "3.12"]
for package in [
    "embreex==4.4.0.post1",
    "xatlas==0.0.11",
    "numpy==2.3.5",
    "scipy==1.18.1",
    "pillow==12.2.0",
    "meshoptimizer==0.2.30a0",
    "fast-simplification==0.2.0",
]:
    uv += ["--with", package]
uv += ["python", "-B"]
env = dict(
    os.environ,
    OMP_NUM_THREADS="2",
    OPENBLAS_NUM_THREADS="1",
    MKL_NUM_THREADS="2",
    NUMEXPR_NUM_THREADS="2",
    PYTHONDONTWRITEBYTECODE="1",
    PYTHONUTF8="1",
)
base = root / "tmp" / "frontier50"


def job(role, stage, kind):
    issued = stage / "issued"
    token = uid(role)
    if kind == "issue":
        for rel in (
            f"desktop/{token}.glb",
            *(f"desktop/vat/{token}/" + f for f in ["positions.png", "normals.png", "vat.json"]),
            f"sources/form-guard/reference/{token}.json",
        ):
            dest = here.parents[1] / rel
            dest.parent.mkdir(exist_ok=True, parents=True)
            shutil.copyfile(issued / rel, dest)
        return
    script = [here / "front.py", stage, role, kind]
    if kind == "rank":
        cmd = uv + [here / "continuity.py", stage, role]
    elif kind == "atlas":
        cmd = uv + script
    else:
        cmd = [
            blender,
            "-b",
            "-t",
            "3",
            "--factory-startup",
            "--python-exit-code",
            "1",
            "-P",
            script[0],
            "--",
            *script[1:],
        ]
    subprocess.run(cmd, env=env, cwd=root, check=True)


def run(role, steps):
    stage = base / "_scratch" / role
    stage.mkdir(exist_ok=True, parents=True)
    assert (out / (role + "Design.svg")).is_file(), role
    # Never project a stale body through fresh equipment cuts.
    if steps.startswith(("atlas", "rank")) and CATALOG[role][-1] == "foot":
        source = stage / (role + "Source.npz")
        if (
            not source.exists()
            or max(
                (here / f).stat().st_mtime
                for f in ["watch.py", "devices.py", "finery.py", "border_grip.py"]
            )
            > source.stat().st_mtime
        ):
            steps = ("model,atlas,bake," if steps.startswith("rank") else "model,") + steps
    for op in steps.split(","):
        start = time.perf_counter()
        job(role, stage, op)
        print(role, op, "seconds", round(time.perf_counter() - start, 1), flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("roles", nargs="+", choices=CATALOG)
    p.add_argument("--steps", default="model,atlas,bake,rank,proof")
    a = p.parse_args()
    if os.getenv("EMPIRE_FRONTIER_TICKET") == "1":
        for r in a.roles:
            run(r, a.steps)
    else:
        subprocess.run(
            [
                "node",
                "tools/job-lock/cli.mjs",
                "run",
                "--resource",
                "light",
                "--name",
                "border-" + "-".join(a.roles),
                "--",
                sys.executable,
                "-B",
                str(Path(__file__).resolve()),
                *sys.argv[1:],
            ],
            env=dict(env, EMPIRE_FRONTIER_TICKET="1"),
            cwd=root,
            check=True,
        )
