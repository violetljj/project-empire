"""Bake one seven-cue TASK-285 score from the project's own MOTIFS.

python music.py east_asia [--ffmpeg PATH] [--track peace_1]
Requires NumPy, Node >= 22.6 (TypeScript type stripping), FFmpeg + ffprobe.
Historical arrangements only: neither audio nor previews from this tool
replace current recordings. See standards/press.py for the six new pairs.
"""
import argparse
import hashlib
import html
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import tempfile
import zlib

import numpy as np

from score_book import BANDS, STYLES, TRACKS, arrangement
from score_voices import RATE, voice


ROOT=Path(__file__).resolve().parents[2]
WORK=ROOT/"tmp/task-285/music"
AUDIO=WORK/"legacy"/"audio"
REVIEW=WORK/"legacy"
STATES={"peace":"和平","tension":"紧张","battle":"交战","age_up":"升代","victory":"胜利","defeat":"落败"}
SOURCE="import {MOTIFS} from './packages/client/src/audio/civ-motifs.ts';console.log(JSON.stringify(MOTIFS));"


def run(args):
    p=subprocess.run([str(x) for x in args],cwd=ROOT,check=False,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    if p.returncode:
        raise RuntimeError(f"{args[0]} failed ({p.returncode}): "+p.stderr.decode("utf8","replace")[-2200:])
    return p


def levels(ffmpeg,path,raw=False):
    fmt=["-f","f32le","-ar",RATE,"-ac",2] if raw else []
    data=run([ffmpeg,"-nostdin","-hide_banner","-nostats",*fmt,"-i",path,"-af",
              "ebur128=peak=true:framelog=verbose","-f","null","-"]).stderr.decode("utf8","replace")
    summary=data.rsplit("Summary:",1)[-1]
    loud=float(re.search(r"\bI:\s*(-?[\d.]+)\s+LUFS",summary)[1])
    peak=float(re.search(r"Peak:\s*(-?[\d.]+)\s+dBFS",summary)[1])
    return loud,peak


def eos(path):
    with path.open("rb") as stream:
        stream.seek(max(0,path.stat().st_size-65307))
        data=stream.read()
    i=data.rfind(b"OggS\0")
    if i<0 or not data[i+5]&4 or i+27+data[i+26]+sum(data[i+27:i+27+data[i+26]])!=len(data):
        raise ValueError(f"No complete final Ogg page: {path}")
    return struct.unpack_from("<Q",data,i+6)[0]


def encode(ffmpeg,source,file,gain,seed):
    # Match the SFX generator's deterministic libvorbis serial and muxer flags,
    # but preserve stereo and the music loudness target.
    run([ffmpeg,"-nostdin","-y","-loglevel","error","-f","f32le","-ar",RATE,"-ac",2,
         "-i",source,"-af",f"volume={gain:.4f}dB","-c:a","libvorbis","-q:a","5",
         "-flags:a","+bitexact","-fflags","+bitexact","-serial_offset",seed&0x7fff_ffff,file])


def seam(ffmpeg,path,frames):
    # Decode the PCM at either side of the exact Vorbis granule boundary.
    def edge(start):
        p=run([ffmpeg,"-nostdin","-v","error","-ss",f"{start/RATE:.9f}","-i",path,
               "-t","0.025000","-f","f32le","-ac",2,"pipe:1"])
        return np.frombuffer(p.stdout,dtype="<f4").reshape(-1,2)
    left,right=edge(frames-1200),edge(0)
    if not len(left) or not len(right):
        raise ValueError(f"Could not decode loop edges: {path}")
    jump=float(np.max(np.abs(right[0]-left[-1])))
    nearby=float(np.percentile(np.abs(np.concatenate((np.diff(left,axis=0),np.diff(right,axis=0)))),99))
    # A regular onset may be percussive; don't accept a lone large seam click.
    if jump>max(.021,nearby*2.1):
        raise ValueError(f"Loop splice is an outlier ({jump:.4f} vs {nearby:.4f}) for {path}")
    return dict(jump=round(jump,6),nearbyP99=round(nearby,6))


def stream_info(ffprobe,file):
    doc=json.loads(run([ffprobe,"-v","error","-select_streams","a:0","-show_entries",
                        "stream=codec_name,sample_rate,channels,bit_rate,duration","-of","json",file]).stdout)
    info=doc["streams"][0]
    if (info["codec_name"],int(info["sample_rate"]),info["channels"])!=("vorbis",RATE,2):
        raise ValueError(f"Invalid score format: {info}")
    return info


def excerpt(ffmpeg,source,file,start,short):
    opts=["-stream_loop","-1"] if short else ["-ss",str(start)]
    run([ffmpeg,"-nostdin","-v","error","-y",*opts,"-i",source,"-t","20","-af","asetpts=N/SR/TB","-c:a","libvorbis",
         "-q:a","4","-fflags","+bitexact",file])
    if eos(file)!=20*RATE:
        raise ValueError(f"Audition is not exactly 20s: {file}")


def make_track(style,track,motif,ffmpeg,ffprobe,tmp):
    ident=style+"."+track.rsplit("_",1)[0]+"."+track.rsplit("_",1)[1]
    kind=track.rsplit("_",1)[0]
    seed=zlib.crc32(ident.encode())
    band,room,_=arrangement(style,track,motif,seed)
    signal=band.finish(room)
    source=tmp/"master.f32"
    signal.astype("<f4",copy=False).tofile(source)
    loud,peak=levels(ffmpeg,source,True)
    gain=-18-loud
    # Reduce only excess crests before the loudness pass, avoiding a limiter
    # with a delayed attack at the loop point. The linear master is untouched
    # for every arrangement already inside the required headroom.
    if peak+gain> -1.45:
        signal*=10**(gain/20)
        ceiling=.81
        knee=.52
        magnitude=np.abs(signal)
        above=magnitude>knee
        signal[above]=np.sign(signal[above])*(knee+(ceiling-knee)*np.tanh((magnitude[above]-knee)/(ceiling-knee)))
        signal.astype("<f4",copy=False).tofile(source)
        loud,_=levels(ffmpeg,source,True)
        gain=-18-loud
    del signal
    output=AUDIO/"music"/style/(track+".ogg")
    output.parent.mkdir(exist_ok=True,parents=True)
    stage=tmp/"final.ogg"
    encode(ffmpeg,source,stage,gain,seed)
    measured,true_peak=levels(ffmpeg,stage)
    if abs(measured+18)>.18:
        gain+=-18-measured
        encode(ffmpeg,source,stage,gain,seed)
        measured,true_peak=levels(ffmpeg,stage)
    if abs(measured+18)>.35 or true_peak> -1:
        raise ValueError(f"{ident}: integrated {measured} LUFS, true peak {true_peak} dBTP")
    frames=eos(stage)
    if frames!=band.frames:
        raise ValueError(f"{ident}: {frames} Vorbis frames vs {band.frames} in score")
    info=stream_info(ffprobe,stage)
    boundary=seam(ffmpeg,stage,frames) if band.loop else None
    preview_dir=WORK/style/"samples"
    preview_dir.mkdir(parents=True,exist_ok=True)
    duration=frames/RATE
    start=max(0,min((18,21,12,9,0,5,3)[TRACKS.index(track)],int(duration-20)))
    excerpt(ffmpeg,stage,preview_dir/output.name,start,kind=="age_up")
    # os.replace is safe on the same checkout even when running separate countries.
    stage.replace(output)
    cue=dict(id=ident,file=output.relative_to(AUDIO).as_posix(),state=kind,civ=style,
             loop=band.loop,loopStartSample=0,loopEndSample=frames,lufs=measured)
    row=dict(cue=cue,title=BANDS[style].titles[TRACKS.index(track)],track=track,seconds=round(duration,5),
             sampleStart=start,sampleSeconds=20,originalReplay=kind=="age_up",events=band.events,
             instruments=sorted(band.instruments),truePeak=true_peak,loopSeam=boundary,
             nominalBitrate=int(info.get("bit_rate",0)),sha256=hashlib.sha256(output.read_bytes()).hexdigest())
    print(f"{ident} {duration:.2f}s {measured:.1f} LUFS {true_peak:.1f} dBTP {band.events} notes",flush=True)
    return row


PLAYER="""<script>
let active=null, timer=0, endTimer=0, began=0, button=null, delay=0;
function stop(){clearInterval(timer);clearTimeout(endTimer);clearTimeout(delay);if(active){active.pause();active.onended=null} if(button){button.textContent='试听 20 秒';button.setAttribute('aria-pressed','false')} active=null;button=null}
for(const b of document.querySelectorAll('button')) b.onclick=async()=>{
  if(button===b){stop();return} stop();button=b;active=new Audio(b.dataset.src);
  const a=active;const replay=b.dataset.replay==='1';
  b.setAttribute('aria-pressed','true');a.currentTime=Number(b.dataset.start);
  a.onended=()=>{if(active===a && replay){delay=setTimeout(()=>{if(active===a){a.currentTime=0;a.play().catch(stop)}},360)}};
  try{await a.play();if(active!==a)return;began=performance.now();
  const label=()=>{b.textContent='停止 · '+Math.max(0,20-Math.floor((performance.now()-began)/1000))+' 秒'};label();
  timer=setInterval(label,200);endTimer=setTimeout(stop,20000)}catch(error){stop();b.textContent='播放失败，可打开原曲'}
};</script>"""


def publish(style,rows):
    output=WORK/style
    output.mkdir(exist_ok=True,parents=True)
    for name,value in (("cues",[r["cue"] for r in rows]),("measurements",rows)):
        (output/(name+".json")).write_text(json.dumps(value,indent=2,ensure_ascii=False)+"\n",encoding="utf8")
    cards=[]
    for row in rows:
        c=row["cue"]
        src=Path(os.path.relpath(AUDIO/c["file"], REVIEW)).as_posix()
        replay=row["originalReplay"]
        blurb="20 秒内重播原提示" if replay else f'取自 {row["sampleStart"]}–{row["sampleStart"]+20} 秒'
        cards.append(f'<tr><td><b>{row["title"]}</b><small>{STATES[c["state"]]} · {row["track"]}</small></td>'
                     f'<td>{row["seconds"]:.1f} 秒<small>{c["lufs"]:.1f} LUFS · {row["truePeak"]:.1f} dBTP</small></td>'
                     f'<td><button aria-pressed="false" data-src="{html.escape(src,quote=True)}" data-start="{row["sampleStart"]}" '
                     f'data-replay="{int(replay)}">试听 20 秒</button><small>{blurb}</small></td>'
                     f'<td><a href="{src}">打开原曲</a></td></tr>')
    page=f"""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{STYLES[style]} · 局内配乐</title><style>
*{{box-sizing:border-box}}body{{margin:0;background:#eeeae0;color:#282924;font:16px/1.5 'Segoe UI','Microsoft YaHei',sans-serif}}
main{{max-width:950px;margin:0 auto;padding:clamp(20px,5vw,68px)}}h1{{font:600 clamp(30px,5vw,49px)/1.12 Georgia,serif;margin:0 0 12px}}
p{{margin:0 0 30px;color:#57584e}}table{{width:100%;border-collapse:collapse}}td{{border-top:1px solid #bdb9ab;padding:14px 6px}}
small{{display:block;font-size:12px;color:#5a5a50;margin-top:4px}}button{{background:#304739;border:0;color:white;padding:8px 13px;cursor:pointer;font:inherit}}
button[aria-pressed=true]{{background:#704f2c}}a{{color:#40513e}} @media(max-width:590px){{main{{padding:25px 10px}}td{{font-size:13px;padding:10px 3px}}button{{font-size:12px;padding:7px}}small{{font-size:10px}}}}
</style><main><h1>{STYLES[style]} · 局内配乐</h1><p>六种局势，七首原曲。试听从所标乐段开始；升代提示按游戏中的自然长度播放并重播。</p>
<table aria-label="原曲与试听"><tbody>{''.join(cards)}</tbody></table></main>{PLAYER}</html>
"""
    REVIEW.mkdir(exist_ok=True,parents=True)
    (REVIEW/("task285-music-"+style+".html")).write_text(page,encoding="utf8")


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("style",choices=STYLES)
    p.add_argument("--ffmpeg",default="ffmpeg")
    p.add_argument("--track",choices=TRACKS)
    args=p.parse_args()
    ffmpeg=Path(shutil.which(args.ffmpeg) or args.ffmpeg)
    ffprobe=ffmpeg.with_name("ffprobe"+ffmpeg.suffix)
    motifs=json.loads(run(["node","--disable-warning=ExperimentalWarning","--experimental-strip-types",
                           "--input-type=module","-e",SOURCE]).stdout)
    dest=WORK/args.style
    dest.mkdir(exist_ok=True,parents=True)
    cache=dest/"records"
    cache.mkdir(exist_ok=True)
    for track in ([args.track] if args.track else TRACKS):
        with tempfile.TemporaryDirectory(dir=dest,prefix=track+"-") as tmp:
            row=make_track(args.style,track,motifs[args.style],ffmpeg,ffprobe,Path(tmp))
            (cache/(track+".json")).write_text(json.dumps(row,ensure_ascii=False),encoding="utf8")
        voice.cache_clear()
    if all((cache/(t+".json")).exists() for t in TRACKS):
        rows=[json.loads((cache/(t+".json")).read_text(encoding="utf8")) for t in TRACKS]
        if len({r["sha256"] for r in rows})!=len(rows):
            raise ValueError("Duplicate encoded scores within country")
        publish(args.style,rows)


if __name__=="__main__":
    main()
