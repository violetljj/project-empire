"""TASK-274 37-degree comparisons. All old models come from the signed revision."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import sys
from tempfile import TemporaryDirectory

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import bpy
from mathutils import Vector

from task274_batch_review import image_set, render_batch, source_shape
from task271_review_data import digest
from task274_dec09_review_sources import BASE, OLD, PILOTS, WORK, original, vat_digest
import task271_review_studio as art


def changed_sources(records, out):
    """Reuse the published photographs only for their exact source and VAT."""
    signed=HERE/"previews"/("task274-dec09-"+out.name.lower()+".html")
    if not signed.is_file() or not (out/"receipt.json").is_file():
        return records
    text=signed.read_text(encoding="utf-8")
    snapshot=json.loads(re.search(r'<script id="signed-assets" type="application/json">(.*?)</script>',text)[1])
    if snapshot["baseline"]!=BASE or [r["id"] for r in records]!=[p["id"] for p in snapshot["items"]]:
        return records
    changed=[]
    for row,expected in zip(records,snapshot["items"],strict=True):
        folder = "desktop" if row["kind"]=="unit" else "building-atlases"
        path=HERE/"authoring"/folder/(row["id"]+".glb")
        vat=path.parent/"vat"/row["id"]
        if digest(path)!=expected["sha256"] or any(vat_digest(vat/f)!=sha for f,sha in expected.get("vat",{}).items()):
            changed.append(row)
    return changed


def photographs(records, work, archive, out, scratch, *, streets):
    changed=changed_sources(records,out) if streets and not out.name.startswith("R") else records
    if len(changed)==len(records) or (changed and any(row["kind"]=="building" for row in records)):
        render_batch(records,work,archive,out,scratch,streets=streets)
        return
    if not changed:
        return
    patch=scratch/"rephotographed"
    render_batch(changed,work,archive,patch,scratch,streets=False)
    prior=json.loads((out/"receipt.json").read_text(encoding="utf-8"))
    updated={item["id"]:item for item in json.loads((patch/"receipt.json").read_text(encoding="utf-8"))["items"]}
    for index,item in enumerate(prior["items"]):
        key=item["id"]
        if key in updated:
            for filename in patch.glob(key+"-*.png"):
                shutil.copy2(filename,out/filename.name)
            prior["items"][index]=updated[key]
    # Batch pages read individual model rows; aggregate raw sheets remain debug-only.
    (out/"receipt.json").write_text(json.dumps(prior,ensure_ascii=False),encoding="utf-8")


REPAIR = {
    "RZ01": [
        ("theodosian_bastion", "三重城墙", "塔身以方整砌块与十字饰面辨认，三道墙层层抬高。"),
        ("monastery", "穹顶教堂", "侧面半穹顶簇拥开窗鼓座；环形饰带标出阵营。"),
    ],
    "RI01": [
        ("bellows_foundry", "正常高炉", "炉口以暖橙色发亮，水轮与风箱在旁。"),
        ("bellows_foundry_cold", "停炉", "炉前团块焦渣高低不一；炉膛熄灭，不发光。"),
        ("hand_cannoneer_guard", "火铳卫兵", "深色短袄上斜过阵营肩带，帽檐缠同色布条。"),
        ("timber_rail_depot", "木轨矿场", "木轨外有带土石肌理的接坡；木轮与马蹄共用行走面。"),
        ("horse_ore_cart", "马拉矿车", "前蹄着实在碎石路上；后方木轮的轮缘与木轨相切。"),
    ],
}


def repaired(group):
    style = "byzantine_med" if group == "RZ01" else "ironforge_guild"
    rows = []
    for role, name, cue in REPAIR[group]:
        key = ("v2_bellows_foundry_ironforge_guild_cold" if role == "bellows_foundry_cold" else f"v2_{role}_{style}")
        rows.append(dict(id=key, kind=PILOTS[key], name=name, role=role, cue=cue,
                         previousId=key, previousKind=PILOTS[key], model={"archStyle":style,"footprintTiles":[2,2]}))
    return rows


def inputs(records):
    records = [dict(row, animatedRoot=str(HERE/"authoring/desktop"), architectureRoot=str(HERE/"authoring/building-atlases")) for row in records]
    for row in records:
        prev = row.get("old", {})
        key = row.get("previousId") or prev.get("model")
        if key:
            kind = row.get("previousKind") or ("unit" if prev.get("kind") in {"foreign","role","ownVAT","alias","shared"} and row["kind"] == "unit" else "building")
            original(key, kind)
            row.update(previousId=key, previousKind=kind)
    return records


def pilots_before(scratch):
    rows = []
    hashes = {}
    for key, kind in PILOTS.items():
        path = original(key, kind)
        shape, _ = source_shape(path, scratch)
        rows.append([(shape, "blue"), (shape, "red")])
        hashes[key] = digest(path)
    scene = bpy.data.scenes.new("Archived pilots")
    image_set(scene, rows, art.GAME_DIRECTION, WORK/"baseline-pilots.png")
    (WORK/"baseline-pilots.json").write_text(json.dumps({"revision":BASE, "models":hashes},indent=2), encoding="utf-8")


def cli():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", action="store_true")
    parser.add_argument("--groups", nargs="+")
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("--only", nargs="+", help="Proof only; never publish a partial batch")
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    os.environ["TASK271_REVIEW_GPU"] = "1"
    WORK.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=WORK) as temp:
        if args.baseline:
            bpy.ops.wm.read_factory_settings(use_empty=True)
            pilots_before(Path(temp))
        if args.groups:
            manifest = json.loads(args.manifest.read_text(encoding="utf-8")) if args.manifest else {}
            for group in args.groups:
                records = repaired(group) if group in REPAIR else manifest[group]
                if args.only:
                    records = [row for row in records if row["role"] in args.only]
                records = inputs(records)
                out = WORK / ("proof" if args.only else "review") / group
                photographs(records, WORK, OLD, out, Path(temp), streets=not args.only and group!="RI01")
                if group == "RI01" and not args.only:
                    from task274_guild_yard import guild_yard
                    by_role = {r["role"]:r for r in records}
                    yard = [by_role[k] for k in ("bellows_foundry","timber_rail_depot",
                                                 "horse_ore_cart","hand_cannoneer_guard")]
                    receipt = json.loads((out/"receipt.json").read_text(encoding="utf-8"))
                    receipt["streets"] = guild_yard(yard, WORK, out, Path(temp))
                    for label in ("bellows_foundry","bellows_foundry_cold"):
                        path = HERE/"authoring/building-atlases"/(by_role[label]["id"]+".glb")
                        scene = bpy.data.scenes.new(label+" hearth")
                        art.attach(scene, art.static(path), "blue")
                        art.shoot(scene,out/(label+".png"),(Vector((-.399,-.17,.205)),.91),
                                  484,296,(.61,-1.80,.90))
                        bpy.data.scenes.remove(scene)
                    (out/"receipt.json").write_text(json.dumps(receipt, ensure_ascii=False), encoding="utf-8")
                (out/"records.json").write_text(json.dumps(records, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    cli()
