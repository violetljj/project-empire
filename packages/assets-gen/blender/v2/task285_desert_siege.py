"""Bake the four Crescent siege exteriors with the established carriage action contract."""
import argparse
import json
from math import tau
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(HERE),str(HERE.parent),str(HERE.parents[1]/"vat")]

import bpy
from mathutils import Vector
from build_slice_vessels import assemble
from task264_land_output import publish
from task271_vehicle import ART, SPEED, export_pack, travel
from task271_vehicle_frames import donor_parts
from task285_desert_carriages import fittings
from villagers.mounted_workwear import mount_rig


ROLES = ("mangonel", "springald", "bombard_cannon", "trebuchet")
SCRATCH = HERE.parents[3] / "tmp/task-285/desert-siege"
CLIPS = ("idle","walk","run","attack","death")


def build(role, output, stage, threads):
    identity = f"v2_{role}_desert_oasis"
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.threads_mode,scene.render.threads,scene.render.fps = "FIXED",threads,30
    source = ART / f"v2_{role}_west_europe.glb"
    groups, frames, radius = donor_parts(source,role,SPEED[role])
    groups.append(fittings(role,groups))
    model = assemble(identity,groups)
    bind = {"Hull":(Vector(),None),**{bone:(Vector(pivot),"Hull") for bone,pivot,_ in groups}}
    rig = mount_rig(identity,bind,model)
    travel(rig,role,frames)
    path, vat, record = export_pack(identity,model,rig,stage,CLIPS)
    publish(path,vat,output)
    return dict(record, source=source.name, cycleFrames=frames, wheelRadius=radius,
                tilesPerSecond=SPEED[role], tilesPerTurn=radius*tau)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("roles",nargs="+",choices=ROLES)
    parser.add_argument("--output",type=Path,default=ART)
    parser.add_argument("--scratch",type=Path,default=SCRATCH)
    parser.add_argument("--threads",type=int,default=2)
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    args.output.mkdir(parents=True,exist_ok=True)
    args.scratch.mkdir(parents=True,exist_ok=True)
    for role in args.roles:
        with TemporaryDirectory(prefix=role+"-",dir=args.scratch) as temp:
            record = build(role,args.output,Path(temp),args.threads)
        (args.scratch/(role+".json")).write_text(json.dumps(record,indent=2)+"\n",encoding="utf8")
        print(role,record["sha256"],record["triangles"],flush=True)
