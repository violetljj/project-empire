"""Resolve the audited historical route or the last approved object, never an invented donor."""
from functools import lru_cache
from html.parser import HTMLParser
import json
from pathlib import Path
import shutil
import subprocess

from task271_review_data import ATLAS, BASELINE, DESKTOP, GATE, HOUSE, MARKET, OFFICIAL, OUT, REPO, digest

FULL = REPO / "tmp/task-271/full"
WORK = FULL / "review"
PILOT = "c54bbdf0"
KING_W = "v2_king_west_europe"
KING_E = "v2_king_steppe_nomad"
REWORK = (OFFICIAL, GATE, HOUSE, MARKET, KING_W, KING_E)
CIVS = {"east_asia": "玄曜", "desert_oasis": "新月", "west_europe": "圣盾", "steppe_nomad": "苍穹"}
ARCHIVE = Path("packages/assets-gen/blender/v2/authoring")


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def historical(revision, relative):
    path = WORK / "baseline" / revision / relative
    if not path.exists():
        data = subprocess.check_output(["git", "cat-file", "blob", f"{revision}:{relative.as_posix()}"], cwd=REPO)
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_bytes(data)
    return path


def frozen(revision, key, kind):
    folder = ARCHIVE / ("desktop" if kind == "unit" else "building-atlases")
    main = historical(revision, folder / (key + ".glb"))
    if kind == "unit":
        for name in ("vat.json", "positions.png", "normals.png"):
            historical(revision, folder / "vat" / key / name)
    return main


def legacy_scene(key):
    """Freeze the actual converted GLB while it still matches the tracked historical source."""
    rel=Path("models/v2")/(key+".glb")
    archive=historical(BASELINE,Path("packages/client/public/assets")/rel)
    cached=WORK/"baseline"/BASELINE/"converted"/rel
    stamp=cached.with_suffix(".receipt.json")
    if cached.exists() and stamp.exists():
        receipt=read(stamp)
        if digest(archive)!=receipt["source"] or digest(cached)!=receipt["desktop"]:
            raise ValueError(f"{key}: frozen desktop receipt does not match source and model")
        return cached,dict(source="desktop GLB + conversion receipt",conversion=receipt)
    desktop=REPO/"crates/empire-client/assets"
    receipt_file=desktop/".desktop-cache"/(str(rel)+".json")
    if receipt_file.is_file():
        receipt=read(receipt_file)
        if digest(archive)==receipt["source"] and digest(desktop/rel)==receipt["desktop"]:
            cached.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(desktop/rel,cached)
            shutil.copyfile(receipt_file,stamp)
            return cached,dict(source="desktop GLB + conversion receipt",conversion=receipt)
    # After scratch cleanup and conversion to the new model, use the *tracked* old scene;
    # explicitly record which representation was rendered rather than claiming a cache hit.
    return archive,dict(source="tracked pre-conversion GLB",path="packages/client/public/assets/"+rel.as_posix())


@lru_cache
def audit():
    data = read(REPO / "tmp/task-271/audit.json")
    if data["head"] != BASELINE:
        raise ValueError("Expected the audited TASK-271 start revision")
    return {r["requestedId"]:r for v in data["styles"].values() for r in v["rows"]}


@lru_cache
def definitions():
    path = historical(BASELINE, Path("crates/empire-client/src/host/registry.generated.json"))
    return {unit["id"]:unit for unit in read(path)["entities"]}


def civilization(key):
    return next(c for c in CIVS if "_"+c in key)


@lru_cache
def plan():
    file=FULL/"plan.json"
    if file.is_file():
        return read(file)
    batches={};records={}
    for info in published().values():
        batches[info["batch"]]=list(info["assets"])
        records.update(info["records"])
    if not records:
        raise FileNotFoundError(f"Provide the replayable batch plan at {file}")
    return dict(batches=batches,records=records)


@lru_cache
def published():
    class Evidence(HTMLParser):
        active=False
        def handle_starttag(self,tag,attrs):
            self.active=tag=="script" and dict(attrs).get("id")=="signed-assets"
        def handle_endtag(self,tag):
            if tag=="script":
                self.active=False
        def handle_data(self,text):
            if self.active:
                self.info=json.loads(text)
    result={}
    for html in OUT.glob("task271-full-*-index.html"):
        p=Evidence()
        p.feed(html.read_text(encoding="utf-8"))
        result[p.info["batch"]]=p.info
    return result


