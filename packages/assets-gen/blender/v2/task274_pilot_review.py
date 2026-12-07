"""Render the first six third-pair objects from the normal review camera and in context."""
import argparse
import json
import math
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import bpy
import numpy as np
from mathutils import Matrix

from task271_full_review import measures, portraits, strips
from task271_review import pngs
from task271_review_data import digest
import task271_review_studio as art
from task271_review_streets import surface,textured


HALL="v2_mead_hall_nordic_viking"
SHIP="v2_viking_longboat_nordic_viking"
FIGHTER="v2_shield_swordsman_nordic_viking"
FARM="v2_farm_meso_sun"
TEMPLE="v2_sun_pyramid_meso_sun"
JAGUAR="v2_jaguar_warrior_meso_sun"
SWORD="v2_shield_swordsman_west_europe"
STAGES=[TEMPLE,*[f"{TEMPLE}_stage{i}" for i in range(2,5)]]
ATLAS=HERE/"authoring/building-atlases"
UNITS={SHIP,FIGHTER,JAGUAR}
PILOTS=[
    (HALL, "霜狼 · 英灵长屋", "暗木纵身、厚草皮和端部交叉山墙。",("religious","landmark")),
    (SHIP, "霜狼 · 龙头长船", "低干舷露出叠木板，方帆下是一排圆盾。",()),
    (FIGHTER, "霜狼 · 盾墙战士", "圆盾、宽毛皮肩和右手单刃斧。",()),
    (TEMPLE, "曦阳 · 阶梯神殿", "白石四级收分、正梯不中断，彩窄檐以上是透空顶饰。",("military","religious")),
    (FARM, "曦阳 · 山坡梯田", "从土垄能数出三条高程，旁边各有一股窄水。",("economic","farm")),
    (JAGUAR, "曦阳 · 美洲豹战士", "宽扇形羽冠、胸背的赭黄斑皮和短齿黑刃。",()),
]


def load(key, units, scratch):
    path=(units if key in UNITS else ATLAS)/(key+".glb")
    model=art.animated(path,scratch) if key in UNITS else None
    return path,art.pose(model) if model else art.static(path),model


