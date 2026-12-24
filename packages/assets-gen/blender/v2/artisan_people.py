"""Cut the pinned workwear and saddle rigs in place, without repacking the atlases.

Blender 5.3: -b --factory-startup -t 2 --python-exit-code 1 --python
packages/assets-gen/blender/v2/artisan_people.py -- v2_villager_west_europe [...]
Stages matched GLBs + 30 fps VAT in tmp/pass-people/current. Review with the
companion script first, then --publish <same explicit IDs> to install that bake.
"""
from __future__ import annotations

import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter

import bpy
import numpy as np

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(HERE), str(HERE.parent), str(HERE.parents[1]/"vat")]

from regiment_rig import retain_streams
from single_mesh import Glb
from task264_land_output import publish
from task269_sources import review_baseline
from vat_bake import run as bake_vat

BASE = "63efc82091b42424bd141ef1d24d96585f18c6f7"
SCRATCH = HERE.parents[3]/"tmp/pass-people"
OUT = HERE/"authoring/desktop"
ROLES = ("villager", "spearman", "archer", "scout_cavalry", "knight")
STYLES = ("west_europe", "steppe_nomad", "east_asia", "desert_oasis", "nordic_viking",
          "meso_sun", "byzantine_med", "ironforge_guild")
IDS = {f"v2_{role}_{style}": (role,style) for role in ROLES for style in STYLES
       if (OUT/f"v2_{role}_{style}.glb").is_file()}


def ramp(x, a, b):
    t = np.clip((x-a)/(b-a), 0., 1.)
    return t*t*(3.-2.*t)


def bell(x, c, r):
    return np.exp(-((x-c)/r)**2)


def clothes(points, role, style):
    """Sculpt in bind millitiles; all layers at a point move together, including the fasteners."""
    x, y, z = points.T
    ax = np.abs(x)
    rider = role in ("scout_cavalry", "knight")
    artisan = role == "villager"
    h = y - (200. if rider else 0.)
    # Neck-to-head transition. Keep the current jaw socket, but bring the hidden
    # forehead out of the shadow of the brim. A high folded hood for the western
    # labourer, a rounder turned-back crown for the herder, upturned roof for reed hats.
    face = ramp(h, 564, 610) * (1.-ramp(ax, 78, 123)) * (1.-ramp(np.abs(z), 92, 134))
    brim = ramp(h, 633, 669) * face
    fx = x + (0. if rider else 1.5)
    fz = z - (18. if rider else -3.)
    dx = fx * face * (.16 if artisan else .135)
    dz = fz * face * .12 + face * 3.5
    dy = face * (h - 586.) * .125
    # Soft malar planes and a slightly stronger chin. These are all rounded fields,
    # rather than selecting a hard ring of vertices along the original UV seams.
    cheek = bell(np.abs(fx), 18., 11.) * bell(h, 627., 10.)
    jaw = bell(fx, 0., 23.) * bell(h, 603., 9.)
    dz += face * ramp(fz, 12., 31.) * (2.1*cheek + 3.3*jaw)
    dx += face * np.tanh(fx/13.) * (1.25*cheek + 1.1*jaw)
    rim = ramp(np.hypot(fx, fz), 30., 60.)
    dy += brim * (rim * 6. + 1.6*np.cos(fx/9.))
    if artisan and style == "west_europe":
        crown = ramp(h, 650., 701.) * face
        dz -= 21. * crown
        dy += 9. * crown + 3. * brim * bell(ax, 26., 9.)
        dx -= 7. * crown
    elif artisan and style in ("steppe_nomad", "nordic_viking"):
        dx += 0.09 * fx * brim
        dy += brim * (6. + 6.*np.sin(x/27.))
    elif style in ("east_asia", "meso_sun"):
        dy += brim * (6. * rim + 5.*np.cos(x/25.))
        dx += .10 * fx * brim
    else:
        dy += brim * (6. * ramp(h, 649., 693.) + 2.5*rim)

    # A wider shoulder yoke with a distinct clavicle line, a close waist, and a
    # heavier hem. Keep the wrist and the hand grips at their authored sockets.
    torso = (1.-ramp(ax, 96., 157.)) * (1.-ramp(np.abs(z), 96., 146.))
    breast = bell(h, 521., 55.) * torso
    back = bell(h, 551., 36.) * torso
    waist = bell(h, 399., 26.) * torso
    dx += x * ((.136 if artisan else .177)*breast + .046*back - .044*waist)
    dy += ramp(ax, 33., 78.) * back * 6.5
    dz += z * (.155*breast + .044*back - .052*waist)
    # A cut-in fold on either side of the sternum; the line forks at the belt.
    fold = bell(h, 464., 62.) * ramp(np.abs(z), 36., 56.) * torso
    dz += np.sign(z)*fold*(3.7*np.cos(x*.144 + h*.025) + 2.4*np.cos(x*.209-h*.021))
    if not rider:
        skirt = ramp(y, 185., 256.) * (1.-ramp(y, 276., 389.)) * torso
        outside = ramp(np.hypot(x, z), 51., 84.)
        pleat = np.sin(x*.135 + y*.023) + .40*np.sin(x*.25-y*.018)
        dx += x * skirt * outside * ((.035 if artisan else .094) + .021*pleat)
        dz += np.sign(z) * skirt * outside * (9.8 + 3.45*pleat)
        dy -= skirt * outside * (9. + 5.*np.cos(x*.09) - 3.*np.sin(z*.060))
        # Pull the cloth return close to the hips on the two hanging work panels.
        if style == "east_asia" and artisan:
            dx -= x * ramp(ax, 45., 100.) * skirt * .155
        leg = 1. - ramp(ax, 98., 116.)
        shin = leg * ramp(y, 0., 41.) * (1.-ramp(y, 155., 203.))
        dx += (.14 + .085*bell(y, 123., 28.)) * shin * (x - np.sign(x)*58.)
        dz += .19 * shin * (z + 14.)
    return np.stack((dx,dy,dz), axis=1)


