"""Fitted horse furniture and riding mantles for the desktop land VAT rigs.

Blender 5.3 -b --factory-startup -t 2 --python-exit-code 1 --python
packages/assets-gen/blender/v2/artisan_rider.py -- <IDs...> --proof comparison
Stage first, review, then --publish <same IDs...>. No shared files are written.
"""
import argparse
import json
from pathlib import Path
import sys

import bpy
import numpy as np

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE))

from artisan_people import (IDS, OUT, Glb, retain_streams, review_baseline, check,
                            same_bundle, bake_vat, publish)
from artisan_people_tailor import Tailor
from artisan_rider_fittings import fit_harness, shell, barding
from task271_foot_mesh import components

BASE = "fa1c93b83213b455c123fe9001aa0269c25187f7"
WORK = HERE.parents[3] / "tmp/living-riders"
OLD = WORK / "before"
STAGE = WORK / "current"
RIDERS = {k: pair for k, pair in IDS.items() if pair[0] in ("knight", "scout_cavalry")}


class Panels:
    """Expose the remaining source triangles to the existing smooth-cloth budgeter."""
    def __init__(self, part, arrays, faces):
        self.data = {index: arrays[k] for k, index in part["attributes"].items()}
        self.data[part["indices"]] = faces.reshape(-1, 1)

    def array(self, index):
        return self.data[index]


class Saddler(Tailor):
    def __init__(self, source):
        role, self.style = RIDERS[source.stem]
        self.heavy = role == "knight"
        self.lamellar = self.heavy and self.style == "east_asia"
        glb = Glb(source)
        retain_streams(glb)
        doc = glb.document
        part, = doc["meshes"][0]["primitives"]
        attrs = part["attributes"]
        arrays = {k: glb.array(v) for k, v in attrs.items() if k != "COLOR_0"}
        color = glb.source_accessors[attrs["COLOR_0"]]
        arrays["COLOR_0"] = np.frombuffer(glb.view(color["bufferView"]), np.uint8).reshape(-1, 4)
        names = [doc["nodes"][i]["name"] for i in doc["skins"][0]["joints"]]
        super().__init__(glb, part, arrays, names, WORK)
        skin = arrays["JOINTS_0"]
        lead = np.array(names)[skin[np.arange(len(skin)), arrays["WEIGHTS_0"].argmax(1)]]
        pos = arrays["POSITION"] * 1000.
        # Anonymous same-rig components only; leave hands, tools and their props intact.
        tris = glb.array(part["indices"]).reshape(-1, 3)
        keep = np.ones(len(tris), dtype=bool)
        groups = components(arrays["POSITION"], tris)
        body = max(groups, key=len)
        self.horse = pos[tris[body]]
        retired = dict(bridle=0, shoulders=0, skirt=0)
        for faces in groups:
            indices = np.unique(tris[faces])
            joints = set(lead[indices])
            points = pos[indices]
            side = next((s for s in (".L", ".R") if "Clavicle" + s in joints), None)
            if len(faces) <= 64 and "HorseHead" in joints and joints <= {"HorseHead", "Hand.L", "Withers"}:
                name = "bridle"
            elif side and len(faces) in (40, 56) and joints == {"Clavicle" + side, "Arm" + side}:
                name = "shoulders"
            elif (self.lamellar and len(faces) in (22, 132) and "Withers" in joints
                  and np.ptp(points[:, 2]) > 720.):
                name = "skirt"
            else:
                continue
            retired[name] += 1
            keep[faces] = False
        if retired["bridle"] < 6 or retired["shoulders"] != 2 or retired["skirt"] != 12 * self.lamellar:
            raise ValueError(f"{source.stem}: unexpected original outfit {retired}")
        self.palm = np.median(pos[lead == "Fingers.L"], axis=0)
        ids, faces = np.unique(tris[keep], return_inverse=True)
        self.arrays = {k: v[ids] for k, v in arrays.items()}
        self.interior = Panels(part, self.arrays, faces.reshape(-1, 3))
        print(f"{source.stem}: retired {retired}; retained {len(ids)} vertices", flush=True)

    def add(self, point, normal, paint, weights):
        direction = np.array(normal, float)
        if np.linalg.norm(direction) < 1.e-7:
            raise ValueError("Cannot attach a surface with zero normal")
        return self.vertex(np.array(point, float), direction / np.linalg.norm(direction), paint, weights)

    def join(self, a, b):
        # Choose front faces from the outward normals; this also mirrors the
        # left and right panels without relying on double-sided rendering.
        points, normal = self.new["POSITION"], self.new["NORMAL"]
        for i in range(len(a)-1):
            j = i+1
            for x, y, z in ((a[i], b[i], a[j]), (a[j], b[i], b[j])):
                n = np.cross(points[y]-points[x], points[z]-points[x])
                if np.linalg.norm(n) < 1.e-10:
                    raise ValueError("Collapsed harness panel")
                if np.dot(n, normal[x]+normal[y]+normal[z]) < 0:
                    y, z = z, y
                self.tri.append((x, y, z))

    def build(self, out):
        fit_harness(self)
        shell(self)
        if self.lamellar:
            barding(self)
        print(f"Added {len(self.tri)} faces, {len(self.new['POSITION'])} vertices", flush=True)
        self.sew(self.interior)
        self.glb.write(out)


