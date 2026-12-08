"""Publish a dated comparison batch or assemble a verified, offline review index."""
import argparse
from html import escape
import json
from pathlib import Path
import re

from PIL import Image, ImageDraw

from task271_review_data import digest, OUT
from task271_review_pages import WIDTH, PAPER, txt, picture
from task274_batch_pages import ROLE, card
from task274_review_pages import html
from task274_dec09_review_sources import BASE, HERE, ROOT, WORK, vat_digest


CUES = {
    "aqueduct_cistern": "水道拱口连接蓄水院，水池居中。",
    "stable": "前沿的马栏、饲槽和开放的马棚区别于民居。",
    "olive_estate": "低墙内的橄榄树冠与作坊一同组成庄园。",
    "terraced_vineyard": "顺着阶地抬升的行列作物与坡面。",
    "theme_barracks": "训练院、军旗和拜占庭式的砖石外墙。",
    "guild_armory": "露出陈列构件的工坊，与有高炉的熔炼场不同。",
    "dromon_fire_ship": "细长的船身和艏部的喷火装置。",
    "camel_rider": "坐鞍在高驼峰后，长颈与马的轮廓明显不同。",
    "carbine_dragoon": "斜背火铳，骑乘时枪身伸出肩后。",
    "cavalry_archer": "马背上的轻装射手，弓在身体外侧。",
    "hand_cannoneer": "手中短铳粗大，枪口伸在身前。",
    "hussar_raider": "轻骑鞍装与驰援武器，不带重甲马裙。",
    "knight": "人马披挂厚甲，侧影比近旁的侦骑厚重。",
    "scout_cavalry": "裸露马肩，身上是轻装而非整副具装。",
    "pavise_warden": "高过腰腹的大盾构成正面轮廓。",
    "organ_gun": "并排的一束炮管搭在同一副轮架上。",
    "landmark_feudal_eco": "商会金库由封闭的贮藏主楼和迎街入口组成。",
    "landmark_feudal_mil": "军工工坊以侧院与宽阔的出入口组织建筑。",
    "landmark_castle_eco": "修院以侧堂簇拥主堂，与相邻世俗建筑区别开来。",
    "landmark_castle_mil": "军学院以设防主屋和演练庭院组成。",
    "landmark_imperial_eco": "交易所用开阔的迎客面组织市集与附屋。",
    "landmark_imperial_mil": "军械地标以储械工坊和装运场面向道路。",
}
GROUPS = {"RZ01":"紫宸样片返修", "RI01":"赤铁样片返修"}


def heading(group, records):
    if group in GROUPS:
        return GROUPS[group]
    return ("紫宸" if records[0]["model"]["archStyle"] == "byzantine_med" else "赤铁") + (
           "建筑" if records[0]["kind"] == "building" else "单位") + " · " + group


def png(canvas, destination):
    canvas.convert("RGB").quantize(colors=256, method=Image.Quantize.MEDIANCUT,
                                  dither=Image.Dither.NONE).save(destination, optimize=True)


def furnace_pixels(directory):
    key="v2_bellows_foundry_ironforge_guild"
    with Image.open(directory/(key+"-new-blue-24.png")) as a, Image.open(directory/(key+"_cold-new-blue-24.png")) as b:
        hot,cold=a.convert("RGB"),b.convert("RGB")
    # Fixed 24px world view, origin top left. ROI frames the visible mouth without the blue banner.
    samples=[(x,y,hot.getpixel((x,y)),cold.getpixel((x,y))) for y in range(11,14) for x in range(7,11)]
    warm=[s for s in samples if s[2][0]-s[3][0]>=50 and s[2][0]-s[2][2]>=45]
    if not warm:
        raise ValueError("No distinguishable warm furnace mouth at native 24px")
    x,y,h,c=max(warm,key=lambda s:s[2][0]-s[3][0])
    return dict(seat="blue",roi=[7,11,10,13],criterion="hot.R-cold.R>=50 && hot.R-hot.B>=45",
                warmPixels=len(warm),peakXY=[x,y],peakHot=h,peakCold=c)


