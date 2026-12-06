"""Additional real VAT shots and measured file data for TASK-269's three core units."""

import struct

import bpy
import numpy as np

import task264_review as studio
import task269_review_inspect as inspect
from task264_fleet_review import blank, PLATE
from task264_land_review_vat import axes, render


CORE_REVISION = "50329d3dcbcf38fd071b2f724e9ad6ea2030db37"
# Single-unit values measured from the desktop ContentRegistry (without formations).
SPEEDS = {"v2_spearman_west_europe":2.00,"v2_archer_steppe_nomad":1.92,"v2_knight_west_europe":2.70}
BOW_PARTS = {"Hand.L","Hand.R","UpperLimb","LowerLimb","UpperString","LowerString","NockedArrow"}


def png_size(data):
    if bytes(data[:8])!=b"\x89PNG\r\n\x1a\n":
        raise ValueError("Expected the published PNG texture")
    return struct.unpack_from(">II",data,16)


def file_facts(model):
    glb = model.glb
    images = []
    for entry in glb.document["images"]:
        data = glb.view(entry["bufferView"])
        w,h = png_size(data)
        name = entry.get("name",f"嵌图 {len(images)+1}").removeprefix("VAT atlas ")
        name = {"base":"底色","normal":"法线","orm":"ORM","ao":"AO"}.get(name,name)
        images.append((name,w,h,len(data)))
    image_bytes = sum(glb.source_views[i]["byteLength"] for i in {entry["bufferView"] for entry in glb.document["images"]})
    # Count each indexed vertex-buffer view once, including any interleaved attributes.
    acc = set()
    for mesh in glb.document["meshes"]:
        for p in mesh["primitives"]:
            acc.update(p["attributes"].values())
            acc.add(p["indices"])
    mesh_bytes = sum(glb.source_views[i]["byteLength"] for i in {glb.source_accessors[a]["bufferView"] for a in acc})
    vat = []
    for name in ("positions","normals"):
        path = model.folder/(name+".png")
        with path.open("rb") as stream:
            w,h = png_size(stream.read(24))
        vat.append((name,w,h,path.stat().st_size))
    return images,vat,len(glb.raw),image_bytes,mesh_bytes


def color_readout(path):
    counts = []
    for size in ("","-24"):
        blue,red = (inspect.load_image(path/(seat+size+".png")).astype(np.int16) for seat in ("blue","red"))
        fg = (blue[:,:,3]>=192)&(red[:,:,3]>=192)
        distinguishable = fg&(blue[:,:,2]-red[:,:,2]>=10)&(red[:,:,0]-blue[:,:,0]>=10)
        n,total = int(distinguishable.sum()),int(fg.sum())
        counts.append(f"{n:,}/{total:,}（{100*n/total:.1f}%）")
    return counts


def floor_text(model):
    floors = {}
    for name,clip in model.vat.clips.items():
        floors[name] = [float(model.vat.points(clip["firstFrame"]+j)[:,2].min()) for j in range(clip["frameCount"])]
    ground = floors["walk"]
    z,name,index = min((min(series),clip,int(np.argmin(series))) for clip,series in floors.items())
    return (f"底面 Z　待机 {model.idle[1][:,2].min():+.4f} 格　／　walk 各帧 {min(ground):+.4f} 至 {max(ground):+.4f} 格",
            f"全动作最低　{z:+.4f} 格　／　{name} F{index:03d}（所有实绘顶点）")