def steed(points):
    """Bigger heart girth, split chest, full shoulder and croup, swan curve to the poll.
    Keep shoe contacts and the middle of the saddle still. Cloth and harness use
    the same field, so they travel with the body rather than sinking into it.
    """
    x,y,z = points.T
    body = ramp(y, 183., 332.) * (1.-ramp(y, 464., 596.))
    shoulder = bell(z, 126., 108.) * body
    croup = bell(z, -258., 100.) * body
    girth = bell(z, 17., 139.) * bell(y, 346., 61.)
    neck = ramp(z, 160., 337.) * ramp(y, 380., 531.)
    muzzle = ramp(z, 348., 465.) * ramp(y, 280., 440.)
    dx = x * (.115*shoulder + .094*croup + .067*girth + .107*neck)
    dy = 10.*croup*bell(y, 504., 61.) - 13.*girth + 38.*neck + 7.*muzzle
    dz = 12.*shoulder - 13.*croup + 11.*neck + 7.*muzzle
    # Shift the crest back toward the saddle, lift the ridge of the mane.
    crest = ramp(y, 493., 623.) * bell(z, 264., 79.)
    dz -= 13.*crest
    dy += 26.*crest + 3.*crest*np.sin(z*.113)
    # Fetlocks, front knees and gaskin. Zero displacement at the ground and at the hoof.
    leg = ramp(y, 35., 69.) * (1.-ramp(y, 217., 296.))
    fore = ramp(z, -5., 62.)
    middle = 62. + .053*np.abs(z)
    bulge = .1 + .16*bell(y, 189., 34.) + .12*bell(y, 64., 16.)
    dx += leg * bulge * (x - np.sign(x)*middle)
    dz += leg * ((z-(fore*173.-(1.-fore)*277.))*.093 + (2.*fore-1.)*6.*bell(y, 185., 30.))
    plume = (1.-ramp(z,-404.,-347.)) * (1.-ramp(y, 289., 478.))
    dx += plume * (.322*x + 10.*np.sin(y*.026))
    dz -= 37.*plume
    return np.stack((dx,dy,dz), axis=1)


