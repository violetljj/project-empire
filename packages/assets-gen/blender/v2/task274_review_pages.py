"""Assemble the phase-one review cards and a one-line identification cue per item."""
import argparse
from html import escape
import json
from pathlib import Path

from PIL import Image, ImageDraw

from task271_full_review_data import CIVS, OUT, civilization, published
from task271_full_review_pages import compose, percentage
from task271_review_data import digest
from task271_review_pages import INK, PAPER, SUB, WIDTH, txt


CUES = {
    "archer": ("贴头布帽、靛袍和细长的弯弓。","白裳、低缠头巾和细长的弯弓。"),
    "field_pioneer": ("麻褐夹衣和露过肩头的成捆木料。",),
    "halberdier": ("高盔、赭红重札和挑出枪杆的戟刃。",),
    "hand_cannoneer": ("外翻的低毡边和短粗火铳。",),
    "heavy_crossbowman": ("低兜盔、整叠黑甲和横着的铁弩。","尖顶缠盔、锁甲和斜挎在弩手背侧的小圆盾。"),
    "hospitaller_standard": ("宽旗、药囊和浅色领巾。","成束的医旗、浅色外衣和腰际的药囊。"),
    "king": ("平直的冕板、下垂珠串、黄袍和权杖。","高缠冠、白仪袍、深色披幅和权杖。"),
    "militia": ("宽边纤维帽、麻褐布和简单的手持木械。","浅缠帽、沙布罩衣和没有重甲的圆盾手。"),
    "monk": ("贴头软帽、素灰袍、数珠与杖，不穿札甲。","白袍、深外披和手中环杖，不穿锁甲。"),
    "pavise_warden": ("从肩盖到小腿的大盾、重肩甲和短剑。",),
    "petard": ("土色绑腿和双手抱住的大桶。",),
    "repeater_crossbowman": ("黑札甲衬出有提梁和长弹匣的箱弩。",),
    "shield_swordsman": ("深漆短盔、剑与紧贴护臂的盾。","白缠铁盔、醒目的圆盾和右手短剑。"),
    "skirmisher": ("轻软帽、空出的肩臂和斜背的投矛。","短沙衫、圆盾和肩后伸出的轻投矛。"),
    "spearman": ("偏高的赭红盔、轻札和越过头顶的长枪。","浅高缠盔、短锁甲和很长的纵向矛杆。"),
    "villager": ("斗笠、麻布和干活的工具，没有头盔和军甲。","无甲白布、沙色腿布和干活的工具。"),
    "scout_cavalry": ("轻布帽、露出肌理的无甲马身和单刃刀。","低缠头巾、露出的无甲马首和弯刀。"),
    "hussar_raider": ("盔后上翘的冠翎、轻鞍袋与单刀。",),
    "knight": ("重肩札与骑枪配成一体，马面另披硬甲。",),
    "cavalry_archer": ("轻头具、侧悬箭袋与张开的短反曲弓。",),
    "carbine_dragoon": ("压扁毡帽下是两手持短铳，另有斜背铳轮廓。",),
    "camel_rider": ("单峰鞍位、长颈、白巾和上举的枪尖。",),
    "imperial_camel": ("长颈单峰上是更高的金属缠盔与厚肩甲。",),
    "ward_official": ("黑幞头、整袍阵营色和手中税册。",),
    "fishing_boat": ("小篷与侧垂方架鱼网。","低舷小艇、布棚和伸向水面的渔具。"),
    "transport_ship": ("宽开口甲板和放下的直跳板。","低艇首和向岸打开的载兵跳板。"),
    "war_galley": ("低艏短甲板、外伸桨和带横桁的小帆。","横出船桨成列，接狭长斜帆。"),
    "fire_ship": ("低长船身与铜色艏喷口。","狭长快船和在船尖的铜质喷头。"),
    "demolition_raft": ("短筏背着连排陶罐，不竖常规船桅。","低扁载台上的一组圆陶罐。"),
    "cannon_galleon": ("横桁帆下有排开的宽舷侧炮。","升高的艏艉与伸出侧舷的黑炮排。"),
    "treasure_junk": ("三重扇帆压住宽船腹、艉楼像两层回廊。",),
    "mamluk_dhow": ("高斜角三角帆、尖首与前端射手平台。",),
    "battering_ram": ("车底伸出粗壮的撞杆，顶上封有护板。","沙色低屋形罩棚包住伸出的撞杆。"),
    "bombard_cannon": ("矮炮架托一根比人还粗的短炮。",),
    "mangonel": ("叉架中央伸出抛勺，机器轮廓比床弩短而高。",),
    "springald": ("宽横臂架在长直的床梁前端。",),
    "trebuchet": ("高立架、长杠杆和悬挂的配重箱。",),
    "trade_cart": ("开放货床、轮轴与平码货物，不带攻城部件。",),
}
KINGS = {
    "v2_king_west_europe": "闭合十字王冠、白鼬皮斗篷和权杖。",
    "v2_king_steppe_nomad": "毛皮汗帽、对襟外袍与双人字披风。",
}


def cue(key):
    if key in KINGS:
        return KINGS[key]
    style = civilization(key)
    role = key.removeprefix("v2_").removesuffix("_"+style)
    options = CUES[role]
    return options[int(len(options)==2 and style=="desert_oasis")]