def seat_pixels24(folder, key):
    with Image.open(folder/(key+"-new-blue-24.png")) as blue, Image.open(folder/(key+"-new-red-24.png")) as red:
        pairs=zip(blue.convert("RGBA").get_flattened_data(),red.convert("RGBA").get_flattened_data(),strict=True)
        solid=[(b,r) for b,r in pairs if min(b[3],r[3])>=128]
    count=sum(r[0]-b[0]>=10 and b[2]-r[2]>=10 for b,r in solid)
    return [count,len(solid)]


def page(group):
    work=WORK/"review"/group
    records=json.loads((work/"records.json").read_text(encoding="utf-8"))
    receipts=json.loads((work/"receipt.json").read_text(encoding="utf-8"))
    items={x["id"]:x for x in receipts["items"]}
    if len(records)!=len(items) or len(records)>8:
        raise ValueError(f"Invalid batch size {group}")
    name="task274-dec09-"+group.lower()
    heat=furnace_pixels(work) if group=="RI01" else None
    plates=[]; links=[]; sections=[]; signed=[]
    # At most three contact sheets, plus up to two same-country streets.
    chunk = (len(records) if group=="RZ01" else (len(records)+1)//2 if group=="RI01" else (len(records)+2)//3)
    for pos in range(0,len(records),chunk):
        panels=[]
        for row in records[pos:pos+chunk]:
            key=row["id"]; item=items[key]; role=row["role"]
            if role in {"iron_rail_depot","steam_foundry"}:
                # Content IDs predate the historical art direction; label what the player sees.
                row["name"]={"iron_rail_depot":"木轨转运站","steam_foundry":"铸造工坊"}[role]
            folder=HERE/"authoring"/("desktop" if row["kind"]=="unit" else "building-atlases")
            file=folder/(key+".glb")
            if digest(file)!=item["current"] or not (0<item["triangles"]<=6000):
                raise ValueError(f"Unmatched source or budget for {key}")
            if "cue" not in row and role not in ROLE:
                row["cue"]=CUES[role]
            panels.append((row,card(row,item,work,file,{})))
            evidence=dict(id=key,source=file.relative_to(ROOT).as_posix(),sha256=item["current"],
                          previous=item["before"],previousTitle=item["beforeTitle"],
                          triangles=item["triangles"],dye=item["dye"])
            if role in {"fire_ship","transport_ship","fishing_boat"}:
                evidence["seatPixels24"]=seat_pixels24(work,key)
            vat=folder/"vat"/key
            if vat.is_dir():
                evidence["vat"]={f.name:vat_digest(f) for f in (vat/n for n in ("vat.json","positions.png","normals.png"))}
                meta=json.loads((vat/"vat.json").read_text(encoding="utf-8"))
                if meta["sourceSha256"]!=item["current"]:
                    raise ValueError(f"Stale VAT for {key}")
            signed.append(evidence)
        filename=f"{name}-{pos//chunk+1:02}.png"
        extra = 352 if group=="RI01" and pos==0 else 0
        height=sum(im.height for _,im in panels)+extra
        sheet=Image.new("RGB",(WIDTH,height),PAPER)
        y=0
        for row,im in panels:
            key=row["id"]; title=escape(row["name"])
            links.append(f'<a href="#{key}">{title}</a>')
            sections.append(f'<article id="{key}"><div class="frame" style="aspect-ratio:{WIDTH}/{im.height}">'
                            f'<a href="{filename}"><img src="{filename}" alt="{title}：37° 新旧蓝红、原生 24 px" '
                            f'style="transform:translateY(-{100*y/height:.8f}%)"></a></div></article>')
            sheet.paste(im,(0,y))
            y+=im.height
        if extra:
            d=ImageDraw.Draw(sheet)
            for index,(role,label) in enumerate((("bellows_foundry","正常 / 暖橙炉口"),
                                                 ("bellows_foundry_cold","停炉 / 炭灰与焦渣"))):
                x=22+index*683
                txt(d,x,y+6,label,19,bold=True)
                picture(sheet,work/(role+".png"),x,y+39,(417,255))
                rec=next(row for row in records if row["role"]==role)
                tiny=work/(rec["id"]+"-new-blue-24.png")
                picture(sheet,tiny,x+453,y+54)
                picture(sheet,tiny,x+450,y+108,(96,96),True)
                txt(d,x+449,y+232,"24 px / 4×",15)
            txt(d,22,y+315,f'蓝方原生 24 px 炉口：{heat["warmPixels"]} 个明显增暖像素。最强点 {tuple(heat["peakXY"])}，热 {tuple(heat["peakHot"])} / 冷 {tuple(heat["peakCold"])}。',17)
            sections.append(f'<section><h2>炉口与焦渣</h2><div class="frame" style="aspect-ratio:{WIDTH}/{extra}"><a href="{filename}"><img src="{filename}" alt="高炉冷热对照近景和原生像素" style="transform:translateY(-{100*y/height:.8f}%)"></a></div></section>')
        png(sheet,OUT/filename)
        plates.append(filename)
    scenes=[]
    for i,street in enumerate(receipts["streets"],1):
        src=work/street["image"]
        if digest(src)!=street["sha256"]:
            raise ValueError(f"Street photograph changed: {src}")
        filename=f"{name}-street-{i}.png"
        with Image.open(src) as im:
            canvas=Image.new("RGBA",im.size,PAPER)
            canvas.alpha_composite(im.convert("RGBA"))
            if group=="RI01":
                scenes.append((canvas,street))
                continue
            png(canvas,OUT/filename)
        plates.append(filename)
        title=escape(street.get("title","同国组合街景"))
        sections.append(f'<section><h2>{title}</h2><a href="{filename}"><img src="{filename}" alt="{title}"></a></section>')
    if scenes:
        strip=Image.new("RGB",(scenes[0][0].width,sum(im.height+58 for im,_ in scenes)),PAPER)
        draw=ImageDraw.Draw(strip)
        y=0
        for im,street in scenes:
            txt(draw,20,y+15,street["title"],21,bold=True)
            strip.paste(im,(0,y+58))
            y+=im.height+58
        filename=f"{name}-street-1.png"
        png(strip,OUT/filename)
        plates.append(filename)
        sections.append(f'<section><h2>矿场总览与木轨细部</h2><a href="{filename}"><img src="{filename}" alt="矿场、马蹄和木轨轮缘"></a></section>')
    if len(plates)>5:
        raise ValueError(f"Too many plates for {group}")
    data=dict(baseline=BASE,group=group,title=heading(group,records),items=signed,vatJsonDigest="sha256(lf)",
        plates={f:digest(OUT/f) for f in plates},streets=[s["entries"] for s in receipts["streets"]])
    if heat:
        data["furnace24"]=heat
    signed_json=json.dumps(data,ensure_ascii=False,separators=(",",":")).replace("<","\\u003c")
    body='<p>左至右：旧蓝、本轮蓝、本轮红、旧红。相机与世界尺度相同；小图是原生 24 px 及最近邻放大。</p>'
    vessels=[(r["name"],item["seatPixels24"]) for r,item in zip(records,signed,strict=True) if "seatPixels24" in item]
    if vessels:
        body+='<p>信号旗 / 原生 24 px 可辨蓝红像素：'+"；".join(f'{escape(name)} {n}/{total}' for name,(n,total) in vessels)+'。统计仅计两席均覆盖半像素以上的船身。</p>'
    body+='<nav>'+"".join(links)+'</nav>'+"".join(sections)
    body+='<script id="signed-assets" type="application/json">'+signed_json+'</script>'
    (OUT/(name+".html")).write_text(html(data["title"],body),encoding="utf-8")
    print(group,len(signed),len(plates),flush=True)


def read_receipt(file):
    document=file.read_text(encoding="utf-8")
    match=re.search(r'<script id="signed-assets" type="application/json">(.*?)</script>',document)
    return json.loads(match.group(1))


def previous_pages():
    targets = {
        "task274-pz01-index.html": ("rz01", "三重墙与穹顶教堂"),
        "task274-pi01-index.html": ("ri01", "炉坊、火铳卫兵与木轨矿场"),
        "task274-mechanisms.html": ("ri01", "高炉冷热与焦渣"),
    }
    for name,(group,subject) in targets.items():
        link = f"task274-dec09-{group}.html"
        if not (OUT/link).is_file():
            raise FileNotFoundError(link)
        file = OUT/name
        original = file.read_text(encoding="utf-8")
        if 'name="asset-source-commit"' in original:
            continue
        revised=original.replace("<title>",f'<meta name="asset-source-commit" content="{BASE}"><title>',1)
        revised=revised.replace("</h1>",f'</h1><p><strong>历史快照 · {BASE}</strong>：本页照片和 SHA 指向该提交时的资产。'
            f'<a href="{link}">查看 12 月 9 日返修：{subject}</a>。</p>',1)
        if revised==original:
            raise ValueError(name)
        file.write_text(revised,encoding="utf-8")


def operator_check(group, needs_fix):
    path=OUT/("task274-dec09-"+group.lower()+".html")
    data=read_receipt(path)
    rows=[]
    for item in data["items"]:
        source=ROOT/item["source"]
        if digest(source)!=item["sha256"]:
            raise ValueError(f"Unreviewed revision: {source}")
        for name,sha in item.get("vat",{}).items():
            if vat_digest(source.parent/"vat"/source.stem/name)!=sha:
                raise ValueError(f"Unreviewed VAT: {source} {name}")
        rows.append((item["id"],item["sha256"]))
    if not set(needs_fix)<=dict(rows).keys():
        raise ValueError(f"Unknown model in {group}: {needs_fix}")
    report=dict(group=group,page=path.name,pageSha256=digest(path),accepted=dict((k,h) for k,h in rows if k not in needs_fix),
        needsFix=dict((k,h) for k,h in rows if k in needs_fix),plates=data["plates"])
    (WORK/"review"/group/"qa.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")


def index(groups):
    pages=[]
    for group in groups:
        path=OUT/("task274-dec09-"+group.lower()+".html")
        meta=read_receipt(path)
        check=json.loads((WORK/"review"/group/"qa.json").read_text(encoding="utf-8"))
        if check["needsFix"] or check["pageSha256"]!=digest(path) or check["accepted"]!={r["id"]:r["sha256"] for r in meta["items"]}:
            raise ValueError(f"Final review still pending for {group}")
        for file,sha in meta["plates"].items():
            if digest(OUT/file)!=sha:
                raise ValueError(file)
        for item in meta["items"]:
            source=ROOT/item["source"]
            if digest(source)!=item["sha256"]:
                raise ValueError(source)
            for name,sha in item.get("vat",{}).items():
                if vat_digest(source.parent/"vat"/source.stem/name)!=sha:
                    raise ValueError((source,name))
        pages.append((path,meta))
    repairs=sum(len(m["items"]) for _,m in pages if m["group"] in GROUPS)
    full=[m for _,m in pages if m["group"] not in GROUPS]
    count=sum(len(m["items"]) for m in full)
    body=f'<p>样片返修 {repairs} 件（两张分表），两国全量 {len(full)} 批 {count} 件。旧版与借模对照固定于 {BASE}；建筑另附同国组合街景。</p>'
    for group in ("返修","紫宸建筑","紫宸单位","赤铁建筑","赤铁单位"):
        selected=[(f,m) for f,m in pages if (group in m["title"])]
        if selected:
            body+=f'<section><h2>{group}</h2><ul>'
            for file,meta in selected:
                names="、".join(re.findall(r'<a href="#v2_[a-z0-9_]+">([^<]+)</a>',file.read_text(encoding="utf-8")))
                body+=f'<li><a href="{file.name}">{meta["title"]}</a> · {len(meta["items"])} 件<br><small>{names}</small></li>'
            body+='</ul></section>'
    (OUT/"task274-dec09-index.html").write_text(html("紫宸与赤铁 · 资产审片",body),encoding="utf-8")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("groups",nargs="+")
    parser.add_argument("--index",action="store_true")
    parser.add_argument("--mark",action="store_true",help="Record operator review of the photographs for these batches")
    parser.add_argument("--needs-fix",nargs="*",default=[])
    parser.add_argument("--history",action="store_true")
    args=parser.parse_args()
    if args.history:
        previous_pages()
    elif args.mark:
        for group in args.groups:
            operator_check(group,args.needs_fix)
    elif args.index:
        index(args.groups)
    else:
        for group in args.groups:
            page(group)