def data_for(key):
    spec = plan()["records"][key]
    if not (REPO/"tmp/task-271/audit.json").exists():
        archive=next(p["assets"][key] for p in published().values() if key in p["assets"])
        return {prop:archive[prop] for prop in ("id","name","style","kind","previous")}
    if key in REWORK:
        kind = "building" if key in (GATE, HOUSE, MARKET) else "unit"
        name = {GATE:"坊门", HOUSE:"民居", MARKET:"商栈", OFFICIAL:"巡坊官吏", KING_W:"国王", KING_E:"国王"}[key]
        return dict(id=key, name=name, style=civilization(key), kind=kind, previous={
            "route":"reviewed", "kind":kind, "id":key, "revision":PILOT, "label":"最近已审同名实物"})
    style, role, logical = (spec[f] for f in ("style","role","logicalKey"))
    if role in {"ward_complete","ward_incomplete","mercenary_arrival"}:
        name = {"ward_complete":"成坊 · 完整围墙与坊门","ward_incomplete":"未成坊 · 残墙边界",
                "mercenary_arrival":"雇佣兵到达标识"}[role]
        return dict(id=key, name=name, style=style, kind="building", previous={
            "route":"none","id":None,"revision":BASELINE,"label":"旧客户端不绘制这一状态"})
    if role.startswith("town_center_"):
        age = {"dark":"黑暗时代","feudal":"封建时代","castle":"城堡时代"}[spec["age"]]
        return dict(id=key,name="城镇中心 · "+age,style=style,kind="building",previous={
            "route":"ownGLB","id":key,"revision":BASELINE,"label":"原有同国时代模型",
            "lookup":"正式实体默认 dark；时代变体按旧归档单独比较。"})
    row = audit().get(key) or audit()["v2_"+logical+"_"+style]
    route = row["normal"]
    previous = dict(route=route["kind"], id=route["model"], lookup=row["normalKey"], revision=BASELINE)
    if route["kind"] == "mass":
        fp = row["footprint"]
        previous.update(footprint=[fp["tilesX"], fp["tilesY"]], tags=definitions()[row["id"]]["tags"],
                        label="旧桌面建筑体块")
    else:
        previous["label"] = {"foreign":"旧桌面借模", "shared":"共享静态模型", "ownGLB":"原有同国静态模型"}[route["kind"]]
    if row["showcase"] and (row["specialKey"] != row["normalKey"] or row["showcase"] != route):
        previous["showcase"] = {"lookup":row["specialKey"], **row["showcase"]}
    name=row["name"]
    if role.startswith("house_"):
        name += " · "+{"tier1":"一级", "tier3":"三级", "v2":"二级 / 变化二", "v3":"二级 / 变化三"}[role[6:]]
    return dict(id=key, name=name, style=style, kind=row["kind"], previous=previous)


def component(key, signature):
    return WORK / "components" / key / signature


def locate(key, preferred=None):
    candidates = ([preferred / (key+".glb")] if preferred else []) + [ATLAS / (key+".glb"), DESKTOP / (key+".glb")]
    return next(p for p in candidates if p.is_file())


def confirm(path, signature):
    actual = digest(path)
    if actual != signature:
        raise ValueError(f"{path}: expected {signature}, found {actual}")
    vat = path.parent / "vat" / path.stem / "vat.json"
    if vat.is_file() and read(vat)["sourceSha256"] != signature:
        raise ValueError(f"{vat}: baked from another source")


def tint_required(key, bones):
    # The registry includes ships, artillery and riderless animals as units.
    # The planner identifies infantry and cavalry; the skeleton also catches an
    # independently skinned human in another batch (rather than classing a hull as a human).
    if key.startswith(("v2_archer_","v2_heavy_crossbowman_","v2_cavalry_archer_","v2_repeater_crossbowman_")):
        return True
    human_roster=any(key in plan()["batches"][batch] for batch in ("F01","F02","M01"))
    human_skin="Head" in bones and ("Hand.L" in bones or "Fore.L" in bones)
    return civilization(key)=="east_asia" and (key==OFFICIAL or human_roster or human_skin)
