"""Publish the local SFX audition sheet from the shipping manifest and decoded sound."""
import argparse
from array import array
from hashlib import sha256
from html import escape
import json
import math
from pathlib import Path
import struct
import subprocess
import sys

import feedback
from task285_sfx import DURATION, NOTICE_LUFS

ROOT = Path(__file__).resolve().parents[2]
AUDIO = ROOT / "crates/empire-client/assets/audio"
PREVIEW = ROOT / "packages/assets-gen/blender/v2/previews/task285-sfx.html"
GROUPS = {
    "点击": [("ui.click", "界面按钮", "木钮按下，黄铜簧片回弹")],
    "选中": [
        ("select.villager", "村民", "藤篮擦过衣料"),
        ("select.foot", "步兵", "靴底落地，甲环轻碰"),
        ("select.mounted", "骑兵", "蹄铁落地，皮鞍受力"),
        ("select.siege", "攻城器", "木轴连续吱转、止住"),
        ("select.ship", "船只", "系绳收紧，浪花沿船身滑落"),
        ("select.building", "建筑", "木门闩抬起、扣住"),
    ],
    "下令": [
        ("order.move", "移动", "一轻一重的两步"),
        ("order.attack", "攻击", "拔刃，护手轻撞"),
    ],
    "建造完成": [("building.complete", "完工", "试榫两下，重锤收紧")],
    "受袭警报": [("alert.under_attack", "遭到攻击", "同一口警钟连敲两声")],
    "升代": [("age.up", "时代晋升", "低铜鸣展开到上方五度")],
}


