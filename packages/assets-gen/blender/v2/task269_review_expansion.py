"""Build seven individually auditable VAT spreads; publish only five persistent plates."""

import hashlib
from html import escape
import json
import os
import shutil


REVISION = "f379b9d71926493e2a12290e8bbcd6cb44c0c9c2"
SPEAR = "v2_spearman_steppe_nomad"
WEST_SWORD = "v2_shield_swordsman_west_europe"
EAST_SWORD = "v2_shield_swordsman_steppe_nomad"
WEST_BOW = "v2_archer_west_europe"
EAST_BOW = "v2_archer_steppe_nomad"
MANGUDAI = "v2_steppe_mangudai_steppe_nomad"
KNIGHT = "v2_knight_west_europe"

# label, speed, distribution directory and source identities used by the builders
RECORDS = {
    SPEAR:("苍穹长矛兵",2.00,"line","human-base-male · soldier-workwear　／　长矛：west-europe-spearman"),
    WEST_BOW:("圣盾弓手",1.92,"archers","human-base-male · soldier-workwear　／　长弓臂取自 steppe-composite-bow；十字罩袍与角形箭囊盖"),
    EAST_BOW:("苍穹弓手",1.92,"archers","沿用已审 human-base-male 与 steppe-composite-bow；本次只改队色衣饰，不换动作"),
    WEST_SWORD:("圣盾剑盾兵",1.84,"line","human-base-male · soldier-workwear　／　aegis-sword、aegis-shield，与圣盾重装封盔"),
    EAST_SWORD:("苍穹剑盾兵",1.84,"line","human-base-male · soldier-workwear　／　steppe-sabre、苍穹人字盾与层甲尖盔"),
    MANGUDAI:("蒙古骑射手",3.46,"mangudai","human-base-male · horse-base · soldier-workwear　／　steppe-composite-bow；骑姿引弦"),
    KNIGHT:("圣盾骑士",2.70,"knight","沿用 f379b9d7 已审骑士、马体与剑盾骑枪；本次只缩内嵌图，动作与外置 VAT 不缩"),
}
GROUPS = {
    "steppe-spearman":(SPEAR,),
    "foot-archers":(WEST_BOW,EAST_BOW),
    "shield-swordsmen":(WEST_SWORD,EAST_SWORD),
    "mangudai":(MANGUDAI,),
    "knight-textures":(KNIGHT,),
}
TITLES = {"steppe-spearman":"苍穹长矛兵","foot-archers":"两国步弓手","shield-swordsmen":"两国剑盾兵",
          "mangudai":"蒙古骑射手","knight-textures":"圣盾骑士 · 贴图复核"}


def source_strip(key,width,embedded):
    import task264_review as studio
    from task264_fleet_review import blank

    height = 91
    board = blank(height,width)
    board[0:1,20:width-20,:3] = studio.RULE
    longest = max(max(w,h) for _,w,h,_ in embedded)
    labels = [(18,21,32,studio.INK,"模型与装备来源"),(16,240,32,studio.INK,RECORDS[key][3]),
              (14,21,66,studio.SUB,f"内嵌材质图最长边 {longest} px　／　上限 2048 px。外置 VAT 保留原生精度，不计入该上限。")]
    if key in (WEST_BOW,EAST_BOW,MANGUDAI):
        labels.append((14,750,66,studio.SUB,"37° 蓝红可辨像素须占共同前景的 20% 或以上。"))
    return board,labels


def component_dir(work,key,digest):
    return work/"components"/key/digest


def source_digest(folder,key):
    digest = hashlib.sha256((folder/(key+".glb")).read_bytes()).hexdigest()
    manifest = json.loads((folder/"vat"/key/"vat.json").read_text(encoding="utf-8"))
    if manifest["sourceSha256"]!=digest:
        raise ValueError(f"{key}: source GLB and VAT differ")
    return digest


