"""Assemble source-signed unit sheets and an offline, relative-link batch index."""

from collections import defaultdict
import argparse
from hashlib import sha256
from html import escape
from html.parser import HTMLParser
import json
import math
import os
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory

sys.dont_write_bytecode=True
from task269_queue import BASELINE, BATCHES
from task269_review_expansion import source_digest


TITLES = {3:"村民与支援",4:"前线步兵",5:"弩弓与火器",6:"僧侣与国王",7:"骑兵",8:"骑射与驼骑",9:"编制旗手"}


class SavedFacts(HTMLParser):
    def __init__(self):
        super().__init__()
        self.active=False
        self.units={}

    def handle_starttag(self,tag,attrs):
        if tag=="script":
            self.active=dict(attrs).get("id")=="review-facts"

    def handle_endtag(self,tag):
        if tag=="script":
            self.active=False

    def handle_data(self,data):
        if self.active:
            self.units=json.loads(data)


def read_metrics(path,index,keys,current):
    if path.is_file():
        values=json.loads(path.read_text(encoding="utf-8-sig"))
    else:
        saved=SavedFacts()
        saved.feed(index.read_text(encoding="utf-8"))
        values={}
        for key in keys:
            item=saved.units[key]
            if item["sourceSha256"]!=source_digest(current,key):
                raise ValueError(f"{key}: archived movement/source facts are for a different model; supply --metrics")
            values[key]={**item["motion"],**item.get("variant",{}),"sha256":item["sourceSha256"]}
    result={}
    for key in keys:
        entry=values[key]
        if not (isinstance(entry["speed"],(float,int)) and entry["speed"]>0 and entry["source"]
                and isinstance(entry.get("slide"),(int,float)) and math.isfinite(entry["slide"]) and entry["slide"]>=0):
            raise ValueError(f"{key}: source attribution, positive registry speed and measured slide required")
        if source_digest(current,key)!=entry.get("sha256"):
            raise ValueError(f"{key}: the source/slide measurement is not for the selected GLB")
        result[key]={field:entry[field] for field in ("speed","slide","source","sha256")}
        extra=("bodySourceId","bodySourceSha256","flagFacesOneSide","flagFacesWithTwoTeamSurfaces")
        if all(field in entry for field in extra):
            result[key]["variant"]={field:entry[field] for field in extra}
    return result


def format_color(item,size):
    n,d=item[size]
    return f"{100*n/d:.1f}%"


def gallery(batch,plates,*,title=None,revision=BASELINE):
    title = title or f"第 {batch} 批 · {TITLES[batch]}"
    items={};links=[];rows=[];articles=[]
    for name,parts in plates:
        total=sum(x["height"] for x in parts);top=0
        for p in parts:
            key=p["id"];label=escape(p["label"]);items[key]=p
            links.append(f'<a href="#{key}">{label}</a>')
            high=[format_color(p[t],"inspect37") for t in ("oldColor","newColor")]
            native=[format_color(p[t],"native24") for t in ("oldColor","newColor")]
            if "oldSpeed" in p:
                speed=f'<td>{p["oldSpeed"]:.2f} → {p["motion"]["speed"]:.2f}</td>'
            else:
                speed=""
            rows.append(f'<tr><th scope="row"><a href="#{key}">{label}</a></th>{speed}<td>{" → ".join(high)}</td>'
                        f'<td>{" → ".join(native)}</td><td>{p["walkSeconds"]*p["motion"]["speed"]:.3f}</td>'
                        f'<td>{p["triangles"]:,}</td></tr>')
            source=p["motion"]["source"]
            if not isinstance(source,str):
                source=json.dumps(source,ensure_ascii=False)
            if "variant" in p:
                v=p["variant"]
                source+=f'　／　本体 {v["bodySourceId"]} · {v["bodySourceSha256"][:12]}，双向旗布 {v["flagFacesWithTwoTeamSurfaces"]}/{v["flagFacesOneSide"]} 片。'
            articles.append(f'<article id="{key}"><header><h2>{label}</h2><a href="{name}">打开完整图版 ↗</a></header>'
                f'<p class="source">模型与装备来源：{escape(source)}</p>'
                f'<div class="window" style="aspect-ratio:1344/{p["height"]}"><img src="{name}" alt="{label}新旧同尺审片" '
                f'style="transform:translateY(-{100*top/total:.9f}%)"></div></article>')
            top+=p["height"]
    payload=json.dumps(items,ensure_ascii=False,separators=(",",":")).replace("<","\\u003c")
    speed_head="<th>旧 → 新行速（格/秒）</th>" if all("oldSpeed" in p for p in items.values()) else ""
    return f'''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title} | TASK-269</title><style>
*{{box-sizing:border-box}} body{{max-width:1376px;margin:32px auto;padding:0 16px;color:#23302d;background:#f6f3e9;font:16px/1.5 "Microsoft YaHei",sans-serif}}
h1,h2{{font-family:"Microsoft YaHei",sans-serif;line-height:1.2}} h1{{font-size:38px;margin:0 0 22px}} h2{{font-size:24px;margin:0}}
nav,header{{display:flex;align-items:baseline;gap:20px;flex-wrap:wrap}} nav{{margin-bottom:20px}} a{{color:#365a61;text-underline-offset:3px}}
table{{border-collapse:collapse;margin:12px 0;width:min(100%,900px);font-variant-numeric:tabular-nums}} th,td{{padding:5px 14px 5px 0;text-align:left;border-bottom:1px solid #c7c7b9}} thead th{{font-weight:500;color:#58645c}}
.method,.source{{color:#56625a;font-size:14px}} article{{border-top:2px solid #839584;margin-top:28px;padding-top:16px;scroll-margin-top:12px}} header{{justify-content:space-between}} .source{{margin:8px 0 12px}} .window{{width:100%;overflow:hidden}} img{{display:block;width:100%;height:auto}}</style>
<main><h1>{title}</h1><nav aria-label="兵种导航">{"".join(links)}</nav>
<table><thead><tr><th>新版／旧版基线 {revision[:8]}</th>{speed_head}<th>37° 阵营色 · 旧 → 新</th><th>24 px · 旧 → 新</th><th>新 walk 格/循环</th><th>实绘三角</th></tr></thead><tbody>{"".join(rows)}</tbody></table>
<p class="method">阵营色以两席共同前景（α ≥ 192）为分母，红、蓝对应通道差均 ≥ 10 为分子。各图列出原始计数、内嵌贴图和外置 VAT 尺寸。</p>
{"".join(articles)}</main><script type="application/json" id="review-facts">{payload}</script></html>'''


