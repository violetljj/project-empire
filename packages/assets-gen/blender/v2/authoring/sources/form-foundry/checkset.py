"""Recheck an issued collection in place, even after retiring the staging folder.

Reproducing from E:/rtx, where $src = "packages/assets-gen/blender/v2/authoring/sources":
  python -B $src/form-foundry/ledger.py
  python -B $src/form-foundry/casting.py Crucible
  python -B $src/form-foundry/casting.py Crucible --steps issue
  python -B $src/form-fjord/roll.py
  python -B $src/form-fjord/submit.py Ulf
  python -B $src/form-fjord/submit.py Ulf --steps issue
Check Front, Strip, Fabric (where present), and the Audit before each issue.
After issuing all tags, run python -B $src/form-foundry/checkset.py [--report].
This checks authoring, not installation in the desktop client.
"""

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path
from xml.etree import ElementTree

sys.dont_write_bytecode = True
here = Path(__file__).resolve().parent
sys.path.insert(1, str(here.parent / "form-fjord"))
import design
import ledger
import plates
import roll


def check(job, artist, report):
    base = job.out
    records = json.loads((base / "Roster.json").read_bytes())
    assert records == job.roster()
    assert len({r["key"] for r in records}) == len(job.kits)
    checked = []
    for index, row in enumerate(records):
        key, tag = row["key"], row["tag"]
        draft = Path(row["draft"]).read_text(encoding="utf8")
        ElementTree.fromstring(draft)
        assert draft == artist.draw(tag, job.kits[tag], index), tag
        scene = Path(row["model"])
        with scene.open("rb") as file:
            header = file.read(7)
        assert header == b"BLENDER" or header.startswith(bytes.fromhex("28b52ffd")), scene
        with Path(row["pic"]).open("rb") as file:
            assert file.read(8) == b"\x89PNG\r\n\x1a\n", tag
        audit = json.loads((base / (tag + "Audit.json")).read_bytes())
        assert audit["id"] == key and audit["passVat"] and len(audit["lod"]) == 4, tag
        assert audit["lod"] == json.loads((base / (tag + "LOD.json")).read_bytes())
        for suffix in ["Strip.jpg"] + (["Fabric.jpg"] if "clothFrontBackSquareMetres" in audit else []):
            with (base / (tag + suffix)).open("rb") as file:
                assert file.read(2) == b"\xff\xd8", tag
        glb = f"desktop/{key}.glb"
        vat = f"desktop/vat/{key}/"
        files = [glb, f"sources/form-guard/reference/{key}.json"]
        files.extend(vat + n for n in ("vat.json", "positions.png", "normals.png"))
        assert set(files) == audit["digests"].keys(), tag
        for path in files:
            source = here.parents[1] / path
            assert hashlib.sha256(source.read_bytes()).hexdigest() == audit["digests"][path], source
        with (here.parents[1] / glb).open("rb") as file:
            magic, version, size, length, kind = struct.unpack("<4s4I", file.read(20))
            assert (magic, version, kind) == (b"glTF", 2, 0x4E4F534A)
            doc = json.loads(file.read(length))
            assert file.seek(0, 2) == size
        triangles = [doc["accessors"][m["primitives"][0]["indices"]]["count"] // 3 for m in doc["meshes"]]
        assert triangles == audit["triangles"] and len(triangles) == 4
        checked.append(audit)
    summary = {
        "kits": len(checked),
        "assets": 5 * len(checked),
        "clips": sum(len(d["clips"]) for d in checked),
        "frames": sum(d["frames"] for d in checked),
        "samples": sum(d["frames"] * d["vertices"] for d in checked),
        "sourceTriangles": sum(d["source"] for d in checked),
        "LODs": [
            [min(values), max(values)] for values in zip(*(d["triangles"] for d in checked), strict=True)
        ],
        "gaitPeak": max(
            m["peakFrameStepMm"] for d in checked for k, m in d["gait"].items() if k != "death"
        ),
        "soleLoopMm": max(m["soleLoopMm"] for d in checked for k, m in d["gait"].items() if k != "death"),
    }
    if report:
        (base / "Acceptance.json").write_text(json.dumps(summary, indent=2), encoding="utf8")
    print(base, summary)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", action="store_true")
    args = parser.parse_args()
    check(ledger, plates, args.report)
    check(roll, design, args.report)
