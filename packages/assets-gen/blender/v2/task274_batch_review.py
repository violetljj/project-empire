"""World-camera comparison sheets for several assets in one physical render."""
import argparse
import json
import math
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import sys

sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import bpy
import numpy as np
from mathutils import Matrix, Vector

from task263_inspect_atlas import count_faces
from task269_review_inspect import area24, load_image
from task271_review_data import digest, save_json
from task271_review_streets import surface, textured
import task271_review_studio as art


CELL=244
SAMPLE_DIR=art.GAME_DIRECTION


def source_shape(path,scratch,clip="idle",frame=0):
    if (path.parent/"vat"/path.stem/"vat.json").is_file():
        model=art.animated(path,scratch)
        return art.pose(model,clip,frame),model
    return art.static(path),None


def candidates(record,root):
    key=record["id"]
    if record["kind"]=="unit":
        folder=record.get("animatedRoot","full-units")
    else:
        folder=record.get("architectureRoot","full-buildings")
    path=(root/folder/(key+".glb")).resolve()
    return path


def reference(record,archive,scratch):
    model=record.get("previousId")
    kind=record.get("previousKind")
    if model is None:
        previous=record.get("old") or {}
        model=previous.get("model")
        kind="unit" if previous.get("kind") in {"foreign","role","ownVAT","alias"} else "building"
    if model:
        options=(archive/"authoring"/("desktop" if kind=="unit" else "building-atlases")/(model+".glb"),
                 archive/"authoring/desktop"/(model+".glb"),
                 archive/"authoring/building-atlases"/(model+".glb"),
                 archive.parents[2]/"client/public/assets/models/v2"/(model+".glb"))
        path=next((p for p in options if p.is_file()),None)
        if path:
            return source_shape(path,scratch)[0],f"旧版 {model}",digest(path)
    if record["kind"]=="building":
        fp=record["model"]["footprintTiles"]
        return art.hall(*fp,record.get("tags",())), "旧桌面建筑占位", ""
    if record.get("newState"):
        return None, "旧版无此状态资产", ""
    raise FileNotFoundError(f"Missing authoritative reference for {record['id']} (wanted {model})")


def image_at(pixels,row,col):
    return np.ascontiguousarray(pixels[row*CELL:(row+1)*CELL,col*CELL:(col+1)*CELL])


def image_set(scene,sheets,direction,target):
    rows,cols=len(sheets),max(map(len,sheets))
    transform=art.axes(direction).transposed()
    right,up=[transform@Vector(v) for v in ((1,0,0),(0,1,0))]
    for r,row in enumerate(sheets):
        visible=[shape.points for shape,seat in row if shape]
        frame=art.view_frame(visible,direction,1,1,.81)
        for c,(shape,seat) in enumerate(row):
            if shape is None:
                continue
            x=c-(cols-1)/2
            y=(rows-1)/2-r
            placement=Matrix.Translation(right*x+up*y)@Matrix.Scale(1/frame[1],4)@Matrix.Translation(-frame[0])
            art.attach(scene,shape,seat,placement)
    art.shoot(scene,target,(Vector((0,0,0)),float(max(rows,cols))),cols*CELL,rows*CELL,direction)
    pixels=load_image(target)
    if pixels.shape[:2]!=(rows*CELL,cols*CELL):
        raise ValueError((target,pixels.shape))
    return pixels


def render_street(bundle,root,out,scratch,nord,label):
    scene=bpy.data.scenes.new("National neighbourhood "+label)
    entries=[]; points=[]
    extent=max(max(r["model"].get("footprintTiles",[1,1])) for r in bundle)
    density=max(1,extent/3.0)
    for index,rec in enumerate(bundle):
        path=candidates(rec,root)
        shape,_=source_shape(path,scratch)
        x,y,yaw=[(-2.16,-.38,13),(1.58,-.81,-15),(-.75,2.85,8),(3.38,2.97,-9),(0.12,5.81,12)][index]
        if not nord:
            yaw=0 if index%2 else 5
        loc=Matrix.Translation((x*density,y*density,0))@Matrix.Rotation(math.radians(yaw),4,"Z")
        art.attach(scene,shape,"blue",loc)
        m=np.asarray(loc)
        points.append(shape.points@m[:3,:3].T+m[:3,3])
        entries.append(dict(id=rec["id"],source=digest(path),x=x*density,y=y*density,yaw=yaw))
    soil=textured("Salt scrub" if nord else "Warm limestone terraces",
                  (.27,.30,.20) if nord else (.40,.34,.26),
                  (.58,.60,.44) if nord else (.72,.66,.52),3.1)
    span=np.concatenate(points)
    x0,y0=span[:,:2].min(0)-1
    x1,y1=span[:,:2].max(0)+1
    surface(scene,[(x0,y0),(x1,y0),(x1,y1),(x0,y1)],-.029,soil,"Shared settlement ground")
    frame=art.view_frame(points,SAMPLE_DIR,1000,610,.86)
    art.shoot(scene,out,(frame[0],frame[1]),1000,610,SAMPLE_DIR)
    bpy.data.scenes.remove(scene)
    return entries