def comparison(spec, units, out, scratch):
    key,name,cue,hints=spec
    dst=out/key
    dst.mkdir(exist_ok=True)
    # Show the mature temple on its card, with all states side by side below.
    sample=STAGES[-1] if key==TEMPLE else key
    source=(units if sample in UNITS else ATLAS)/(sample+".glb")
    receipt=dst/"receipt.json"
    if receipt.is_file():
        data=json.loads(receipt.read_text(encoding="utf-8"))
        if data["sha256"]==digest(source) and all(digest(dst/name)==sha for name,sha in data["pictures"].items()):
            return
    bpy.ops.wm.read_factory_settings(use_empty=True)
    path,new,model=load(sample,units,scratch)
    if key in UNITS:
        oldpath=HERE/"authoring/desktop"/(SWORD+".glb")
        old=art.pose(art.animated(oldpath,scratch))
        before="旧桌面借用圣盾剑盾兵"
    else:
        old=art.hall(3,3,hints)
        before="旧桌面建筑占位体块"
    direction=art.GAME_DIRECTION
    frame=art.view_frame([old.points,new.points],direction,448,448,.86)
    portraits([("old",old),("new",new)],key,frame,dst)
    if model:
        drawn=len(model.geometry)
        actions=strips(model,key,dst,only_walk=True)
    else:
        from task263_inspect_atlas import count_faces
        _,drawn,_,_=count_faces(path)
        actions=[]
    record=dict(key=key,name=name,cue=cue,before=before,model=sample,sha256=digest(path),triangles=drawn,
                textures=pngs(path),colors=measures(dst,"new"),actions=actions)
    record["pictures"]={path.name:digest(path) for path in dst.glob("*.png")}
    (dst/"receipt.json").write_text(json.dumps(record,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print("PILOT-CARD",key,drawn,record["colors"],flush=True)


def composition(layout, root, out, scratch, *, ground=None, direction=art.GAME_DIRECTION,clip="idle"):
    receipt=out.with_suffix(".json")
    if receipt.is_file() and out.is_file():
        data=json.loads(receipt.read_text(encoding="utf-8"))
        if (data["layout"]==[list(c) for c in layout] and digest(out)==data["sha256"]
                and all(digest((root if k in UNITS else ATLAS)/(k+".glb"))==sha
                        for k,sha in data["models"].items())):
            return
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    points=[]
    cached={}
    identities={}
    for key,seat,x,y,z,yaw in layout:
        if key not in cached:
            path,shape,model=load(key,root,scratch)
            cached[key]=art.pose(model,clip,0) if model and clip!="idle" else shape
            identities[key]=digest(path)
        shape=cached[key]
        transform=Matrix.Translation((x,y,z))@Matrix.Rotation(math.radians(yaw),4,"Z")
        art.attach(scene,shape,seat,transform)
        m=np.asarray(transform)
        points.append(shape.points@m[:3,:3].T+m[:3,3])
    if ground:
        ground(scene)
    frame=art.view_frame(points,direction,1260,720,.82)
    art.shoot(scene,out,frame,1260,720,direction)
    facts=dict(sha256=digest(out),models=identities,layout=layout)
    out.with_suffix(".json").write_text(json.dumps(facts,indent=2)+"\n",encoding="utf-8")


def shore(scene):
    turf=textured("Salt grass between houses",(.30,.34,.24),(.54,.55,.39),2.7)
    pebble=textured("Wet pebbles above the tide",(.29,.28,.23),(.50,.48,.39),4.3)
    water=textured("Quiet water of the bay",(.124,.237,.270),(.24,.40,.41),1.15)
    surface(scene,[(-6,-1.9),(-4,-1.63),(-2,-1.72),(0,-2.11),(2,-2.13),(4,-1.65),(6,-1.44),
                   (6,7),(-6,7)],-.017,turf,"Irregular land shelf")
    surface(scene,[(-6,-2.46),(-4,-2.16),(-2,-2.21),(0,-2.55),(2,-2.60),(4,-2.16),(6,-2.0),
                   (6,-1.4),(4,-1.61),(2,-2.10),(0,-2.08),(-2,-1.68),(-4,-1.59),(-6,-1.87)],
            -.012,pebble,"Curved tide boundary")
    surface(scene,[(-8,-8),(8,-8),(8,7),(-8,7)],-.039,water,"Connected tidal water")


def ridge(scene):
    earth=textured("Sandy dry ridge",(.42,.35,.22),(.62,.53,.34),2.45)
    flag=textured("Lime flags on ceremonial causeway",(.56,.51,.39),(.70,.63,.50),3.45)
    surface(scene,[(-9,-8),(9,-8),(9,8),(-9,8)],-.029,earth,"Ground under the precinct")
    surface(scene,[(-.52,-7),(.52,-7),(.52,3.1),(-.52,3.1)],-.018,flag,"Fixed sun-temple axis")


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--units",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--cpu",action="store_true")
    p.add_argument("--civ",choices=("nordic","solaris"),required=True)
    a=p.parse_args(sys.argv[sys.argv.index("--")+1:])
    if not a.cpu:
        os.environ.setdefault("TASK271_REVIEW_GPU","1")
    a.out.mkdir(exist_ok=True,parents=True)
    with TemporaryDirectory(dir=a.out) as work:
        t=Path(work)
        for spec in PILOTS[:3] if a.civ=="nordic" else PILOTS[3:]:
            comparison(spec,a.units,a.out,t)
        if a.civ=="nordic":
            composition([(HALL,"blue",-2.32,.28,0,16),(HALL,"blue",1.02,1.32,0,-13),
                         (SHIP,"blue",1.4,-2.96,0,42),(FIGHTER,"blue",-1.03,-1.22,0,-8)],
                        a.units,a.out/"nordic-shore.png",t,ground=shore)
            composition([(FIGHTER,"blue",.202*i,-.036*i,0,-12) for i in (-1,0,1)],
                        a.units,a.out/"nordic-wall.png",t,direction=(.54,-1.5,.37),clip="brace")
        else:
            composition([(STAGES[3],"blue",0,1.53,0,0),(FARM,"blue",-3.11,-1.0,0,7),
                         (FARM,"blue",3.22,-1.4,0,-6),(JAGUAR,"blue",.56,-1.2,0,-16)],
                        a.units,a.out/"solaris-ridge.png",t,ground=ridge)
            composition([(k,"blue",(i-1.5)*3.6,0,0,0) for i,k in enumerate(STAGES)],
                        a.units,a.out/"solaris-stages.png",t,direction=(.37,-1.30,.81))


if __name__=="__main__":
    main()
