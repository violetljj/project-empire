"""Render individual frozen GLBs, VAT phases or a batch street using the task-271 Blender lock."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bpy
import numpy as np
from mathutils import Matrix, Vector

from task263_inspect_atlas import count_faces
from task269_review_core import png_size
import task271_review_studio as art
import task271_full_review_data as data
from task271_review_data import CARAVAN, OFFICIAL, REPO, SEATS, digest, save_json
from task271_review import pngs


def old_shape(item, scratch):
    old=item["previous"]
    route,key,rev=old["route"],old["id"],old["revision"]
    if route=="none":
        return None
    if route=="mass":
        return art.hall(*old["footprint"],old["tags"])
    if route in {"shared","ownGLB"}:
        path,proof=data.legacy_scene(key)
        old.update(proof)
        kind="building"
    else:
        kind=old.get("kind","unit")
        path=data.frozen(rev,key,kind)
    old["sha256"]=digest(path)
    return art.pose(art.animated(path,scratch)) if kind=="unit" else art.static(path)


def measures(target, version):
    result={}
    for label,suffix in (("inspect37",""),("native24","-24")):
        blue,red=(art.load_image(target/f"{version}-{seat}{suffix}.png").astype(np.int16) for seat in SEATS)
        both=(blue[:,:,3]>=192)&(red[:,:,3]>=192)
        changed=both&(blue[:,:,2]-red[:,:,2]>=10)&(red[:,:,0]-blue[:,:,0]>=10)
        result[label]=[int(changed.sum()),int(both.sum())]
    return result


def portraits(objects,key,frame,target):
    if key in data.REWORK:
        for label,shape in objects:
            for seat in SEATS:
                art.portrait(shape,seat,target/f"{label}-{seat}.png",frame)
        return
    # One orthographic photograph of isolated positions; the extra full-frame
    # empty space between specimens prevents contact shadows and changes no pixel scale.
    seats=[(label,shape,seat) for label,shape in objects for seat in SEATS]
    scene=bpy.data.scenes.new("Simultaneous colour readback")
    right=art.axes(art.GAME_DIRECTION).transposed()@Vector((1,0,0))
    centre,span=frame
    side=448; columns=2*len(seats)-1
    for i,(_,shape,seat) in enumerate(seats):
        offset=(2*i-(columns-1)/2)*span
        art.attach(scene,shape,seat,Matrix.Translation(right*offset))
    with TemporaryDirectory(dir=target) as temp:
        path=Path(temp)/"paired.png"
        art.shoot(scene,path,(centre,span*columns),side*columns,side)
        packed=art.load_image(path)
    bpy.data.scenes.remove(scene)
    for i,(label,_,seat) in enumerate(seats):
        raw=np.ascontiguousarray(packed[:,2*i*side:(2*i+1)*side])
        if not np.any(raw[:,:,3]>=192):
            raise ValueError(f"{key}: empty {label} {seat}")
        if np.any(raw[[0,-1],:,3]>48) or np.any(raw[:,[0,-1],3]>48):
            raise ValueError(f"{key}: clipped portrait")
        path=target/f"{label}-{seat}.png"
        art.studio.write_board(raw,[],path)
        art.studio.write_board(art.area24(raw),[],path.with_stem(path.stem+"-24"))


def phase_samples(model,key):
    groups=[]
    clips=model.vat.clips
    slots=[]
    for name,c in clips.items():
        n=c["frameCount"]-1
        frame=0 if name=="idle" or not n else n if name=="death" else model.vat.peak(name)
        slots.append((name,frame))
    groups.append(("全部动作槽",slots))
    if "walk" in clips:
        end=clips["walk"]["frameCount"]-1
        phases=[8,9,18,19] if key==OFFICIAL else [round(end*f) for f in (0,.25,.5,.75)]
        groups.append(("行进 · 四个步相",[("walk",f) for f in phases]))
    if "attack" in clips:
        end=clips["attack"]["frameCount"]-1
        phases=([0,13,23,end] if key==OFFICIAL else [0,round(end*.35),model.vat.peak("attack"),end])
        groups.append(("核税 · 展册与回收" if key==OFFICIAL else "attack · 起势与复位",
                       [("attack",f) for f in phases]))
    return groups


def strips(model,key,target,*,only_walk=False):
    """Place the poses in one orthographic world per row: identical ground, zoom and lighting."""
    result=[]
    for row,(name,entries) in enumerate(phase_samples(model,key)):
        if only_walk and not all(clip == "walk" for clip,_ in entries):
            continue
        poses=[art.pose(model,clip,f) for clip,f in entries]
        direction=(.8,-1.35,.38) if row!=1 else (1,-.4,.27)
        if "archer" in key and row==2:
            direction=(-1,-.68,.4)
        frame=art.view_frame([p.points for p in poses],direction,1,1,.86)
        centre,span=frame
        width=220
        scene=bpy.data.scenes.new("Registered motion strip")
        right=art.axes(direction).transposed()@Vector((1,0,0))
        for column,shape in enumerate(poses):
            delta=(column-(len(poses)-1)/2)*span
            art.attach(scene,shape,"blue",Matrix.Translation(right*delta))
        path=target/f"motion-{row}.png"
        art.shoot(scene,path,(centre,span*len(poses)),width*len(poses),width,direction)
        bpy.data.scenes.remove(scene)
        result.append(dict(title=name,frames=entries,path=path.name))
    return result


def recipe():
    h=sha256()
    h.update(os.environ.get("TASK271_REVIEW_GPU","0").encode())
    for file in (__file__,art.__file__,data.__file__):
        h.update(Path(file).read_bytes())
    return h.hexdigest()


def render_item(key,signature,preferred,scratch):
    path=data.locate(key,preferred)
    data.confirm(path,signature)
    target=data.component(key,signature)
    target.mkdir(parents=True,exist_ok=True)
    stamp=target/"stamp.json"
    version=recipe()
    if stamp.exists():
        existing=data.read(stamp)
        if existing.get("recipe")==version and all(digest(target/name)==sha for name,sha in existing["pictures"].items()):
            print("Using verified pictures:",key,flush=True)
            return
    bpy.ops.wm.read_factory_settings(use_empty=True)
    meta=data.data_for(key)
    meta.update(sha256=signature,recipe=version,images=pngs(path),bytes=path.stat().st_size,
                cyclesDevice="OptiX" if os.environ.get("TASK271_REVIEW_GPU")=="1" else "CPU")
    model=None
    if meta["kind"]=="unit":
        model=art.animated(path,scratch)
        shape=art.pose(model)
        meta.update(triangles=len(model.geometry),clips=model.meta["clips"],vat=[
            list(png_size((model.folder/n).read_bytes()[:24])) for n in ("positions.png","normals.png")])
        meta["requires20"]=data.tint_required(key,set(model.vat.bones))
    else:
        shape=art.static(path)
        front,faces,team,source=count_faces(path)
        if source!=signature:
            raise ValueError(f"{key}: atlas replaced before rendering")
        meta.update(triangles=faces,frontTriangles=front,teamTriangles=team)
    old=old_shape(meta,scratch)
    objects=[("new",shape)]
    if old:
        objects.append(("old",old))
    frame=art.view_frame([o.points for _,o in objects],art.GAME_DIRECTION,448,448,.86)
    meta["camera"]={"positionDirection":list(art.GAME_DIRECTION),"centre":list(frame[0]),"span":frame[1]}
    portraits(objects,key,frame,target)
    for label,obj in objects:
        meta["colors" if label=="new" else "oldColors"]=measures(target,label)
    if model:
        meta["actions"]=strips(model,key,target)
    data.confirm(path,signature)
    meta["pictures"]={p.name:digest(p) for p in sorted(target.glob("*.png"))}
    save_json(stamp,meta)
    print("Signed",key,signature,meta["colors"],flush=True)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--item",action="append",default=[],metavar="ID=FULL_SHA256")
    p.add_argument("--source",type=Path,help="Optional candidate folder; default is the formal authoring archive")
    p.add_argument("--street",metavar="BATCH")
    p.add_argument("--cpu",action="store_true",help="Use the two-thread CPU fallback for the same Cycles studio")
    args=p.parse_args(sys.argv[sys.argv.index("--")+1:])
    if args.cpu:
        os.environ.pop("TASK271_REVIEW_GPU",None)
    elif (args.street and args.street!="R01") or any(s.split("=")[0] not in data.REWORK for s in args.item):
        os.environ.setdefault("TASK271_REVIEW_GPU","1")
    data.WORK.mkdir(exist_ok=True,parents=True)
    with TemporaryDirectory(dir=data.WORK) as tmp:
        for spec in args.item:
            key,signature=spec.split("=",1)
            render_item(key,signature,args.source,Path(tmp))
        if args.street:
            from task271_full_review_street import render_batch
            render_batch(args.street,Path(tmp))


if __name__=="__main__":
    main()
