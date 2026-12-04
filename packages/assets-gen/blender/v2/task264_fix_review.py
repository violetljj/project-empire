"""Compare the TASK-264 fleet fixes to the accepted blue/red idle plates."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import bpy
import imbuf
import numpy as np

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import task264_review as review
from task264_fleet_review import CIVS, ROLES, PLATE, W, H, blank, projected_axes, render_card

ROOT = HERE.parents[3]
MODELS = HERE/"authoring/desktop"
BASE = "cd172c36"
TARGETS = {
    "v2_cannon_galleon_steppe_nomad": (.8,3.0),
    "v2_fire_ship_steppe_nomad": (.3,3.0),
    "v2_war_galley_steppe_nomad": (1.9,3.0),
    "v2_transport_ship_steppe_nomad": (2.2,3.0),
    "v2_fishing_boat_steppe_nomad": (.5,2.0),
    "v2_fire_ship_west_europe": (2.5,3.0),
    "v2_demolition_raft_west_europe": (None,3.0),
    "v2_demolition_raft_steppe_nomad": (None,3.0),
}
DETAIL = {
    "v2_demolition_raft_steppe_nomad": ("Cargo",(1,-.72,1.16),"罐口与封面"),
    "v2_demolition_raft_west_europe": ("Cargo",(.92,-.86,1.18),"罐口与封面"),
    "v2_fire_ship_west_europe": ("Nozzle",(.77,-1.08,.62),"兽首喷口表面与口沿"),
}
METHOD = {
    "source": "Left idle hero of the accepted fleet/review card, and the matching candidate render; geometrical framing is fixed by the baseline VAT.",
    "roi_xywh": [16,133,696,272], "red_roi_xywh": [728,133,696,272],
    "foreground": "max(abs(R-232),abs(G-232),abs(B-221)) > 15",
    "saturated_blue": "foreground and B >= 90 and B - R >= 50 and B - G > 10",
    "visible_red": "foreground and R >= 90 and R - B >= 50 and R - G > 10",
    "percent": "100 * saturated blue pixels / foreground pixels, compared before rounding",
    "calibration": "Reconstructed from the six published one-decimal reference values; the original reviewer threshold script was unavailable.",
    "thresholds": "Six published thresholds; this follow-up also checks both demolition rafts against the 3% non-fishing target.",
}


def title(key):
    style = next(s for s in CIVS if key.endswith(s))
    role = key.removeprefix("v2_").removesuffix("_"+style)
    return CIVS[style]+" · "+ROLES[role]


def load_image(path):
    buf = imbuf.load(str(path))
    try:
        with buf.with_buffer() as view:
            return np.asarray(view)[::-1].copy()
    finally:
        buf.free()


def solid_panel(pixels):
    alpha = pixels[:,:,3:4]/255.
    result = pixels.copy()
    result[:,:,:3] = np.rint(pixels[:,:,:3]*alpha + np.asarray(PLATE)*(1-alpha))
    result[:,:,3] = 255
    return result


def seats(board):
    return [board[133:405,x:x+696].copy() for x in (16,728)]


def measure(tiles):
    result = {}
    for seat,tile in zip(("blue","red"),tiles,strict=True):
        rgb = tile[:,:,:3].astype(np.int16)
        foreground = np.max(np.abs(rgb-PLATE),axis=2)>15
        r,g,b = rgb.transpose((2,0,1))
        if seat == "red":
            b,r = r,b
        color = foreground & (b>=90) & (b-r>=50) & (b-g>10)
        pixels,total = int(color.sum()),int(foreground.sum())
        if not total:
            raise ValueError(f"No foreground pixels in {seat} panel")
        result[seat] = {"pixels":pixels,"foreground":total,"percent":round(100*pixels/total,6)}
    return result


def snapshot(key,out):
    files = [f"{key}.glb",*[f"vat/{key}/{name}" for name in ("vat.json","positions.png","normals.png")]]
    for relative in files:
        dest = out/relative
        dest.parent.mkdir(parents=True,exist_ok=True)
        ref = str((MODELS/relative).relative_to(ROOT).as_posix())
        with dest.open("wb") as stream:
            subprocess.run(["git","-C",str(ROOT),"show",f"{BASE}:{ref}"],stdout=stream,check=True)


def idle(vat,meta):
    n,total = meta["vertices"],meta["frames"]
    w,lanes = meta["atlas"]["width"],meta["atlas"]["vertexLanes"]
    frame, = [c["firstFrame"] for c in meta["clips"] if c["name"]=="idle"]
    def channels(file,count):
        arr = review.read_png(vat/file).reshape(lanes,total,w,count)
        return review.frame_from_atlas(arr,frame,n)
    lo,hi = (np.asarray(meta["bounds"][key],np.float32) for key in ("min","max"))
    points = review.decode_positions(channels("positions.png",3),lo,hi-lo)
    normals = review.decode_normals(channels("normals.png",2))
    return 0,review.gltf_to_blender(points),review.gltf_to_blender(normals)


def capture(key,folder,scratch,basis=None):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    vat,meta,glb,_,parts = review.ship_meshes(key,folder,scratch)
    pose = idle(vat,meta)
    paints = review.seat_palettes(parts)
    hero_axes = projected_axes(review.VIEW)
    hero_frame = review.measured_frame([pose],hero_axes,654,272) if basis is None else basis[0]
    hero = None
    if basis is not None:
        for x,seat in ((364,"蓝方"),(1076,"红方")):
            review.add_pose(scene,parts,pose,paints[seat],hero_axes,hero_frame,(x,262),H)
        raw = review.camera(scene,scratch/"hero.png",W,H)
        hero = [solid_panel(tile) for tile in seats(raw)]
    detail,detail_frame = None,None
    if key in DETAIL:
        fitting,direction,_ = DETAIL[key]
        axes = projected_axes(direction)
        if basis is None:
            _,ids = review.attack_vertices(glb,meta,fitting)
            points = pose[1][ids]
            if fitting == "Cargo":
                # Use the upper half of the accepted pottery to frame the surface treatment.
                points = points[points[:,2] >= np.percentile(points[:,2],52)]
            detail_frame = review.measured_frame([(0,points,None)],axes,582,206)
        else:
            detail_frame = basis[1]
        studio = bpy.data.scenes.new("Fixed surface detail")
        review.add_pose(studio,parts,pose,paints["蓝方"],axes,detail_frame,(348,137),274)
        detail = solid_panel(review.camera(studio,scratch/"detail.png",696,274))
    return (hero_frame,detail_frame),hero,detail,meta["sourceSha256"]


def card(key,old,new,old_detail,new_detail,measurements,out):
    has_detail = old_detail is not None
    board = blank(1125 if has_detail else 798,1440)
    labels = [(32,24,44,review.INK,title(key)), (16,25,76,review.SUB,"同一待机斜视　·　原像素计数　·　前后共用旧版相机与比例")]
    for x,tag,images,detail,data in ((16,"修前",old,old_detail,measurements[0]),(728,"修后",new,new_detail,measurements[1])):
        for y,seat,tile in ((120,"蓝方",images[0]),(498,"红方",images[1])):
            board[y:y+272,x:x+696] = tile
            labels.append((18,x+2,y-7,review.INK,tag+"  /  "+seat))
        count = data["blue"]
        labels.append((17,x+2,425,review.INK,f"饱和蓝   {count['pixels']:,} / {count['foreground']:,} 船体像素    {count['percent']:.2f}%"))
        if has_detail:
            board[826:1100,x:x+696] = detail
            labels.append((18,x+2,815,review.INK,tag+"  /  "+DETAIL[key][2]))
    review.write_board(board,labels,out/(key+".png"))


def stern_panel(key,scratch):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    vat,meta,glb,_,parts = review.ship_meshes(key,MODELS,scratch)
    pose = idle(vat,meta)
    axes = projected_axes((.69,1.30,1.24))
    frame = review.measured_frame([pose],axes,683,376)
    review.add_pose(scene,parts,pose,review.seat_palettes(parts)["蓝方"],axes,frame,(348,193),386)
    beauty = solid_panel(review.camera(scene,scratch/"stern.png",696,386))
    # Project the real emissive UV map through the same depth-tested ship.
    # Only pixels of the visible emissive surface can survive this second render.
    doc = glb.document
    mat, = doc["materials"]
    emitter = mat["emissiveTexture"]
    texture = doc["textures"][emitter["index"]]
    img = doc["images"][texture["source"]]
    maskfile = scratch/"ember-uv.png"
    maskfile.write_bytes(glb.view(img["bufferView"]))
    mask = bpy.data.materials.new("Visibility of the real emission mask")
    mask.use_nodes = True
    tree = mask.node_tree
    tex = tree.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(str(maskfile))
    tex.image.colorspace_settings.name = "Non-Color"
    emit = tree.nodes.new("ShaderNodeEmission")
    tree.links.new(tex.outputs["Color"],emit.inputs["Color"])
    tree.links.new(emit.outputs[0],tree.nodes.get("Material Output").inputs["Surface"])
    for obj in scene.objects:
        if obj.type == "MESH":
            for i in range(len(obj.data.materials)):
                obj.data.materials[i] = mask
    visibility = review.camera(scene,scratch/"visible-mask.png",696,386)
    rows,cols = np.where((visibility[:,:,0]>140) & (visibility[:,:,3]>220))
    if len(rows)<2:
        raise ValueError(f"{key}: emissive surface is occluded at the stern review angle")
    nearest = np.argmin((rows-rows.mean())**2+(cols-cols.mean())**2)
    x,y = int(cols[nearest]),int(rows[nearest])
    print(f"{key}: emissive UV{emitter.get('texCoord',0)}, {len(cols)} visible pixels, marker ({x},{y})",flush=True)
    return beauty,x,y,len(cols)


def stern_sheet(out):
    board = blank(1018,1440)
    labels=[(32,25,46,review.INK,"船尾火星"),
            (16,26,78,review.SUB,"待机 F000，船尾斜上方视角。定位取自正式 GLB 发光贴图的可见像素，坐标从左图左上角起算。")]
    with TemporaryDirectory(prefix="stern-review-",dir=out) as temp:
        for i,style in enumerate(CIVS):
            key = f"v2_demolition_raft_{style}"
            native,x,y,count = stern_panel(key,Path(temp))
            top = 140+i*455
            board[top:top+386,16:712] = native
            # Keep the colored flecks intact, including in the zoom.
            rx = max(0,min(696-232,x-116))
            ry = max(0,min(386-128,y-64))
            zoom = native[ry:ry+128,rx:rx+232].repeat(3,axis=0).repeat(3,axis=1)
            board[top:top+384,728:1424] = zoom
            for px,py in ((16+x,top+y),(728+3*(x-rx)+1,top+3*(y-ry)+1)):
                for dx in (-1,1):
                    board[py:py+2,px+dx*23-4:px+dx*23+4,:3] = (78,166,164)
                for dy in (-1,1):
                    board[py+dy*23-4:py+dy*23+4,px:px+2,:3] = (78,166,164)
            labels.extend([(21,18,top-11,review.INK,title(key)),(17,730,top-11,review.INK,"火星局部　·　原画面三倍放大"),
                           (15,18,top+410,review.SUB,f"可见火星坐标 ({x}, {y})　·　左图 696 × 386 像素")])
    review.write_board(board,labels,out/"stern-embers.png")


def ship(key,out,previous):
    with TemporaryDirectory(prefix="fix-review-",dir=out) as tmp:
        scratch = Path(tmp)
        archived = scratch/"old"
        snapshot(key,archived)
        original = previous/f"inspect_{key}.png"
        if not original.is_file():
            style = next(s for s in CIVS if key.endswith(s))
            role = key.removeprefix("v2_").removesuffix("_"+style)
            print(f"{key}: rebuilding missing baseline card from {BASE}",flush=True)
            render_card(role,style,archived,scratch)
            original = scratch/original.name
        old = seats(load_image(original))
        basis,_,old_detail,old_sha = capture(key,archived,scratch)
        _,new,new_detail,new_sha = capture(key,MODELS,scratch,basis)
    old_stats,new_stats = measure(old),measure(new)
    expected,target = TARGETS[key]
    if expected is not None and round(old_stats["blue"]["percent"],1) != expected:
        raise ValueError(f"{key}: baseline mismatch: {old_stats}, expected {expected}%")
    card(key,old,new,old_detail,new_detail,(old_stats,new_stats),out)
    print(f"{key}: {old_stats['blue']} -> {new_stats['blue']} target={target}",flush=True)
    return {"baseline_glb_sha256":old_sha,"candidate_glb_sha256":new_sha,"reference_percent":expected,
            "threshold_percent":target,"baseline":old_stats,"candidate":new_stats}


def website(out,data):
    rows,plates = [],[]
    for key,entry in data["ships"].items():
        old,new = (entry[name]["blue"] for name in ("baseline","candidate"))
        target = entry["threshold_percent"]
        threshold = f"{target:g}%"
        result = "达标" if 100*new["pixels"]>=target*new["foreground"] else "待修"
        rows.append(f'<tr><th><a href="#{key}">{title(key)}</a></th><td>{old["pixels"]} / {old["foreground"]}</td>'
                    f'<td>{old["percent"]:.2f}%</td><td>{new["pixels"]} / {new["foreground"]}</td>'
                    f'<td>{new["percent"]:.2f}%</td><td>{threshold}</td><td>{result}</td></tr>')
        plates.append(f'<section id="{key}"><h2>{title(key)}</h2><a href="{key}.png">'
                      f'<img src="{key}.png" alt="{title(key)}改前改后的蓝红待机对照"></a></section>')
    html = """<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>TASK-264 船只小修复核</title><style>*{box-sizing:border-box}body{margin:35px auto;max-width:1320px;padding:0 20px;background:#f6f3ea;color:#1f2f2f;font:16px/1.65 "Microsoft YaHei",sans-serif}
h1{font-size:clamp(26px,4vw,40px);margin:0}h2{font-size:24px}a{color:#314d47}section{border-top:1px solid #bfc3b6;margin-top:32px}img{width:100%;height:auto;display:block}
.scroll{overflow-x:auto}table{border-collapse:collapse;min-width:720px;width:100%}td,th{text-align:left;border-bottom:1px solid #c5c7bc;padding:7px 10px;font-variant-numeric:tabular-nums}p{max-width:88ch}</style>
<h1>船只小修复核</h1><p>用八艘船的蓝方待机原图计算覆盖率。改前取自已审船队卡，改后读取配套 GLB 与 VAT。
两侧按旧版顶点定下的角度、比例和原点拍摄，红方作为对照。</p>
<div class="scroll"><table><thead><tr><th>船只</th><th>修前蓝 / 船体像素</th><th>修前</th><th>修后蓝 / 船体像素</th><th>修后</th><th>门槛</th><th>结果</th></tr></thead><tbody>"""
    details = """</tbody></table></div><p>计数使用 8 位 RGB。与背景 (232, 232, 221) 任一通道相差超过 15 即算船体。船体内同时满足 B ≥ 90、B − R ≥ 50、B − G &gt; 10 的像素计作饱和蓝。以实际计数判门槛，表中百分比取两位小数。
本次从修前原图复现了原审六个一位小数，原审脚本的具体阈值未找到。两艘爆破火船本轮一并按非渔船的 3% 门槛复核。</p>"""
    supplement = ""
    if (out/"stern-embers.png").is_file():
        supplement = ('<section id="stern"><h2>两国爆破火船 · 船尾火星</h2><a href="stern-embers.png">'
                      '<img src="stern-embers.png" alt="船尾斜视和两国可见火星的原像素放大"></a></section>')
    (out/"index.html").write_text(html+"".join(rows)+details+supplement+"".join(plates)+"</html>",encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--only",nargs="+",choices=list(TARGETS),default=list(TARGETS))
    parser.add_argument("--output",type=Path,default=ROOT/"tmp/task-264/fleet-fixes/review")
    parser.add_argument("--previous",type=Path,default=ROOT/"tmp/task-264/fleet/review")
    parser.add_argument("--record",type=Path,default=HERE/"previews/task264-fleet-fixes.json")
    parser.add_argument("--stern-only",action="store_true",help="Add the two stern closeups to an existing completed review.")
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    out = args.output.resolve()
    out.mkdir(parents=True,exist_ok=True)
    staging = out/"metrics.json"
    if args.stern_only:
        data = json.loads(staging.read_text(encoding="utf-8"))
        stern_sheet(out)
        website(out,data)
        return
    if staging.exists():
        data = json.loads(staging.read_text(encoding="utf-8"))
    else:
        data = {"baseline_commit":BASE,"ships":{}}
    data["method"] = METHOD
    data.pop("pass",None)
    for key in args.only:
        data["ships"][key] = ship(key,out,args.previous.resolve())
        for entry in data["ships"].values():
            current = entry["candidate"]["blue"]
            entry["pass"] = 100*current["pixels"] >= entry["threshold_percent"]*current["foreground"]
        staging.write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    website(out,data)
    if set(data["ships"]) == set(TARGETS):
        for key,entry in data["ships"].items():
            if not entry["pass"]:
                raise ValueError(f"{key}: blue coverage is below its target. Diagnostic card and metrics in {out}.")
            if sha256((MODELS/(key+".glb")).read_bytes()).hexdigest() != entry["candidate_glb_sha256"]:
                raise ValueError(f"{key}: card predates the current GLB; rerun --only {key}")
        if any(key.startswith("v2_demolition_raft_") for key in args.only):
            stern_sheet(out)
            website(out,data)
        data["pass"] = True
        staging.write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        args.record.write_text(staging.read_text(encoding="utf-8"),encoding="utf-8")


if __name__ == "__main__":
    main()