def gallery(out,work,index):
    nav,entries = [],[]
    for group,parts in index.items():
        title = TITLES[group]
        url = escape(os.path.relpath(out/f"task269-expansion-{group}.png",work).replace(os.sep,"/"))
        total = sum(p["height"] for p in parts)
        top = 0
        for part in parts:
            key,h = part["id"],part["height"]
            name = RECORDS[key][0]
            nav.append(f'<a href="#{key}">{name}</a>')
            entries.append(f'<article id="{key}"><header><h2>{name}</h2><a href="{url}">查看{title}整图</a></header>'
                           f'<div class="window" style="aspect-ratio:1344/{h}"><img src="{url}" alt="{name} 新旧审片" '
                           f'style="transform:translateY(-{100*top/total:.9f}%)"></div></article>')
            top += h
    html = """<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>TASK-269 · 核心军队扩展</title><style>*{box-sizing:border-box}body{max-width:1376px;margin:26px auto;padding:0 16px;color:#1f2f2f;background:#f6f3ea;font:16px/1.5 "Microsoft YaHei",sans-serif}h1{margin:0}
nav{display:flex;gap:22px;flex-wrap:wrap;padding:14px 0}a{color:#425f65}
article{padding-top:14px;margin:24px 0;border-top:1px solid #afb3a5}header{display:flex;align-items:baseline;justify-content:space-between}h2{font-size:23px;margin:0 0 10px}
.window{width:100%;overflow:hidden}.window img{display:block;width:100%;height:auto}</style><h1>核心军队扩展</h1>
<p>七件资产，五张审片图。以下按兵种展示，相同角色的两国步兵收在同一张整图中。旧版基线：f379b9d7。</p>"""
    (work/"index.html").write_text(html+"<nav>"+"".join(nav)+"</nav>"+"".join(entries)+"</html>",encoding="utf-8")


def assemble(out,work,sources,image_name):
    """Only publish units whose rendered signature matches the selected matched source/VAT pair."""
    import numpy as np
    import task264_review as studio
    from task264_fix_review import load_image

    groups = {}
    for group,units in GROUPS.items():
        parts = []
        for key in units:
            digest = source_digest(sources[key],key)
            directory = component_dir(work,key,digest)
            stamp = json.loads((directory/"component.json").read_text(encoding="utf-8"))
            if stamp["baselineRevision"]!=REVISION or stamp["sourceSha256"]!=digest:
                raise ValueError(f"{key}: component is not from the selected expansion baseline and source")
            source = directory/image_name(key)
            if hashlib.sha256(source.read_bytes()).hexdigest()!=stamp["cardSha256"]:
                raise ValueError(f"{key}: component PNG no longer matches its signed render")
            parts.append((source,stamp))
        groups[group] = parts
    out.mkdir(parents=True,exist_ok=True)
    index = {}
    for group,parts in groups.items():
        path = out/f"task269-expansion-{group}.png"
        if len(parts)==1:
            shutil.copyfile(parts[0][0],path)
        else:
            # Stack at the original 1344px width: native thumbnails and pixel counts remain exact.
            pixels = np.concatenate([load_image(p) for p,_ in parts])
            studio.write_board(pixels,[],path)
        index[group] = [stamp for _,stamp in parts]
    gallery(out,work,index)
    (work/"published.json").write_text(json.dumps(index,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")


def run(args,keys,work,out,render_card,image_name,audit):
    import numpy as np

    sources = {key:(args.packed_root/record[2]/"packed" if args.packed_root else args.current)
               for key,record in RECORDS.items()}
    if not args.assemble_only:
        for key in keys:
            folder = sources[key]
            digest = source_digest(folder,key)
            speed = RECORDS[key][1]
            if audit and not np.isclose(audit[key]["speedTilesPerSecond"],speed):
                raise ValueError(f"{key}: card speed and audited speed disagree")
            directory = component_dir(work,key,digest)
            directory.mkdir(parents=True,exist_ok=True)
            render_card(key,args.baseline,folder,args.references,work,directory,
                        {"speedTilesPerSecond":speed},args.inspect_only,expansion=True)
            if args.inspect_only:
                continue
            path = directory/image_name(key)
            with path.open("rb") as f:
                size = f.read(24)
            stamp = {"id":key,"sourceSha256":digest,"baselineRevision":REVISION,
                     "height":int.from_bytes(size[20:24],"big"),"cardSha256":hashlib.sha256(path.read_bytes()).hexdigest()}
            (directory/"component.json").write_text(json.dumps(stamp,indent=2)+"\n",encoding="utf-8")
            print(f"Expansion review: {path}",flush=True)
    if args.assemble_only or (not args.only and not args.inspect_only):
        assemble(out,work,sources,image_name)
