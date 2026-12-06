"""TASK-269: repeatable, isolated VAT readbacks at the repository inspect angle."""

import hashlib
from inspect import getsource, getsourcefile
import json
from pathlib import Path

import bpy
from mathutils import Vector
import numpy as np

import task264_review as studio
from inspect_asset import GAME_DIRECTION
from inspect_v2 import palette
from task264_fix_review import load_image
from task264_fleet_review import blank, PLATE
from task264_land_review_vat import axes, render


REFERENCE = {
    "west_europe": ("v2_spearman_west_europe", "圣盾长矛兵"),
    "steppe_nomad": ("v2_steppe_mangudai_steppe_nomad", "蒙古骑射手"),
}
SIDE = 448
PIXELS_PER_TILE = 272
FOCUS = (0, 0, .44)
SEATS = (("blue", "蓝方"), ("red", "红方"))
SECTION_H = 390


def reference_for(key):
    return next(value for civ,value in REFERENCE.items() if key.endswith("_"+civ))


def seat_palettes(parts):
    """Match vat.wesl / rim.wesl: replace marked RGB, never multiply it by the atlas."""
    materials = {m for mesh,_ in parts for m in mesh.materials
                 if m.name.split(".")[0] in {"MAT_VAT_ATLAS","MAT_TEAM_COLOR"}}
    if not materials:
        raise ValueError("No VAT team mask or legacy team material on the imported unit")
    paints = {}
    for (_,label),hex_code in zip(SEATS,palette()[:2],strict=True):
        color = studio.team_paint(label,hex_code).node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value[:]
        paints[label] = {}
        for mat in materials:
            painted = mat.copy()
            tree = painted.node_tree
            base = next(n for n in tree.nodes if n.type=="BSDF_PRINCIPLED").inputs["Base Color"]
            if mat.name.split(".")[0]=="MAT_VAT_ATLAS":
                atlas = next(n for n in tree.nodes if n.type=="TEX_IMAGE" and n.image.name.startswith("VAT atlas base"))
                mask = tree.nodes.new("ShaderNodeVertexColor")
                mask.layer_name = "Color"
                channels = tree.nodes.new("ShaderNodeSeparateColor")
                tree.links.new(mask.outputs["Color"],channels.inputs[0])
                threshold = tree.nodes.new("ShaderNodeMath")
                threshold.operation = "GREATER_THAN"
                tree.links.new(channels.outputs[0],threshold.inputs[0])
                threshold.inputs[1].default_value = .5
                mix = tree.nodes.new("ShaderNodeMixRGB")
                tree.links.new(threshold.outputs[0],mix.inputs[0])
                tree.links.new(atlas.outputs["Color"],mix.inputs[1])
                mix.inputs[2].default_value = color
                tree.links.new(mix.outputs[0],base)
            else:
                for link in list(base.links):
                    tree.links.remove(link)
                base.default_value = color
            paints[label][mat] = painted
    return paints


def write_rgba(path,image):
    studio.write_board(np.ascontiguousarray(image),[],path)


def area24(source):
    """Box integration in linear light, with partial coverage kept in straight alpha."""
    size = source.shape[0]
    edges = np.linspace(0,size,25)
    pixels = np.arange(size)
    kernel = np.maximum(0,np.minimum(edges[1:,None],pixels+1)-np.maximum(edges[:-1,None],pixels))
    kernel /= size/24
    rgba = source.astype(np.float64)/255
    rgb = rgba[...,:3]
    linear = np.where(rgb<=.04045,rgb/12.92,((rgb+.055)/1.055)**2.4)
    rgba[...,:3] = linear*rgba[...,3:4]
    reduced = np.einsum("hi,ijc,wj->hwc",kernel,rgba,kernel,optimize=True)
    rgb = np.divide(reduced[...,:3],reduced[...,3:4],out=np.zeros_like(reduced[...,:3]),where=reduced[...,3:4]>0)
    reduced[...,:3] = np.where(rgb<=.0031308,12.92*rgb,1.055*rgb**(1/2.4)-.055)
    return np.uint8(np.rint(np.clip(reduced,0,1)*255))


def framing(model,paired=None):
    view = axes(GAME_DIRECTION)
    focus = view @ Vector(FOCUS)
    points = model.idle[1] if paired is None else np.concatenate((model.idle[1],paired.idle[1]))
    projected = points @ np.asarray(view).T
    gain = PIXELS_PER_TILE
    if paired is not None:
        # One camera and native crop for both versions. Long lances need room
        # inside the printed detail, not just the 448px transparent readback.
        span = np.ptp(projected[:,:2],axis=0)
        if np.max(np.abs(projected[:,:2]-np.asarray(focus)[:2]))*gain>151:
            focus = Vector((projected.max(0)+projected.min(0))/2)
            gain = min(gain,302/max(span))
    mapped = (projected-np.asarray(focus))[:,:2]*(gain,-gain) + SIDE/2
    low,high = mapped.min(0),mapped.max(0)
    if min(low)<2 or max(high)>SIDE-2:
        raise ValueError(f"37° world frame clips the idle GLB: {low} – {high}")
    square = int(np.ceil(max(high-low)*24/22.5))
    left,top = np.floor((high+low-square)/2).astype(int)
    if left<0 or top<0 or max(left,top)+square>SIDE:
        raise ValueError(f"24px crop does not fit the fixed 37° camera: {(left,top,square)}")
    return view,focus,float(gain),[int(left),int(top),square]