def sculpt(source, target):
    role, style = IDS[source.stem]
    glb = Glb(source)
    retain_streams(glb)
    doc = glb.document
    part, = doc["meshes"][0]["primitives"]
    a = part["attributes"]
    pos = glb.array(a["POSITION"]).astype(np.float64)*1000.
    joint = glb.array(a["JOINTS_0"])
    weight = glb.array(a["WEIGHTS_0"])
    names = np.array([doc["nodes"][j]["name"] for j in doc["skins"][0]["joints"]])
    dominant = names[joint[np.arange(len(joint)), weight.argmax(axis=1)]]
    mount = np.char.startswith(dominant,"Horse")
    for key in ("Withers","Front.","Hind.","Tail"):
        mount |= np.char.startswith(dominant, key)
    fixed = np.zeros(len(pos), bool)
    for key in ("Hand.","WorkTool","Thumb.","Fingers.","UpperString","LowerString","Nocked","LowerLimb","UpperLimb"):
        fixed |= np.char.startswith(dominant,key)
    scalp = np.zeros(len(pos),bool)
    if style not in ("west_europe","steppe_nomad"):
        from task271_foot_mesh import components
        # Rigs with a close cap have an untrimmed scalp beneath the fabric.
        # Restrict the adjustment to the connected head/neck, not brim or crest.
        tris=glb.array(part["indices"]).reshape(-1,3)
        for faces in components(pos,tris):
            vertices=np.unique(tris[faces])
            if {"Head","Neck"}.issubset(dominant[vertices]) and pos[vertices,1].min()>555.:
                scalp[vertices]=True
    # The end of a rein follows the horse, the other end remains at the palm.
    def field(points):
        delta = clothes(points,role,style)
        if role in ("spearman","archer"):
            # The apron is a divided flap, not a skirt: keep the armoured
            # hip joints free through the double-support portion of a stride.
            delta *= (1.-ramp(points[:,1],170.,238.)*(1.-ramp(points[:,1],392.,450.)))[:,None]
        # These rigs have narrow gussets that fold back against the thigh at
        # full knee lift. Don't change their support rings or fitted sleeves;
        # moving them, even slightly, collapses the normals at peak flexion.
        if (style=="nordic_viking" or
            (role=="spearman" and style in ("byzantine_med","east_asia","desert_oasis"))):
            delta *= ramp(points[:,1],390.,450.)[:,None]
        if role=="archer" and style=="steppe_nomad":
            delta *= ramp(points[:,1],578.,620.)[:,None]
        if scalp.any():
            start=645.+(200. if mount.any() else 0.)
            delta[scalp,1]-=17.*ramp(points[scalp,1],start,start+39.)
        delta[fixed] = 0
        if mount.any():
            delta[mount] = steed(points[mount])
            if role=="knight" and style=="east_asia":
                # Preserve the very wide segmented harness on this mount.
                outer=mount & (np.abs(pos[:,0])>145.)
                delta[outer]=0.
        return delta
    new = pos + field(pos)
    # Transport hard edges and smooth UV seams through the local deformation.
    # Normals transform by inverse transpose, tangents by the Jacobian itself.
    eps = .05
    gradient = np.stack([(field(pos+e)-field(pos-e))/(2.*eps) for e in np.eye(3)*eps],axis=2) + np.eye(3)
    if np.linalg.det(gradient).min() <= 0.:
        raise ValueError(f"{source.stem}: inverted local surface")
    def normalized(arr):
        return arr/np.linalg.norm(arr, axis=1, keepdims=True)
    normals = normalized(np.linalg.solve(gradient.transpose(0,2,1), glb.array(a["NORMAL"])[...,None])[...,0])
    tangents = glb.array(a["TANGENT"]).copy()
    tangent = (gradient @ tangents[:,:3,None])[...,0]
    # Some original UV poles have a zero tangent. Supply a finite orthogonal
    # frame, exactly as the runtime shader must do for collapsed islands.
    bad = np.linalg.norm(tangent, axis=1) < 1e-6
    if bad.any():
        axis = np.eye(3)[np.argmin(np.abs(normals[bad]),axis=1)]
        tangent[bad] = np.cross(axis, normals[bad])
        print(f"{source.stem}: repaired {int(bad.sum())} singular UV tangents",flush=True)
    tangents[:,:3] = normalized(tangent)
    from artisan_people_tailor import Tailor
    arrays = {name: glb.array(index) for name,index in a.items() if name != "COLOR_0"}
    arrays["POSITION"]=(new/1000.).astype("<f4")
    arrays["NORMAL"]=normals.astype("<f4")
    arrays["TANGENT"]=tangents
    color=glb.source_accessors[a["COLOR_0"]]
    arrays["COLOR_0"]=np.frombuffer(glb.view(color["bufferView"]),np.uint8).reshape(-1,4)
    tailor=Tailor(glb,part,arrays,names.tolist(),SCRATCH)
    if role=="villager":
        tailor.cape(style)
    else:
        tailor.pauldron(role,style)
    if mount.any():
        tailor.breastcollar(style)
    tailor.sew()
    glb.write(target)


