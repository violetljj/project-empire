"""Photograph a landed or staged mesh against its frozen TASK-271 counterpart."""
import argparse
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))

import bpy

import task271_review_studio as studio
from task271_full_review import measures, portraits, strips
from task271_review import pngs
from task271_review_data import digest


def comparison(key, before, after, target, scratch, motion):
    receipt = target/"review.json"
    if receipt.is_file():
        signed = json.loads(receipt.read_text(encoding="utf-8"))
        if (signed["sha256"] == digest(after/(key+".glb"))
                and signed["previousSha256"] == digest(before/(key+".glb"))
                and all(digest(target/name) == sha for name,sha in signed["pictures"].items())
                and (not motion or "actions" in signed)):
            print("Verified existing photographs",key,flush=True)
            return
    bpy.ops.wm.read_factory_settings(use_empty=True)
    models = [studio.animated(folder/(key+".glb"),scratch) for folder in (before,after)]
    poses = [(label,studio.pose(model)) for label,model in zip(("old","new"),models,strict=True)]
    frame = studio.view_frame([pose.points for _,pose in poses],studio.GAME_DIRECTION,448,448,.86)
    target.mkdir(parents=True,exist_ok=True)
    portraits(poses,key,frame,target)
    old,new = models
    info = dict(id=key,sha256=new.digest,previousSha256=old.digest,triangles=len(new.geometry),
                colors=measures(target,"new"),oldColors=measures(target,"old"),
                images=pngs(after/(key+".glb")),clips=new.meta["clips"])
    if motion:
        info["actions"] = strips(new,key,target,only_walk=True)
    info["pictures"] = {p.name:digest(p) for p in target.glob("*.png")}
    (target/"review.json").write_text(json.dumps(info,indent=2)+"\n",encoding="utf-8")
    print("REVIEW",key,info["colors"],flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ids",nargs="+")
    parser.add_argument("--before",type=Path,required=True)
    parser.add_argument("--after",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--cpu",action="store_true")
    parser.add_argument("--motion",action="store_true")
    opts = parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    if not opts.cpu:
        os.environ.setdefault("TASK271_REVIEW_GPU","1")
    opts.output.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=opts.output) as scratch:
        for key in opts.ids:
            comparison(key,opts.before,opts.after,opts.output/key,Path(scratch),opts.motion)


if __name__=="__main__":
    main()
