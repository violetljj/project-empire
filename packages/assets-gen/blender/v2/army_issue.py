"""Blender 5.3 | Stage, audit and publish whole issued GLB/VAT sets.

-P .../army_issue.py -- --work tmp/wardrobe v2_spearman_east_asia [...]
Run again with --publish only after inspection. --previous <stage> accepts
only exact prior reviewed bundles, never an arbitrary working tree.
"""
from pathlib import Path
import argparse
from hashlib import sha256
import json
import sys
import traceback

import bpy
import numpy as np

sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from artisan_people import OUT, Glb, bake_vat, publish, same_bundle
from task269_sources import review_baseline
from army_cut import tailored
from army_grip import articulate

BASE="348f12e1b95532668d8ea4107aa85f15fdc90992"


def issue(key,old,target,ease):
    g=Glb(old)
    changes,arrays,grips,cuts=tailored(key,g,target.parent,ease)
    a=g.document["meshes"][0]["primitives"][0]["attributes"]
    g.document["accessors"]=list(g.source_accessors)
    for i,view in enumerate(g.source_views):
        props={k:v for k,v in view.items() if k not in ("buffer","byteOffset","byteLength")}
        g.append(changes.get(i,g.view(i)),**props)
    report=articulate(g,key,arrays,grips)
    for name,values in arrays.items():
        acc=g.document["accessors"][a[name]]
        vals=values.astype(g.array(a[name]).dtype)
        view=g.document["bufferViews"][acc["bufferView"]]
        if not np.isfinite(vals).all() or vals.nbytes!=view["byteLength"] or acc.get("byteOffset",0):
            raise ValueError(f"{key}: unexpected {name} layout")
        if "min" in acc:
            acc.update(min=vals.min(0).tolist(),max=vals.max(0).tolist())
        start=view["byteOffset"]
        g.binary[start:start+vals.nbytes]=vals.tobytes()
    g.write(target)
    return dict(id=key,cuts=cuts,grip=report,ease=ease)


def verify(key,old,stage):
    a,b=[Glb(where/(key+".glb")) for where in (old,stage)]
    prev,data=[json.loads((folder/"vat"/key/"vat.json").read_text("utf8")) for folder in (old,stage)]
    if any(a.document[f]!=b.document[f] for f in ("materials","images","textures")):
        raise ValueError("Unexpected material layout")
    for field in ("fps","vertices","frames","atlas"):
        if prev[field]!=data[field]:
            raise ValueError(f"changed {field}")
    for prop in ("name","firstFrame","frameCount","durationSeconds","loopByDefault"):
        if [c[prop] for c in prev["clips"]]!=[c[prop] for c in data["clips"]]:
            raise ValueError("changed clip timing")
    if data["sourceSha256"]!=sha256(b.raw).hexdigest() or max(data["maxBakedPositionErrorMm"],
                                                               data["maxBakedNormalErrorDegrees"])>.1:
        raise ValueError("invalid bake")
    part,=b.document["meshes"][0]["primitives"]
    triangles=len(b.array(part["indices"]))//3
    # Standard bearers include an explicit reverse on the flag. Count
    # both sides against the limit and check every index against the donor.
    original,=a.document["meshes"][0]["primitives"]
    if (triangles>6000 or part["extras"]!=original["extras"]
            or not np.array_equal(a.array(original["indices"]), b.array(part["indices"]))):
        raise ValueError("triangle budget")
    for field in ("COLOR_0","WEIGHTS_0","TEXCOORD_1"):
        if field in part["attributes"]:
            idx=part["attributes"][field]
            if field=="TEXCOORD_1" and idx==part["attributes"]["TEXCOORD_0"]:
                # The two original workwear atlases sample AO directly from
                # ORM.r using UV0. Both lookups must follow the wider rail.
                if len(b.document["images"])!=3 or b.document["materials"][0]["occlusionTexture"]["index"]!=2:
                    raise ValueError("Unexpected shared AO layout")
                continue
            if a.view(a.source_accessors[idx]["bufferView"])!=b.view(b.source_accessors[idx]["bufferView"]):
                raise ValueError(f"unexpected {field} change")
    return dict(triangles=triangles,vertices=data["vertices"],frames=data["frames"],sha=data["sourceSha256"])


def main():
    cli=argparse.ArgumentParser()
    cli.add_argument("--work",required=True,type=Path)
    cli.add_argument("--previous",type=Path)
    cli.add_argument("--publish",action="store_true")
    cli.add_argument("ids",nargs="+")
    args=cli.parse_args(sys.argv[sys.argv.index("--")+1:])
    stage=args.work/"current"
    stage.mkdir(parents=True,exist_ok=True)
    failed=[]
    for key in args.ids:
        if not key.startswith("v2_") or not key.replace("_","").isalnum():
            raise ValueError(key)
        try:
            old=review_baseline(key,args.work/"before",BASE)
            model=stage/(key+".glb")
            vat=stage/"vat"/key
            if not args.publish:
                # A few narrow gussets collapse when a draw or kneel
                # compresses an already tight bend. Refit the pattern with
                # less displacement, always checking every pose again.
                for ease in (1., .82, .64, .48):
                    report=issue(key,old/model.name,model,ease)
                    bpy.ops.wm.read_factory_settings(use_empty=True)
                    bpy.context.scene.render.threads_mode,bpy.context.scene.render.threads="FIXED",2
                    try:
                        bake_vat(model,vat,30,False)
                        break
                    except ValueError as error:
                        if str(error)!="Degenerate vertex normals in the sampled geometry" or ease==.48:
                            raise
                        print("Refit", key, ease, flush=True)
                report.update(verify(key,old,stage))
                (args.work/(key+".json")).write_text(json.dumps(report),"utf8")
                print("STAGED",key,report,flush=True)
            else:
                verify(key,old,stage)
                if not same_bundle(key,stage):
                    if not same_bundle(key,old) and not (args.previous and same_bundle(key,args.previous)):
                        raise ValueError(f"{key}: base changed")
                    publish(model,vat,OUT)
                print("ISSUED",key,flush=True)
        except Exception:
            failed.append(key)
            traceback.print_exc()
            print("REJECTED",key,flush=True)
    if failed:
        raise ValueError(f"Review {failed}")


if __name__=="__main__":
    main()