def run(key):
    start = perf_counter()
    old = review_baseline(key,SCRATCH/"before",BASE)
    stage = SCRATCH/"current"
    stage.mkdir(parents=True,exist_ok=True)
    glb = stage/(key+".glb")
    sculpt(old/glb.name,glb)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.render.threads_mode, bpy.context.scene.render.threads = "FIXED",2
    bake_vat(glb,stage/"vat"/key,30,False)
    check(key,old,stage)
    print(f"{key}: {perf_counter()-start:.2f}s",flush=True)


def check(key, old, stage, *, compact=False):
    prev,curr = [json.loads((base/"vat"/key/"vat.json").read_text("utf8")) for base in (old,stage)]
    for base,meta in zip((old,stage),(prev,curr),strict=True):
        if meta["sourceSha256"] != sha256((base/(key+".glb")).read_bytes()).hexdigest():
            raise ValueError(f"{key}: GLB/animation mismatch")
    old_atlas,atlas = prev["atlas"],curr["atlas"]
    if compact and atlas["vertexLanes"] < old_atlas["vertexLanes"]:
        # Removing broad rigid panels can free an entire texture lane.
        lanes = (curr["vertices"]+old_atlas["width"]-1)//old_atlas["width"]
        old_atlas = dict(old_atlas, vertexLanes=lanes, height=lanes*prev["frames"])
    if old_atlas!=atlas:
        raise ValueError(f"{key}: changed atlas")
    for index in ("frames","fps"):
        if prev[index]!=curr[index]:
            raise ValueError(f"{key}: changed {index}")
    for name in ("name","frameCount","firstFrame","durationSeconds"):
        if [c[name] for c in prev["clips"]] != [c[name] for c in curr["clips"]]:
            raise ValueError(f"{key}: changed {name}")
    if curr["maxBakedPositionErrorMm"] > .1 or curr["maxBakedNormalErrorDegrees"] > .1:
        raise ValueError(f"{key}: bake quantisation error")
    donor,model=(Glb(base/(key+".glb")) for base in (old,stage))
    for field in ("materials","skins","animations","nodes","images"):
        if donor.document[field]!=model.document[field]:
            raise ValueError(f"{key}: altered {field}")
    part,=model.document["meshes"][0]["primitives"]
    attrs=part["attributes"]
    c=model.source_accessors[attrs["COLOR_0"]]
    color=np.frombuffer(model.view(c["bufferView"]),np.uint8).reshape(-1,4)
    if not c["normalized"] or not np.array_equal(np.unique(color[:,0]),[0,255]):
        raise ValueError(f"{key}: invalid player dye")
    triangles=len(model.array(part["indices"]))//3
    if triangles>6000:
        print(f"[art-review] {key}: {triangles} triangles vs 6000 reference")
    if triangles<=0 or triangles!=part["extras"]["empireFrontTriangles"]:
        raise ValueError(f"{key}: invalid faces")
    if curr["vertices"]!=part["extras"]["empireFrontVertices"] or any(
        model.source_accessors[a]["count"]!=curr["vertices"] for a in attrs.values()
    ):
        raise ValueError(f"{key}: VAT vertex mismatch")
    for name,size in curr["textureBytes"].items():
        if (stage/"vat"/key/name).stat().st_size!=size:
            raise ValueError(f"{key}: incomplete texture {name}")
    return curr


def same_bundle(key,reference):
    files=[Path(key+".glb")]+[Path("vat")/key/f for f in ("positions.png","normals.png","vat.json")]
    for name in files:
        a,b=OUT/name,reference/name
        if name.suffix==".json":
            if json.loads(a.read_text("utf8"))!=json.loads(b.read_text("utf8")):
                return False
        elif a.read_bytes()!=b.read_bytes():
            return False
    return True


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("ids",choices=sorted(IDS),nargs="+")
    parser.add_argument("--publish",action="store_true")
    args=parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    for key in args.ids:
        if not args.publish:
            run(key)
            continue
        old,stage=SCRATCH/"before",SCRATCH/"current"
        check(key,old,stage)
        if same_bundle(key,stage):
            continue
        if not same_bundle(key,old):
            raise ValueError(f"{key}: refusing to overwrite a different authoring revision")
        publish(stage/(key+".glb"),stage/"vat"/key,OUT)


if __name__=="__main__":
    main()
