"""Frozen review roster and original, byte-exact TASK-274 comparison models."""
from functools import lru_cache
from hashlib import sha256
from html import unescape
import json
import os
from pathlib import Path
import re
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
REWORK = os.environ.get("TASK280_BUILDING_PASS") == "rework"
BASE = "b7c675cb" if REWORK else "01c05cec"
PREFIX = "task280-r" if REWORK else "task280-"
INDEX = "task280-rework.html" if REWORK else "task280-index.html"
STREET_IMAGE = "task280-rework-street.png" if REWORK else "task280-street.png"
STUDIO = "packages/assets-gen/blender/v2"
ATLAS = HERE / "authoring/building-atlases"
OUT = HERE / "previews"
WORK = ROOT / "tmp/task-280" / ("rework" if REWORK else "review")
HEAT = "v2_bellows_foundry_ironforge_guild"
GROUPS = tuple(f"B{i:02d}" for i in range(1, 7))


def sha(path):
    return sha256(path.read_bytes()).hexdigest()


def blob(relative):
    return subprocess.check_output(["git", "cat-file", "blob", f"{BASE}:{relative}"], cwd=ROOT)


@lru_cache
def roster(group):
    if group not in GROUPS:
        raise ValueError(f"Unknown review batch: {group}")
    archived = blob(f"{STUDIO}/previews/task274-dec09-i{group.lower()}.html").decode()
    rows = [(model, unescape(name)) for model, name in
            re.findall(r'<a href="#(v2_[a-z0-9_]+)">([^<]+)</a>', archived)]
    if group == "B01":
        rows.append((HEAT, "鼓风高炉 · 热态"))
    if len(rows) != 7 or len(dict(rows)) != 7:
        raise ValueError(f"Unexpected signed roster for {group}")
    return rows


def archived(model):
    relative = f"{STUDIO}/authoring/building-atlases/{model}.glb"
    data = blob(relative)
    path = WORK / "baseline" / BASE / (model + ".glb")
    if not path.is_file() or sha(path) != sha256(data).hexdigest():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    return path


def current(model):
    return ATLAS / (model + ".glb")


def dump(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def signed(path):
    text = path.read_text(encoding="utf-8")
    return json.loads(re.search(r'<script id="signed-data" type="application/json">(.*?)</script>', text)[1])
