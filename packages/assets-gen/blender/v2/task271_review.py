"""TASK-271: render frozen objects under task-271's job-lock, then publish with task271_review_pages.py.

blender -b -t 2 -P task271_review.py -- --only v2_ward_gate_east_asia
blender -b -t 2 -P task271_review.py -- --street east_asia desert_oasis
"""
import argparse
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))

import bpy
import numpy as np

from task263_inspect_atlas import count_faces
from task269_review_core import png_size
import task271_review_studio as art
from task271_review_data import (BASELINE,CARAVAN,CIVS,GATE,HOUSE,MARKET,NAMES,OFFICIAL,
                                 ROUTES,SEATS,SWORD,UNITS,VILLAGER,WORK,checked_current,digest,
                                 old_static,old_unit,save_json)
from task271_review_streets import render_street


def fallback(key,scratch):
    role=ROUTES[key][0]
    if role=="none":
        return None,{"kind":"derivedNotRendered","sha256":None}
    if role=="hall":
        size=2 if key==HOUSE else 3
        return art.hall(size,size),{"kind":"settledMass","footprint":[size,size],"rust":"placeholder::spawn"}
    if role=="sword":
        path=old_unit(SWORD)
        return art.pose(art.animated(path,scratch)),{"kind":"borrowedVAT","id":SWORD,"sha256":digest(path)}
    path=old_static("v2_cart")
    return art.static(path),{"kind":"sharedStatic","id":"v2_cart","sha256":digest(path)}


def pngs(path):
    glb=art.studio.Glb(path)
    return [dict(name=i.get("name",""),size=list(png_size(glb.view(i["bufferView"]))))
            for i in glb.document["images"]]


def actions(key,model,target):
    """Show every authored slot in one fixed frame; the detailed strips use a lateral view."""
    captions={"idle":"候令" if key==OFFICIAL else "驻队","walk":"持册行走" if key==OFFICIAL else "商队行进",
              "run":"巡坊兼容槽" if key==OFFICIAL else "急行","attack":"核验／登记" if key==OFFICIAL else "避让",
              "death":"倒地","gather":"交易等候","build":"整理行装"}
    chosen=[]
    for name,clip in model.vat.clips.items():
        end=clip["frameCount"]-1
        if name=="death":
            f=end
        elif name=="idle":
            f=0
        elif name=="walk":
            f=round(end*.25)
        else:
            f=model.vat.peak(name)
        chosen.append((name,f,captions[name]))
    walk=model.vat.clips["walk"]
    end=walk["frameCount"]-1
    if key==OFFICIAL:
        chosen.extend(("walk",f,t) for f,t in ((8,"换足前"),(9,"离地"),(18,"换足前"),(19,"离地")))
    else:
        chosen.extend(("walk",round(end*t),f"{t:.0%} 步相") for t in (0,.25,.50,.75))
    clip="attack" if key==OFFICIAL else "gather" if "gather" in model.vat.clips else "idle"
    end=model.vat.clips[clip]["frameCount"]-1
    detail_frames=(0,13,23) if key==OFFICIAL else (0,model.vat.peak(clip),end)
    chosen.extend((clip,f,"") for f in detail_frames)
    poses=[art.pose(model,clip,f) for clip,f,_ in chosen]
    view=(1,-.27,.23) if key==CARAVAN else (.68,-1.25,.38)
    frame=art.view_frame([p.points for p in poses],view,344,280,.90)
    close=frame
    if key==OFFICIAL:
        ids=model.vat.indices(["Head","Chest","Fore.L","Fore.R","Hand.L","Hand.R","WorkTool"])
        close=art.view_frame([p.points[ids] for p in poses[-3:]],view,344,280,.83)
    rows=[]
    for i,((clip,f,title),shape) in enumerate(zip(chosen,poses,strict=True)):
        scene=bpy.data.scenes.new("Action")
        art.attach(scene,shape,"blue")
        name=f"action-{i:02d}.png"
        art.shoot(scene,target/name,close if i>=len(chosen)-3 else frame,344,280,view)
        bpy.data.scenes.remove(scene)
        rows.append({"clip":clip,"frame":f,"label":title,"photo":name})
    return rows


