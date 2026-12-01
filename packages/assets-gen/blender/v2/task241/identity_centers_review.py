"""Build a shared-scale 24 px silhouette and plan sheet from the actual GLBs."""

import argparse
import itertools
import json
from pathlib import Path
import sys

import bpy
import imbuf
from mathutils import Vector
import numpy as np

sys.dont_write_bytecode = True
HERE=Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parents[1])]
from gen_portraits import draw_text, load_fonts, to_imbuf
from inspect_asset import read_geometry


SIZE=24
SAMPLES=5
BACK=(35,37,39)
ROOT=HERE.parents[4]
STYLES=(
    ("west_europe","圣盾"),("steppe_nomad","苍穹"),("east_asia","玄曜"),("nordic_viking","霜狼"),
    ("meso_sun","曦阳"),("desert_oasis","新月"),("byzantine_med","紫宸"),("ironforge_guild","赤铁"),
)
AGES=(("dark","黑暗"),("feudal","封建"),("castle","城堡"))


def triangles(path, spec):
    entry={**spec,"hardLimit":25000,"targetMax":25000}
    _,pieces,report=read_geometry(path,entry)
    if not report["ok"]:
        raise ValueError(report)
    faces=[]
    for geom,world,_slots in pieces:
        points=np.empty((len(geom.vertices),3),np.float32)
        geom.vertices.foreach_get("co",points.ravel())
        indices=np.empty((len(geom.loop_triangles),3),np.int32)
        geom.loop_triangles.foreach_get("vertices",indices.ravel())
        matrix=np.asarray(world)
        faces.append((points @ matrix[:3,:3].T + matrix[:3,3])[indices])
    return np.concatenate(faces)


def frame(shapes, direction):
    axes=np.asarray((-direction).to_track_quat("-Z","Y").to_matrix().transposed())
    projected=[(geometry@axes.T) for geometry in shapes]
    lo=np.min([geometry.min(axis=(0,1))[:2] for geometry in projected],axis=0)
    hi=np.max([geometry.max(axis=(0,1))[:2] for geometry in projected],axis=0)
    return projected, (lo+hi)*.5, (SIZE-1.5)/max(hi-lo)


def raster(projected, original, center, gain):
    width=SIZE*SAMPLES
    xy=(projected[...,:2]-center)*np.array((gain*SAMPLES,-gain*SAMPLES))+width*.5
    z=projected[...,2]
    depth=np.full((width,width),-np.inf,np.float32)
    color=np.full((width,width,3),BACK,np.uint8)
    normals=np.cross(original[:,1]-original[:,0],original[:,2]-original[:,0])
    lengths=np.linalg.norm(normals,axis=1)
    key=np.array((-.37,-.64,.67),np.float32)
    diffuse=np.maximum(0,normals @ key / np.maximum(lengths,1e-8))
    light=np.clip(95+151*diffuse,93,242)
    shade=np.stack((light,light*.969,light*.903),axis=1).astype(np.uint8)
    for p,h,rgb in zip(xy,z,shade,strict=True):
        a,b,c=p
        ab=b-a
        ac=c-a
        area=ab[0]*ac[1]-ac[0]*ab[1]
        if abs(area)<1e-7:
            continue
        x0,y0=np.maximum(0,np.floor(p.min(axis=0)).astype(int))
        x1,y1=np.minimum(width,np.ceil(p.max(axis=0)).astype(int))
        if x0>=x1 or y0>=y1:
            continue
        y,x=np.ogrid[y0+.5:y1+.5,x0+.5:x1+.5]
        dx=x-a[0]
        dy=y-a[1]
        u=(dx*ac[1]-dy*ac[0])/area
        v=(dy*ab[0]-dx*ab[1])/area
        hit_z=(1-u-v)*h[0]+u*h[1]+v*h[2]
        old=depth[y0:y1,x0:x1]
        hit=(u>=0)&(v>=0)&(u+v<=1)&(hit_z>old)
        old[hit]=hit_z[hit]
        color[y0:y1,x0:x1][hit]=rgb
    blocks=lambda a: a.reshape(SIZE,SAMPLES,SIZE,SAMPLES,*a.shape[2:]).mean(axis=(1,3))
    return np.rint(blocks(color)).astype(np.uint8), blocks(np.isfinite(depth)) >= .32


