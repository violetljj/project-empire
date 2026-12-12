"""Fixed-camera proof sheets from the exported VAT clips, never from the bind mesh."""
import argparse
from pathlib import Path
import sys

import bpy

sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from artisan_people import IDS, SCRATCH
import task264_review as studio
import task269_review_inspect as inspect
from task264_land_review_vat import LandVat, axes, render


def review(keys, name, root=SCRATCH):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    height=len(keys)*298
    for row,key in enumerate(keys):
        rider=IDS[key][0] in ("scout_cavalry","knight")
        samples=[]
        for directory in ("before","current"):
            folder,meta,g,_,parts=studio.ship_meshes(key,root/directory,root)
            cloth=inspect.seat_palettes(parts)
            vat=LandVat(folder, meta, g)
            samples.append((parts,cloth,vat))
        for pair,(direction,clip) in enumerate([
            ((-1.45,-.86,.4) if rider else (-.84,-1.5,.4),"idle"),
            ((.8,.9,.90),"walk"),
        ]):
            view=axes(direction)
            poses=[v.pose(clip,0 if clip=="idle" else 3) for _,_,v in samples]
            frame=studio.measured_frame(poses,view,315,285)
            for i,((parts,cloth,_),pose) in enumerate(zip(samples,poses,strict=True)):
                xy=((pair*2+i)*330+165,row*298+149)
                studio.add_pose(scene,parts,pose,list(cloth.values())[pair],view,frame,xy,height)
    render(scene,root/(name+".png"),1320,height)


def lineup(keys,name,motion=None,root=SCRATCH):
    """Show both player colours or six consecutive VAT frames on one scale."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    lanes=6 if motion else 2
    across=1 if motion else 3
    rows=(len(keys)+across-1)//across
    size=185 if motion else 182
    height=rows*size
    for i,key in enumerate(keys):
        folder,meta,glb,_,parts=studio.ship_meshes(key,root/"current",root)
        paints=list(inspect.seat_palettes(parts).values())
        vat=LandVat(folder,meta,glb)
        if motion:
            view=axes((-1.6,-.8,.51))
            poses=[vat.pose(motion,f) for f in range(2,2+lanes)]
            frame=studio.measured_frame(poses,view,size-4,size-4)
        for c in range(lanes):
            if motion:
                pose=poses[c]
            else:
                pose=vat.pose(("idle","run")[c],(0,6)[c])
                view=axes(((-1.12,-1.34,.78),(.9,.94,.91))[c])
                frame=studio.measured_frame([pose],view,size-4,size-4)
            xy=((i%across*lanes+c+.5)*size,(i//across+.5)*size)
            studio.add_pose(scene,parts,pose,paints[0 if motion else c],view,frame,xy,height)
    render(scene,root/(name+".png"),size*lanes*across,height)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("name")
    parser.add_argument("ids",choices=sorted(IDS),nargs="+")
    parser.add_argument("--roster",action="store_true")
    parser.add_argument("--motion",metavar="CLIP")
    args=parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    if args.roster or args.motion:
        lineup(args.ids,args.name,args.motion)
    else:
        review(args.ids,args.name)
