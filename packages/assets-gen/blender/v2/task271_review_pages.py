"""Publish the six signed pilot reviews as five local PNGs and a self-contained HTML index."""
import argparse
from functools import lru_cache
from html import escape
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from PIL import Image, ImageDraw, ImageFont

sys.dont_write_bytecode=True
from task271_review_data import (BASELINE,CARAVAN,CIVS,GATE,HOUSE,MARKET,NAMES,OFFICIAL,OUT,ROUTES,
                                UNITS,WELL,WORK,checked_current,civ,digest,old_static)

WIDTH=1400
PAPER="#f6f3ea"
PANEL="#eae8dc"
INK="#273430"
SUB="#52615a"
RULE="#bdc3b3"
CIV_INK={"east_asia":"#804733","desert_oasis":"#84643a"}
PLATES={"east-buildings":(GATE,HOUSE),"oasis-buildings":(WELL,MARKET),"units":(OFFICIAL,CARAVAN)}
INDEX="task271-pilots-index.html"


@lru_cache
def font(size,bold=False):
    return ImageFont.truetype("C:/Windows/Fonts/"+("msyhbd.ttc" if bold else "msyh.ttc"),size)


def txt(draw,x,y,value,size=17,color=INK,bold=False):
    draw.text((x,y),value,font=font(size,bold),fill=color,anchor="lt")


def picture(canvas,path,x,y,size=None,nearest=False):
    with Image.open(path) as src:
        im=src.convert("RGBA")
    if size:
        im=im.resize(size,Image.Resampling.NEAREST if nearest else Image.Resampling.LANCZOS)
    canvas.paste(im,(x,y),im.getchannel("A"))


def row(canvas,top,left,title,photos,folder):
    d=ImageDraw.Draw(canvas)
    d.rectangle((left,top,left+663,top+364),fill=PANEL)
    txt(d,left+15,top+13,title,20,bold=True)
    if not photos:
        txt(d,left+115,top+160,"无独立坊门可绘制",27,SUB)
        txt(d,left+95,top+211,"旧成坊是规则状态，不是场上的门或方盒。",17,SUB)
        return
    for j,tag in enumerate(photos):
        x=left+12+j*325
        picture(canvas,folder/(tag+".png"),x,top+69,(218,218))
        txt(d,x+5,top+319,("蓝方","红方")[j],15,SUB)
        # The first swatch is exactly 24 screen pixels in the original PNG.
        picture(canvas,folder/(tag+"-24.png"),x+263,top+109)
        picture(canvas,folder/(tag+"-24.png"),x+220,top+157,(96,96),True)
        txt(d,x+225,top+264,"24 px／4×",13,SUB)


