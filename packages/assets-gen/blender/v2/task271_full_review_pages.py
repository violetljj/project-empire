"""Publish source-signed, offline comparison plates from the archived world-camera readbacks."""
import argparse
from html import escape
import json
import math
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

sys.dont_write_bytecode=True
from PIL import Image, ImageDraw
import task271_full_review_data as data
from task271_review_data import digest
from task271_review_pages import WIDTH, PAPER, PANEL, INK, SUB, RULE, txt, picture, row


def percentage(pair):
    n,total=pair
    return f"{n:,}/{total:,}（{100*n/total:.1f}%）" if total else f"{n}/0（无前景）"


def closeup(canvas,d,top,meta,folder):
    # Cut both crops from the SAME world pixel rectangle; no separate zoom-to-fit.
    titles={"v2_ward_gate_east_asia":"门楼 · 正脊、鸱吻和瓦垄",
            "v2_house_east_asia":"民居 · 正脊、鸱吻和翼角",
            "v2_market_desert_oasis":"商栈 · 灰白与暖石灰白穹面",
            "v2_ward_official_east_asia":"官服 · 黑幞头、深色领缘与阵营色袍身"}
    txt(d,28,top,titles.get(meta["id"],"王服 · 冠形、肩部与大氅"),20,bold=True)
    files=[folder/(which+"-blue.png") for which in ("old","new")]
    images=[Image.open(p).convert("RGBA") for p in files]
    b=[im.getchannel("A").point(lambda n:255 if n>=96 else 0).getbbox() for im in images]
    x0=min(v[0] for v in b);x1=max(v[2] for v in b)
    y0=min(v[1] for v in b);y1=max(v[3] for v in b)
    w=max(32,x1-x0);h=min(max(40,round((y1-y0)*.52)),round(w*.94))
    cut=(x0-4,y0-4,x1+4,y0+h)
    for i,im in enumerate(images):
        pix=im.crop(cut); pix.thumbnail((580,204),Image.Resampling.LANCZOS)
        x=28+681*i;d.rectangle((x,top+37,x+663,top+260),fill=PANEL)
        canvas.paste(pix,(x+(664-pix.width)//2,top+44),pix)
        txt(d,x+12,top+44,("上轮","本轮")[i],16,SUB)


def compose(meta,folder):
    key=meta["id"]; old=meta["previous"]; groups=meta.get("actions",[])
    h=645+(282 if key in data.REWORK else 0)+len(groups)*244
    canvas=Image.new("RGB",(WIDTH,h),PAPER);d=ImageDraw.Draw(canvas)
    d.rectangle((0,0,WIDTH,6),fill={"east_asia":"#8e4c36","west_europe":"#3b5969",
                                    "desert_oasis":"#967641","steppe_nomad":"#775143"}[meta["style"]])
    txt(d,28,26,data.CIVS[meta["style"]]+"　／　"+meta["name"],35,bold=True)
    txt(d,29,79,key,17,SUB)
    txt(d,950,29,f'{meta["triangles"]:,} 实绘三角',23,bold=True)
    txt(d,950,77,"GLB　"+meta["sha256"][:16],16,SUB)
    if old["route"]!="none":
        row(canvas,122,28,"上轮　／　"+old["label"],["old-blue","old-red"],folder)
    else:
        d.rectangle((28,122,691,486),fill=PANEL)
        txt(d,43,139,"上轮　／　未渲染",20,bold=True)
        txt(d,87,280,"旧客户端无这一状态物的场景实例。",24,SUB)
    row(canvas,122,709,"本轮　／　"+meta["name"],["new-blue","new-red"],folder)
    subtitle="旧版 "+old["revision"][:8]+"　／　"+(old.get("id") or old["label"])
    if old.get("footprint"):
        subtitle+="　"+ " × ".join(map(str,old["footprint"]))+" 格"
    if old.get("showcase"):
        s=old["showcase"]
        subtitle+="　／　专测旧路由："+s["lookup"]+" → "+(s["model"] or "建筑体块")
    txt(d,28,508,subtitle,17)
    colors=meta["colors"]
    txt(d,28,545,"本轮阵营色　37°："+percentage(colors["inspect37"])+"　／　原生 24 px："+percentage(colors["native24"]),18,bold=True)
    textures="　".join(dict.fromkeys(f'{p["size"][0]}×{p["size"][1]}' for p in meta["images"]))
    info="内嵌贴图　"+textures
    if "vat" in meta:
        info+="　／　VAT 位置、法线　"+"，".join(f"{w}×{h}" for w,h in meta["vat"])
    txt(d,28,583,info,16,SUB)
    if meta.get("oldColors"):
        txt(d,28,610,"上轮同口径　37°："+percentage(meta["oldColors"]["inspect37"])+"　／　24 px："+percentage(meta["oldColors"]["native24"]),15,SUB)
    if meta.get("motion"):
        m=meta["motion"]
        label=f'行速 {m["speed"]:.2f} 格/s　×　walk {m["duration"]:.3f}s　=　{m["advance"]:.3f} 格/剪辑'
        if "slide" in m:
            label+=f'　·　支撑滑移 {m["slide"]:.4f} 格'
        txt(d,706,610,label,15,SUB)
    y=645
    if key in data.REWORK:
        closeup(canvas,d,y,meta,folder); y+=282
    for group in groups:
        frames=group["frames"]; n=len(frames)
        d.line((28,y,WIDTH-28,y),fill=RULE);txt(d,28,y+10,group["title"],19,bold=True)
        with Image.open(folder/group["path"]) as strip:
            strip=strip.convert("RGBA")
        cell=(WIDTH-56)//n
        for i,(clip,f) in enumerate(frames):
            x=28+i*cell
            d.rectangle((x,y+40,x+cell-6,y+229),fill=PANEL)
            s=strip.height
            tile=strip.crop((i*s,0,(i+1)*s,s))
            tile.thumbnail((cell-12,156),Image.Resampling.LANCZOS)
            canvas.paste(tile,(x+(cell-tile.width)//2,y+46),tile)
            txt(d,x+12,y+206,f"{clip}　F{f:03}",15)
        y+=244
    return canvas


def gallery(batch,assets,entries,streets,sequences):
    nav=[];articles=[];towns=[]
    for k,(plate,y,height,total) in entries.items():
        name=escape(data.CIVS[assets[k]["style"]]+assets[k]["name"])
        nav.append(f'<a href="#{k}">{name}</a>')
        articles.append(f'<article id="{k}"><header><h2>{name}</h2><a href="{plate}">完整图版 ↗</a></header>'
            f'<div class="crop" style="aspect-ratio:{WIDTH}/{height}"><img src="{plate}" alt="{name}同尺新旧卡" '
            f'style="transform:translateY(-{100*y/total:.10f}%)"></div></article>')
    for plate in sequences:
        towns.append(f'<a href="{plate}"><img src="{plate}" alt="本批建筑同国三维街景"></a>')
    records={key:data.plan()["records"][key] for key in assets}
    payload=json.dumps(dict(batch=batch,records=records,assets=assets,streets=streets),ensure_ascii=False,separators=(",",":")).replace("<","\\u003c")
    label="四项样片返修与两国王服" if batch=="R01" else "玄曜与新月资产"
    return f'''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{batch} · {label}</title><style>
*{{box-sizing:border-box}}body{{background:{PAPER};color:{INK};font:16px/1.55 "Microsoft YaHei",sans-serif;margin:0}}
main{{max-width:1452px;margin:auto;padding:36px 24px 60px}}h1{{font-size:40px;margin:0}}h2{{font-size:24px;margin:0}}
a{{color:#365a58;text-underline-offset:.18em}}nav,header{{display:flex;gap:15px;align-items:baseline;flex-wrap:wrap}}nav{{margin:18px 0}}
header{{justify-content:space-between}}article{{margin-top:25px;padding-top:12px;border-top:2px solid #95a088;scroll-margin:12px}}article header{{padding-bottom:10px}}
.crop{{overflow:hidden}}img{{display:block;width:100%;height:auto}}.method{{font-size:14px;color:{SUB}}}
</style><main><h1>{batch}　／　{label}</h1><nav>{"".join(nav)}</nav>
<p class="method">上轮与本轮使用同一 37° 正交镜头、照明与世界尺度。24 px 取线性光面积积分，下方 4 倍为最近邻放大。阵营色分母是两席 α≥192 的共同前景，分子是红、蓝对应通道差均≥10 的像素。单位动作来自实际 VAT；街景为真实模型同场摆放，不是游戏运行截图。</p>
{"".join(towns)}{"".join(articles)}</main><script type="application/json" id="signed-assets">{payload}</script></html>'''


def publish(batch):
    ids=data.plan()["batches"][batch]; prefix="task271-full-"+batch.lower()
    assets={};folders={}
    for key in ids:
        path=data.locate(key);signature=digest(path);data.confirm(path,signature)
        folder=data.component(key,signature);folders[key]=folder
        record=data.read(folder/"stamp.json")
        if record["sha256"]!=signature or any(digest(folder/k)!=h for k,h in record["pictures"].items()):
            raise ValueError(f"{key}: source or image signature changed")
        n,d=record["colors"]["inspect37"]
        if record.get("requires20") and n<d*.20:
            raise ValueError(f"{key}: {n}/{d} does not meet the 20% 37° requirement")
        if not record["colors"]["native24"][1]:
            raise ValueError(f"{key}: no solid foreground survives the shared native 24px crop")
        if "clips" in record:
            previous=data.published().get(batch,{}).get("assets",{}).get(key,{})
            speeds=data.FULL/"speeds.json"
            speed_table=data.read(speeds) if speeds.is_file() else {}
            speed=speed_table.get(key,previous.get("motion",{}).get("speed"))
            metrics=data.FULL/("mounted" if batch=="M01" else "foot")/(batch+".json")
            movement=data.read(metrics).get(key,{}) if metrics.exists() else {}
            if movement.get("sha256")==signature:
                speed=movement.get("speed",speed)
            if speed is not None:
                duration=next(c["durationSeconds"] for c in record["clips"] if c["name"]=="walk")
                motion=dict(speed=speed,duration=duration,advance=speed*duration)
                if movement.get("sha256")==signature and "slide" in movement:
                    motion["slide"]=movement["slide"]
                elif previous.get("sha256")==signature and "slide" in previous.get("motion",{}):
                    motion["slide"]=previous["motion"]["slide"]
                record["motion"]=motion
        assets[key]=record
    layout={};street_meta=[];streets=[]
    with TemporaryDirectory(dir=data.WORK,prefix=batch+"-") as temp:
        stage=Path(temp)
        # Even counting the offline HTML itself, the batch ships at most five files.
        stride=3 if len(ids)>6 and any(p["kind"]=="building" for p in assets.values()) else 2
        for i in range(0,len(ids),stride):
            ks=ids[i:i+stride];parts=[compose(assets[k],folders[k]) for k in ks]
            height=sum(p.height for p in parts)
            sheet=Image.new("RGB",(WIDTH,height),PAPER)
            name=prefix+f"-{1+i//stride:02d}.png";y=0
            for key,im in zip(ks,parts,strict=True):
                sheet.paste(im,(0,y));layout[key]=(name,y,im.height,height);y+=im.height
            sheet.save(stage/name)
        folders_street=sorted((data.WORK/batch).glob("street-*/stamp.json"))
        buildings={key for key in ids if assets[key]["kind"]=="building"}; covered=set()
        for fn in folders_street:
            meta=data.read(fn); objects=meta["objects"]
            if not 3<=len({o["id"] for o in objects})<=5 or digest(fn.parent/"street.png")!=meta["photo"]:
                raise ValueError(f"{fn}: invalid street signature or actor count")
            for o in objects:
                if o["id"] in assets and o["sha256"]!=assets[o["id"]]["sha256"]:
                    raise ValueError(f"{fn}: stale {o['id']}")
                covered.add(o["id"])
            street_meta.append(meta)
        if buildings-covered:
            raise ValueError("Missing from the streets: "+", ".join(sorted(buildings-covered)))
        if folders_street:
            name=prefix+"-streets.png";streets.append(name)
            ph=560;pw=700;cols=min(2,len(folders_street))
            sheet=Image.new("RGB",(pw*cols,ph*math.ceil(len(folders_street)/cols)),PAPER)
            d=ImageDraw.Draw(sheet)
            for i,(fn,meta) in enumerate(zip(folders_street,street_meta,strict=True)):
                x=i%cols*pw;y=i//cols*ph
                txt(d,x+16,y+16,f'{data.CIVS[meta["style"]]}　／　街景 {i+1}',24,bold=True)
                picture(sheet,fn.parent/"street.png",x,y+54,(700,452))
                names=[assets[o["id"]]["name"] if o["id"] in assets else
                       {"town_center":"城镇中心","ward_gate":"坊门","market":"商栈","oasis_well":"商路水井",
                        "ward_official":"官吏","trade_cart":"商队","house":"民居","ward_workshop":"坊作坊"}[o["id"][3:].split("_"+meta["style"])[0]]
                       for o in meta["objects"]]
                txt(d,x+16,y+518,"　·　".join(names),15,SUB)
            sheet.save(stage/name)
        index=prefix+"-index.html"
        (stage/index).write_text(gallery(batch,assets,layout,street_meta,streets),encoding="utf-8")
        for p in sorted(stage.glob("*.png")):
            os.replace(p,data.OUT/p.name)
        os.replace(stage/index,data.OUT/index)
    print(f"{batch}: {len(assets)} signed comparisons, {len(street_meta)} streets -> {index}")


def publish_master():
    from task271_full_review_sizes import section as large_assets
    plan=data.plan();all_pages=data.published()
    batches=plan["batches"]
    if set(all_pages)!=set(batches):
        raise ValueError(f"Missing final pages: {sorted(set(batches)-set(all_pages))}")
    headings={"R":"已审返修","E":"玄曜建筑与坊区","D":"新月建筑与商路","F":"玄曜徒步单位","G":"新月徒步单位",
              "N":"两国舰船","V":"攻城与运输","M":"两国骑兵"}
    groups=[]
    for code,title in headings.items():
        links=[]
        for batch,ids in batches.items():
            if not batch.startswith(code):
                continue
            published=all_pages[batch]["assets"]
            if list(published)!=ids:
                raise ValueError(f"{batch}: group is not the signed batch plan")
            href="task271-full-"+batch.lower()+"-index.html"
            names="、".join(published[key]["name"] for key in ids)
            links.append(f'<li><a href="{href}"><b>{batch}</b>　{escape(names)}</a><span>{len(ids)} 件</span></li>')
        groups.append(f'<section><h2>{title}</h2><ul>{"".join(links)}</ul></section>')
    count=sum(map(len,batches.values()))
    html=f'''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>玄曜与新月 · 全量审片</title><style>*{{box-sizing:border-box}}body{{margin:0;background:{PAPER};color:{INK};font:17px/1.6 "Microsoft YaHei",sans-serif}}
main{{max-width:1250px;margin:36px auto;padding:0 30px}}h1{{font-size:40px;margin:0}}h2{{font-size:23px;margin:0 0 6px}}p,span{{color:{SUB}}}
section{{border-top:2px solid #889781;margin:26px 0;padding:12px 0 0}}ul{{padding:0;margin:0}}li{{list-style:none;padding:7px 0;border-bottom:1px solid #d0d2c5;display:flex;gap:14px;justify-content:space-between}}span{{white-space:nowrap}}a{{color:#365a58;text-underline-offset:.17em}}</style>
<main><h1>玄曜与新月　／　全量审片</h1><p>{len(batches)} 个已冻结批次，{count} 件逐件对照。<a href="task271-pilots-index.html">查看首轮六件样片</a></p>
{"".join(groups)}{large_assets(all_pages)}</main></html>'''
    target=data.OUT/"task271-full-index.html"
    target.write_text(html,encoding="utf-8")
    print(f"{target}: {len(batches)} batches / {count} assets")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("batch",choices=[*data.plan()["batches"],"all"])
    selected=parser.parse_args().batch
    publish_master() if selected=="all" else publish(selected)
