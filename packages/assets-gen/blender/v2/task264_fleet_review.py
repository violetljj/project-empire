"""Review the twelve naval VATs, their hull recoil, and both civilizations at 24 px."""

import argparse
from hashlib import sha256
from html import escape
from importlib import import_module
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import bpy
from mathutils import Vector
import numpy as np

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import task264_review as review
from task264_review_data import ATTACK, CIVS, CLIPS, FLEET_CAPTIONS, MAPPING_ZH, SHIPS

ROLES = {
    "fishing_boat":"渔船", "transport_ship":"运输船", "war_galley":"战舰", "fire_ship":"喷火战船",
    "demolition_raft":"爆破火船", "cannon_galleon":"重炮盖伦",
}
W,H = 1440,1212
PAPER,INK,SUB,RULE = review.PAPER,review.INK,review.SUB,review.RULE
PLATE = (232,232,221)
OTHER = [name for name in CLIPS if name != "attack"]


def identity(role,style):
    return f"v2_{role}_{style}"


def action_notes(key,role,style):
    if key in SHIPS:
        module_name = SHIPS[key][2]
        moves = import_module(module_name).MOVES
        captions = MAPPING_ZH[module_name]
    else:
        family = "west_fleet" if style == "west_europe" else (
            "steppe_workboats" if role in ("fishing_boat","transport_ship") else "steppe_warfleet")
        moves = import_module("task264_"+family).MOVES[role]
        captions = FLEET_CAPTIONS[family][role]
    if set(moves) != set(CLIPS) or set(captions) != set(moves):
        raise ValueError(f"{key}: missing authored clip or Chinese action caption")
    return captions


def blank(height,width):
    board = np.empty((height,width,4),dtype=np.uint8)
    board[:,:,:3],board[:,:,3] = PAPER,255
    return board


def projected_axes(direction):
    return (-Vector(direction)).to_track_quat("-Z","Y").to_matrix().transposed()


def render_card(role,style,models,out):
    key = identity(role,style)
    notes = action_notes(key,role,style)
    legacy = SHIPS.get(key,(None,None,None))[2]
    evade = legacy == "task264_fishing"
    attack_direction = ATTACK[legacy][3] if legacy in ATTACK else (1,-.52,.46)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    axes = projected_axes(review.VIEW)
    attack_axes = projected_axes(attack_direction)
    board = blank(H,W)
    labels = []
    with TemporaryDirectory(prefix="fleet-card-",dir=out) as work:
        scratch = Path(work)
        vat,meta,glb,faces,parts = review.ship_meshes(key,models,scratch)
        paints = review.seat_palettes(parts)
        hull = review.attack_vertices(glb,meta,None)
        poses,attack = review.sample_vat(vat,meta,hull,hull_peak=True)
        idle = poses["idle"][0]
        length = np.ptp(idle[1][:,1])
        labels.extend([(34,25,48,INK,f"{CIVS[style]}   {ROLES[role]}"),
                       (17,27,79,SUB,f"待机纵长 {length:.2f} 格    ·    {len(faces):,} 三角面    ·    {meta['fps']} 帧/秒"),
                       (15,884,48,SUB,key)])
        hero_frame = review.measured_frame([idle],axes,654,272)
        for x,seat in ((16,"蓝方"),(728,"红方")):
            board[99:409,x:x+696,:3] = PLATE
            review.add_pose(scene,parts,idle,paints[seat],axes,hero_frame,(x+348,262),H)
            labels.append((17,x+14,127,INK,seat+"  ·  待机 F000"))
        frames,movement,_ = attack
        attack_frame = review.measured_frame(frames,attack_axes,427,187)
        board[433:434,25:-25,:3] = RULE
        labels += [(22,26,465,INK,"攻击   attack"),(16,201,463,SUB,notes["attack"]),
                   (14,1065,463,SUB,"三帧同尺，细线固定在起始水线原点。")]
        for col,((f,verts,normals),(_,offset)) in enumerate(zip(frames,movement,strict=True)):
            x = 16+col*475
            board[480:735,x:x+458,:3] = PLATE
            center = (x+229,610)
            origin,gain = attack_frame
            fixed_x = round(center[0]-origin.x*gain*review.UNIT)
            fixed_y = round(center[1]+origin.y*gain*review.UNIT)
            board[515:713:5,fixed_x:fixed_x+1,:3] = (170,170,153)
            board[fixed_y:fixed_y+1,x+10:x+448:5,:3] = (170,170,153)
            magnitude = np.linalg.norm(offset[[0,2]])
            if magnitude < .0005:
                magnitude = 0.
            phase = ("攻击前","避让最远" if evade else "后坐峰值","复位")[col]
            labels.extend([(16,x+12,507,INK,f"{phase}   F{f:03d}"),
                           (15,x+12,725,SUB,f"船体水平位移  {magnitude:.3f} 格")])
            review.add_pose(scene,parts,(f,verts,normals),paints["蓝方"],attack_axes,attack_frame,center,H)
        nonterminal = [p for name in OTHER if name != "death" for p in poses[name]]
        small_frame = review.measured_frame(nonterminal,axes,247,121)
        sinking = review.measured_frame(poses["death"],axes,247,121)
        for col,name in enumerate(OTHER):
            x = 21+col*283
            if col:
                board[768:1156,x-6:x-5,:3] = RULE
            labels.append((21,x+5,788,INK,f"{CLIPS[name]}   {name}"))
            caption = notes[name].rstrip("。")
            # CJK captions wrap at natural punctuation when available.
            if len(caption) > 18:
                split = caption.rfind("，",6,18)+1 or 17
                lines = [caption[:split],caption[split:]]
            else:
                lines = [caption]
            for j,line in enumerate(lines):
                labels.append((15,x+5,815+20*j,SUB,line))
            for j,pose in enumerate(poses[name]):
                y = 910+j*160
                review.add_pose(scene,parts,pose,paints["蓝方"],axes,sinking if name=="death" else small_frame,
                                (x+132,y),H)
                labels.append((14,x+5,y+79,SUB,f"{'首帧' if j==0 else '运动峰值'}   F{pose[0]:03d}"))
        image = review.camera(scene,scratch/"studio.png",W,H)
    left = image[133:405,16:712].astype(np.int16)
    right = image[133:405,728:1424].astype(np.int16)
    team = (right[:,:,0]>left[:,:,0]+13) & (left[:,:,2]>right[:,:,2]+13) & (left[:,:,3]>150) & (right[:,:,3]>150)
    if np.count_nonzero(team) < 8:
        raise ValueError(f"{key}: no visible team-colored geometry")
    alpha = image[:,:,3:4]/255.
    board[:,:,:3] = np.rint(board[:,:,:3]*(1-alpha)+image[:,:,:3]*alpha)
    labels.append((14,26,1190,SUB,"帧号按 VAT 动作起点从 0 计。沉没的两帧另用一组固定比例，以容纳水线下的船体。"))
    review.write_board(board,labels,out/f"inspect_{key}.png")
    measurements = [(int(p[0]),float(np.linalg.norm(m[1][[0,2]]))) for p,m in zip(frames,movement,strict=True)]
    print(f"{key} {len(faces)} tris, {np.count_nonzero(team)} colored pixels, attack frames / horizontal displacement {measurements}",flush=True)
    return idle[1][faces],notes