def audition_link(ffmpeg, key, idx, path, name, receipts):
    source = AUDIO / path
    blob = source.read_bytes()
    offset = 27 + blob[26]
    if (blob[:4] != b"OggS" or blob[offset:offset+7] != b"\x01vorbis"
            or struct.unpack_from("<IBI",blob,offset+7) != (0,1,48000)):
        raise ValueError(f"Expected mono 48 kHz Vorbis: {source}")
    result = subprocess.run([ffmpeg,"-nostdin","-v","error","-i",str(source),
                             "-f","f32le","pipe:1"],
                            capture_output=True,check=True)
    pcm = array("f",result.stdout)
    if sys.byteorder == "big":
        pcm.byteswap()
    duration = DURATION[key][idx]
    if not pcm or abs(len(pcm)/48000-duration) > .025:
        raise ValueError(f"Truncated or unexpectedly long: {source}")
    rms = math.sqrt(sum(x*x for x in pcm)/len(pcm))
    if rms < .015 or max(map(abs,pcm)) >= .98 or max(map(abs,pcm[-120:])) >= .015:
        raise ValueError(f"Silent, clipped or abrupt tail: {source}")
    # Fixed-height normalized peak trace for locating attacks; not a loudness scale.
    scale = max(map(abs,pcm))
    peaks = [round(100*max(map(abs,pcm[i*len(pcm)//48:(i+1)*len(pcm)//48]))/scale) for i in range(48)]
    receipts.append({"id":key,"take":idx+1,"path":path,"seconds":duration,"sha256":sha256(blob).hexdigest()})
    href = source.relative_to(ROOT).as_posix()
    tag = "AB"[idx]
    return (f'<a class="take" href="../../../../../{escape(href)}" data-take="{tag}" '
            f'aria-label="播放{name}变体 {tag}" title="{name} · {tag}">'
            f'<b>{tag}</b><canvas width="104" height="24" data-peaks="{",".join(map(str,peaks))}" aria-hidden="true"></canvas>'
            f'<span>{round(duration*1000)} ms</span></a>')


STYLE = """
:root{color-scheme:light;--paper:#f5f0e4;--ink:#252923;--quiet:#535a4f;--edge:#c1bcab;--accent:#983e23}
*{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink);font:16px/1.45 system-ui,"Microsoft YaHei",sans-serif}
main{max-width:1130px;margin:auto;padding:36px 52px 50px}header{border-top:6px solid var(--ink);padding:22px 0 15px}
h1{font-family:Georgia,"Noto Serif CJK SC",SimSun,serif;font-size:clamp(32px,4vw,52px);margin:0 0 6px;letter-spacing:-.04em}
p{margin:0;color:var(--quiet)}.transport{position:sticky;top:0;z-index:1;display:flex;align-items:center;gap:18px;padding:14px 0;background:var(--paper);border-top:1px solid var(--edge);border-bottom:2px solid var(--ink)}
button{font:inherit;font-weight:650;padding:6px 17px;cursor:pointer;background:var(--ink);color:var(--paper);border:1px solid var(--ink)}
button:disabled{cursor:default;opacity:.60}button#halt{background:transparent;color:var(--ink)}output{color:var(--quiet);font-size:14px}
section{display:grid;grid-template-columns:120px minmax(0,1fr);border-bottom:1px solid var(--edge)}
h2{font-size:19px;letter-spacing:.02em;color:var(--accent);margin:15px 0}.row{display:grid;grid-template-columns:minmax(145px,1fr) minmax(140px,1.1fr) auto;align-items:center;gap:14px;min-height:61px;padding:7px 0;border-top:1px solid #d6d1c3}
.row:first-child{border-top:0}.name{font-weight:650;line-height:1.25}.id{display:block;font:11px/1.4 Consolas,monospace;color:var(--quiet);margin-top:3px}
.detail{font-size:14px;color:var(--quiet)}.takes{display:flex;gap:9px}.take{color:var(--ink);display:grid;grid-template-columns:14px 70px auto;gap:5px;align-items:center;text-decoration:none;border:1px solid var(--edge);padding:6px 7px;font:11px/1.5 Consolas,monospace;white-space:nowrap}
.take b{font-size:14px}.take canvas{width:70px;height:17px}.take:hover{border-color:var(--accent);color:var(--accent)}
.take[aria-current=true]{border-color:var(--accent);box-shadow:inset 3px 0 var(--accent);background:#eadac6;color:#77280e}
:focus-visible{outline:3px solid #215c73;outline-offset:3px}.row:last-child{padding-bottom:8px}
@media(max-width:900px){main{padding:26px 22px}section{grid-template-columns:92px minmax(0,1fr)}.row{grid-template-columns:1fr auto;gap:3px 12px}.detail{grid-column:1;font-size:12px}.takes{grid-row:1/3;grid-column:2}.take canvas{width:48px}.take{grid-template-columns:12px 48px auto}}
@media(max-width:600px){main{padding:18px 12px}section{display:block}h2{margin-bottom:3px}.takes{gap:4px}.take{grid-template-columns:auto auto}.take canvas{display:none}.transport{gap:8px}.transport button{padding:5px 8px}}
"""

PLAYER = """
const links=[...document.querySelectorAll('.take')];
const statusLabel=document.querySelector('output'),playAll=document.querySelector('#all'),halt=document.querySelector('#halt'),player=document.querySelector('audio');
let active=null,sequence=[],ticket=0;
function stop(msg='已停止'){
  ++ticket;player.pause();sequence=[];if(active)active.removeAttribute('aria-current');active=null;
  halt.disabled=true;statusLabel.textContent=msg;
}
function play(link){
  let own=++ticket;
  if(active)active.removeAttribute('aria-current');
  active=link;active.setAttribute('aria-current','true');halt.disabled=false;
  const name=active.closest('.row').dataset.name;
  statusLabel.textContent='正在播放：'+name+' · '+active.dataset.take;
  player.src=link.href;
  player.play().catch(error=>{if(ticket===own)stop('播放失败：'+name+'（'+error.name+'）')});
}
for(const l of links){
  const c=l.querySelector('canvas'),ctx=c.getContext('2d'),row=c.dataset.peaks.split(',').map(Number);
  ctx.fillStyle='#585e51';for(const [i,v] of row.entries()){let h=Math.max(1,v*.20);ctx.fillRect(2+i*2,12-h*.5,1.6,h)}
  l.addEventListener('click',e=>{if(e.ctrlKey||e.metaKey||e.shiftKey||e.altKey)return;e.preventDefault();sequence=[];play(l)});
}
playAll.addEventListener('click',()=>{sequence=links.filter(l=>l.dataset.take==='A');play(sequence.shift())});
halt.addEventListener('click',()=>stop());
player.addEventListener('ended',()=>{if(!sequence.length){stop('播放完毕');return}
  const own=ticket;setTimeout(()=>{if(own===ticket&&sequence.length)play(sequence.shift())},230)});
player.addEventListener('error',()=>{if(active)stop('无法读取：'+active.closest('.row').dataset.name+' · '+active.dataset.take)});
document.addEventListener('keydown',e=>{if(e.key==='Escape')stop()});
"""


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--ffmpeg", default="ffmpeg")
    cli.add_argument("--check", action="store_true", help="Verify the released page, masters and mix levels without writing")
    args = cli.parse_args()
    manifest = json.loads((AUDIO/"manifest.json").read_text(encoding="utf8"))
    sections = []
    receipts = []
    for category, items in GROUPS.items():
        rows = []
        for key,name,note in items:
            paths = manifest["events"][key]["variants"]
            if len(paths)!=2 or any("_placeholder_" in p for p in paths):
                raise ValueError(f"Missing production takes: {key}")
            links = "".join(audition_link(args.ffmpeg,key,i,p,name,receipts) for i,p in enumerate(paths))
            rows.append(f'<div class="row" data-name="{name}"><div class="name">{name}<code class="id">{key}</code></div>'
                        f'<div class="detail">{note}</div><div class="takes">{links}</div></div>')
        sections.append(f'<section><h2>{category}</h2><div>{"".join(rows)}</div></section>')
    html = ('<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
            '<title>六类高频音效 · TASK-285</title><style>'+STYLE+'</style></head><body><main>'
            '<header><h1>六类高频音效</h1><p>点击波形对照 A / B 两个变体；连听按事件各播一次 A。升代只试听音效，不叠加文明乐句。</p></header>'
            '<div class="transport"><button type="button" id="all">连听 12 个事件</button><button type="button" id="halt" disabled>停止</button>'
            '<output aria-live="polite">48 kHz · 单声道</output></div><audio preload="none"></audio>'
            +''.join(sections)+'</main><script id="signed-data" type="application/json">'+json.dumps(receipts,ensure_ascii=False,separators=(",",":"))
            +'</script><script>'+PLAYER+'</script></body></html>\n')
    if not args.check:
        PREVIEW.write_text(html, encoding="utf-8", newline="\n")
        return
    if PREVIEW.read_text(encoding="utf8") != html:
        raise ValueError("Stale audition page; rebuild after publishing the definitive audio")
    hit = manifest["events"]["unit.hit"]
    hit_lufs = feedback.reference_energy(args.ffmpeg,AUDIO,hit["variants"])
    hit_gain = hit["volume"] * manifest["buses"][hit["bus"]]
    for row in receipts:
        key = row["id"]
        spec = manifest["events"][key]
        gain = spec["volume"] * manifest["buses"][spec["bus"]]
        target = NOTICE_LUFS.get(key, hit_lufs - 3 + 20*math.log10(hit_gain/gain))
        actual = feedback.measure(args.ffmpeg,AUDIO/row["path"])
        if abs(actual-target) > .15:
            raise ValueError(f"{key} take {row['take']}: measured {actual:.3f}, target {target:.3f} LUFS")
    if len({row["sha256"] for row in receipts}) != 24:
        raise ValueError("Expected 24 unique, signed takes")
    print("PASS: 6 classes, 12 events, 24 signed 48 kHz mono Vorbis takes; headroom, tail, level and audition links")


if __name__=="__main__":
    main()
