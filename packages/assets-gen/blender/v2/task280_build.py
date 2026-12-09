"""Rebuild TASK-280 iron guild architecture, leaving the signed cold state untouched.

Blender -b -P task280_build.py -- v2_bellows_foundry_ironforge_guild [more IDs]
Use --output to pack an isolated proof instead of publishing to building-atlases.
"""
import argparse
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
AUTHORING = HERE / "authoring" / "building-atlases"
HOT = "v2_bellows_foundry_ironforge_guild"
STYLE = "ironforge_guild"


def main():
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(HERE))
    import build_slice_atlases as atlas

    entries = {
        row["id"]: row for row in json.loads((AUTHORING / "manifest.json").read_text(encoding="utf8"))
        if row["archStyle"] == STYLE and row["id"] not in (
            HOT + "_cold", "v2_timber_rail_depot_ironforge_guild"
        )
    }
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ids", nargs="+", choices=sorted(entries))
    parser.add_argument("--output", type=Path, default=AUTHORING)
    parser.add_argument("--source-root", type=Path, help="Keep the signed multi-material GLBs for ground and surface inspection")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])

    # Only this authoring pass dispatches the hot variant to the new furnace recipe.
    # The legacy state workshop remains available for reproducing its original cold mesh.
    atlas.WORKSHOPS[HOT] = ("task280_hot_foundry", "build")
    atlas.ATLAS = args.output.resolve()
    atlas.ATLAS.mkdir(parents=True, exist_ok=True)
    scratch = HERE.parents[3] / "tmp" / "task-280" / "bake"
    scratch.mkdir(parents=True, exist_ok=True)
    for identity in args.ids:
        with TemporaryDirectory(prefix=identity + "-", dir=scratch) as folder:
            work = Path(folder)
            raw = args.source_root or work / "unpacked"
            raw.mkdir(parents=True, exist_ok=True)
            atlas.build(entries[identity], raw, work)


if __name__ == "__main__":
    main()