def idle_geometry(key,models):
    """Read only the first idle VAT frame for unchanged vessels in an incremental sheet."""
    vat = models/"vat"/key
    meta = json.loads((vat/"vat.json").read_text(encoding="utf-8"))
    glb = review.Glb(models/(key+".glb"))
    if sha256(glb.raw).hexdigest() != meta["sourceSha256"]:
        raise ValueError(f"{key}: dock sheet source does not match the published VAT")
    n = meta["vertices"]
    atlas = meta["atlas"]
    pixels = review.read_png(vat/"positions.png").reshape(atlas["vertexLanes"],meta["frames"],atlas["width"],3)
    frame, = [c["firstFrame"] for c in meta["clips"] if c["name"] == "idle"]
    lo,hi = (np.asarray(meta["bounds"][side],np.float32) for side in ("min","max"))
    points = review.gltf_to_blender(review.decode_positions(review.frame_from_atlas(pixels,frame,n),lo,hi-lo))
    return np.concatenate([points[glb.array(glb.document["meshes"][p["mesh"]]["primitives"][p["primitive"]]["indices"])
                           .reshape(-1,3).astype(np.int32)+p["vertexOffset"]] for p in meta["primitives"]])


def silhouettes(geometry,out,styles):
    review.add_docks(geometry)
    angles = {"侧视":(1,0,0), "船首正视":(0,-1,0), "战场斜视":(1,-1,.82)}
    shapes = list(geometry.values())
    setups = {name:review.silhouette_frame(shapes,Vector(d)) for name,d in angles.items()}
    scale = min(v[2] for v in setups.values())
    masks = {}
    for i,(key,shape) in enumerate(geometry.items()):
        if not any(key.endswith(style) for style in styles):
            continue
        masks[key] = {}
        for name,d in angles.items():
            all_projections,center,_ = setups[name]
            _,common = review.silhouette_raster(all_projections[i],shape,center,scale)
            local,mid,gain = review.silhouette_frame([shape],Vector(d))
            _,fit = review.silhouette_raster(local[0],shape,mid,gain)
            masks[key][name] = (common,fit)
    for style in styles:
        civ = CIVS[style]
        board = blank(1010,1400)
        labels = [(33,23,52,INK,f"{civ}   船体轮廓"),
                  (17,25,83,SUB,"六艘船取 VAT 待机首帧。最右列为本国正式 3 × 3 格码头。每个轮廓旁保留 24 × 24 原图。")]
        keys = [identity(role,style) for role in ROLES]+[f"v2_dock_{style}"]
        for col,key in enumerate(keys):
            x = 129+col*180
            is_dock = col==len(keys)-1
            title = "码头" if is_dock else list(ROLES.values())[col]
            size = "3 × 3 格" if is_dock else f"{np.ptp(geometry[key][:,:,1]):.2f} 格"
            labels.extend([(21,x,135,INK,title),(15,x,161,SUB,size)])
        for section,head in enumerate((f"共同比例   {scale:.2f} 像素/格","逐件适配   同款视角内分别放大至 24 px")):
            top = 185+section*398
            board[top:top+1,24:-24,:3] = RULE
            labels.append((18,25,top+27,INK,head))
            for row,angle in enumerate(angles):
                y = top+48+row*115
                labels.append((17,25,y+56,SUB,angle))
                for col,key in enumerate(keys):
                    x = 129+col*180
                    rgb = np.where(masks[key][angle][section][:,:,None],INK,PAPER).astype(np.uint8)
                    board[y:y+96,x:x+96,:3] = rgb.repeat(4,axis=0).repeat(4,axis=1)
                    board[y+72:y+96,x+101:x+125,:3] = rgb
        review.write_board(board,labels,out/(style+"-24px.png"))


