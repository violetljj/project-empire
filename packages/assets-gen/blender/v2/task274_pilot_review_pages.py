"""Publish the pilot casebooks from the signed third-pair photographs."""
import argparse
from html import escape
import json
from pathlib import Path
from shutil import copy2

from PIL import Image, ImageDraw

from task271_review_data import DESKTOP, OUT, digest
from task271_review_pages import INK, PAPER, PANEL, SUB, WIDTH, row, txt
from task274_review_pages import html


REVIEWS={
    "nordic": {
        "title":"霜狼公国 · 海湾三件样片",
        "nation":"nordic_viking",
        "ids":("v2_mead_hall_nordic_viking","v2_viking_longboat_nordic_viking","v2_shield_swordsman_nordic_viking"),
        "scenes":(("nordic-shore","顺岸而建 · 两座错转长屋、长船、守岸步兵"),
                  ("nordic-wall","盾墙 · 三人均取 GLB 的 brace 槽")),
    },
    "solaris": {
        "title":"曦阳神国 · 山脊三件样片",
        "nation":"meso_sun",
        "ids":("v2_sun_pyramid_meso_sun","v2_farm_meso_sun","v2_jaguar_warrior_meso_sun"),
        "scenes":(("solaris-ridge","同国组合 · 中轴通向神殿，两翼生产坡面"),
                  ("solaris-stages","神殿四态 · 左起低祭台、两层神龛、三层、四层")),
    },
}


def retained_glb(key):
    name=key+".glb"
    unit=DESKTOP/name
    return unit if unit.is_file() else DESKTOP.parent/"building-atlases"/name


def write_card(item,folder):
    height=890 if item["actions"] else 649
    canvas=Image.new("RGB",(WIDTH,height),PAPER)
    d=ImageDraw.Draw(canvas)
    d.rectangle((0,0,WIDTH,6),fill="#65704f" if "霜狼" in item["name"] else "#9b5239")
    txt(d,28,22,item["name"],34,bold=True)
    txt(d,30,77,item["model"],16,SUB)
    txt(d,976,29,f'{item["triangles"]:,} 实绘三角',23,bold=True)
    txt(d,976,76,"GLB "+item["sha256"][:16],15,SUB)
    row(canvas,123,28,item["before"],["old-blue","old-red"],folder)
    row(canvas,123,709,"本轮模型",["new-blue","new-red"],folder)
    txt(d,28,510,"一眼靠什么认出它："+item["cue"],23,bold=True)
    sizes=sorted({(p["size"][0],p["size"][1]) for p in item["textures"]})
    maps=" / ".join(f"{x}×{y}" for x,y in sizes)
    n,total=item["colors"]["inspect37"]
    details=f"37° 可辨阵营色 {n/total:.1%}　·　内嵌 {maps}　·　24 px 原尺寸与 4 倍并排"
    txt(d,28,554,details,17,SUB)
    if item["actions"]:
        action=item["actions"][0]
        txt(d,28,619,"行进帧　／　VAT 四个步相",20,bold=True)
        with Image.open(folder/action["path"]) as strip:
            for i,(clip,frame) in enumerate(action["frames"]):
                x=28+i*338
                d.rectangle((x,658,x+330,848),fill=PANEL)
                s=strip.height
                pose=strip.crop((i*s,0,(i+1)*s,s)).convert("RGBA")
                pose.thumbnail((190,179),Image.Resampling.LANCZOS)
                canvas.paste(pose,(x+68,663),pose)
                txt(d,x+10,816,f"{clip}  F{frame:03}",14,INK)
    return canvas


def publish(root,civ):
    spec=REVIEWS[civ]
    artifacts=[]
    stamp={}
    for index,key in enumerate(spec["ids"],1):
        folder=root/key
        item=json.loads((folder/"receipt.json").read_text(encoding="utf-8"))
        assert digest(retained_glb(item["model"]))==item["sha256"],key
        assert all(digest(folder/path)==sha for path,sha in item["pictures"].items()),key
        name=f"task274-{civ}-{index:02}.png"
        card=write_card(item,folder)
        card.save(OUT/name,optimize=True)
        title=escape(item["name"])
        artifacts.append(f'<article id="{key}"><h2>{title}</h2><p>{escape(item["cue"])}</p>'
                         f'<a href="{name}"><img src="{name}" width="{card.width}" height="{card.height}" alt="{title} 37 度蓝红、旧版和 24 像素对照"></a></article>')
        stamp[key]={k:v for k,v in item.items() if k not in {"pictures","actions"}}
    for slug,title in spec["scenes"]:
        photo=root/(slug+".png")
        proof=json.loads((photo.with_suffix(".json")).read_text(encoding="utf-8"))
        assert digest(photo)==proof["sha256"],slug
        assert all(digest(retained_glb(k))==sha for k,sha in proof["models"].items()),slug
        name="task274-"+photo.name
        copy2(photo,OUT/name)
        artifacts.append(f'<section><h2>{escape(title)}</h2><a href="{name}">'
                         f'<img src="{name}" width="1260" height="720" alt="{escape(title)}"></a></section>')
        stamp[slug]=proof
    data=json.dumps(stamp,separators=(",",":"),ensure_ascii=False).replace("<","\\u003c")
    bodies=f'<p><a href="../../../../../docs/art/civs/{spec["nation"]}/town-form.md">材质、色板和城镇形态</a>　·　<a href="task274-livery-index.html">上一段换装索引</a></p>'
    if civ=="solaris":
        bodies+="<p>分层是四件独立资产，当前样片不含阶段触发接线。</p>"
    bodies+="".join(artifacts)+f'<script type="application/json" id="signed-assets">{data}</script>'
    (OUT/f"task274-{civ}-pilot-index.html").write_text(html(spec["title"],bodies),encoding="utf-8")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("civ",choices=REVIEWS)
    p.add_argument("--review",type=Path,required=True)
    a=p.parse_args()
    publish(a.review,a.civ)