def motions(scene,items,target):
    if not items:
        return {}
    phases=[]
    for key,model in items:
        sequence=[]
        clip="walk"
        if "walk" not in model.vat.clips:
            clip=next(iter(model.vat.clips))
        last=model.vat.clips[clip]["frameCount"]-1
        frames=[round(last*q) for q in (0,.25,.50,.75)]
        for t in frames:
            sequence.append((art.pose(model,clip,t),"blue"))
        phases.append((key,sequence,clip,frames))
    pixels=image_set(scene,[row for _,row,_,_ in phases],(.90,-1.28,.34),target)
    data={}
    for row,(key,_,clip,frames) in enumerate(phases):
        file=target.parent/(key+"-walk.png")
        art.studio.write_board(np.ascontiguousarray(pixels[row*CELL:(row+1)*CELL]),[],file)
        data[key]=dict(clip=clip,frames=frames,file=file.name,sha256=digest(file))
    return data


def render_batch(records,work,archive,out,scratch,*,streets=True,walking=True):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    out.mkdir(parents=True,exist_ok=True)
    scene=bpy.data.scenes.new("Aligned independent model rows")
    sheets=[]; items=[]; actors=[]
    for record in records:
        path=candidates(record,work)
        shape,anim=source_shape(path,scratch)
        before,before_title,before_sha=reference(record,archive,scratch)
        sheets.append([(before,"blue"),(shape,"blue"),(shape,"red"),(before,"red")])
        info=dict(id=record["id"],current=digest(path),before=before_sha,beforeTitle=before_title)
        if anim:
            info["triangles"]=len(anim.geometry)
            if walking:
                actors.append((info["id"],anim))
        else:
            info["triangles"]=count_faces(path)[1]
        items.append(info)
    photo=out/"photography.png"
    pixels=image_set(scene,sheets,SAMPLE_DIR,photo)
    for row,item in enumerate(items):
        labels=["old-blue","new-blue","new-red","old-red"]
        assets={}
        for col,tag in enumerate(labels):
            tile=image_at(pixels,row,col)
            if sheets[row][col][0] is not None:
                mask=tile[:,:,3]>=192
                if not mask.any() or mask[[0,-1],:].any() or mask[:,[0,-1]].any():
                    raise ValueError(f"{item['id']} {tag}: invalid photo framing")
                path=out/(item["id"]+"-"+tag+".png")
                art.studio.write_board(tile,[],path)
                art.studio.write_board(area24(tile),[],path.with_stem(path.stem+"-24"))
                assets[tag]=path.name
        b,r=[image_at(pixels,row,col).astype(np.int16) for col in (1,2)]
        opaque=(b[:,:,3]>=192)&(r[:,:,3]>=192)
        dyed=opaque&(b[:,:,2]-r[:,:,2]>=10)&(r[:,:,0]-b[:,:,0]>=10)
        item.update(images=assets,dye=[int(dyed.sum()),int(opaque.sum())])
    bpy.data.scenes.remove(scene)
    if actors:
        scene=bpy.data.scenes.new("Qualified animation frames")
        walks=motions(scene,actors,out/"walks.png")
        for item in items:
            if item["id"] in walks:
                item["motion"]=walks[item["id"]]
        bpy.data.scenes.remove(scene)
    places=[]
    if out.name=="PI01":
        from task274_guild_yard import guild_yard
        places.extend(guild_yard(records,work,out,scratch))
        streets=False
    buildings=[rec for rec in records if rec["kind"]=="building"] if streets else []
    if buildings:
        group_count=2 if len(buildings)>5 else 1
        for n in range(group_count):
            block=buildings[n::group_count]
            for rec in records:
                if len(block)>=3:
                    break
                if rec not in block:
                    block.append(rec)
            path=out/f"street-{n+1}.png"
            entries=render_street(block,work,path,scratch,block[0]["model"]["archStyle"]=="nordic_viking",str(n))
            places.append(dict(image=path.name,sha256=digest(path),entries=entries))
    save_json(out/"receipt.json",dict(items=items,streets=places))
    print("REVIEW",out.name,len(items),[(p["id"],round(p["dye"][0]*100/p["dye"][1],1)) for p in items],flush=True)


def cli():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--manifest",type=Path,required=True)
    p.add_argument("--work",type=Path,required=True)
    p.add_argument("--before",type=Path,required=True)
    p.add_argument("--cpu",action="store_true")
    p.add_argument("groups",nargs="+")
    a=p.parse_args(sys.argv[sys.argv.index("--")+1:])
    if not a.cpu:
        os.environ["TASK271_REVIEW_GPU"]="1"
    work=a.work.resolve()
    with TemporaryDirectory(dir=work,prefix="review-batches-") as scratch:
        out=work/"review"
        pld=json.loads(a.manifest.read_text(encoding="utf8"))
        for group in a.groups:
            entries=pld[group]
            render_batch(entries,work,a.before.resolve(),out/group,Path(scratch),
                         streets=not group.startswith("R"))


if __name__=="__main__":
    cli()
