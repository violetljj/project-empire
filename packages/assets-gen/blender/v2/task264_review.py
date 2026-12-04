"""Render TASK-264 pilot cards from the published VAT PNGs and their matching GLBs."""

import argparse
from html import escape
import importlib
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import bpy
import imbuf
from mathutils import Matrix, Vector
import numpy as np

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent), str(HERE.parents[1]/"vat"), str(HERE/"task241")]

from codec import decode_normals, decode_positions, frame_from_atlas, read_png
from gen_portraits import draw_text, load_fonts, resize, to_imbuf
from glb_source import BlenderSource, TEAM_COLOR, annotate_glb, gltf_to_blender
from identity_centers_review import frame as silhouette_frame, raster as silhouette_raster
from inspect_asset import pbr_studio, team_paint
from inspect_v2 import palette
from review_single_mesh import cull_preview_backfaces
from single_mesh import Glb


SHIPS = {
    "v2_fishing_boat_west_europe": ("圣盾王国", "渔船", "task264_fishing"),
    "v2_war_galley_steppe_nomad": ("苍穹汗国", "战舰", "task264_steppe_galley"),
    "v2_cannon_galleon_west_europe": ("圣盾王国", "重炮盖伦", "task264_galleon"),
}
CLIPS = {"idle": "待机", "walk": "航行", "gather": "采集", "build": "建造", "attack": "攻击", "death": "沉没"}
MAPPING_ZH = {
    "task264_fishing": {
        "idle": "船身轻摇，帆和桅旗随之摆动。", "walk": "船身起伏，艉桨摆动。",
        "gather": "舷侧抄网上下摆动。", "build": "网架转动，抄网向上提起。",
        "attack": "船身侧倾转向，舷侧网具随动。", "death": "船身大幅侧倾，向水线下沉。",
    },
    "task264_steppe_galley": {
        "idle": "皮筏轻摇，马鬃旗下的垂带摆动。", "walk": "双浮筒随船起伏，两舷长桨划动。",
        "gather": "长桨收住，信号鼓轻晃。", "build": "船身缓摆，长桨收住。",
        "attack": "船首木弩回弹，双浮筒随船体向后退。", "death": "长桨收住，双浮筒侧倾下沉。",
    },
    "task264_galleon": {
        "idle": "船身轻摇，帆面和主桅旗摆动。", "walk": "船身倾侧，帆桁与舵摆动。",
        "gather": "船位保持，甲板绞盘转动。", "build": "船身缓摆，甲板绞盘转动。",
        "attack": "右舷四炮齐射，炮口内收，船体向左舷后坐。", "death": "船身逐渐倾侧，向水线下沉。",
    },
}
W, H, UNIT = 1200, 1100, 200
PAPER, INK, SUB, RULE = (246,243,234), (31,47,47), (75,88,83), (205,206,193)
VIEW = Vector((1.10,-.59,.57)).normalized()
CIVS = {"west_europe": "圣盾王国", "steppe_nomad": "苍穹汗国"}
ATTACK = {
    "task264_steppe_galley": ("BowRig", "木弩回弹", "船首木弩", (1,-.55,.69)),
    "task264_galleon": ("BroadsideR", "右舷齐射", "右舷前炮门", (.64,-1.02,.40)),
}