def verify_contact(key):
    """Follow both rein ends on the decoded atlas, including non-looping clips."""
    from task264_land_review_vat import LandVat

    folder = STAGE / "vat" / key
    model = Glb(STAGE / (key + ".glb"))
    meta = json.loads((folder / "vat.json").read_text("utf8"))
    vat = LandVat(folder, meta, model)
    part, = model.document["meshes"][0]["primitives"]
    attr = part["attributes"]
    pos = model.array(attr["POSITION"])
    groups = components(pos, vat.faces)
    cords = []
    for group in groups:
        if len(group) != 33:
            continue
        ids = np.unique(vat.faces[group])
        if {"Hand.L", "HorseHead"} <= set(vat.bones[ids]):
            cords.append(ids)
    if len(cords) != 2 or any(len(ids) != 19 for ids in cords):
        raise ValueError(f"{key}: expected two complete reins from cheek to hand")
    tips = np.array([ids[-1] for ids in cords])
    roots = np.array([ids[:3] for ids in cords])
    fingers = np.flatnonzero(vat.bones == "Fingers.L")
    hood = np.setdiff1d(np.flatnonzero(vat.bones == "HorseHead"), np.ravel(cords))
    palm_gap = cheek_gap = 0.
    for frame in range(meta["frames"]):
        p = vat.points(frame) * 1000.
        palm = np.linalg.norm(p[tips, None] - p[fingers], axis=2)
        bits = np.linalg.norm(p[roots].mean(1)[:, None] - p[hood], axis=2)
        palm_gap = max(palm_gap, float(palm.min(1).max()))
        cheek_gap = max(cheek_gap, float(bits.min(1).max()))
    print(f"{key}: {meta['frames']} VAT frames, furthest endpoints to nearest "
          f"glove and tack vertex: {palm_gap:.2f}, {cheek_gap:.2f} mm", flush=True)
    if palm_gap > 20. or cheek_gap > 12.:
        raise ValueError(f"{key}: rein pulled clear of hand or bridle")


def make(key):
    old = review_baseline(key, OLD, BASE)
    STAGE.mkdir(parents=True, exist_ok=True)
    glb = STAGE / (key + ".glb")
    Saddler(old / glb.name).build(glb)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.render.threads_mode, bpy.context.scene.render.threads = "FIXED", 2
    bake_vat(glb, STAGE / "vat" / key, 30, False)
    check(key, OLD, STAGE, compact=True)
    verify_contact(key)


def install(keys):
    for key in keys:
        check(key, OLD, STAGE, compact=True)
        verify_contact(key)
        if not (same_bundle(key, OLD) or same_bundle(key, STAGE)):
            raise ValueError(f"{key}: source changed after staging")
    for key in keys:
        if not same_bundle(key, STAGE):
            publish(STAGE / (key + ".glb"), STAGE / "vat" / key, OUT)
            if not same_bundle(key, STAGE):
                raise ValueError(f"{key}: incomplete publication")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("ids", nargs="+", choices=sorted(RIDERS))
    parser.add_argument("--publish", action="store_true")
    parser.add_argument("--staged", action="store_true")
    parser.add_argument("--proof")
    parser.add_argument("--roster")
    parser.add_argument("--motion")
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    if args.publish:
        install(args.ids)
        return
    if not args.staged:
        for key in args.ids:
            make(key)
    if args.proof or args.roster or args.motion:
        from artisan_people_review import review, lineup
        if args.proof:
            review(args.ids, args.proof, WORK)
        if args.roster:
            lineup(args.ids, args.roster, root=WORK)
        if args.motion:
            lineup(args.ids, "motion-" + args.motion, args.motion, WORK)


if __name__ == "__main__":
    main()
