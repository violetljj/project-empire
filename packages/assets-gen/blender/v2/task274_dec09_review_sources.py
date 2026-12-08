"""Immutable TASK-274 comparisons: store only the selected blobs under tmp, not a second checkout."""
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
BASE = "30af4ab4"
WORK = ROOT/"tmp/task-274/dec09-review"
OLD = WORK/"baseline"/"packages/assets-gen/blender/v2"
PILOTS = {
    "v2_bellows_foundry_ironforge_guild": "building",
    "v2_bellows_foundry_ironforge_guild_cold": "building",
    "v2_monastery_byzantine_med": "building",
    "v2_theodosian_bastion_byzantine_med": "building",
    "v2_hand_cannoneer_guard_ironforge_guild": "unit",
    "v2_timber_rail_depot_ironforge_guild": "building",
    "v2_horse_ore_cart_ironforge_guild": "unit",
}
AUTHOR = "packages/assets-gen/blender/v2/authoring"
BROWSER = "packages/client/public/assets/models/v2"


def vat_digest(path):
    data=path.read_bytes()
    if path.name=="vat.json":
        data=data.replace(b"\r\n",b"\n")
    return sha256(data).hexdigest()


@lru_cache
def tree():
    paths = subprocess.check_output(["git", "ls-tree", "-r", "--name-only", BASE, "--", AUTHOR, BROWSER], cwd=ROOT)
    return set(paths.decode().splitlines())


def materialise(relative):
    dest = WORK/"baseline"/relative
    if not dest.is_file():
        dest.parent.mkdir(exist_ok=True, parents=True)
        payload = subprocess.check_output(["git","show",f"{BASE}:{relative}"], cwd=ROOT)
        dest.write_bytes(payload)
    return dest


def original(key, kind):
    directory = "desktop" if kind == "unit" else "building-atlases"
    candidates = [f"{AUTHOR}/{directory}/{key}.glb", f"{BROWSER}/{key}.glb"]
    path = next((f for f in candidates if f in tree()), None)
    if not path:
        raise FileNotFoundError(f"{BASE} has no {kind} reference {key}")
    if kind == "unit":
        vat = f"{AUTHOR}/desktop/vat/{key}"
        if vat+"/vat.json" in tree():
            for name in ("vat.json","positions.png","normals.png"):
                materialise(f"{vat}/{name}")
    return materialise(path)


if __name__ == "__main__":
    for key,kind in PILOTS.items():
        print(original(key,kind).relative_to(WORK))
