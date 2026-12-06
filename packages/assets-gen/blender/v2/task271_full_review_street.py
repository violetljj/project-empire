"""Arrange each building in a three-to-five-object, single-world street (never a collage)."""
import math
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix

import task271_full_review_data as data
import task271_review_studio as art
from task271_review_data import CARAVAN,GATE,HOUSE,MARKET,OFFICIAL,WELL,digest,save_json
from task271_review_streets import LAYOUT, street_ground, textured, surface


def neighborhoods(batch):
    specs=data.plan()["records"]
    if batch=="E06":
        complete="v2_ward_complete_east_asia"
        open_edge="v2_ward_incomplete_east_asia"
        shop="v2_ward_workshop_east_asia"
        return [("east_asia",[k for k in data.plan()["batches"][batch] if k not in (complete,open_edge)]),
                ("east_asia",[complete,HOUSE,shop,"v2_market_east_asia",OFFICIAL]),
                ("east_asia",[open_edge,HOUSE,shop,OFFICIAL])]
    groups=[]
    for style in ("east_asia","desert_oasis"):
        ids=[k for k in data.plan()["batches"][batch] if specs[k]["kind"]=="building" and specs[k]["style"]==style]
        if not ids:
            continue
        house=HOUSE if style=="east_asia" else "v2_house_desert_oasis"
        dark="v2_town_center_"+style+"_dark"
        donors=[GATE,HOUSE,OFFICIAL,dark] if style=="east_asia" else [WELL,MARKET,CARAVAN,dark]
        # Do not suggest several town-centre eras / alternative settlements coexist in play.
        tiers=[k for k in ids if "town_center_" in k or "_ward_complete_" in k or "_ward_incomplete_" in k]
        peers=[k for k in ids if k not in tiers]
        if not tiers:
            count=math.ceil(len(peers)/4)
            parts=[peers[i::count] for i in range(count)]
        else:
            parts=[[k] for k in tiers]
            for i,k in enumerate(peers):
                parts[i%len(parts)].append(k)
        for part in parts:
            for k in donors:
                if len(part)>=4:
                    break
                if k not in part and not (k==dark and any("town_center_" in p for p in part)):
                    part.append(k)
            groups.append((style,part))
    return groups


def source(key,scratch):
    if key in (OFFICIAL,CARAVAN):
        path=data.DESKTOP/(key+".glb")
        model=art.animated(path,scratch)
        pose=art.pose(model,"walk",min(4,model.vat.clips["walk"]["frameCount"]-1))
        return pose,digest(path)
    path=data.ATLAS/(key+".glb")
    if not path.is_file() and "town_center_" in key:
        path=data.historical(data.BASELINE,Path("packages/client/public/assets/models/v2")/(key+".glb"))
    return art.static(path),digest(path)


