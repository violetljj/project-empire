"""Publish TASK-280 unit photography: <batch>, --accept <batch>, and finally --index."""
import argparse
from hashlib import sha256
from html import escape
import json

from PIL import Image

from task280_review_pages import CELL, SMALL, STRIDE, TAGS, page, panel, script
from task280_unit_review_data import (BASE, CURRENT, GROUPS, OUT, TRIO, WORK, archived, dump,
                                      output, photo_dir, roster, sha, signature, signed)

MOVE = 116
TRIO_FILE = "task280-iu01-silhouettes.webp"
DETAILS = {
    "archer": "弓身的曲线和帽后的斜羽，衬着持弓手臂的金属护具。",
    "heavy_crossbowman": "横持的弩与肩背外侧的小盾分列身体两侧。",
    "halberdier": "长戟高出盔顶；宽肩和高梳铁盔连成重甲侧影。",
    "carbine_dragoon": "铳身越过骑手肩侧，腰侧配药壶和火绳。",
    "field_pioneer": "工兵携带施工器具，护臂和单肩铁片叠在短袄之外。",
    "hand_cannoneer": "短铳伸在身前；腰侧的药壶与垂绳区别于肩带。",
    "hospitaller_standard": "旗杆高过双肩，铁肩甲仍露在旗布之外。",
    "hussar_raider": "轻骑只把铁甲集中在肩颈，鞍布下摆仍随阵营换色。",
    "king": "冠与手杖保留，肩甲与颈部护具不取代王服。",
    "knight": "宽肩板甲围住颈口，马衣下摆独立换色。",
    "militia": "圆盾仍是辨认标志，铁护肩和前臂护片没有盖过短袄。",
    "monk": "杖与素衣保留，金属集中在衣领。",
    "pavise_warden": "向外凸出的大盾挡住躯干，金属肩片在持盾侧旁露出。",
    "petard": "两臂拢住桶身；靠近腰侧可看见药壶与垂绳。",
    "scout_cavalry": "轻装骑手保留裸露的马肩，肩片与手臂护具不连成重马甲。",
    "shield_swordsman": "单手盾与剑仍是主要外轮廓，两个肩头换成层叠铁片。",
    "skirmisher": "投矛伸出身体，近肩、前臂的金属片不随阵营变色。",
    "spearman": "窄刃长矛高出头顶，双肩铁片包住上臂。",
    "villager": "工具仍在身前，单侧肩片与腰带、短袄分开。",
    "battering_ram": "木棚顶上的横压条换成锻黑铁，铆头与底架包角不染掉周围的木色。",
    "bombard_cannon": "从炮口到炮尾换成黑铁，炮架与辐条仍是木色。",
    "cannon_galleon": "深色炮管与舷侧铁带压在木板上，帆面不被染黑。",
    "demolition_raft": "低筏的货载不变，靠外的窄铁带压住甲板边角。",
    "fire_ship": "沿短炮口看向船尾，舷边是间断黑铁带，不是一整条黑船身。",
    "fishing_boat": "侧出的鱼网仍是识别标志，船端的铁带与棕色船板分开。",
    "mangonel": "投臂仍是木构，车床边缘的铁包角与车轮分开。",
    "organ_gun": "成排炮口换成黑铁；横压炮管的箍与下面的木架仍可区分。",
    "springald": "横弩臂下是低木床，边缘用深色包角扣合。",
    "trade_cart": "挽畜和货箱保留原来的颜色，箱角的黑铁护片贴住木板。",
    "transport_ship": "敞开的甲板仍见棕色船板，铁带只跨过舷缘。",
    "trebuchet": "长投臂保持木色，底架用黑铁角片压住接合处。",
    "war_galley": "桨列和帆仍清楚，铁包角沿木舷分段出现。",
}


