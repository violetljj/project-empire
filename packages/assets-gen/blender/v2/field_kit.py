"""Fitted kit and articulated strokes on the issued Human rig. Blender 5.3.

Stage one or more IDs under --work, review, then repeat with --publish.
No resampling of animation time, texture replacement, or extra draw calls.
"""
import argparse
from hashlib import sha256
import json
from math import cos, radians, sin, tau
from pathlib import Path
import sys

import bpy
from mathutils import Euler
import numpy as np

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE))

from artisan_people import OUT, Glb, bake_vat, publish, same_bundle
from artisan_people_tailor import Tailor
from regiment_rig import node_matrices, quaternion, retain_streams, source_keys, xyzw
from task269_sources import review_baseline

BASE = "94f53a5b6c75916f04ab9ce891de68781f01a4eb"
IDS = ("v2_militia_west_europe", "v2_spearman_nordic_viking",
       "v2_villager_west_europe", "v2_spearman_west_europe")


def turn(clip, t, role):
    """Additional rotations in character axes (degrees), not bone-local Euler angles."""
    def pulse(start, peak, stop):
        v = (t-start)/(peak-start) if t < peak else (stop-t)/(stop-peak)
        v = min(1., max(0., v))
        return v*v*(3.-2.*v)

    if clip == "idle":
        breath = sin(tau*t)
        settle = .5-.5*cos(tau*t)
        return {"Chest": (-2.5*breath, 3*settle, 1.6*breath),
                "Neck": (1.7*breath, -4*settle, -1.4*breath),
                "Fore.R": (-4*settle, 0, 0), "Fore.L": (-5*settle, 0, 0)}
    if clip in ("build", "gather"):
        # Lift from the back before the arm. Decelerate the tool first,
        # bow over the strike, then unwind the spine. Eyes stay on the work.
        lift = pulse(.03, .34, .57)
        load = pulse(.42, .68, .95)
        bend = 7*load - 5*lift
        return {"Spine": (bend, 4*lift-3*load, -2.5*load),
                "Neck": (-.8*bend, 0, 2*load), "Fore.R": (-9*lift, 0, 0),
                "Arm.L": (12*load-7*lift, 0, 4*lift)}
    pike = role == "spearman"
    wind = pulse(.03, .36 if pike else .30, .52)
    push = pulse(.38, .60 if pike else .51, .78)
    check_back = pulse(.62, .76, .96)
    # Right shoulder advances (+Y yaw in glTF) before the wrist. Keep
    # the point of the pike level and let the empty arm balance the lunge.
    if role == "militia":
        # The short blade already returns in a tight arc past the belt.
        # Stop driving the wrist once the cutting edge has passed the target.
        push *= pulse(.17, .51, .644)
        check_back = 0.
    yaw = -11*wind + (8 if pike else 13)*push - 5*check_back
    bow = -4*wind + 4*push - 3*check_back
    return {"Spine": (bow, yaw*.55, -2.5*wind+2*push),
            "Chest": (0, yaw*.45, 0), "Neck": (-.85*bow, -.85*yaw, 0),
            "Arm.L": (14*push-10*wind, 0, 6*wind),
            "Arm.R": (-5*wind-6*push, 0, -4*wind),
            "Fore.R": (-(6 if pike else 14)*wind-7*check_back, 0, 0),
            "Hand.R": (2*push if pike else 4*check_back, -.5*yaw if pike else 0, 0)}