def readback(key,model,root,frame=None):
    """Each seat occupies the same pixels in separate scenes (identical Cycles seed)."""
    target = root/key/model.digest
    target.mkdir(parents=True,exist_ok=True)
    view,focus,gain,crop = framing(model) if frame is None else frame
    # Include imported camera, masking, culling and decoding helpers: a model SHA
    # alone does not identify a photograph. The cache also depends on Blender.
    recipe = hashlib.sha256()
    # Card captions or an unrelated attack angle do not change an idle photograph.
    recipe.update(getsource(type(model)).encode("utf-8"))
    for obj in (readback,studio.add_pose,studio.ship_meshes,studio.BlenderSource,studio.cull_preview_backfaces,
                type(model.vat),render,studio.pbr_studio,studio.read_png,load_image,studio.write_board,studio.to_imbuf):
        recipe.update(Path(getsourcefile(obj)).read_bytes())
    info = {
        "id":key,"sourceSha256":model.digest,"pose":"idle[0]","cameraDirectionBlender":list(GAME_DIRECTION),
        "orthographicPixelsPerTile":gain,"worldFocusXYZ":list(view.transposed() @ focus),"rgbaSide":SIDE,
        "seatHex":dict(zip((s for s,_ in SEATS),palette()[:2],strict=True)),
        "seatMaterial":"vat.wesl / rim.wesl: replace base RGB where COLOR_0.r > 0.5; retain alpha and PBR inputs",
        "studio":"inspect_asset.pbr_studio / Cycles CPU, 10 samples, 3 bounces, seed 0, denoising",
        "nativeCropLeftTopSide":crop,"nativeSize":24,"resampling":"linear-light, premultiplied-alpha area integration; output sRGB straight RGBA8",
        "recipeSha256":recipe.hexdigest(),"blenderVersion":bpy.app.version_string,
    }
    manifest = target/"info.json"
    files = [target/(s+suffix+".png") for s,_ in SEATS for suffix in ("","-24")]
    if manifest.exists() and json.loads(manifest.read_text(encoding="utf-8"))==info and all(p.is_file() for p in files):
        return target
    left,top,side = crop
    for seat,zh in SEATS:
        scene = bpy.data.scenes.new(key+" "+seat)
        studio.add_pose(scene,model.parts,model.idle,model.paint[zh],view,(focus,gain/studio.UNIT),
                        (SIDE/2,SIDE/2),SIDE)
        path = target/(seat+".png")
        raw = render(scene,path,SIDE,SIDE)
        if not np.any(raw[...,3]>=192):
            raise ValueError(f"{key} {seat}: empty 37° readback")
        native = area24(raw[top:top+side,left:left+side])
        write_rgba(target/(seat+"-24.png"),native)
    manifest.write_text(json.dumps(info,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(f"37° readback: {target}",flush=True)
    return target


def paste(board,rgba,x,y):
    h,w = rgba.shape[:2]
    dest = board[y:y+h,x:x+w,:3]
    a = rgba[...,3:4]/255
    dest[:] = np.rint(rgba[...,:3]*a + dest*(1-a))


def panel(unit_name,ref_name,paths,width,*,same_unit=False,revision="50329d3d"):
    """Keep world scale fixed in four high-resolution views; native swatches are long-edge fit."""
    board = blank(SECTION_H,width)
    ink,sub = studio.INK,studio.SUB
    board[0:1,20:width-20,:3] = studio.RULE
    detail = (f"新版与 {revision} 旧版使用同一机位、灯光、世界尺度和 24 px 裁切。"
              if same_unit else "同一正交镜头、相同灯光与世界比例；新版与已过审的同国核心兵种并排。")
    labels = [(23,21,34,ink,"37° 实机视角　·　阵营色"),(15,415,32,sub,detail)]
    titles = ("新版","旧版") if same_unit else ("新版","同国参照")
    for i,(name,source,title) in enumerate(zip((unit_name,ref_name),paths,titles,strict=True)):
        x = 20+i*657
        board[52:351,x:x+647,:3] = PLATE
        labels.append((19,x+12,82,ink,title+"　／　"+name))
        for j,(seat,zh) in enumerate(SEATS):
            left = x+j*316
            raw = load_image(source/(seat+".png"))
            # Same world-space crop for every unit, with no independent auto-zoom.
            cut = 64
            if np.any(raw[...,3]>127) and np.count_nonzero(raw[...,3]>127)!=np.count_nonzero(raw[cut:-cut,cut:-cut,3]>127):
                raise ValueError(f"37° printed close-up clips {source}")
            hd = studio.resize(raw[cut:-cut,cut:-cut],224,224)
            paste(board,hd,left+4,92)
            tiny = load_image(source/(seat+"-24.png"))
            paste(board,tiny,left+269,145)
            paste(board,tiny.repeat(4,0).repeat(4,1),left+232,182)
            labels.extend([(14,left+84,332,sub,zh+"　37°"),(13,left+244,305,sub,"原图 / 4×")])
    note = ("待机 VAT 第 0 帧；24 × 24 使用两版合并包围框，不分别拉伸。下方 4 倍为最近邻原像素。"
            if same_unit else "彩图取自待机 VAT 第 0 帧。右侧 24 × 24 彩图按最长边适配，蓝红共用裁切；下方 4 倍为最近邻原像素。")
    labels.append((14,21,378,sub,note))
    return board,labels
