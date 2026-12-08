"""Publish the signed model comparisons, state studies and same-world street plates."""
import argparse
from hashlib import sha256
from html import escape
import json
import math
from pathlib import Path
import struct

from PIL import Image, ImageDraw

from task271_review_pages import INK, PAPER, PANEL, SUB, WIDTH, picture, txt
from task274_review_pages import html


OUT = Path(__file__).resolve().parent/"previews"
COUNTRY = {"east_asia":"玄曜","nordic_viking":"霜狼","meso_sun":"曦阳",
           "byzantine_med":"紫宸","ironforge_guild":"赤铁"}
ROLE = {
    "archery_range":"目标排在练习空地前，棚内留出射道。","arsenal":"有盖的储械场与成组木料架。",
    "barracks":"门口是挂盾的演武空地，两端留出进出路线。","blacksmith":"临街炉口和相邻铁砧。",
    "castle":"四角抬起的守楼把中庭围在里面。","dock":"栈板通水，岸端有修船棚和系缆柱。",
    "farm":"一条条深土垄和绿苗，靠外是农具棚。","field_stakes":"斜朝外成排的尖桩。",
    "granary":"低门洞旁有架高的粮床和收纳格。","guild_hall":"宽正门、附属工坊和入院旗。",
    "harbor_fort":"贴水矮堡，岸向护角和硬石防线。","house":"进深短、入口窄，屋前留日常做工的位置。",
    "iron_rail_depot":"木工转运和低轮架，不用钢轨或蒸汽件。","keep_tower":"四根粗脚上托出独立瞭望层。",
    "lumber_camp":"伐开的长材平码在工具棚前。","mill":"门旁裸露的木轮和石轴座。",
    "mining_camp":"低工棚边的碎岩堆，没有另设高屋顶。","monastery":"独立礼拜主厅和低矮的侧屋。",
    "obsidian_forge":"加工棚旁的矮炉、工作面和相邻料堆。","outpost":"紧凑木石脚下是立在高处的守位。",
    "palisade_gate":"成排短桩中留出门洞，上方有横过的木闩。",
    "palisade_wall":"上下不同高度的尖木桩被连续横条连住。",
    "runestone_circle":"符文石围着低供台，入口留开一角。",
    "siege_workshop":"宽工棚挨着长材，预留拼装空地。",
    "steam_foundry":"本国低炉与手工料场；沿用实体 ID，不画蒸汽机。",
    "stone_bastion":"多边短厚石脚和高出的守角楼。",
    "stone_gate":"两边石垛承住中央跨过门洞的一条厚梁。",
    "stone_wall":"连续白石脚和向外凸出的一道压顶。",
    "town_center":"本国主厅前有集会空地；后两时代沿原轴加高。",
    "treasury_vault":"厚石脚护住高台门口，外侧另设贴地储柜。",
    "university":"主讲厅背后有成对副室，入口前保留长平台。",
    "war_camp":"低营棚旁放短盾靶，整体比兵营小。",
    "watch_tower":"低占地的四脚望楼，顶上只有一座开敞守位。",
    "wonder":"国别化的主脊与礼仪前场，纵深显著大于通常公建。",
    "market":"两边摊棚围出露天换货区。",
    "archer":"低冠、两手之间的弯弓和背侧箭具。",
    "battering_ram":"遮住车床的低棚下探出撞杆。",
    "bombard_cannon":"短粗炮与低重心轮架。",
    "cannon_galleon":"高过舷板的缝帆和横向炮列。",
    "demolition_raft":"一组大陶罐堆在低扁筏腹。",
    "eagle_scout":"凸出的鹰喙和上翘的侧羽尖。",
    "field_pioneer":"斗肩木料和绑腿工作服。","fire_ship":"低艏喷口和窄长快船，两边桨杆伸出。",
    "fishing_boat":"小棚边侧出一整块方形鱼网。",
    "frost_berserker":"厚毛肩连开脸软盔与高举的斧。",
    "halberdier":"高护鼻盔边露出长柄戟的宽斧面。",
    "heavy_crossbowman":"低持的横弩和上方较重护具。",
    "hospitaller_standard":"高医旗、药囊和浅色披带。",
    "king":"冠与权杖，比兵士更宽的国服下摆。","mangonel":"矮叉支架托住扬起的抛勺。",
    "militia":"轻帽、简衣、没有专业重甲的大圆板。","monk":"软帽、朴素布袍和手杖。",
    "petard":"双手捧的大桶遮住腹部。","saga_champion":"披肩、斧和画狼纹的重圆盾。",
    "shield_swordsman":"圆盾贴近护臂，兵刃留在外侧。",
    "skirmisher":"露肩的轻服与从肩后伸出的投矛。",
    "solar_captive_laborer":"石匠工具和粗布罩衣；不是仍被缚的俘徒。",
    "spearman":"窄长矛和肩臂处的短甲。","springald":"横臂压在低直床梁前。",
    "trade_cart":"原牛拉动平码陶罐与系绳框。","transport_ship":"中央开甲板、连排座板和艏部跳板。",
    "trebuchet":"高塔、长杠杆与配重结构。","villager":"工作服和在身前活动的农具。",
    "war_galley":"低舷、横出的排桨和艏部矮战位。"
}


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def glb(path):
    raw=path.read_bytes()
    length=struct.unpack_from("<I",raw,12)[0]
    return json.loads(raw[20:20+length]),memoryview(raw)[length+28:]


