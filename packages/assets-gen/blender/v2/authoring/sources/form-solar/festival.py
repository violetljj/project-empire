"""Run patterns.py first, then: python -B festival.py Balam Kot --publish.
Stock poses are under ATELIER/{Jade,Court,Banner,Civic}; all work is per pattern.
"""

from pathlib import Path
import argparse
import os
import shutil
import subprocess
import sys
import time
from codex_sun import roll as catalog, here, concepts


def run_key(key, args):
    role = catalog[key]
    asset = role.asset
    stage = args.stage.resolve() / key
    stage.mkdir(parents=True, exist_ok=True)
    issued = stage / "issued"
    root = args.atelier.resolve()
    (root / "Solar").mkdir(parents=True, exist_ok=True)
    shutil.copyfile(concepts / (key + "Design.svg"), root / "Solar" / (key + "Design.svg"))
    tools = [shutil.which("uv.exe") or shutil.which("uv"), "run", "--offline", "--python", "3.12"]
    for pkg in [
        "embreex==4.4.0.post1",
        "xatlas==0.0.11",
        "numpy==2.3.5",
        "scipy==1.18.1",
        "pillow==12.2.0",
        "meshoptimizer==0.2.30a0",
        "fast-simplification==0.2.0",
    ]:
        tools.extend(["--with", pkg])
    tools.extend(["python", "-B"])
    blend = [args.blender, "-b", "-t", "3", "--factory-startup", "--python-exit-code", "1", "-P"]
    commands = {
        "stage": [*blend, here / "sun_stage.py", "--", root, stage, key],
        "cuts": [*tools, here / "poly.py", stage, key],
        "bake": [*blend, here / "movement.py", "--", stage, key],
        "outline": [*tools, here / "poly.py", "refresh", stage, key],
        "verify": [
            "node",
            "packages/assets-gen/qa/vat-bounds.mjs",
            "--model",
            issued / "desktop" / (asset + ".glb"),
            "--vat",
            issued / "desktop/vat" / asset,
        ],
    }
    env = dict(
        os.environ,
        OPENBLAS_NUM_THREADS="1",
        OMP_NUM_THREADS="3",
        MKL_NUM_THREADS="1",
        EMPIRE_AUTHORING_ROOT=str(issued),
    )
    for mark, cmd in list(commands.items())[list(commands).index(args.begin) :]:
        when = time.perf_counter()
        print(key, mark, flush=True)
        log = stage / (mark + ".log")
        with log.open("wb") as file:
            code = subprocess.call(cmd, env=env, stdout=file, stderr=subprocess.STDOUT)
        print(key, mark, "code", code, "elapsed", round(time.perf_counter() - when, 2), flush=True)
        if code:
            return False
    if args.publish:
        # Only copy complete, validated packages back to authoring.
        assert all(
            (issued / "desktop/vat" / asset / filename).is_file()
            for filename in ("positions.png", "normals.png", "vat.json")
        )
        for rel in ["desktop/" + asset + ".glb", "sources/form-guard/reference/" + asset + ".json"] + [
            "desktop/vat/" + asset + "/" + x for x in ("positions.png", "normals.png", "vat.json")
        ]:
            target = here.parents[1] / rel
            target.parent.mkdir(exist_ok=True, parents=True)
            temp = target.with_suffix(target.suffix + ".part")
            shutil.copyfile(issued / rel, temp)
            for attempt in range(24):
                try:
                    temp.replace(target)
                    break
                except PermissionError:
                    if attempt == 23:
                        raise
                    time.sleep(0.25)
        print("published", asset, flush=True)
    return True


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("keys", nargs="+", choices=list(catalog))
    p.add_argument("--begin", default="stage")
    p.add_argument("--stage", type=Path, default=here.parents[6] / "tmp" / here.name / "_scratch")
    p.add_argument("--atelier", type=Path, default=Path("F:/Atelier"))
    p.add_argument("--blender", default="F:/SteamLibrary/steamapps/common/Blender/blender.exe")
    p.add_argument("--publish", action="store_true")
    args = p.parse_args()
    failed = [key for key in args.keys if not run_key(key, args)]
    print("failed", failed, flush=True)
    sys.exit(int(bool(failed)))