def street(style,keys,folder,scratch,pilot_axes=False):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    models=[source(k,scratch) for k in keys]
    # Largest civic landmark at the back; use source extents for alley clearance.
    models=sorted(zip(keys,models,strict=True),key=lambda e:max(np.ptp(e[1][0].points,axis=0)))
    sizes=[max(np.ptp(shape.points,axis=0)[:2]) for _,(shape,_) in models]
    far=float(max(sizes))
    spacing=far*.83+.75
    places=([(0,-.85),(-.90,.15),(.93,.18),(0,1.15),(-1,1.7)] if style=="east_asia"
            else [(.18,-1),(-1,-.05),(1.11,.05),(-.36,1.18),(.84,1.55)])
    if len(models)==3:
        places=[(-.55,-.58),(.83,.05),(-.38,.92)]
    ward=any("_ward_complete_" in k or "_ward_incomplete_" in k for k in keys)
    harbor=any(k.startswith("v2_dock_") for k in keys)
    entries=[];points=[]
    for i,(key,(shape,signature)) in enumerate(models):
        x,y=[v*spacing for v in places[i]]
        angle=0 if style=="east_asia" else (8,-14,12,-5,17)[i]
        # Unit donors belong in a lane rather than looking out from behind the roof.
        if key in (OFFICIAL,CARAVAN):
            x+=.18*spacing; y-=.1*spacing
        if pilot_axes:
            _,x,y,angle=next(row for row in LAYOUT[style] if row[0]==key)
        if ward:
            # Keep the actual houses inside their 12×12 enclosure. The unfinished
            # ward intentionally lacks the commercial building, not an arbitrary wall.
            x,y=({HOUSE:(-3,-2.1),"v2_ward_workshop_east_asia":(-3,2.5),
                  "v2_market_east_asia":(2.8,2.4),OFFICIAL:(1,-4.3)}.get(key,(0,0)))
            angle=0
        if harbor:
            role=key.removeprefix("v2_").split("_"+style)[0]
            pos={"dock":(-.75,-.55),"harbor_fort":(.71,-.52),"arsenal":(-.70,.72),
                 "stone_bastion":(.71,.82),"oasis_well":(-.66,.56)}
            x,y=pos[role];x*=spacing;y*=spacing;angle=0
        transform=Matrix.Translation((x,y,0))@Matrix.Rotation(math.radians(angle),4,"Z")
        art.attach(scene,shape,"blue",transform)
        m=np.asarray(transform)
        points.append(shape.points@m[:3,:3].T+m[:3,3])
        entries.append(dict(id=key,sha256=signature,x=x,y=y,yaw=angle))
    if pilot_axes:
        street_ground(scene,style)
        points.append(np.array([(x,y,z) for x in (-5.5,5.6) for y in (-4.6,5.9) for z in (-.39,0)]))
        shoot_scene(scene,style,entries,points,folder)
        return
    allp=np.concatenate(points)
    x0,y0=allp[:,:2].min(0)-.5; x1,y1=allp[:,:2].max(0)+.5
    green=style=="east_asia"
    soil=textured("Tamped roadbed",(.37,.35,.27) if green else (.53,.39,.25),
                  (.65,.61,.48) if green else (.85,.74,.54),2.7)
    art.box(scene,"Continuous ground",(x0+x1)/2,(y0+y1)/2,-.142,x1-x0,y1-y0,.26,soil)
    if harbor:
        # The southern piers and mooring bays face the photographed shoreline.
        sea=textured("Harbour water",(.13,.29,.31),(.29,.52,.51),1.55)
        bank=-.58*spacing
        surface(scene,[(x0,y0),(x1,y0),(x1,bank),(x0,bank)],-.002,sea,"Water at the wharf")
    road=textured("Lane",(.50,.47,.39) if green else (.57,.43,.29),
                  (.72,.68,.55) if green else (.90,.79,.55),3)
    half=.48
    if green:
        # Orthogonal paving follows the same north–south axis as the gateways.
        for axis in (0,1):
            cx,cy=.37*spacing,-.30*spacing
            path=([(cx-half,y0),(cx+half,y0),(cx+half,y1),(cx-half,y1)] if axis==0 else
                  [(x0,cy-half),(x1,cy-half),(x1,cy+half),(x0,cy+half)])
            surface(scene,path,-.009+axis*.002,road,"Axial lane")
    else:
        verts=[]
        for i in range(41):
            y=y0+(y1-y0)*i/40;x=.28*spacing+.52*spacing*math.sin(y/spacing*1.6)
            verts.extend(((x-half,y,-.006),(x+half,y,-.006)))
        art.solid(scene,"Curved caravan route",verts,[(2*i,2*i+1,2*i+3,2*i+2) for i in range(40)],road)
    points.append(np.array([(x,y,-.28) for x in (x0,x1) for y in (y0,y1)]))
    shoot_scene(scene,style,entries,points,folder)


def shoot_scene(scene,style,entries,points,folder):
    frame=art.view_frame(points,art.GAME_DIRECTION,1100,710,.94)
    folder.mkdir(parents=True,exist_ok=True)
    art.shoot(scene,folder/"street.png",frame,1100,710)
    save_json(folder/"stamp.json",dict(style=style,objects=entries,photo=digest(folder/"street.png")))


def render_batch(batch,scratch):
    for i,(style,keys) in enumerate(neighborhoods(batch),1):
        folder=data.WORK/batch/f"street-{i:02d}"
        stamp=folder/"stamp.json"
        if stamp.exists() and (folder/"street.png").exists():
            saved=data.read(stamp)
            source_hashes={o["id"]:o["sha256"] for o in saved["objects"]}
            if (set(source_hashes)==set(keys) and saved["photo"]==digest(folder/"street.png")
                    and all((data.ATLAS/(key+".glb")).is_file() or (data.DESKTOP/(key+".glb")).is_file() for key in keys)
                    and all(digest(data.locate(key))==source_hashes[key] for key in keys)):
                print("Using verified street",batch,i,flush=True)
                continue
        street(style,keys,folder,scratch,pilot_axes=batch=="R01")