def website(out,notes):
    sections = []
    for style,civ in CIVS.items():
        rows = []
        for role,name in ROLES.items():
            key = identity(role,style)
            clips = "".join(f'<tr><th>{CLIPS[clip]} <code>{clip}</code></th><td>{escape(notes[key][clip])}</td></tr>'
                            for clip in CLIPS)
            rows.append(f'<details id="{key}" class="ship"><summary>{name}</summary>'
                        f'<a href="inspect_{key}.png"><img src="inspect_{key}.png" width="{W}" height="{H}" '
                        f'loading="lazy" alt="{civ}{name}蓝红阵营、攻击三时相与其他五动作"></a>'
                        f'<table aria-label="{name}动作映射">{clips}</table></details>')
        sections.append(f'<section id="{style}"><h2>{civ}</h2><h3>24 px 轮廓与码头</h3>'
                        f'<a href="{style}-24px.png"><img src="{style}-24px.png" width="1400" height="1010" '
                        f'alt="{civ}六种船与正式码头的同尺和逐件适配轮廓"></a><h3>船只审片卡</h3>'
                        +''.join(rows)+'</section>')
    html = """<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>TASK-264 船舶整批审片</title>
<style>*{box-sizing:border-box}html{scroll-padding:20px}body{margin:32px auto;max-width:1380px;padding:0 22px;
font:16px/1.65 "Microsoft YaHei",sans-serif;background:#f6f3ea;color:#1f2f2f}
h1{font-size:clamp(28px,4vw,43px);margin:0}h2{font-size:30px;margin:0}h3{font-size:18px;margin:16px 0}
header p{margin:8px 0 20px;color:#4b5853}nav{display:flex;gap:24px}a{color:#344e4a}
section{border-top:2px solid #66746c;margin-top:32px;padding:22px 0}img{width:100%;height:auto;display:block}
details{border-top:1px solid #c4c7b9}summary{cursor:pointer;padding:10px 1px;font-size:20px}
summary:hover,summary:focus-visible{color:#6c491f}details[open]>summary{font-weight:bold}table{margin:14px 0 24px}
th,td{text-align:left;vertical-align:top;padding:4px 16px 4px 0}th{white-space:nowrap}code{font-size:.9em;color:#4b5853}
@media(max-width:530px){body{padding:0 12px;margin:18px auto}h2{font-size:25px}summary{font-size:18px}}
</style><header><h1>船舶整批审片</h1><p>两国共 12 艘船，72 条动作。展开船名查看阵营色和 VAT 抽帧，点击图片可看原尺寸。
水图上的浮高、航迹和码头边编队由主代理实机复核。</p><nav aria-label="选择文明">
<a href="#west_europe">圣盾王国</a><a href="#steppe_nomad">苍穹汗国</a></nav></header>"""
    (out/"index.html").write_text(html+"".join(sections)+"</html>",encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    all_keys = [identity(role,style) for style in CIVS for role in ROLES]
    parser.add_argument("--models",type=Path,default=HERE/"authoring/desktop")
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--cards","--only",nargs="*",choices=all_keys,default=all_keys,
                        help="Render only these ship cards. Pass an empty --cards list for silhouettes alone.")
    parser.add_argument("--sheets",nargs="*",choices=list(CIVS),default=list(CIVS),
                        help="Regenerate the named civilizations using a scale measured across the full fleet.")
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    out = args.output.resolve()
    out.mkdir(parents=True,exist_ok=True)
    geometry,notes = {},{}
    models = args.models.resolve()
    for style in CIVS:
        for role in ROLES:
            key = identity(role,style)
            if key in args.cards:
                geometry[key],notes[key] = render_card(role,style,models,out)
            else:
                notes[key] = action_notes(key,role,style)
                if args.sheets:
                    geometry[key] = idle_geometry(key,models)
    if args.sheets:
        silhouettes(geometry,out,args.sheets)
    images = [f"inspect_{key}.png" for key in all_keys]+[f"{style}-24px.png" for style in CIVS]
    if all((out/name).is_file() for name in images):
        website(out,notes)


if __name__ == "__main__":
    main()
