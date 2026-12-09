"""TASK-285 B02, fixed 37° studio. Render: blender -b -P task285_batch2_review.py -- [--only ID ...] [--cpu]
Publish signed frames: python task285_batch2_review.py --page  (Pillow; requires all seven completed renders).
"""
import argparse
from hashlib import sha256
from html import escape
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
WORK = HERE.parents[3] / "tmp/task-285/b02-review"
PREVIEWS = HERE / "previews"
SPEC = {
    "v2_stable_nordic_viking": ("霜狼马厩", "霜狼", False),
    "v2_market_nordic_viking": ("霜狼市场", "霜狼", False),
    "v2_neutral_market": ("中立市场", "中立", False),
    "v2_mangonel_desert_oasis": ("投石车", "新月", True),
    "v2_trebuchet_desert_oasis": ("配重抛石机", "新月", True),
    "v2_springald_desert_oasis": ("弩炮", "新月", True),
    "v2_bombard_cannon_desert_oasis": ("重型火炮", "新月", True),
}
HERO = 256
SEATS = ("blue", "red")
VAT = ("vat.json", "positions.png", "normals.png")


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def source(key):
    return HERE / "authoring" / ("desktop" if SPEC[key][2] else "building-atlases") / (key + ".glb")


def signatures(key):
    path = source(key)
    files = [path]
    if SPEC[key][2]:
        folder = path.parent / "vat" / key
        files += [folder / name for name in VAT]
        info = json.loads((folder / "vat.json").read_bytes())
        if info["assetId"] != key or info["sourceSha256"] != digest(path):
            raise ValueError(f"{key}: VAT does not match this GLB")
    return {p.relative_to(HERE).as_posix(): digest(p) for p in files}


def render(key, scratch):
    import bpy
    import numpy as np
    import task271_review_studio as art
    from task263_inspect_atlas import count_faces
    from task269_review_inspect import load_image

    path, signatures_before = source(key), signatures(key)
    target = WORK / key
    target.mkdir(parents=True, exist_ok=True)
    receipt = target / "proof.json"
    if receipt.exists():
        old = json.loads(receipt.read_bytes())
        if (old["source"] == signatures_before and old.get("renderer") == digest(Path(__file__))
                and all(digest(target / name) == signature for name, signature in old["frames"].items())):
            return
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if SPEC[key][2]:
        model = art.animated(path, scratch)
        shape = art.pose(model, "idle", 0)
        triangles = len(model.geometry)
        clip = {k: v for k,v in model.vat.clips["idle"].items() if k in ("name", "firstFrame", "frameCount")}
    else:
        triangles, _, masked, _ = count_faces(path)
        if (masked == 0) != (key == "v2_neutral_market"):
            raise ValueError(f"{key}: unexpected building team mask: {masked}/{triangles} faces")
        shape, clip = art.static(path), None
    frame = art.view_frame([shape.points], art.GAME_DIRECTION, 1, 1, .84)
    frames = {}
    for seat in SEATS:
        scene = bpy.data.scenes.new("Task 285 portrait")
        art.attach(scene, shape, seat)
        large = target / (seat + ".png")
        art.shoot(scene, large, frame, HERO, HERO)
        small = target / (seat + "-24.png")
        # Native 24 is a second path-traced render at this resolution, not a scaled inspection photo.
        scene.render.resolution_x = scene.render.resolution_y = 24
        scene.render.filepath = str(small)
        bpy.ops.render.render(write_still=True, scene=scene.name)
        for shot, size in ((large, HERO), (small, 24)):
            rgba = load_image(shot)
            mask = rgba[:, :, 3] >= 192
            if rgba.shape != (size,size,4) or not mask.any() or mask[[0,-1],:].any() or mask[:,[0,-1]].any():
                raise ValueError(f"Empty or clipped portrait: {shot}")
            frames[shot.name] = digest(shot)
        bpy.data.scenes.remove(scene)
    colours = {}
    for name in ("", "-24"):
        blue, red = (load_image(target / (s+name+".png")).astype(np.int16) for s in SEATS)
        opaque = (blue[:,:,3] >= 192) & (red[:,:,3] >= 192)
        changed = opaque & (blue[:,:,2]-red[:,:,2] >= 10) & (red[:,:,0]-blue[:,:,0] >= 10)
        colours[name or "inspect"] = [int(changed.sum()),int(opaque.sum())]
        if not name and (not changed.any()) != (key == "v2_neutral_market"):
            raise ValueError(f"{key}: unexpected seat colour difference in {name or 'inspection'}")
    if signatures(key) != signatures_before:
        raise RuntimeError(f"{key}: model changed during photography; rerun")
    receipt.write_text(json.dumps(dict(id=key,source=signatures_before,frames=frames,renderer=digest(Path(__file__)),
        triangles=triangles,clip=clip,colour=colours,camera=list(art.GAME_DIRECTION)),indent=2), encoding="utf-8")
    print("SIGNED", key, triangles, colours, flush=True)