def attack_vertices(glb, meta, fitting):
    groups = {"Hull": [], fitting: []}
    doc = glb.document
    for p in meta["primitives"]:
        attrs = doc["meshes"][p["mesh"]]["primitives"][p["primitive"]]["attributes"]
        skin = doc["skins"][doc["nodes"][p["node"]]["skin"]]
        names = [doc["nodes"][j]["name"] for j in skin["joints"]]
        # Each display fitting is rigidly weighted to one bone.
        weights = glb.array(attrs["WEIGHTS_0"])
        joint = np.take_along_axis(glb.array(attrs["JOINTS_0"]),weights.argmax(axis=1)[:,None],axis=1)[:,0]
        for name,group in groups.items():
            group.append(np.flatnonzero((joint == names.index(name)) & (weights.max(axis=1) > .999)) + p["vertexOffset"])
    hull,part = (np.concatenate(ids) for ids in groups.values())
    if not len(hull) or not len(part):
        raise ValueError(f"No rigid VAT vertices for Hull/{fitting}")
    return hull[::max(1,len(hull)//180)],part


def sample_vat(folder, meta, tracked):
    n, total = meta["vertices"], meta["frames"]
    w, lanes = meta["atlas"]["width"], meta["atlas"]["vertexLanes"]
    positions = read_png(folder/"positions.png").reshape(lanes,total,w,3)
    normals = read_png(folder/"normals.png").reshape(lanes,total,w,2)
    low, high = (np.asarray(meta["bounds"][key],dtype=np.float32) for key in ("min","max"))
    def xyz(frame):
        return decode_positions(frame_from_atlas(positions,frame,n),low,high-low)

    clips = {c["name"]:c for c in meta["clips"]}
    if set(clips) != set(CLIPS):
        raise ValueError(f"{folder}: expected six ship clips, got {list(clips)}")
    poses,attack = {},None
    for name in CLIPS:
        c = clips[name]
        first = c["firstFrame"]
        base = xyz(first)
        # Small elements like the fishing net must count as well as the hull.
        # Pick the noninitial frame with greatest mean squared movement in the
        # most displaced 5 percent of vertices, using the authentic VAT range.
        tail = max(1,n//20)
        def movement(i):
            d = np.sum((xyz(first+i)-base)**2,axis=1)
            return np.partition(d,-tail)[-tail:].mean()
        def pose(i):
            return (i,gltf_to_blender(xyz(first+i)),
                    gltf_to_blender(decode_normals(frame_from_atlas(normals,first+i,n))))
        if name == "attack" and tracked is not None:
            hull,part = tracked
            origin = base[hull].mean(axis=0)
            ref = base[hull]-origin
            def travel(i):
                now = xyz(first+i)
                center = now[hull].mean(axis=0)
                # Remove the rigid hull transform only for measuring fitting travel.
                # All rendered vertices and the hull-origin measurement retain world motion.
                u,_,v = np.linalg.svd(ref.T @ (now[hull]-center))
                u[:,-1] *= np.linalg.det(u @ v)
                rot = u @ v
                displacement = now[part]-((base[part]-origin) @ rot + center)
                return np.linalg.norm(displacement,axis=1).mean(),center-origin @ rot
            last = c["frameCount"]-1
            motion = [travel(i) for i in range(last+1)]
            peak = max(range(1,last),key=lambda i:motion[i][0])
            frames = (0,peak,last)
            attack = ([pose(i) for i in frames],[motion[i] for i in frames],part)
            poses[name] = attack[0][:2]
        else:
            peak = max(range(1,c["frameCount"]),key=movement)
            poses[name] = [pose(i) for i in (0,peak)]
    return poses,attack


def seat_material(mat, color, seat):
    paint = mat.copy()
    paint.name = f"{mat.name} — {seat}"
    tree = paint.node_tree
    base = next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Base Color"]
    packed = mat.name.split(".")[0] == "MAT_VAT_ATLAS"
    if packed:
        albedo = next(n for n in tree.nodes if n.type == "TEX_IMAGE" and n.image.name.startswith("VAT atlas base")).outputs["Color"]
    else:
        albedo = base.links[0].from_socket if base.is_linked else None
    mix = tree.nodes.new("ShaderNodeMixRGB")
    mix.blend_type = "MULTIPLY"
    mix.inputs[0].default_value = 1
    mix.inputs[2].default_value = color
    if albedo is not None:
        tree.links.new(albedo,mix.inputs[1])
    else:
        mix.inputs[1].default_value = tuple(base.default_value)
    if packed:
        attr = tree.nodes.new("ShaderNodeVertexColor")
        attr.layer_name = "Color"
        channel = tree.nodes.new("ShaderNodeSeparateColor")
        tree.links.new(attr.outputs["Color"],channel.inputs[0])
        masked = tree.nodes.new("ShaderNodeMixRGB")
        tree.links.new(channel.outputs[0],masked.inputs[0])
        tree.links.new(albedo,masked.inputs[1])
        tree.links.new(mix.outputs[0],masked.inputs[2])
        tree.links.new(masked.outputs[0],base)
    else:
        tree.links.new(mix.outputs[0],base)
    return paint


def seat_palettes(models):
    mats = {m for src,_ in models for m in src.materials
            if m.name.split(".")[0] in {TEAM_COLOR,"MAT_VAT_ATLAS"}}
    if not mats:
        raise ValueError("The sampled GLB has no team material or masked atlas")
    result = {}
    for name,color in zip(("蓝方","红方"),palette()[:2],strict=True):
        rgb = tuple(team_paint(name,color).node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value)
        result[name] = {mat:seat_material(mat,rgb,name) for mat in mats}
    return result


def camera(studio, scratch, width=W, height=H):
    lens = bpy.data.objects.new("Ship review",bpy.data.cameras.new("Ship review"))
    studio.collection.objects.link(lens)
    lens.location = (width/(2*UNIT),height/(2*UNIT),14)
    lens.data.type, lens.data.ortho_scale = "ORTHO", max(width,height)/UNIT
    studio.camera = lens
    pbr_studio(studio)
    studio.render.threads_mode, studio.render.threads = "FIXED", 4
    studio.render.engine = "CYCLES"
    studio.cycles.samples, studio.cycles.max_bounces = 10,3
    studio.cycles.use_denoising = True
    studio.render.film_transparent = True
    studio.render.resolution_x, studio.render.resolution_y = width,height
    studio.render.resolution_percentage = 100
    studio.render.image_settings.file_format, studio.render.image_settings.color_mode = "PNG","RGBA"
    studio.render.filepath = str(scratch)
    bpy.ops.render.render(write_still=True,scene=studio.name)
    buf = imbuf.load(str(scratch))
    try:
        with buf.with_buffer() as view:
            return np.asarray(view)[::-1].copy()
    finally:
        buf.free()


def measured_frame(poses,axes,width,height):
    xyz = np.concatenate([pose[1] @ np.asarray(axes).T for pose in poses])
    lo, hi = xyz.min(axis=0),xyz.max(axis=0)
    return Vector((lo+hi)/2), .91*min(width/(hi[0]-lo[0]),height/(hi[1]-lo[1]))/UNIT


def add_pose(studio,model,pose,paints,axes,frame,center,height=H):
    _,points,normals = pose
    origin,gain = frame
    transform = (Matrix.Translation((center[0]/UNIT,(height-center[1])/UNIT,0)) @ Matrix.Scale(gain,4)
                 @ Matrix.Translation(-origin) @ axes.to_4x4())
    for template,ids in model:
        mesh = template.copy()
        mesh.vertices.foreach_set("co",points[ids].ravel())
        mesh.update()
        mesh.normals_split_custom_set_from_vertices(normals[ids])
        for i,mat in enumerate(mesh.materials):
            if mat in paints:
                mesh.materials[i] = paints[mat]
        cull_preview_backfaces(mesh,Vector(axes[2]))
        obj = bpy.data.objects.new("VAT ship frame",mesh)
        studio.collection.objects.link(obj)
        obj.matrix_world = transform


def write_board(canvas, labels, path):
    buf = to_imbuf(canvas)
    try:
        font = load_fonts()[0]
        for size,x,y,color,copy in labels:
            draw_text(buf,font,size,x,y,color,copy)
        imbuf.write(buf,filepath=str(path))
    finally:
        buf.free()


def attack_sheet(identity,parts,paint,attack,scratch,out):
    poses,motion,group = attack
    civ,title,module = SHIPS[identity]
    bone,action,detail,direction = ATTACK[module]
    axes = (-Vector(direction)).to_track_quat("-Z","Y").to_matrix().transposed()
    width,height = 900,630
    frame = measured_frame(poses,axes,width-44,height-32)
    center,gain = frame
    points = poses[0][1][group]
    if bone == "BroadsideR":
        points = points[points[:,1] < np.percentile(points[:,1],21)]
    xy = ((points.mean(axis=0) @ np.asarray(axes).T)[:2]-np.asarray(center)[:2])*gain*UNIT
    # The crop and both reference marks come from the first frame and stay put.
    cx,cy = np.rint(np.array((width/2,height/2))+xy*(1,-1)).astype(int)
    x0,y0 = np.clip((cx-188,cy-92),(0,0),(width-376,height-184))
    scene = bpy.data.scenes.new("Attack fixed camera")
    for i,pose in enumerate(poses):
        add_pose(scene,parts,pose,paint,axes,frame,((i+.5)*width,height/2),height)
    raw = camera(scene,scratch/"attack.png",3*width,height)
    board = np.full((682,1200,4),255,np.uint8)
    board[:,:,:3] = PAPER
    labels = [(30,24,46,INK,f"{civ}   {title}   /   {action}"),
              (16,26,77,SUB,"三个时相共用机位和比例。短线标出攻击前的部件中心，局部取自上图同一位置。")]
    for i,(phase,pose,(local,offset)) in enumerate(zip(("攻击前",action+"峰值","复位"),poses,motion,strict=True)):
        x = 16+i*400
        tile = raw[:,i*width:(i+1)*width].copy()
        alpha = tile[:,:,3:4]/255.
        tile[:,:,:3] = np.rint((1-alpha)*np.array((232,232,220))+alpha*tile[:,:,:3])
        tile[:,:,3] = 255
        for side in (-1,1):
            tile[cy+side*13-4:cy+side*13+4,cx-1:cx+1,:3] = (139,87,54)
            tile[cy-1:cy+1,cx+side*13-4:cx+side*13+4,:3] = (139,87,54)
        board[134:397,x:x+376] = resize(tile,376,263)
        board[433:617,x:x+376] = tile[y0:y0+184,x0:x0+376]
        # GLB +Z is Blender -Y; the authored bow faces Blender -Y.
        hull = -float(offset[0] if bone == "BroadsideR" else offset[2])
        labels.extend([(18,x,117,INK,f"{phase}   F{pose[0]:03d}"),(14,x,423,SUB,detail+" · 固定局部"),
                       (15,x,646,INK,f"船体{'向左舷' if bone == 'BroadsideR' else '向后'} {hull:+.3f} 格　部件行程 {local:.3f} 格")])
    labels.append((14,17,673,SUB,"船体位移取水线原点。部件行程取其顶点相对船体的平均位移。单位为地图格，帧号从 0 计。"))
    write_board(board,labels,out/f"attack_{identity}.png")
    print(f"{identity} attack closeup: {[(p[0],round(float(m[0]),4),m[1].round(4).tolist()) for p,m in zip(poses,motion)]}",flush=True)


def card(identity, folder, out):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    civ,title,module = SHIPS[identity]
    moves = importlib.import_module(module).MOVES
    model = folder/(identity+".glb")
    vat = folder/"vat"/identity
    meta = json.loads((vat/"vat.json").read_text(encoding="utf-8"))
    glb = Glb(model)
    faces = np.concatenate([glb.array(glb.document["meshes"][p["mesh"]]["primitives"][p["primitive"]]["indices"])
                            .reshape(-1,3).astype(np.int32)+p["vertexOffset"] for p in meta["primitives"]])
    with TemporaryDirectory(prefix="ship-review-",dir=out) as tmp:
        scratch = Path(tmp)
        marked = scratch/"indexed.glb"
        count,_,bindings,digest = annotate_glb(model,marked)
        if digest != meta["sourceSha256"] or count != meta["vertices"] or bindings != meta["primitives"]:
            raise ValueError(f"{identity}: GLB does not match the published VAT bindings")
        if set(moves) != set(CLIPS) or set(MAPPING_ZH[module]) != set(moves):
            raise ValueError(f"{identity}: missing authored action mappings")
        source = BlenderSource(marked,count,meta["fps"],scene=bpy.data.scenes.new("Indexed ship"))
        graph = bpy.context.evaluated_depsgraph_get()
        parts = [(bpy.data.meshes.new_from_object(p.object.evaluated_get(graph),preserve_all_data_layers=True,
                  depsgraph=graph),p.ids) for p in source.parts]
        paints = seat_palettes(parts)
        bpy.context.window.scene = scene
        tracked = attack_vertices(glb,meta,ATTACK[module][0]) if module in ATTACK else None
        poses,attack = sample_vat(vat,meta,tracked)
        axes = (-VIEW).to_track_quat("-Z","Y").to_matrix().transposed()
        idle = poses["idle"][0]
        hero = measured_frame([idle],axes,556,280)
        for x,seat in ((310,"蓝方"),(890,"红方")):
            add_pose(scene,parts,idle,paints[seat],axes,hero,(x,257))
        motion = measured_frame([pose for k,pair in poses.items() if k != "death" for pose in pair],
                                axes,252,116)
        sinking = measured_frame(poses["death"],axes,252,116)
        for i,name in enumerate(CLIPS):
            left,top = 28+(i%2)*580,445+(i//2)*205
            for j,pose in enumerate(poses[name]):
                add_pose(scene,parts,pose,paints["蓝方"],axes,sinking if name == "death" else motion,
                         (left+146+273*j,top+118))
        raster = camera(scene,scratch/"studio.png")
        if attack is not None:
            attack_sheet(identity,parts,paints["蓝方"],attack,scratch,out)
    first,second = raster[115:401,24:596],raster[115:401,604:1176]
    red,blue = second.astype(np.int16),first.astype(np.int16)
    visible = ((red[:,:,0]>blue[:,:,0]+13)&(blue[:,:,2]>red[:,:,2]+13)&(red[:,:,3]>150)&(blue[:,:,3]>150))
    if np.count_nonzero(visible) < 8:
        raise ValueError(f"{identity}: red/blue team color was not visible")
    canvas = np.empty((H,W,4),np.uint8)
    canvas[:,:,:3],canvas[:,:,3] = PAPER,255
    canvas[82:402,22:W-22,:3] = (233,232,220)
    for y in (425,642,847):
        canvas[y:y+1,28:W-28,:3] = RULE
    canvas[442:1048,598:599,:3] = RULE
    alpha = raster[:,:,3:4]/255.
    canvas[:,:,:3] = np.rint(canvas[:,:,:3]*(1-alpha)+raster[:,:,:3]*alpha)
    chinese,_,mono = load_fonts()
    buf = to_imbuf(canvas)
    try:
        draw_text(buf,chinese,30,28,52,INK,f"{civ}   {title}")
        draw_text(buf,mono,15,600,48,SUB,f"{len(faces):,} tris    {meta['frames']} VAT frames    {meta['fps']} fps")
        for x,seat in ((42,"蓝方"),(622,"红方")):
            draw_text(buf,chinese,16,x,111,INK,seat+"   /   同一待机帧")
        for i,(name,label) in enumerate(CLIPS.items()):
            left,top = 28+(i%2)*580,445+(i//2)*205
            draw_text(buf,chinese,19,left+12,top+18,INK,f"{label}   {name}")
            draw_text(buf,chinese,15,left+12,top+42,SUB,MAPPING_ZH[module][name])
            for j,(f,_,_) in enumerate(poses[name]):
                draw_text(buf,mono,12,left+124+273*j,top+187,SUB,f"F{f:03d}")
        draw_text(buf,chinese,14,30,1081,SUB,"每组取首帧与运动峰值，帧号从动作起点计。前五组同尺，沉没组缩小以容纳全过程。")
        imbuf.write(buf,filepath=str(out/f"inspect_{identity}.png"))
    finally:
        buf.free()
    print(f"Reviewed {identity}: {len(faces)} tris, {np.count_nonzero(visible)} visible seat pixels",flush=True)
    return idle[1][faces], {k:MAPPING_ZH[module][k] for k in moves}


def sheets(geometry,out):
    for style in CIVS:
        key = f"v2_dock_{style}"
        dock = Glb(HERE/"authoring/building-atlases"/(key+".glb"))
        node, = dock.document["nodes"]
        if set(node) != {"mesh","name"}:
            raise ValueError(f"Expected an untransformed dock atlas: {key}")
        faces = []
        for primitive in dock.document["meshes"][node["mesh"]]["primitives"]:
            points = gltf_to_blender(dock.array(primitive["attributes"]["POSITION"]))
            faces.append(points[dock.array(primitive["indices"]).reshape(-1,3)])
        geometry[key] = np.concatenate(faces)
    ids = list(geometry)
    shapes = [geometry[k] for k in ids]
    axes = [Vector((1,-1,1)),Vector((1,0,.01))]
    prepared = [silhouette_frame(shapes,d) for d in axes]
    scale = min(setup[2] for setup in prepared)
    masks = {}
    for i,identity in enumerate(ids):
        masks[identity] = []
        for d,(projections,center,_) in zip(axes,prepared,strict=True):
            _,common = silhouette_raster(projections[i],shapes[i],center,scale)
            local,ctr,fit = silhouette_frame([shapes[i]],d)
            _,normalized = silhouette_raster(local[0],shapes[i],ctr,fit)
            masks[identity].append((common,normalized))
    for style,civ in CIVS.items():
        board = np.full((672,1104,4),255,np.uint8)
        board[:,:,:3] = PAPER
        board[111:113,26:-26,:3] = INK
        labels = [(30,26,56,INK,f"{civ}   船体轮廓"),
                  (16,28,91,SUB,f"VAT 待机首帧与本国正式码头　·　共同比例 {scale:.2f} 像素/格　·　放大图旁为 24 × 24 原图")]
        for col,key in enumerate([*sorted(SHIPS,key=lambda k:not k.endswith(style)), f"v2_dock_{style}"]):
            x = 28+col*274
            ship_civ,name,_ = SHIPS.get(key,(civ,"码头",""))
            labels.append((21,x,151,INK,name))
            size = np.ptp(geometry[key][:,:,1])
            source = f"待机纵长 {size:.2f} 格" if key in SHIPS else "正式模型 · 3 × 3 格"
            labels.append((14,x,177,SUB,f"{ship_civ} · {source}"))
            for row,caption in enumerate(("共同比例　斜视","共同比例　侧视","单件适配　斜视","单件适配　侧视")):
                mask = masks[key][row%2][row//2]
                rgb = np.where(mask[:,:,None],INK,PAPER).astype(np.uint8)
                y = 190+row*109
                board[y:y+72,x:x+72,:3] = rgb.repeat(3,axis=0).repeat(3,axis=1)
                board[y+48:y+72,x+80:x+104,:3] = rgb
                labels.append((14,x,y+95,SUB,caption))
        labels.append((14,28,653,SUB,"上两行显示实际体量关系，下两行分别放大每件模型以便辨读外形。"))
        write_board(board,labels,out/(style+"-24px.png"))


def website(out,moves):
    items = []
    for key,(civ,name,module) in SHIPS.items():
        rows = "".join(f"<tr><th>{CLIPS[k]} <code>{k}</code></th><td>{escape(moves[key][k])}</td></tr>" for k in CLIPS)
        items.append(f'<section><h2>{civ} · {name}</h2><a href="inspect_{key}.png"><img src="inspect_{key}.png"'
                     f' alt="{civ}{name}的红蓝阵营对照与六动作 VAT 抽帧"></a><details><summary>动作映射</summary>'
                     f'<table>{rows}</table></details>')
        if module in ATTACK:
            items.append(f'<h3>{ATTACK[module][1]} · 三个时相</h3><a href="attack_{key}.png">'
                         f'<img src="attack_{key}.png" alt="{name}攻击前、回弹峰值与复位的固定机位及局部"></a>')
        items.append('</section>')
    for style,civ in CIVS.items():
        items.append(f'<section><h2>{civ} · 24 px 轮廓</h2><a href="{style}-24px.png">'
                     f'<img src="{style}-24px.png" alt="{civ}船只与对方样船的轮廓对照"></a></section>')
    html = """<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>TASK-264 船舶复审</title><style>
*{box-sizing:border-box}body{margin:32px auto;max-width:1240px;padding:0 18px;color:#202f2e;background:#f6f3ea;font:16px/1.6 "Microsoft YaHei",sans-serif}
h1{font-size:clamp(25px,4vw,40px);margin:0}h2{margin:0 0 12px}p{color:#4b5853}section{margin:38px 0;border-top:1px solid #b9bdb0;padding-top:16px}
img{max-width:100%;height:auto;display:block}summary{cursor:pointer;margin:10px 0}th,td{text-align:left;vertical-align:top;padding:4px 16px 4px 0}code{font-size:.9em}
</style><h1>船舶复审</h1><p>3 / 18 件待复审。两国轮廓图各附本国正式码头，同尺展示 3 格码头与三艘样船。</p>
<p>码头旁的编队尺度、浮高、水线、航迹与水花，由主代理在整批交付时进入首发水图实机复核。点击图片可查看原尺寸。</p>"""
    (out/"index.html").write_text(html+"".join(items)+"</html>",encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--models",type=Path,default=HERE/"authoring/desktop")
    parser.add_argument("--output",type=Path,required=True)
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    out = args.output.resolve()
    out.mkdir(parents=True,exist_ok=True)
    geometry,moves = {},{}
    for key in SHIPS:
        geometry[key],moves[key] = card(key,args.models.resolve(),out)
    sheets(geometry,out)
    website(out,moves)


if __name__ == "__main__":
    main()
