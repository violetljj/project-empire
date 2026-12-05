"""Measure the medical standard on the exact pixel grid used for its published sheet."""

from hashlib import sha256
import json
import numpy as np

import task264_review as studio
from building_single_mesh import building_attribute
from task264_land_review_vat import dominant_bones, mask


def flag_geometry(key,models):
    glb = studio.Glb(models/(key+".glb"))
    meta = json.loads((models/"vat"/key/"vat.json").read_bytes())
    if sha256(glb.raw).hexdigest()!=meta["sourceSha256"]:
        raise ValueError("Medical standard: geometry and VAT provenance differ")
    standard,cloth = [],[]
    for binding in meta["primitives"]:
        primitive = glb.document["meshes"][binding["mesh"]]["primitives"][binding["primitive"]]
        idx = glb.array(primitive["indices"]).reshape(-1,3)
        bones = dominant_bones(glb,binding)[idx]
        rig = np.isin(bones,("WorkTool","Pennant","Standard")).all(axis=1)
        color = building_attribute(glb,"COLOR_0",primitive["attributes"]["COLOR_0"])
        field = (color[idx,0]>.5).all(axis=1) & rig
        standard.append(rig)
        cloth.append(field)
    standard,cloth = np.concatenate(standard),np.concatenate(cloth)
    if not cloth.any() or not (standard & ~cloth).any():
        raise ValueError("Missing the medical standard's fabric or its physical support")
    return standard,cloth


def connected(occupied,seed,diagonal):
    reached = np.zeros_like(occupied)
    pending = [tuple(seed)]
    height,width = occupied.shape
    steps = [(-1,0),(1,0),(0,-1),(0,1)]
    if diagonal:
        steps += [(-1,-1),(-1,1),(1,-1),(1,1)]
    while pending:
        y,x = pending.pop()
        if not (0<=y<height and 0<=x<width) or reached[y,x] or not occupied[y,x]:
            continue
        reached[y,x] = True
        pending.extend((y+dy,x+dx) for dy,dx in steps)
    return reached


def check_flag(parts,geometry,view,gain,floor,full,mode,unit):
    standard,cloth = parts
    horizontal = geometry @ np.asarray(view[0])
    limits = (horizontal.min(),horizontal.max())
    def pixels(selection):
        return mask(geometry[selection],view,gain,floor,x_bounds=limits)
    rig,field,shaft,body = (pixels(s) for s in (standard,cloth,standard & ~cloth,~standard))
    # Trace from an actual fabric pixel through standard geometry only, so a
    # body or hat behind a missing middle section cannot accidentally bridge it.
    fabric = np.argwhere(field)
    if not len(fabric) or not shaft.any() or not body.any():
        raise ValueError(f"Medical standard {mode}: fabric, pole or body vanished at native size")
    seed = fabric[np.square(fabric-fabric.mean(axis=0)).sum(axis=1).argmin()]
    base_row = int(np.nonzero(shaft)[0].max())
    pole_y = geometry[standard & ~cloth] @ np.asarray(view[1])
    expected_base = int(np.ceil(24.-(pole_y.min()-floor)*gain)-1)
    body_pixel = np.argwhere(body)
    torso = body_pixel[np.square(body_pixel-body_pixel.mean(axis=0)).sum(axis=1).argmin()]
    result = {"unit":unit,"grid":mode,"pixelsPerTile":round(gain,5),"clothPixels":int(field.sum()),
              "shaftBaseRow":base_row,"geometricBaseRow":expected_base,
              "clothSeed":seed.tolist(),"torsoSeed":torso.tolist()}
    for neighbors in (4,8):
        on_rig = connected(rig,seed,neighbors==8)
        on_full = connected(full,seed,neighbors==8)
        result[str(neighbors)] = {
            "reachesPoleBase":bool(abs(base_row-expected_base)<=1 and np.any(on_rig[base_row] & shaft[base_row])),
            "reachesBearer":bool(on_full[tuple(torso)]),
            "lowestRigRowReached":int(np.nonzero(on_rig)[0].max()),
        }
    print("MEDIC_STANDARD_NATIVE "+json.dumps(result),flush=True)
    return result