def shot(key,scratch):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    path,signature=checked_current(key)
    target=WORK/"components"/key/signature
    target.mkdir(parents=True,exist_ok=True)
    meta={"id":key,"sha256":signature,"baseline":BASELINE,"images":pngs(path)}
    if key in UNITS:
        model=art.animated(path,scratch)
        new=art.pose(model)
        meta["triangles"]=len(model.geometry)
        meta["clips"]=model.meta["clips"]
        meta["vat"]=[list(png_size((model.folder/n).read_bytes()[:24])) for n in ("positions.png","normals.png")]
    else:
        front,triangles,team,matches=count_faces(path)
        if matches!=signature:
            raise ValueError(f"{key}: atlas changed during inspection")
        new=art.static(path)
        meta.update(triangles=triangles,frontTriangles=front,teamTriangles=team)
    old,meta["previous"]=fallback(key,scratch)
    pairs=[("new",new)]
    if old:
        pairs.append(("old",old))
    if key==OFFICIAL:
        alias=old_unit(VILLAGER)
        meta["showcaseAlias"]={"id":VILLAGER,"sha256":digest(alias)}
        pairs.append(("alias",art.pose(art.animated(alias,scratch))))
    camera=art.view_frame([s.points for _,s in pairs],art.GAME_DIRECTION,448,448,.86)
    for kind,shape in pairs:
        for seat in SEATS:
            art.portrait(shape,seat,target/f"{kind}-{seat}.png",camera)
    # These counts refer to the jointly occupied pixels, not the empty square.
    meta["colors"]={}
    for label,suffix in (("inspect37",""),("native24","-24")):
        blue,red=(art.load_image(target/f"new-{seat}{suffix}.png").astype(np.int16) for seat in SEATS)
        shared=(blue[:,:,3]>=192)&(red[:,:,3]>=192)
        changed=shared&(blue[:,:,2]-red[:,:,2]>=10)&(red[:,:,0]-blue[:,:,0]>=10)
        meta["colors"][label]=[int(changed.sum()),int(shared.sum())]
    if key in UNITS:
        meta["actions"]=actions(key,model,target)
    if checked_current(key)[1]!=signature:
        raise ValueError(f"{key}: source replaced while rendering; rerender matching poses")
    meta["pictures"]={p.name:digest(p) for p in sorted(target.glob("*.png"))}
    save_json(target/"stamp.json",meta)
    print("Signed review",key,signature,meta["colors"],flush=True)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--only",choices=NAMES,nargs="+")
    p.add_argument("--street",choices=CIVS,nargs="+")
    p.add_argument("--baseline-proof",action="store_true",help="Render only the historical borrowed/placeholder models into scratch")
    args=p.parse_args(sys.argv[sys.argv.index("--")+1:])
    WORK.mkdir(exist_ok=True,parents=True)
    with TemporaryDirectory(dir=WORK) as tmp:
        scratch=Path(tmp)
        if args.baseline_proof:
            proof=WORK/"proof"
            proof.mkdir(exist_ok=True)
            records={}
            for key in NAMES:
                bpy.ops.wm.read_factory_settings(use_empty=True)
                shape,records[key]=fallback(key,scratch)
                if shape:
                    camera=art.view_frame([shape.points],art.GAME_DIRECTION,448,448,.84)
                    art.portrait(shape,"blue",proof/(key+".png"),camera)
            save_json(proof/"baseline.json",{"base":BASELINE,"normal":records})
            return
        for key in args.only or ([] if args.street else NAMES):
            shot(key,scratch)
        for style in args.street or []:
            render_street(style,scratch)


if __name__=="__main__":
    main()