def check_source(row):
    key = row["id"]
    if signature(CURRENT,key)[:2] != (row["sha256"],row["vat"]) or signature(archived(key),key)[:2] != (row["oldSha256"],row["oldVat"]):
        raise ValueError(f"Unreviewed revision: {key}")
    if row["sha256"] == row["oldSha256"] or not 0 < row["triangles"] <= 6000:
        raise ValueError(f"Unchanged source or exceeded budget: {key}")


def write_sheet(path, image):
    image.save(path, lossless=True, exact=True, method=5)
    return path.name, sha(path)


def placed(atlas, folder, item, filename, xy, size=None):
    path = folder/filename
    if sha(path) != item["raw"][filename]:
        raise ValueError(f"Changed raw photograph: {path}")
    with Image.open(path) as source:
        image = source.convert("RGBA")
        if size:
            image = image.resize(size, Image.Resampling.LANCZOS)
        atlas.paste(image, xy)


def portraits(group, items, first):
    sheet = Image.new("RGBA",(4*CELL,len(items)*STRIDE))
    for j,item in enumerate(items):
        folder = photo_dir(group,item["id"])
        for col,tag in enumerate(TAGS):
            for suffix,dy in (("",0),("-24",CELL)):
                placed(sheet,folder,item,tag+suffix+".png",(col*CELL,j*STRIDE+dy))
    return write_sheet(OUT/f"task280-{group.lower()}-{first//3+1:02d}.webp",sheet)


def motion_plate(group, items):
    sheet = Image.new("RGBA",(MOVE*4,MOVE*len(items)))
    for i,item in enumerate(items):
        placed(sheet,photo_dir(group,item["id"]),item,item["motion"]["file"],(0,MOVE*i),(MOVE*4,MOVE))
    return write_sheet(OUT/f"task280-{group.lower()}-motion.webp",sheet)


def trio_plate(items):
    folder = WORK/"trio"
    info = json.loads((folder/"measurement.json").read_text(encoding="utf-8"))
    signed_rows = {r["id"]:(r["sha256"],r["vat"]) for r in items}
    sheet = Image.new("RGBA",(CELL*3,CELL+SMALL*2))
    for col, rec in enumerate(info["sources"]):
        key = rec["id"]
        if key != TRIO[col] or signed_rows[key] != (rec["sha256"],rec["vat"]):
            raise ValueError("Stale three-unit comparison")
        for mode, y in (("portrait",0),("colour",CELL),("mask",CELL+SMALL)):
            placed(sheet,folder,info,key+"-"+mode+".png",(col*CELL,y))
    plate, digest = write_sheet(OUT/TRIO_FILE,sheet)
    evidence={k:v for k,v in info.items() if k!="raw"}
    evidence.update(file=plate,sha256=digest)
    return evidence


def trio_view():
    height=CELL+2*SMALL
    columns=[]
    for col,name in enumerate(("弓箭手","重甲劲弩手","重戟禁卫")):
        src=f"background-image:url({TRIO_FILE});background-repeat:no-repeat;"
        large=f"{src}background-size:300% {height/CELL*100:.6f}%;background-position:{col*50}% 0;"
        strips=[]
        for y in (CELL,CELL+SMALL):
            sizes=[]
            for zoom in (1,3):
                w=SMALL*zoom
                style=(f"{src}width:{w}px;height:{w}px;background-size:{3*CELL*zoom}px {height*zoom}px;"
                       f"background-position:{-col*CELL*zoom}px {-y*zoom}px;")
                sizes.append(f'<span class="swatch" style="{style}"></span>')
            strips.append('<div class="triosamples">'+"".join(sizes)+"</div>")
        columns.append(f'<div class="cell"><b>{name}</b><a href="{TRIO_FILE}" class="photo" aria-label="{name}" '
                       f'style="{large}"></a>{"".join(strips)}</div>')
    return ('<section id="silhouettes"><h2>弓、弩、戟：24 像素剪影</h2>'
            '<p>三人共用同一世界比例、地面原点、37° 镜头与待机首帧。每列先看彩图，再看仅保留模型遮挡的剪影；两行都保留 24 px 原图与 3 倍最近邻放大。</p>'
            '<div class="triorow">'+"".join(columns)+"</div></section>")