def assemble(batch,keys,current,work,out,index,metrics,stack):
    groups=defaultdict(list)
    for key in keys:
        digest=source_digest(current,key)
        path=work/"components"/key/digest/"card.png"
        p=json.loads((path.parent/"stamp.json").read_text(encoding="utf-8"))
        expected_motion={f:metrics[key][f] for f in ("speed","slide","source")}
        if (p["sourceSha256"]!=digest or p["baselineRevision"]!=BASELINE or p["motion"]!=expected_motion
                or p.get("variant")!=metrics[key].get("variant")
                or p["cardSha256"]!=sha256(path.read_bytes()).hexdigest()):
            raise ValueError(f"{key}: scratch sheet and selected GLB/VAT/baseline do not match")
        groups[p["role"]].append((p,path))
    if len(groups)>5:
        raise ValueError(f"Batch {batch} unexpectedly needs more than five role sheets: {list(groups)}")
    out.mkdir(parents=True,exist_ok=True)
    plates=[]
    with TemporaryDirectory(dir=work,prefix="publish-") as tmp:
        stage=Path(tmp)
        for role,parts in groups.items():
            name=f"task269-batch{batch}-{role.replace('_','-')}.png"
            if len(parts)==1:
                shutil.copyfile(parts[0][1],stage/name)
            else:
                stack([p for _,p in parts],stage/name)
            plates.append((name,[p for p,_ in parts]))
        (stage/index.name).write_text(gallery(batch,plates),encoding="utf-8")
        for f,_ in plates:
            os.replace(stage/f,out/f)
        os.replace(stage/index.name,index)
    print(f"Published {len(keys)} units / {len(plates)} plates: {index}",flush=True)


def stack_pngs(paths,target):
    """Lossless publishing only: no resizing, compositing with a background or 3D rendering."""
    from PIL import Image

    with Image.open(paths[0]) as first:
        mode=first.mode
        width=first.width
    tiles=[]
    for path in paths:
        with Image.open(path) as src:
            if src.mode!=mode or src.width!=width:
                raise ValueError(f"Incompatible unit sheet: {path}")
            tiles.append(src.copy())
    dest=Image.new(mode,(width,sum(im.height for im in tiles)))
    y=0
    for im in tiles:
        dest.paste(im,(0,y))
        y+=im.height
    dest.save(target)


if __name__=="__main__":
    p=argparse.ArgumentParser(description="Publish already rendered, SHA-matched sheets without Blender.")
    p.add_argument("--batch",type=int,choices=BATCHES,required=True)
    p.add_argument("--current",type=Path);p.add_argument("--metrics",type=Path);p.add_argument("--output",type=Path)
    p.add_argument("--work",type=Path,help="Component directory parent used by the queue renderer")
    a=p.parse_args()
    here=Path(__file__).resolve().parent
    root=here.parents[3]/"tmp"/"task-269"/f"batch{a.batch}"
    out=(a.output or here/"previews").resolve()
    index=out/f"task269-batch{a.batch}-index.html"
    current=a.current or root/"packed"
    ids=BATCHES[a.batch]
    metrics=read_metrics(a.metrics or root/"metrics.json",index,ids,current)
    assemble(a.batch,ids,current,a.work or root/"plates",out,index,metrics,stack_pngs)
