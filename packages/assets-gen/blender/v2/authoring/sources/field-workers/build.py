"""Produce the worker authoring sources, not the desktop deployment."""

import argparse
import os
import subprocess
import sys
from layout import here, stage


def run(*args):
    subprocess.run(args, cwd=here, check=True, env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--blender", default=os.environ.get("BLENDER_BIN", "blender"))
    p.add_argument("--studio", action="store_true", help="also save and render a full-detail Blender file")
    p.add_argument("--motion-only", action="store_true", help="reuse the previously staged male bind mesh")
    p.add_argument("--only", choices=("man", "woman"))
    p.add_argument("--check", action="store_true", help="rebuild privately and compare with checked-in files")
    args = p.parse_args()
    members = [args.only] if args.only else ["man", "woman"]

    def blender(script, *values):
        run(
            args.blender,
            "-b",
            "-t",
            "4",
            "--factory-startup",
            "--python-exit-code",
            "1",
            "-P",
            str(here / script),
            "--",
            *values,
        )

    if "man" in members:
        if not args.motion_only:
            run(sys.executable, "-B", "tailor.py")
            blender("occlusion.py")
            run(sys.executable, "-B", "pigment.py")
        if args.studio:
            blender("studio.py")
    if args.check:
        os.environ["EMPIRE_WORKER_OUTPUT"] = str(stage / "check")
    blender("bake.py", *members)
    if args.check:
        for member in members:
            key = "v2_villager_west_europe_" + member
            for rel in [
                f"desktop/{key}.glb",
                f"sources/field-workers/reference/{key}.json",
                *[f"desktop/vat/{key}/{f}" for f in ("vat.json", "positions.png", "normals.png")],
            ]:

                def read(folder):
                    file = folder / rel
                    return file.read_text("utf8") if rel.endswith(".json") else file.read_bytes()

                if read(stage / "check") != read(here.parents[1]):
                    raise ValueError(f"Different output: {rel}")
            print(f"{key}: reproducible")


if __name__ == "__main__":
    main()