EXTRA_CSS = """<style>.triorow{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:7px}.triosamples{display:flex;align-items:center;justify-content:center;flex-wrap:wrap;gap:4px;min-height:76px}
.walk{display:block;max-width:540px;width:100%;aspect-ratio:4;background-color:#e9e6d9;background-repeat:no-repeat}
@media(max-width:460px){.triorow{gap:3px}.triosamples{gap:2px}.triorow .cell{padding:2px}} </style>"""


def render_page(title, body):
    return page(title,body).replace("</head>",EXTRA_CSS+"</head>")


def publish(group):
    rows=[]
    for key,_ in roster(group):
        row=json.loads((photo_dir(group,key)/"measurement.json").read_text(encoding="utf-8"))
        check_source(row)
        rows.append(row)
    movement, digest=motion_plate(group,rows)
    plates={movement:digest}
    panels=[]
    evidence=[]
    for first in range(0,len(rows),3):
        members=rows[first:first+3]
        name,signature=portraits(group,members,first)
        plates[name]=signature
        for k,item in enumerate(members):
            index=first+k
            element=panel(item,name,k,len(members))
            motion=item["motion"]
            move=(f'<div class="facts">{escape(motion["clip"])} · 新 VAT 四相，帧 '
                  f'{" / ".join(map(str,motion["frames"]))}（{item["fps"]} fps）</div><a class="walk" '
                  f'aria-label="{escape(item["name"])}四相" href="{movement}" '
                  f'style="background-image:url({movement});background-size:100% {len(rows)*100}%;'
                  f'background-position:0 {index*100/(len(rows)-1):.7f}%"></a>')
            role=item["id"].removeprefix("v2_").removesuffix("_ironforge_guild")
            note=f'<p class="facts">{DETAILS[role]}</p>'
            panels.append(element.removesuffix("</article>")+note+move+"</article>")
            public={key:value for key,value in item.items() if key not in ("raw","motion")}
            public["plate"]=dict(file=name,row=k,cell=CELL,stride=STRIDE)
            public["motion"]=dict(clip=motion["clip"],frames=motion["frames"],file=movement,row=index,cell=MOVE)
            evidence.append(public)
    document=dict(baseline=BASE,group=group,vatJsonDigest="sha256(lf)",items=evidence,plates=plates)
    extra=""
    if group=="IU01":
        document["trio"]=trio_plate(rows)
        plates[TRIO_FILE]=document["trio"]["sha256"]
        extra=trio_view()
    if len(plates)>5:
        raise ValueError("Exceeded per-batch photograph budget")
    category="兵士与骑乘" if group.startswith("IU") else "器械与舰船"
    title=f"赤铁{category} · {group}"
    links="".join(f'<a href="#{r["id"]}">{escape(r["name"])}</a>' for r in rows)
    header=(f'<header><a href="task280-units.html">兵士、骑乘与器械总览</a><h1>{title}</h1>'
            f'<p>旧版取自 {BASE}。主图同用 37° 镜头、光照与待机帧；下方分别是原生 24 px 和 3 倍放大。动作行采样自新 VAT。</p>'
            f'<nav>{links}</nav></header>')
    output(group).write_text(render_page(title,header+extra+"".join(panels)+script(document)),encoding="utf-8")


