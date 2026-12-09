"""Frozen 274 comparison roster and GLB/VAT input contracts for TASK-280 units."""
from functools import lru_cache
from hashlib import sha256
from html import unescape
import json
from pathlib import Path
import re

from task280_review_data import BASE, HERE, OUT, ROOT, STUDIO, blob, dump, sha, signed

WORK = ROOT / "tmp/task-280/unit-review"
CURRENT = HERE / "authoring/desktop"
ARCHIVE = WORK / "baseline" / BASE
GROUPS = {"IU01": 6, "IU02": 6, "IU03": 7, "IV01": 6, "IV02": 7}
TRIO = tuple(f"v2_{role}_ironforge_guild" for role in ("archer", "heavy_crossbowman", "halberdier"))
VAT = ("vat.json", "positions.png", "normals.png")


@lru_cache
def roster(group):
    text = blob(f"{STUDIO}/previews/task274-dec09-{group.lower()}.html").decode()
    rows = [(key, unescape(name)) for key, name in re.findall(r'<a href="#(v2_[a-z0-9_]+)">([^<]+)</a>', text)]
    if len(dict(rows)) != GROUPS[group] or len(rows) != GROUPS[group]:
        raise ValueError(f"Unexpected roster for {group}")
    return rows


def files(key):
    return [Path(key+".glb"), *(Path("vat") / key / filename for filename in VAT)]


def hash_file(path):
    data = path.read_bytes()
    if path.name == "vat.json":
        data = data.replace(b"\r\n", b"\n")
    return sha256(data).hexdigest()


@lru_cache
def archived(key):
    for relative in files(key):
        data = blob(f"{STUDIO}/authoring/desktop/{relative.as_posix()}")
        target = ARCHIVE/relative
        if not target.exists() or sha(target) != sha256(data).hexdigest():
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
    return ARCHIVE


def signature(root, key):
    glb = root/(key+".glb")
    folder = root/"vat"/key
    model_sha = sha(glb)
    info = json.loads((folder/"vat.json").read_text(encoding="utf-8"))
    if info["sourceSha256"] != model_sha or info["assetId"] != key:
        raise ValueError(f"{key}: GLB/VAT do not form one release")
    return model_sha, {filename: hash_file(folder/filename) for filename in VAT}, info


def timing(info):
    return [(c["name"], c["frameCount"], c["durationSeconds"]) for c in info["clips"]]


def photo_dir(group, key):
    return WORK / group / key


def output(group):
    return OUT / ("task280-"+group.lower()+".html")