def actions(canvas,top,folder,meta):
    d=ImageDraw.Draw(canvas)
    arts=meta["actions"]
    n=len(meta["clips"])
    sections=(("动作槽",arts[:n]),("行走　／　同一循环的四个步相",arts[n:n+4]),
              ("税册核验　／　手部近摄" if meta["id"]==OFFICIAL else "停市等候",arts[n+4:]))
    for j,(heading,photos) in enumerate(sections):
        y=top+j*230
        d.line((28,y,WIDTH-28,y),fill=RULE)
        txt(d,28,y+11,heading,19,bold=True)
        cell=(WIDTH-56)//len(photos)
        for i,item in enumerate(photos):
            x=28+i*cell
            d.rectangle((x,y+43,x+cell-7,y+220),fill=PANEL)
            picture(canvas,folder/item["photo"],x+(cell-183)//2,y+45,(183,149))
            label=(item["label"]+"  " if item["label"] else "")+f'{item["clip"]}  F{item["frame"]:03d}'
            txt(d,x+10,y+197,label,14)


def unit_card(meta,folder):
    key=meta["id"]; style=civ(key)
    has_alias="showcaseAlias" in meta
    h=606+(102 if has_alias else 0)+(742 if key in UNITS else 0)
    canvas=Image.new("RGB",(WIDTH,h),PAPER);d=ImageDraw.Draw(canvas)
    d.rectangle((0,0,WIDTH,5),fill=CIV_INK[style])
    txt(d,28,22,CIVS[style]+"  /  "+NAMES[key],34,bold=True)
    txt(d,30,76,key,16,SUB);txt(d,942,31,f"{meta['triangles']:,} 实绘三角",21,bold=True)
    txt(d,942,73,f'GLB SHA-256  {meta["sha256"][:16]}',15,SUB)
    top=119
    row(canvas,top,28,"上轮　／　"+ROUTES[key][1],[] if key==GATE else ["old-blue","old-red"],folder)
    row(canvas,top,709,"本轮　／　"+NAMES[key],["new-blue","new-red"],folder)
    txt(d,28,504,ROUTES[key][2],17)
    vals=meta["colors"]
    def read(pair):
        n,den=pair
        return f"{n:,}/{den:,}（{100*n/den:.1f}%）"
    txt(d,28,539,f'37° 共同镜头及世界尺度　／　新版两席可辨：37° {read(vals["inspect37"])}；原生 24 px {read(vals["native24"])}。',17,SUB)
    shapes=", ".join(dict.fromkeys(f'{x["size"][0]}×{x["size"][1]}' for x in meta["images"]))
    details="内嵌图："+shapes
    if "vat" in meta:
        details+="　／　VAT 位置、法线："+"，".join(f"{w}×{h}" for w,h in meta["vat"])
    if key==GATE:
        details+="　／　门节只供成坊状态试摆；未成坊不放本件。"
    txt(d,28,573,details,15,SUB)
    y=604
    if key in UNITS:
        gait=meta["gait"]
        txt(d,28,y+5,f'行速 {gait["speed"]:.2f} 格/秒 × 步态 {gait["duration"]:.3f} 秒 = {gait["advance"]:.3f} 格/圈　／　实测支撑滑移 {gait["slide"]:.4f} 格',16,SUB)
        y+=40
    if has_alias:
        d.rectangle((28,y,WIDTH-28,y+93),fill=PANEL)
        picture(canvas,folder/"alias-blue.png",39,y+2,(88,88))
        picture(canvas,folder/"alias-red.png",131,y+2,(88,88))
        txt(d,235,y+21,"坊城专测中的另一条旧路由",18,bold=True)
        txt(d,235,y+54,f'ward_official → villager → {meta["showcaseAlias"]["id"]}；这不是官吏自己的旧模型。',15,SUB)
        y+=102
    if key in UNITS:
        actions(canvas,y,folder,meta)
    return canvas


def street_card(style,folder):
    canvas=Image.new("RGB",(WIDTH,1090),PAPER);d=ImageDraw.Draw(canvas)
    title="坊门与中轴" if style=="east_asia" else "水井与商路"
    d.rectangle((0,0,WIDTH,5),fill=CIV_INK[style])
    txt(d,30,24,CIVS[style]+"  /  "+title,37,bold=True)
    txt(d,32,82,"四种真实模型在同一三维场景中布置；固定 37° 镜头与光照。",18,SUB)
    picture(canvas,folder/"street.png",0,111)
    note=("南侧坊门、低宅、巡坊官吏、本国黑暗时代城镇中心。门节沿中轴试摆，不代表客户端已接入成坊状态。"
          if style=="east_asia" else "井是聚落中心，商栈面向弯曲商路，驼队沿路经过；后方为本国黑暗时代城镇中心。")
    txt(d,32,1053,note,17,SUB)
    return canvas


class Records(HTMLParser):
    def handle_starttag(self,tag,attrs):
        self.active=tag=="script" and dict(attrs).get("id")=="signed-assets"
    def handle_endtag(self,tag):
        if tag=="script":
            self.active=False
    def handle_data(self,data):
        if getattr(self,"active",False):
            self.data=json.loads(data)


def html(stamps,streets,parts):
    document=[]
    nav=[]
    for key in NAMES:
        name=escape(CIVS[civ(key)]+NAMES[key])
        file,y,height,total=parts[key]
        nav.append(f'<a href="#{key}">{name}</a>')
        document.append(f'<article id="{key}"><header><h2>{name}</h2><a href="{file}">完整图版 ↗</a></header>'
            f'<div class="crop" style="aspect-ratio:{WIDTH}/{height}"><img src="{file}" alt="{name}实物对照与显色读数" '
            f'style="transform:translateY(-{100*y/total:.10f}%)"></div></article>')
    gallery=[]
    for style in CIVS:
        path="task271-pilots-street-"+style.replace("_","-")+".png"
        gallery.append(f'<a href="{path}"><img src="{path}" alt="{CIVS[style]}四件实物构成的三维街景"></a>')
    payload=json.dumps({"baseline":BASELINE,"assets":stamps,"streets":streets},ensure_ascii=False,separators=(",",":")).replace("<","\\u003c")
    return f'''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>玄曜与新月 · 六件样片 | 代号：帝国</title><style>
*{{box-sizing:border-box}}body{{margin:0;background:#f6f3ea;color:#273430;font:16px/1.55 "Microsoft YaHei",sans-serif}}
main{{max-width:1448px;padding:36px 24px;margin:auto}}h1,h2{{margin:.2em 0}}h1{{font-size:40px;letter-spacing:.02em}}h2{{font-size:23px}}
a{{color:#365853;text-underline-offset:.2em}}.towns{{display:grid;grid-template-columns:1fr 1fr;gap:18px;margin:1.4em 0}}img{{width:100%;display:block}}
header,nav{{display:flex;align-items:center;justify-content:space-between;gap:16px;flex-wrap:wrap}}nav{{justify-content:start;padding:.8em 0}}
.method{{font-size:14px;color:#56645a;max-width:76em}}article{{border-top:2px solid #919e87;margin-top:26px;padding-top:12px;scroll-margin:12px}}.crop{{overflow:hidden}}
</style><main><h1>玄曜与新月 · 六件样片</h1><div class="towns">{"".join(gallery)}</div>
<nav aria-label="样片">{"".join(nav)}</nav>
<p class="method">旧版依据 {BASELINE[:8]} 的桌面查找顺序及资产。借用模型取实际 GLB／VAT；体块按旧占位生成器复现，坊门旧状态不补画。
图为 Blender 同尺复拍与独立场景摆设，不是游戏运行截图。24 px 由原图在线性光下按面积缩小；可辨色的分母为两席 α≥192 的交集，分子要求红、蓝对应通道差均≥10。</p>
{"".join(document)}</main><script type="application/json" id="signed-assets">{payload}</script></html>'''


def publish(expected):
    if set(expected)!=set(NAMES):
        raise ValueError("A complete, externally confirmed six-asset SHA list is required")
    audit_path=WORK.parent/"audit.json"
    if audit_path.is_file():
        audit=json.loads(audit_path.read_text(encoding="utf-8"))
        if audit["head"]!=BASELINE:
            raise ValueError("Historical routes must come from the reviewed baseline")
        audited={r["requestedId"]:r for c in audit["styles"].values() for r in c["rows"]}
    else:
        history=Records()
        history.feed((OUT/INDEX).read_text(encoding="utf-8"))
        audited={key:m["resolver"] for key,m in history.data["assets"].items() if key!=GATE}
    stamps={};folders={};streets={}
    for key in NAMES:
        _,sha=checked_current(key)
        folder=WORK/"components"/key/sha
        m=json.loads((folder/"stamp.json").read_text(encoding="utf-8"))
        if sha!=expected[key] or m["sha256"]!=sha or m["baseline"]!=BASELINE:
            raise ValueError(f"{key}: finalized model or historical route differs")
        if key!=GATE:
            route=audited[key]
            if route["normal"]["model"]!=m["previous"].get("id") or (key==OFFICIAL and route["showcase"]["model"]!=m["showcaseAlias"]["id"]):
                raise ValueError(f"{key}: displayed old model differs from the desktop audit")
            m["resolver"]={f:route[f] for f in ("normalKey","specialKey","normal","showcase")}
        for name,signature in m["pictures"].items():
            if digest(folder/name)!=signature:
                raise ValueError(f"{key}: changed picture {name}")
        if key in UNITS:
            clip=next(c for c in m["clips"] if c["name"]=="walk")
            metric=WORK.parent/("official" if key==OFFICIAL else "caravan")/"metrics.json"
            if metric.exists():
                gait=json.loads(metric.read_text(encoding="utf-8-sig"))[key]
                if gait["sha256"]!=sha:
                    raise ValueError(f"{key}: gait metrics do not match the review specimen")
                duration=clip["durationSeconds"]
                m["gait"]={"speed":gait["speed"],"slide":gait["slide"],"duration":duration,"advance":duration*gait["speed"]}
            else:
                history=Records();history.feed((OUT/INDEX).read_text(encoding="utf-8"))
                prior=history.data["assets"][key]
                if prior["sha256"]!=sha:
                    raise ValueError(f"{key}: no matching gait measurement")
                m["gait"]=prior["gait"]
        stamps[key]=m;folders[key]=folder
    for style in CIVS:
        folder=WORK/"streets"/style
        m=json.loads((folder/"stamp.json").read_text(encoding="utf-8"))
        if len({x["id"] for x in m["objects"]})!=4 or digest(folder/"street.png")!=m["sha256"]:
            raise ValueError(f"{style}: expected four distinct 3D inputs and the signed render")
        for item in m["objects"]:
            key=item["id"]
            if item["sha256"]!=(expected[key] if key in expected else digest(old_static(key))):
                raise ValueError(f"{style}: stale street instance {key}")
        streets[style]=m
    with TemporaryDirectory(dir=WORK) as d:
        stage=Path(d);parts={}
        for group,keys in PLATES.items():
            name=f"task271-pilots-{group}.png"
            tiles=[unit_card(stamps[k],folders[k]) for k in keys]
            sheet=Image.new("RGB",(WIDTH,sum(im.height for im in tiles)),PAPER);y=0
            for key,im in zip(keys,tiles,strict=True):
                sheet.paste(im,(0,y));parts[key]=(name,y,im.height,sheet.height);y+=im.height
            sheet.save(stage/name)
        for style in CIVS:
            street_card(style,WORK/"streets"/style).save(stage/("task271-pilots-street-"+style.replace("_","-")+".png"))
        (stage/INDEX).write_text(html(stamps,streets,parts),encoding="utf-8")
        for image in stage.glob("*.png"):
            os.replace(image,OUT/image.name)
        os.replace(stage/INDEX,OUT/INDEX)
    print(OUT/INDEX)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expected",type=Path,help="JSON mapping every pilot ID to its final SHA-256")
    args=parser.parse_args()
    if args.expected:
        expected=json.loads(args.expected.read_text(encoding="utf-8-sig"))
    else:
        history=Records();history.feed((OUT/INDEX).read_text(encoding="utf-8"))
        expected={key:item["sha256"] for key,item in history.data["assets"].items()}
    publish(expected)