def previous_units():
    return {k:(batch,meta) for batch,page in published().items() for k,meta in page["assets"].items()
            if meta["kind"]=="unit"}


def card(key,folder):
    prior=previous_units()[key][1]
    info=json.loads((folder/"review.json").read_text(encoding="utf-8"))
    assert info["previousSha256"]==prior["sha256"],key
    for name,sha in info["pictures"].items():
        assert digest(folder/name)==sha,f"{key} {name}"
    info.update(name=prior["name"],style=prior["style"],
                previous={"route":"reviewed","label":"TASK-271 正式模型","revision":"c58e6035","id":key})
    old=compose(info,folder)
    result=Image.new("RGB",(WIDTH,old.height+52),PAPER)
    result.paste(old,(0,0))
    txt(ImageDraw.Draw(result),28,old.height+11,"一眼靠什么认出它： "+cue(key),19,bold=True)
    return result,info


STYLE = """
*{box-sizing:border-box}body{margin:0;background:#f6f3ea;color:#273430;font:16px/1.65 "Microsoft YaHei",sans-serif}
main{max-width:1440px;margin:0 auto;padding:32px 22px 60px}h1{font-size:38px;line-height:1.1;margin:0}h2{margin:0;font-size:23px}
p,small{color:#52615a}a{color:#345b54;text-underline-offset:.19em}nav{display:flex;gap:8px 16px;flex-wrap:wrap}
section,article{border-top:1px solid #a5a994;margin-top:20px;padding-top:12px}
.frame{overflow:hidden;margin-top:9px}img{display:block;width:100%;height:auto}
li{margin:.32rem 0}
"""


def html(title,body):
    return f"""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(title)}</title><style>{STYLE}</style><main><h1>{escape(title)}</h1>{body}</main></html>"""


def publish_batch(batch,root,out):
    units=previous_units()
    ids=[k for k,(code,_) in units.items() if code==batch]
    assert 1<=len(ids)<=8,batch
    cards=[(key,*card(key,root/key)) for key in ids]
    articles=[]
    facts={}
    for i in range(0,len(cards),2):
        picked=cards[i:i+2]
        height=sum(im.height for _,im,_ in picked)
        board=Image.new("RGB",(WIDTH,height),PAPER)
        y=0
        name=f"task274-livery-{batch.lower()}-{i//2+1:02}.png"
        for key,im,info in picked:
            title=CIVS[info["style"]]+" · "+info["name"]
            articles.append(f'<article id="{key}"><h2>{escape(title)}</h2><p>一眼靠什么认出它：'
                            f'{escape(cue(key))}　<a href="{name}">原图</a></p>'
                            f'<div class="frame" style="aspect-ratio:{WIDTH}/{im.height}">'
                            f'<img src="{name}" alt="{escape(title)}新旧及蓝红对照" '
                            f'style="transform:translateY(-{100*y/height:.8f}%)"></div></article>')
            facts[key]={"sha256":info["sha256"],"old":info["previousSha256"],
                        "triangles":info["triangles"],"colors":info["colors"]}
            board.paste(im,(0,y))
            y+=im.height
        board.save(out/name,optimize=True)
    links="".join(f'<a href="#{key}">{escape(units[key][1]["name"])}</a>' for key in ids)
    signed=json.dumps(facts,separators=(",",":"))
    body=f'<p><a href="task274-livery-index.html">全量索引</a> · 同一个 37° 机位，24 px 原图与放大并排。</p><nav>{links}</nav>'
    body+="".join(articles)+f'<script id="signed-assets" type="application/json">{signed}</script>'
    (out/f"task274-livery-{batch.lower()}-index.html").write_text(html(f"单位换装 · {batch}",body),encoding="utf-8")


def master(out):
    units=previous_units()
    assert len(units)==58,len(units)
    groups=[]
    for batch in ("F01","F02","G01","G02","M01"):
        path=out/f"task274-livery-{batch.lower()}-index.html"
        if not path.exists():
            raise FileNotFoundError(path)
        groups.append(f'<li><a href="{path.name}">{batch}　'+
                      "、".join(escape(v["name"]) for b,v in units.values() if b==batch)+"</a></li>")
    same=[]
    for key,(b,v) in units.items():
        if b not in ("R01","N01","N02","V01"):
            continue
        same.append(f'<li><a href="task271-full-{b.lower()}-index.html#{key}">'
                    f'{escape(CIVS[v["style"]]+" · "+v["name"])}</a>：{escape(cue(key))}</li>')
    assert len(same)==24
    body=("<p>TASK-271 纳入复核的 58 件中，34 件换装，24 件保留：21 件舰船或载具、玄曜官吏和两件他国王服。"
          "未换装项链接到原版同尺审片卡。<br>身形来源、骨架和动作槽沿用上一轮；只有衣装、护具和展示配件改版。</p>"
          "<section><h2>34 件换装</h2><ul>"+"".join(groups)+"</ul></section>"
          "<section><h2>24 件保持原样</h2><ul>"+"".join(same)+"</ul></section>")
    (out/"task274-livery-index.html").write_text(html("玄曜 × 新月 · 单位换装",body),encoding="utf-8")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("batch",choices=("F01","F02","G01","G02","M01","all"))
    parser.add_argument("--review",type=Path,required=True)
    args=parser.parse_args()
    master(OUT) if args.batch=="all" else publish_batch(args.batch,args.review,OUT)