def articulate(glb, role):
    doc = glb.document
    # Reopen the repacked buffer; the tailor may have changed vertex counts.
    for act in doc["animations"]:
        clip = act["name"]
        if clip not in ("idle", "attack", "build", "gather"):
            continue
        names = turn(clip, .5, role)
        tracks = {}
        for ch in act["channels"]:
            node = ch["target"]["node"]
            name = doc["nodes"][node]["name"]
            if name not in names or ch["target"]["path"] != "rotation":
                continue
            sam = act["samplers"][ch["sampler"]]
            tracks[name] = node, sam
        if names.keys() != tracks.keys():
            raise ValueError(f"{clip}: missing articulated joints")
        clock = max((s["input"] for _, s in tracks.values()), key=lambda idx: len(glb.array(idx)))
        grid = glb.array(clock).ravel()
        rotations = {name: np.empty((len(grid), 4), dtype="<f4") for name in tracks}
        for i, seconds in enumerate(grid):
            keys = source_keys(glb, clip, seconds)
            worlds, parents = node_matrices(doc, keys)
            for name, angles in turn(clip, float(seconds/grid[-1]), role).items():
                node, _ = tracks[name]
                parent = worlds[parents[node]].to_quaternion()
                delta = Euler(tuple(map(radians, angles))).to_quaternion()
                authored = quaternion(keys[node]["rotation"])
                rotations[name][i] = xyzw((parent.inverted() @ delta @ parent @ authored).normalized())
        # Wrist and neck tracks often only have two keys. Share the existing
        # densest joint clock; don't overwrite constant samplers used by other clips.
        for name, (_, sam) in tracks.items():
            values = rotations[name]
            view = glb.append(values.tobytes())
            sam.update(input=clock, output=len(doc["accessors"]))
            doc["accessors"].append(dict(bufferView=view, componentType=5126, count=len(grid), type="VEC4"))


def band(tailor, rows, bones, count, *, z=-7., x=0., fold=0., fall=0.):
    """Cut concentric courses, from throat to hem. Drop the front and back."""
    for top, bottom in zip(rows, rows[1:]):
        # Duplicate the seam. Interpolating UVs between swatches would
        # run a narrow strip through every unrelated island of the atlas.
        rings = []
        for h, rx, rz in (top[:3], bottom[:3]):
            ring = []
            for i in range(count):
                a = tau*i/count
                flute = fold*cos(6*a)
                pos = np.array([x+(rx+flute)*sin(a), h-fall*cos(a)**2, z+(rz+flute)*cos(a)])
                normal = np.array([sin(a), .32 + .18*cos(6*a), cos(a)])
                skin = bones(a) if callable(bones) else bones
                ring.append(tailor.vertex(pos, normal/np.linalg.norm(normal), bottom[3], skin))
            rings.append(ring)
        prev, ring = rings
        for i in range(count):
            j = (i+1) % count
            tailor.tri.extend(((prev[i], ring[i], ring[j]), (prev[i], ring[j], prev[j])))


def fit(src, target):
    g = Glb(src)
    retain_streams(g)
    part, = g.document["meshes"][0]["primitives"]
    attrs = part["attributes"]
    names = [g.document["nodes"][i]["name"] for i in g.document["skins"][0]["joints"]]
    arrays = {k: g.array(v).copy() for k,v in attrs.items() if k != "COLOR_0"}
    col = g.source_accessors[attrs["COLOR_0"]]
    arrays["COLOR_0"] = np.frombuffer(g.view(col["bufferView"]), np.uint8).reshape(-1, 4)
    t = Tailor(g, part, arrays, names, target.parent)
    role = src.stem.split("_")[1]
    if role == "militia":
        # Leather shoulder yoke, dun facing and a narrow dyed welt. Clear the
        # blade and buckler by leaving the outer arms off the yoke.
        def shoulder(a):
            # Follow the clavicle, not the head, on a raised sword arm.
            side = "L" if sin(a) > 0 else "R"
            load = sin(a)**4
            return {"Neck": .58-.48*load, "Chest": .42-.32*load,
                    "Clavicle."+side: .63*load, "Arm."+side: .17*load}
        band(t, [(638, 48, 51), (624, 104, 84, "umber"),
                 (602, 121, 98, "leather"), (575, 123, 97, "leather"),
                 (567, 122, 97, "trim")], shoulder, 14, fold=2., fall=30.)
    elif role == "villager":
        # Rolled hatband with a woven centre; no heraldic metal on straw.
        band(t, [(707, 51, 55), (700, 57, 61, "trim"),
                 (686, 59, 63, "team"), (678, 63, 66, "leather")],
             {"Head": 1.}, 12, x=-4.)
    else:
        north = "nordic" in src.stem
        if north:
            # The original domed shell sits too high on the skull. Lower the
            # whole rigid cap together, leaving the animated face untouched.
            from task271_foot_mesh import components
            triangles = g.array(part["indices"]).reshape(-1, 3)
            p = arrays["POSITION"]
            for comp in components(p, triangles):
                verts = np.unique(triangles[comp])
                if p[verts, 1].min() > .680 and abs(p[verts, 0]).max() < .08:
                    p[verts, 1] -= .028
        crown = 680 if north else 670
        band(t, [(crown+22, 58, 65), (crown+6, 65, 73, "steel"),
                 (crown+1, 66, 74, "brass"), (crown-10, 65, 72, "umber")],
             {"Head": 1.}, 16, z=-10.)
        # A dark girdle with an ochre welt, above the hip flexors.
        band(t, [(425, 96, 87), (414, 103, 93, "trim"),
                 (388, 103, 94, "leather"), (382, 103, 94, "umber")],
             {"Spine": .82, "Pelvis": .18}, 16, fold=1., fall=4.)
    t.sew()
    g.write(target)
    out = Glb(target)
    retain_streams(out)
    articulate(out, role)
    out.write(target)