def verify(group):
    data=signed(output(group))
    if data["baseline"]!=BASE or list(dict(roster(group)))!=[r["id"] for r in data["items"]]:
        raise ValueError(f"Wrong roster: {group}")
    for name, signature in data["plates"].items():
        if sha(OUT/name)!=signature:
            raise ValueError(name)
    for row in data["items"]:
        check_source(row)
        info=row["plate"]
        y=STRIDE*info["row"]
        with Image.open(OUT/info["file"]) as sheet:
            for blue,red,field in ((0,3,"oldCounts"),(1,2,"counts")):
                b,r=[sheet.crop((c*CELL,y,(c+1)*CELL,y+CELL)).convert("RGBA") for c in (blue,red)]
                pairs=[(x,z) for x,z in zip(b.get_flattened_data(),r.get_flattened_data(),strict=True) if min(x[3],z[3])>=192]
                result=[sum(z[0]-x[0]>=10 and x[2]-z[2]>=10 for x,z in pairs),len(pairs)]
                if result!=row[field]:
                    raise ValueError(f'{row["id"]}: published image changed ({field})')
    if group=="IU01":
        trio=data["trio"]
        masks={}
        with Image.open(OUT/trio["file"]) as sheet:
            for col, entry in enumerate(trio["sources"]):
                key=entry["id"]
                portrait=next(r for r in data["items"] if r["id"]==key)
                if key!=TRIO[col] or entry["sha256"]!=portrait["sha256"] or entry["vat"]!=portrait["vat"]:
                    raise ValueError(f"Wrong silhouette source: {key}")
                x=col*CELL
                native=sheet.crop((x,CELL,x+SMALL,CELL+SMALL)).getchannel("A")
                mask=sheet.crop((x,CELL+SMALL,x+SMALL,CELL+2*SMALL)).getchannel("A")
                if native.tobytes()!=mask.tobytes():
                    raise ValueError(f"Silhouette is not the real 24px outline: {key}")
                masks[key]={i for i,a in enumerate(mask.get_flattened_data()) if a>=128}
        for pair in trio["pairs"]:
            a,b=(masks[k] for k in pair["ids"])
            if (len(a&b),len(a|b))!=(pair["intersection"],pair["union"]):
                raise ValueError("Silhouette comparison pixels changed")
    return data


def accept(group):
    data=verify(group)
    dump(WORK/group/"qa.json",dict(group=group,pageSha256=sha(output(group)),
         accepted={r["id"]:r["sha256"] for r in data["items"]},needsFix={}))


def index():
    entries=[]
    data={}
    for group in GROUPS:
        meta=verify(group)
        report=json.loads((WORK/group/"qa.json").read_text(encoding="utf-8"))
        if report["pageSha256"]!=sha(output(group)) or report["accepted"]!={r["id"]:r["sha256"] for r in meta["items"]}:
            raise ValueError(f"Awaiting inspection of {group}")
        href=output(group).name
        # Git checks out HTML with platform line endings. The published index signs LF.
        page_bytes=output(group).read_bytes().replace(b"\r\n",b"\n")
        data[group]=dict(file=href,sha256=sha256(page_bytes).hexdigest())
        names="、".join(escape(r["name"]) for r in meta["items"])
        entries.append(f'<a class="entry" href="{href}"><strong>{group}</strong> {names}</a>')
    title="赤铁工坊邦 · 兵士、骑乘与器械"
    top=(f'<header><h1>{title}</h1><p>19 名兵士与骑手，13 件器械与舰船。对照 {BASE} 的原资产，'
         '分别检查板甲和火器配件、木构黑铁包角与炮管。</p></header>')
    body=top+trio_view()+'<section class="directory"><h2>五批逐件对照</h2>'+"".join(entries)+'</section>'
    overview=dict(baseline=BASE,pageDigest="sha256(lf)",groups=data,trio=signed(output("IU01"))["trio"])
    (OUT/"task280-units.html").write_text(render_page(title,body+script(overview)),encoding="utf-8")


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("groups",nargs="*")
    cli.add_argument("--accept",action="store_true")
    cli.add_argument("--index",action="store_true")
    args=cli.parse_args()
    if not args.groups and not args.index:
        cli.error("Select a batch or --index")
    for group in args.groups:
        if args.accept:
            accept(group)
        else:
            publish(group)
    if args.index:
        index()
