"""Restore the exact published animation streams to a re-dressed anatomical rig."""
from pathlib import Path
from regiment_rig import retain_streams
from single_mesh import Glb
from task269_sources import _read_blob


APPROVED = "c54bbdf0"
PREFIX = "packages/assets-gen/blender/v2/authoring/desktop/"


def archived(identity, scratch):
    path=Path(scratch)/(identity+"-approved.glb")
    path.write_bytes(_read_blob(APPROVED, PREFIX+identity+".glb"))
    return path


def copy_actions(path, reference, replace=None):
    out,old=Glb(path),Glb(reference)
    retain_streams(out)
    nodes={node["name"]:i for i,node in enumerate(out.document["nodes"])}
    old_clips=[a for a in old.document["animations"] if replace is None or a["name"] in replace]
    names={a["name"] for a in old_clips}
    kept=[a for a in out.document.get("animations",[]) if a["name"] not in names]
    processed={}
    def move(index):
        if index not in processed:
            accessor=old.source_accessors[index].copy();view=accessor["bufferView"]
            kwargs={k:v for k,v in old.source_views[view].items() if k not in ("buffer","byteOffset","byteLength")}
            accessor["bufferView"]=out.append(old.view(view),**kwargs)
            processed[index]=len(out.document["accessors"])
            out.document["accessors"].append(accessor)
        return processed[index]
    for clip in old_clips:
        for sampler in clip["samplers"]:
            sampler["input"],sampler["output"]=move(sampler["input"]),move(sampler["output"])
        for channel in clip["channels"]:
            key=old.document["nodes"][channel["target"]["node"]]["name"]
            channel["target"]["node"]=nodes[key]
    out.document["animations"]=[*kept,*old_clips]
    out.write(path)

def copy_walk_legs(path, reference):
    """Keep the arbalest carrier and both hands; borrow the 1.92 g/s infantry footfall."""
    out,old=Glb(path),Glb(reference)
    retain_streams(out)
    def channels(glb):
        action=next(a for a in glb.document["animations"] if a["name"]=="walk")
        nodes=glb.document["nodes"]
        return {(nodes[c["target"]["node"]]["name"],c["target"]["path"]):action["samplers"][c["sampler"]]
                for c in action["channels"]}
    replacement=channels(old)
    for (bone,prop),sampler in channels(out).items():
        if bone.split(".")[0] not in {"Root","Pelvis","Thigh","Shin","Foot","Toes"}:
            continue
        donor=replacement[(bone,prop)]
        for k in ("input","output"):
            idx=donor[k]
            acc=old.source_accessors[idx].copy()
            view=acc["bufferView"]
            args={name:value for name,value in old.source_views[view].items()
                  if name not in ("buffer","byteOffset","byteLength")}
            acc["bufferView"]=out.append(old.view(view),**args)
            sampler[k]=len(out.document["accessors"])
            out.document["accessors"].append(acc)
    out.write(path)