def texture_sizes(path):
    doc,payload=glb(path)
    sizes={struct.unpack_from(">II",payload,doc["bufferViews"][img["bufferView"]].get("byteOffset",0)+16)
           for img in doc["images"]}
    assert sizes and max(max(s) for s in sizes)<=2048,path
    return sorted(sizes)


def card(record,receipt,photos,model,hip):
    walking="motion" in receipt
    height=612 if walking else 432
    p=Image.new("RGB",(WIDTH,height),PAPER)
    d=ImageDraw.Draw(p)
    d.rectangle((0,0,WIDTH,4),fill="#67704c" if record["model"]["archStyle"]=="nordic_viking" else "#9b603f")
    title=COUNTRY[record["model"]["archStyle"]]+" · "+record["name"]
    txt(d,22,22,title,30,bold=True)
    txt(d,24,66,record["id"],16,SUB)
    txt(d,894,32,f'{receipt["triangles"]:,} 实绘三角　·　{receipt["current"][:12]}',19,bold=True)
    labels=(("old-blue","旧版蓝方"),("new-blue","本轮蓝方"),("new-red","本轮红方"),("old-red","旧版红方"))
    for i,(tag,label) in enumerate(labels):
        left=23+342*i
        d.rectangle((left,96,left+329,360),fill=PANEL)
        txt(d,left+8,108,label,16,bold=True)
        file=receipt["images"].get(tag)
        if file:
            dst=photos/file
            picture(p,dst,left+6,132,(204,204))
            tiny=dst.with_stem(dst.stem+"-24")
            picture(p,tiny,left+252,140)
            picture(p,tiny,left+229,179,(72,72),True)
            txt(d,left+232,271,"24 px / 3×",13,SUB)
        else:
            txt(d,left+34,196,"旧版无此状态",17,SUB)
    cue=(record["cue"] if "cue" in record else ROLE[record["role"]])
    n,total=receipt["dye"]
    txt(d,24,371,"一眼靠什么认出它："+cue,18,bold=True)
    dims=" / ".join(f"{w}×{h}" for w,h in texture_sizes(model))
    txt(d,24,402,f'{receipt["beforeTitle"]}　·　37° 可辨阵营色 {n/total:.1%}　·　贴图 {dims}',14,SUB)
    if walking:
        info=receipt["motion"]
        img=photos/info["file"]
        assert digest(img)==info["sha256"]
        if record["id"] in hip:
            proof=hip[record["id"]]
            txt(d,24,442,f'四步相　·　髋高真实下降 {proof["hipDrop"]:.1%}（旧 {proof["oldDrop"]:.1%}）',15,bold=True)
        else:
            txt(d,24,442,"四步相　·　"+info["clip"],15,bold=True)
        picture(p,img,684,425,(692,173))
    return p