def data_panel(models,pictures,width):
    facts = [file_facts(model) for model in models]
    max_imgs = max(len(f[0]) for f in facts)
    image_rows = (max_imgs+1)//2
    height = 319+image_rows*23
    board = blank(height,width)
    board[0:1,20:width-20,:3] = studio.RULE
    labels = [(23,21,33,studio.INK,"交付数据"),(14,246,31,studio.SUB,
               "GLB 内嵌图、几何与外置 VAT 分开计；1 MB = 1,000,000 字节。底面来自实际顶点，不作归零。")]
    for j,(model,photo,f) in enumerate(zip(models,pictures,facts,strict=True)):
        x = 20+j*657
        board[46:height-10,x:x+647,:3] = PLATE
        images,vat,total,img_bytes,mesh_bytes = f
        labels.append((18,x+12,73,studio.INK,("新版","旧版")[j]+f"　GLB {total/1e6:.2f} MB　／　{len(model.geometry):,} 三角"))
        for k,(name,w,h,length) in enumerate(images):
            labels.append((15,x+12+(k%2)*315,103+(k//2)*23,studio.INK,f"{name}　{w}×{h}　{length/1e6:.2f} MB"))
        y = 113+image_rows*23
        tail = total-img_bytes-mesh_bytes
        prefix = "超 10 MB：" if total>10_000_000 else "构成："
        labels.append((15,x+12,y,studio.INK,f"{prefix}嵌图 {img_bytes/1e6:.2f} MB，几何 {mesh_bytes/1e6:.2f} MB，其余 {tail/1e6:.2f} MB"))
        vt = "　／　".join(f"{n} {w}×{h} · {length/1e6:.2f} MB" for n,(_,w,h,length) in zip(("位置","法线"),vat,strict=True))
        labels.append((15,x+12,y+27,studio.SUB,"VAT　"+vt))
        floor,lowest = floor_text(model)
        labels.extend([(15,x+12,y+54,studio.SUB,floor),(15,x+12,y+81,studio.SUB,lowest)])
        high,native = color_readout(photo)
        labels.append((15,x+12,y+108,studio.INK,"蓝红可辨　37° "+high+"　／　24 px "+native))
        labels.append((13,x+12,y+134,studio.SUB,"分母为两席 α ≥ 192 的交集；分子须红、蓝对应通道同向差均 ≥ 10。"))
        labels.append((13,x+12,y+162,studio.SUB,"其余含骨架、动画、JSON 与对齐填充；外置 VAT 不计入 GLB 大小。"))
    return board,labels


def string_depth(model,points):
    # The real upper and lower string meshes meet at the nock. Measure the
    # distance from that junction to the line joining the two far string ends.
    upper = points[model.vat.indices(["UpperString"])]
    lower = points[model.vat.indices(["LowerString"])]
    gap = np.linalg.norm(upper[:,None,:]-lower[None,:,:],axis=2)
    i,j = np.unravel_index(gap.argmin(),gap.shape)
    nock = (upper[i]+lower[j])/2
    high = upper[np.argmax(np.linalg.norm(upper-nock,axis=1))]
    low = lower[np.argmax(np.linalg.norm(lower-nock,axis=1))]
    axis = high-low
    return float(np.linalg.norm(np.cross(nock-low,axis))/np.linalg.norm(axis))


def detail_row(model,clip,frames,titles,direction,scratch,width,heading,caption,bow=False,focus_groups=()):
    view = axes(direction)
    poses = [model.vat.pose(clip,int(i)) for i in frames]
    if bow or focus_groups:
        ids = np.flatnonzero(np.isin(model.vat.bones,list(focus_groups or BOW_PARTS)))
        if not len(ids):
            raise ValueError("No bound weapon vertices for the action close-up")
        focus_poses = [(i,points[ids],normals[ids]) for i,points,normals in poses]
    else:
        focus_poses = poses
    cell,ih = 500,232
    frame = studio.measured_frame(focus_poses,view,285,185)
    scene = bpy.data.scenes.new(heading)
    for i,pose in enumerate(poses):
        studio.add_pose(scene,model.parts,pose,model.paint["蓝方"],view,frame,((i+.5)*cell,ih/2),ih)
    raw = render(scene,scratch/f"{clip}-detail.png",cell*len(poses),ih)
    row = blank(330,width)
    row[0:1,20:width-20,:3] = studio.RULE
    labels = [(23,21,34,studio.INK,heading),(14,380,31,studio.SUB,caption)]
    sw = (width-40)//len(poses)
    for i,(pose,title) in enumerate(zip(poses,titles,strict=True)):
        x = 20+i*sw
        row[50:319,x:x+sw-6,:3] = PLATE
        cx = int((i+.5)*cell)
        tile = raw[:,cx-155:cx+155]
        if not bow and not focus_groups:
            ground = int(50+ih/2+frame[0][1]*frame[1]*studio.UNIT)
            if 50<ground<279:
                row[ground:ground+1,x+16:x+sw-22,:3] = studio.RULE
        inspect.paste(row,tile,x+(sw-310)//2,50)
        label = f"{title}　F{pose[0]:03d}"
        if bow:
            label += f"　弦深 {string_depth(model,pose[1]):.3f} 格"
        labels.append((15,x+12,305,studio.INK,label))
    return row,labels


def supplements(key,unit,model,scratch,width,local_frame):
    clips = model.vat.clips
    role = key.split("_")[1]
    if role=="archer" or key=="v2_steppe_mangudai_steppe_nomad":
        frames = (4,17,20,30) if role=="archer" else (6,16,20,33)
        phases = [local_frame(model,"attack",t/33) for t in frames]
        return [detail_row(model,"attack",phases,unit.new_attack_labels,unit.attack_view,scratch,width,
                           "弓手手部与弦　／　attack","四格固定裁切；弦深为实际弦中点到两端弓梢连线的距离。",True)]
    if role=="spearman":
        end = clips["brace"]["frameCount"]-1
        peak = model.vat.peak("brace")
        return [detail_row(model,"brace",(0,peak,end),("首帧","架矛位","末帧"),unit.attack_view,scratch,width,
                           "架矛　／　brace","从真实架矛段取初始、相对起点位移峰值和末帧。")]
    if role!="knight":
        return []
    rows = []
    for clip,heading,names in (("charge","冲锋　／　charge",("初始","冲锋姿态","末帧")),
                               ("recoil","后仰　／　recoil",("初始","后仰姿态","末帧"))):
        end = clips[clip]["frameCount"]-1
        if clip=="charge":
            duration = clips[clip]["durationSeconds"]
            caption = f"四骑默认方阵：2.48 格/秒 × {duration:.3f} 秒 = {2.48*duration:.3f} 格/循环；不同于单骑 walk。"
        else:
            caption = "同一固定机位，取起点、后仰峰值和稳定末帧；地线不随蹄移动。"
        rows.append(detail_row(model,clip,(0,model.vat.peak(clip),end),names,(-1,-.30,.36),scratch,width,heading,
                               caption))
    return rows