def check(key, old, stage):
    before, after = [Glb(folder/(key+".glb")) for folder in (old, stage)]
    prev, data = [json.loads((folder/"vat"/key/"vat.json").read_text("utf8"))
                  for folder in (old, stage)]
    for field in ("materials", "skins", "nodes", "images"):
        if before.document[field] != after.document[field]:
            raise ValueError(f"{key}: altered {field}")
    for field in ("fps", "frames", "atlas"):
        if prev[field] != data[field]:
            raise ValueError(f"{key}: changed {field}")
    for prop in ("name", "firstFrame", "durationSeconds", "frameCount"):
        if [c[prop] for c in prev["clips"]] != [c[prop] for c in data["clips"]]:
            raise ValueError(f"{key}: clip timing")
    if data["sourceSha256"] != sha256(after.raw).hexdigest() or max(
            data["maxBakedPositionErrorMm"], data["maxBakedNormalErrorDegrees"]) > .1:
        raise ValueError(f"{key}: invalid VAT")
    part, = after.document["meshes"][0]["primitives"]
    faces = part["extras"]["empireFrontTriangles"]
    if faces > 6000:
        print(f"[art-review] {key}: {faces} triangles vs 6000 reference")
    if (faces <= 0 or len(after.array(part["indices"])) != faces*3
            or any(after.source_accessors[i]["count"] != data["vertices"]
                   for i in part["attributes"].values())):
        raise ValueError(f"{key}: invalid geometry")
    return data


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--work", required=True, type=Path)
    parser.add_argument("--previous", type=Path, help="exact previous reviewed stage being replaced")
    parser.add_argument("--publish", action="store_true")
    parser.add_argument("ids", choices=IDS, nargs="+")
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    stage = args.work/"current"
    stage.mkdir(parents=True, exist_ok=True)
    for key in args.ids:
        old = review_baseline(key, args.work/"before", BASE)
        model = stage/(key+".glb")
        vat = stage/"vat"/key
        if not args.publish:
            fit(old/model.name, model)
            bpy.ops.wm.read_factory_settings(use_empty=True)
            bpy.context.scene.render.threads_mode, bpy.context.scene.render.threads = "FIXED", 2
            bake_vat(model, vat, 30, False)
        data = check(key, old, stage)
        if args.publish and not same_bundle(key, stage):
            if not same_bundle(key, old) and not (args.previous and same_bundle(key, args.previous)):
                raise ValueError(f"{key}: changed since baseline")
            publish(model, vat, OUT)
        print(key, "triangles:", Glb(model).document["meshes"][0]["primitives"][0]["extras"]
              ["empireFrontTriangles"], "frames:", data["frames"], flush=True)


if __name__ == "__main__":
    main()