def page():
    from PIL import Image
    PREVIEWS.mkdir(parents=True, exist_ok=True)
    # One lossless sprite sheet; native 24px cells are pasted without resampling.
    sprite = Image.new("RGBA", (2*HERO+48, HERO*len(SPEC)))
    cards = []
    for index, (key,(label,civ,animated)) in enumerate(SPEC.items()):
        target = WORK / key
        record = json.loads((target / "proof.json").read_bytes())
        if record["source"] != signatures(key):
            raise ValueError("Stale source: "+key)
        for i, seat in enumerate(SEATS):
            for suffix, x in (("", i*HERO), ("-24",2*HERO+24*i)):
                file = target / (seat+suffix+".png")
                if record["frames"][file.name] != digest(file):
                    raise ValueError("Frame changed: "+str(file))
                with Image.open(file) as image:
                    sprite.paste(image, (x, index*HERO))
        def seat_view(i):
            seat = "蓝方" if i == 0 else "红方"
            return (f'<figure><span class="large sprite" style="--x:{-i*HERO}px" role="img" aria-label="{seat}实装"></span>'
                    f'<figcaption>{seat}<span class="small sprite" style="--x:{-2*HERO-i*24}px" role="img" aria-label="原生24像素"></span></figcaption></figure>')
        count, total = record["colour"]["-24"]
        info = "实烘 VAT · idle 0" if animated else "静态建筑图集"
        note = "中立 · 两方不染色" if civ == "中立" else f"原生双色差异 {count}/{total} 像素"
        checks = "".join(f'<li><code>{escape(p)}</code><br><code>{sha}</code></li>' for p,sha in record["source"].items())
        cards.append(f'<article id="{key}" style="--y:{-index*HERO}px"><header><p>{civ} / {info}</p><h2>{label}</h2></header>'
            f'<div class="pair">{seat_view(0)}{seat_view(1)}</div><footer><span>{record["triangles"]:,} 个正面三角形 · {note}</span>'
            f'<details><summary>源文件与 SHA-256</summary><ul>{checks}</ul></details></footer></article>')
    sprite.save(PREVIEWS/"task285-b02.webp", lossless=True, method=6)
    css = """
*{box-sizing:border-box}html{color-scheme:dark}body{margin:0;background:#191c1a;color:#eee9df;font:15px/1.5 "Microsoft YaHei UI",sans-serif}
main{max-width:1256px;margin:0 auto;padding:42px 28px 58px}h1,h2{font-family:"SimSun",serif;margin:0;font-weight:600}
h1{font-size:clamp(30px,4vw,52px);letter-spacing:.025em}h2{font-size:26px}p{margin:0;color:#bdb7a5}
.intro{padding-bottom:26px;border-bottom:2px solid #9e865d}.intro p{margin-top:12px}
section{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(490px,100%),1fr));gap:24px;margin-top:24px}
article{min-width:0;background:#242824;border:1px solid #485044}article header,footer{padding:14px 20px}article header p{font-size:12px;letter-spacing:.08em;color:#d2c196}
.pair{display:flex;justify-content:space-evenly;background:#30372f}.pair figure{margin:0;min-width:0;display:grid;justify-items:center;flex:1}
.sprite{display:block;background-image:url("task285-b02.webp");background-position:var(--x) var(--y);background-repeat:no-repeat}
.large{width:256px;height:256px}.small{width:24px;height:24px;image-rendering:pixelated}
figcaption{display:flex;align-items:center;gap:12px;color:#d4dbc8;font-size:13px;margin:0 0 9px}
footer{font-size:12px;color:#c8c5ba}details{margin-top:5px}summary{cursor:pointer}li{overflow-wrap:anywhere;margin:.4em 0}
@media(max-width:600px){main{padding:20px 8px}.pair{flex-wrap:wrap}.pair figure{flex-basis:256px}}
"""
    html = ('<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
        '<title>TASK-285 · 市场、马厩与攻城器</title><style>'+css+'</style><main><header class="intro">'
        '<h1>市场、马厩与攻城器</h1><p>TASK-285 / 第二批 · 同一 37° 游戏机位。每件并排展示蓝红两席；席名旁为独立渲染的原生 24 × 24 像素。</p>'
        '</header><section>'+''.join(cards)+'</section></main></html>')
    (PREVIEWS/"task285-b02.html").write_text(html, encoding="utf-8")


if __name__ == "__main__":
    if "--page" in sys.argv:
        page()
    else:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("--only", nargs="+", choices=SPEC)
        parser.add_argument("--cpu", action="store_true")
        args = parser.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
        if not args.cpu:
            os.environ["TASK271_REVIEW_GPU"] = "1"
        sys.path.insert(0, str(HERE))
        WORK.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=WORK) as temporary:
            for item in args.only or SPEC:
                render(item, Path(temporary))
