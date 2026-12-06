"""Relax a pinched cloth junction using its actual deformed triangle and rest neighbours."""
from pathlib import Path
import numpy as np

from glb_source import BlenderSource, annotate_glb
from regiment_rig import retain_streams
from single_mesh import Glb, combine
from vat_bake import sample_times

# The movement extremes of these five roles include a deep brace, swing or reach.
FITTED_ROLES={"field_pioneer","hand_cannoneer","heavy_crossbowman","shield_swordsman","spearman"}


def folded_vertices(packed,marked):
    count,clips,_,_=annotate_glb(packed,marked)
    actor=BlenderSource(marked,count,30)
    folded=set()
    for name,duration in clips.items():
        actor.select_clip(name)
        for t in sample_times(duration,30):
            _,normals=actor.sample(t)
            folded.update(np.flatnonzero(np.sum(normals*normals,axis=-1)<.99).tolist())
    return folded


def relax_surface(raw,indexes,issued_vertices,attempt):
    """Edit only actual garment seam vertices; never move the source weapons, soles or hands."""
    if min(indexes)<issued_vertices:
        raise ValueError(f"Pinch is on original issued geometry: {min(indexes)}/{issued_vertices}")
    glb=Glb(raw)
    parts=glb.document["meshes"][0]["primitives"]
    sizes=[glb.source_accessors[p["attributes"]["POSITION"]]["count"] for p in parts]
    pos=np.concatenate([glb.array(p["attributes"]["POSITION"]) for p in parts])
    normal=np.concatenate([glb.array(p["attributes"]["NORMAL"]) for p in parts])
    offsets=np.cumsum([0,*sizes])
    tris=np.concatenate([glb.array(p["indices"]).reshape(-1,3)+int(off) for p,off in zip(parts,offsets)])
    welded,point=np.unique(pos.round(6),axis=0,return_inverse=True);point=point.ravel()
    faces=point[tris];updated=pos.copy()
    for key in np.unique(point[sorted(indexes)]):
        here=np.flatnonzero(point==key)
        ring=np.unique(faces[(faces==key).any(axis=1)])
        ring=ring[ring!=key]
        # Rest-space fairing relieves the crease while changing only a submillimetre
        # of the needlework. All UV-split copies follow the same correction.
        p=welded[key];avg=welded[ring].mean(axis=0)-p
        n=normal[here].mean(axis=0);n=n/max(np.linalg.norm(n),1e-8)
        patch=avg+.004*n
        shift=patch/max(np.linalg.norm(patch),1e-8)*(.00075+.0005*attempt)
        updated[here]+=shift
    retain_streams(glb)
    for p,lo,hi in zip(parts,offsets,offsets[1:]):
        if np.any(updated[lo:hi]!=pos[lo:hi]):
            p["attributes"]["POSITION"]=glb.accessor(updated[lo:hi],5126,"VEC3",bounds=True)
    glb.write(raw)


def fit_deep_poses(raw,issued):
    check=raw.with_name("fit-vat-input.glb");marked=raw.with_name("fit-vat-marked.glb")
    front=sum(len(np.unique(tris)) for _,tris,_ in issued)
    for attempt in range(5):
        combine(raw,check)
        folded=folded_vertices(check,marked)
        if not folded:return
        print("Cloth junction fit",attempt+1,raw.stem,sorted(folded),flush=True)
        if attempt<4: relax_surface(raw,folded,front,attempt)
    raise ValueError(f"{raw.stem}: cloth still collapses under the released movement: {sorted(folded)}")