def publish(group,records,work,hip):
    photos=work/"review"/group
    receipt=json.loads((photos/"receipt.json").read_text(encoding="utf-8"))
    render={row["id"]:row for row in receipt["items"]}
    plates=[];sections=[]
    size=math.ceil(len(records)/3) if not group.startswith("R") else len(records)
    for i in range(0,len(records),size):
        board=[]
        for record in records[i:i+size]:
            key=record["id"]
            data=render[key]
            folder=record.get("animatedRoot","full-units") if record["kind"]=="unit" else record.get("architectureRoot","full-buildings")
            model=(work/folder/(key+".glb")).resolve()
            assert digest(model)==data["current"],key
            assert 0<data["triangles"]<=6000,key
            board.append((record,card(record,data,photos,model,hip)))
        h=sum(im.height for _,im in board)
        strip=Image.new("RGB",(WIDTH,h),PAPER)
        y=0
        filename=f"task274-{group.lower()}-{i//size+1:02}.png"
        for record,img in board:
            key=record["id"]
            title=escape(record["name"])
            sections.append(f'<article id="{key}"><div class="frame" style="aspect-ratio:{WIDTH}/{img.height}">'
                            f'<a href="{filename}"><img src="{filename}" alt="{title}：新旧、37度、24像素与行进" '
                            f'style="transform:translateY(-{y*100/h:.9f}%)"></a></div></article>')
            strip.paste(img,(0,y))
            y+=img.height
        strip.save(OUT/filename,optimize=True)
        plates.append(filename)
    for i,old in enumerate(receipt["streets"],1):
        source=photos/old["image"]
        assert digest(source)==old["sha256"]
        filename=f"task274-{group.lower()}-street-{i}.png"
        (OUT/filename).write_bytes(source.read_bytes())
        sections.append(f'<section><h2>{escape(old.get("title", f"同国组合街景 {i}"))}</h2><img src="{filename}" width="1000" height="610" '
                        'alt="同国模型在同一三维场地的组合外观"></section>')
        plates.append(filename)
    assert len(plates)<=5
    links="".join(f'<a href="#{r["id"]}">{escape(r["name"])}</a>' for r in records)
    data=json.dumps(receipt,ensure_ascii=False,separators=(",",":")).replace("<","\\u003c")
    title={"PZ01":"紫宸 · 三件样片","PI01":"赤铁 · 三件样片"}.get(group)
    if title is None:
        title="复审" if group.startswith("R") else COUNTRY[records[0]["model"]["archStyle"]]+"全量资产"
    body='<p>同一机位、同一世界比例；新旧并排、37° 蓝红及原生 24 px。点图可打开原图。</p>'
    body+=f'<nav>{links}</nav>'+"".join(sections)+f'<script id="signed-assets" type="application/json">{data}</script>'
    filename=f"task274-{group.lower()}-index.html"
    (OUT/filename).write_text(html(title+" · "+group,body),encoding="utf-8")
    return [*plates,filename]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--work",type=Path,required=True)
    p.add_argument("--manifest",type=Path,required=True)
    p.add_argument("groups",nargs="+")
    a=p.parse_args()
    manifest=json.loads(a.manifest.read_text(encoding="utf-8"))
    evidence=a.work/"hip-proof.json"
    hip=json.loads(evidence.read_text(encoding="utf-8")) if evidence.is_file() else {}
    for group in a.groups:
        publish(group,manifest[group],a.work.resolve(),hip)


if __name__=="__main__":
    main()
