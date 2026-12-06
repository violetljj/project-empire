"""Sources of the six pilot plates; old means the desktop resolver at the audited revision."""
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess

HERE=Path(__file__).resolve().parent
REPO=HERE.parents[3]
WORK=REPO/"tmp/task-271/review"
OUT=HERE/"previews"
BASELINE="2a6153660f423693e2370cfa0312cfcdf83b39eb"
ATLAS=HERE/"authoring/building-atlases"
DESKTOP=HERE/"authoring/desktop"
GATE="v2_ward_gate_east_asia"
HOUSE="v2_house_east_asia"
OFFICIAL="v2_ward_official_east_asia"
WELL="v2_oasis_well_desert_oasis"
MARKET="v2_market_desert_oasis"
CARAVAN="v2_trade_cart_desert_oasis"
UNITS={OFFICIAL,CARAVAN}
CIVS={"east_asia":"玄曜","desert_oasis":"新月"}
NAMES={GATE:"坊门",HOUSE:"民居",OFFICIAL:"巡坊官吏",WELL:"商路水井",MARKET:"商栈",CARAVAN:"骆驼商队"}
ROUTES={
    GATE:("none","旧版没有坊门模型","成坊是派生状态；旧客户端不消费该状态，成坊和未成坊都没有独立门节。"),
    HOUSE:("hall","2×2 建筑占位","标准开局和坊城专测均为建在石基上的灰色坡顶体块，非玄曜民居模型。"),
    OFFICIAL:("sword","跨国借模 · 圣盾剑盾兵","普通局借圣盾剑盾兵；坊城专测的开局键是 villager，另借圣盾村民。"),
    WELL:("sword","跨国借模 · 圣盾剑盾兵","标准开局与商道专测均借圣盾剑盾兵；后者的查找键为 outpost。"),
    MARKET:("hall","3×3 建筑占位","旧版普通 market 走石基坡顶体块，不是绿洲大巴扎。"),
    CARAVAN:("cart","中性木车 · v2_cart","旧版以无骨骼的共享木车随实体移动；既没有驼身，也没有旧版步态。"),
}
SWORD="v2_shield_swordsman_west_europe"
VILLAGER="v2_villager_west_europe"
SEATS={"blue":(.16,.36,.78),"red":(.78,.18,.14)}


def civ(key):
    return "east_asia" if key.endswith("_east_asia") else "desert_oasis"


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def current(key):
    if key not in UNITS:
        return ATLAS/(key+".glb")
    folder="official" if key==OFFICIAL else "caravan"
    scratch=WORK.parent/folder/"packed"/(key+".glb")
    return scratch if scratch.is_file() else DESKTOP/(key+".glb")


def checked_current(key):
    path=current(key)
    signature=digest(path)
    if key in UNITS:
        info=json.loads((path.parent/"vat"/key/"vat.json").read_text(encoding="utf-8"))
        if info["sourceSha256"]!=signature:
            raise ValueError(f"{key}: GLB and VAT source signatures differ")
    return path,signature


def baseline_blob(repository_path):
    target=WORK/"baseline"/repository_path
    if not target.exists():
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes(subprocess.check_output(["git","cat-file","blob",f"{BASELINE}:{repository_path}"],cwd=REPO))
    return target


def old_static(key):
    rel=f"models/v2/{key}.glb"
    root=REPO/"crates/empire-client/assets"
    target=WORK/"baseline"/"desktop"/rel
    receipt_path=target.with_suffix(".receipt.json")
    if target.exists() and receipt_path.exists():
        receipt=json.loads(receipt_path.read_text(encoding="utf-8"))
    else:
        receipt=json.loads((root/".desktop-cache"/(rel+".json")).read_text(encoding="utf-8"))
        target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(root/rel,target)
        save_json(receipt_path,receipt)
    donor=baseline_blob("packages/client/public/assets/"+rel)
    if digest(donor)!=receipt["source"] or digest(target)!=receipt["desktop"]:
        raise ValueError(f"{key}: desktop cache does not come from the audited baseline")
    return target


def old_unit(key):
    folder="packages/assets-gen/blender/v2/authoring/desktop"
    path=baseline_blob(f"{folder}/{key}.glb")
    for filename in ("vat.json","positions.png","normals.png"):
        baseline_blob(f"{folder}/vat/{key}/{filename}")
    return path


def save_json(path,data):
    path.parent.mkdir(exist_ok=True,parents=True)
    path.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf-8")