def render_sheet(source, output, base):
    models={
        folder: {item["id"]:item for item in json.loads(
            (folder/"manifest.json").read_text(encoding="utf-8"))["models"]}
        for folder in (base,source)
    }
    keys=[(style,age) for age,_ in AGES for style,_ in STYLES]
    solids=[]
    for style,age in keys:
        identity=f"v2_town_center_{style}_{age}"
        folder=base if style in {"west_europe","steppe_nomad"} else source
        solids.append(triangles(folder/f"{identity}.glb",models[folder][identity]))
    # Bevy's default camera offset is 40,40,40 in glTF axes.
    view_specs=(("战场斜视",(1,-1,1)),("城镇俯视",(0,0,1)))
    rendered={}
    for label,d in view_specs:
        projected,center,scale=frame(solids,Vector(d))
        rendered[label]=[raster(points,original,center,scale)
                         for points,original in zip(projected,solids,strict=True)]

    output.mkdir(parents=True,exist_ok=True)
    width=1388
    height=606
    canvas=np.full((height,width,4),255,np.uint8)
    canvas[...,:3]=BACK
    fonts=load_fonts()
    labels=[
        (fonts[0],21,26,34,(242,231,207),"TASK-241　八国城镇中心 · 24 px 共用比例"),
        (fonts[0],13,27,60,(176,171,154),"各格右下角为原生 24 px，放大图保持同一份像素与投影。"),
    ]
    column_x=lambda col: 125+153*col
    for col,(_,label) in enumerate(STYLES):
        labels.append((fonts[0],16,column_x(col)+7,91,(223,213,193),label))
    for row,(_,label) in enumerate(AGES):
        y=112+157*row
        labels.append((fonts[0],15,26,y+27,(223,213,193),label))
        for col in range(len(STYLES)):
            x=column_x(col)
            rendered_idx=row*len(STYLES)+col
            primary,_=rendered["战场斜视"][rendered_idx]
            top,_=rendered["城镇俯视"][rendered_idx]
            canvas[y:y+145,x:x+151,:3]=(46,48,50)
            canvas[y+8:y+104,x+4:x+100,:3]=np.repeat(np.repeat(primary,4,axis=0),4,axis=1)
            canvas[y+112:y+136,x+114:x+138,:3]=primary
            canvas[y+62:y+110,x+102:x+150,:3]=np.repeat(np.repeat(top,2,axis=0),2,axis=1)
    plate=to_imbuf(canvas)
    for text in labels:
        draw_text(plate,*text)
    imbuf.write(plate,filepath=str(output/"eight-civ-centers-24px.png"))
    plate.free()

    scores={}
    for age,_ in AGES:
        items={style:rendered["战场斜视"][i][1] for i,(style,phase) in enumerate(keys) if phase==age}
        values=[]
        for (left,a),(right,b) in itertools.combinations(items.items(),2):
            dissimilarity=float(np.sum(a^b)/np.sum(a|b))
            values.append({"left":left,"right":right,"silhouetteDisagreement":round(dissimilarity,4)})
        scores[age]=sorted(values,key=lambda row:row["silhouetteDisagreement"])
    transitions={}
    for style,_ in STYLES:
        masks=[rendered["战场斜视"][i][1] for i,(civ,_age) in enumerate(keys) if civ==style]
        transitions[style]=[round(float(np.sum(a^b)/np.sum(a|b)),4)
                            for a,b in zip(masks[:-1],masks[1:],strict=True)]
    scores["ageTransitions"]=transitions
    (output/"silhouette-distances.json").write_text(json.dumps(scores,indent=2)+"\n",encoding="utf-8")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--models",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--blackwood",type=Path,default=ROOT/"packages/client/public/assets/models/v2")
    args=parser.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    render_sheet(args.models,args.output,args.blackwood)


if __name__=="__main__":
    main()
