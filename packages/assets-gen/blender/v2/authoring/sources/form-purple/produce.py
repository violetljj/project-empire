"""python -B produce.py tmp/purple50/_scratch/first Klibanos [--only dress atlas bake audit outline proof].
Copy verified results into authoring only with --publish. Requires the Form2 masters."""

import argparse
import os
import shutil
import subprocess
from pathlib import Path
from time import perf_counter

from catalog import source, themes, unit

blender = os.getenv("BLENDER", "F:/SteamLibrary/steamapps/common/Blender/blender.exe")
uv = ["uv", "run", "--offline", "--python", "3.12"]
for dep in (
    "embreex==4.4.0.post1",
    "xatlas==0.0.11",
    "numpy==2.3.5",
    "scipy==1.18.1",
    "pillow==12.2.0",
    "meshoptimizer==0.2.30a0",
    "fast-simplification==0.2.0",
):
    uv += ["--with", dep]
uv += ["python", "-B", source / "process.py"]
model = [
    blender,
    "-b",
    "-t",
    "3",
    "--factory-startup",
    "--python-exit-code",
    "1",
    "-P",
    source / "process.py",
    "--",
]
env = dict(
    os.environ,
    OMP_NUM_THREADS="2",
    OPENBLAS_NUM_THREADS="1",
    MKL_NUM_THREADS="1",
    PYTHONDONTWRITEBYTECODE="1",
    RAYON_NUM_THREADS="3",
    PYTHONUTF8="1",
)


def build(k, stage, steps):
    stage.mkdir(parents=True, exist_ok=True)
    for step in steps:
        start = perf_counter()
        tool = (
            uv
            if step in ("atlas", "outline")
            or (step == "audit" and k in ("Cheira", "Akontion"))
            else model
        )
        subprocess.run(
            [
                "node",
                "tools/job-lock/cli.mjs",
                "run",
                "--name",
                "purple-" + k + "-" + step,
                "--resource",
                "light",
                "--",
                *tool,
                k,
                stage,
                step,
            ],
            check=True,
            cwd=source.parents[6],
            env=env,
        )
        print(k, step, round(perf_counter() - start, 2), "s incl. queue", flush=True)


def publish(k, stage):
    uid = unit(k)
    files = ["desktop/" + uid + ".glb", "sources/form-guard/reference/" + uid + ".json"]
    files += [
        "desktop/vat/" + uid + "/" + s
        for s in ["vat.json", "positions.png", "normals.png"]
    ]
    import hashlib
    import json

    root = stage / "issued"
    ref = json.loads((root / files[1]).read_bytes())
    meta = json.loads((root / files[2]).read_bytes())
    assert meta["assetId"] == uid and meta["frames"] == len(ref["samples"])
    for i, key in [(0, "source"), (2, "metadata"), (4, "normals")]:
        assert hashlib.sha256((root / files[i]).read_bytes()).hexdigest() == ref[key]
    assert (root / files[3]).is_file() and ref["asset"] == uid
    for item in files:
        dest = source.parents[1] / item
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(root / item, dest)
    print("published", uid, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("roles", nargs="+", choices=list(themes))
    parser.add_argument(
        "--only",
        nargs="*",
        default=["dress", "atlas", "bake", "audit", "outline", "proof"],
    )
    parser.add_argument("--publish", action="store_true")
    args = parser.parse_args()
    for role in args.roles:
        path = (args.work / role).resolve()
        build(role, path, args.only)
        if args.publish:
            publish(role, path)
