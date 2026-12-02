"""Fit the image-to-3D ewe to the sheep rig and publish its desktop GLB and VAT."""

import argparse
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import bpy
from mathutils import Matrix, Vector

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(HERE), str(HERE.parent)]

from animal_scale import scale_authored_animal
from finish import verify_glb
from mesh import activate
from sheep_motion import animate_sheep, eased
from units_build import ROOT, TEXTURE_FILES, bake_vat, export_rigged, validate_unit


AUTHORING = HERE / "authoring"
SHEEP_ID = "v2_sheep"
RAW = AUTHORING / "sources/sheep/raw.glb"
TRIANGLE_LIMIT = 2500
SHOULDER_HEIGHT = .70 * .82 / 1.75
# Landmarks on the source mesh in Blender space (+Z up, -Y forward).
SOURCE_WITHERS = 1.113
BONES = {
    "Torso": ((0, .22, .66), None),
    "Tail": ((0, .80, .895), "Torso"),
    "Neck": ((.019, -.355, .662), "Torso"),
    "Head": ((.046, -.640, 1.140), "Neck"),
    "Jaw": ((.062, -.717, 1.032), "Head"),
    "EarL": ((-.067, -.653, 1.221), "Head"),
    "EarR": ((.143, -.625, 1.218), "Head"),
}
SOURCE_LEGS = {
    "ForeL": (-.086, -.292, .575, -.351, .279, -.368, .076),
    "ForeR": (.076, -.265, .575, -.246, .277, -.228, .073),
    "HindL": (-.131, .614, .621, .643, .304, .569, .076),
    "HindR": (.105, .716, .621, .837, .292, .828, .074),
}


def fit_rig(transform):
    rig = bpy.data.objects.new("Sheep rig", bpy.data.armatures.new("Sheep skeleton"))
    bpy.context.collection.objects.link(rig)
    activate(rig)
    bpy.ops.object.mode_set(mode="EDIT")

    def add_bone(name, pivot, parent):
        bone = rig.data.edit_bones.new(name)
        bone.head = transform @ Vector(pivot)
        bone.tail = bone.head + Vector((0, .025, 0))
        if parent:
            bone.parent = rig.data.edit_bones[parent]
        return bone.head.copy()

    for name, (pivot, parent) in BONES.items():
        add_bone(name, pivot, parent)
    legs = {}
    for name, (x, hip, hip_z, knee, knee_z, ankle, ankle_z) in SOURCE_LEGS.items():
        upper = add_bone(name, (x, hip, hip_z), "Torso")
        shin = add_bone(name + "Shin", (x, knee, knee_z), name)
        hoof = add_bone(name + "Hoof", (x, ankle, ankle_z), name + "Shin")
        legs[name] = (upper.x, upper.y, upper.z, shin.y, shin.z, hoof.y, hoof.z)
    bpy.ops.object.mode_set(mode="OBJECT")
    return rig, legs


def sheep_weights(x, y, z):
    side = "L" if x < 0 else "R"
    tail = eased((y - .795) / .13) * eased((z - .49) / .10)
    if z < .65:
        leg = ("Fore" if y < .12 else "Hind") + side
        _, hip, _, _, knee_z, ankle, _ = SOURCE_LEGS[leg]
        join = eased((z - .32) / .22)
        thigh = (1 - eased((abs(y - hip) - .10) / .18)) * eased((abs(x) - .012) / .055)
        strength = (1 - join + join * thigh) * (1 - eased((z - .44) / .21))
        if strength > 0:
            hoof = 1 - eased((z - .046) / .096)
            shin = 1 - eased((z - knee_z + .075) / .15)
            return {"Torso": (1 - strength) * (1 - tail), "Tail": (1 - strength) * tail,
                    leg: strength * (1 - shin),
                    leg + "Shin": strength * shin * (1 - hoof), leg + "Hoof": strength * shin * hoof}

    if tail > 0:
        return {"Torso": 1 - tail, "Tail": tail}
    neck = eased((-y - .252 + (z - .72) * .28) / .262)
    head = neck * eased((-y - .516 + (z - 1.10) * .26) / .230)
    ear = eased((z - 1.208) / .079) * eased((abs(x - .042) - .083) / .092)
    jaw = eased((-y - .720) / .134) * (1 - eased((z - 1.017) / .055))
    ear_side = "L" if x < .042 else "R"
    return {"Torso": 1 - neck, "Neck": neck - head, "Head": head * (1 - ear) * (1 - jaw),
            "Ear" + ear_side: head * ear, "Jaw": head * (1 - ear) * jaw}


def build(source, destination):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.render.fps = 24
    bpy.ops.import_scene.gltf(filepath=str(source), merge_vertices=True)
    model, = (obj for obj in bpy.context.scene.objects if obj.type == "MESH")
    model.name = "Body"
    activate(model)
    model.data.calc_loop_triangles()
    decimate = model.modifiers.new("Sheep triangle budget", "DECIMATE")
    decimate.ratio = TRIANGLE_LIMIT / len(model.data.loop_triangles)
    decimate.use_collapse_triangulate = True
    bpy.ops.object.modifier_apply(modifier=decimate.name)
    for face in model.data.polygons:
        face.use_smooth = True

    xyz = tuple(zip(*(vertex.co for vertex in model.data.vertices), strict=True))
    ground = min(xyz[2])
    center = (-(min(xyz[0]) + max(xyz[0])) / 2, -(min(xyz[1]) + max(xyz[1])) / 2, -ground)
    scale = SHOULDER_HEIGHT / (SOURCE_WITHERS - ground)
    transform = Matrix.Scale(scale, 4) @ Matrix.Translation(center)
    rig, legs = fit_rig(transform)
    groups = {bone.name: model.vertex_groups.new(name=bone.name) for bone in rig.data.bones}
    for vertex in model.data.vertices:
        for name, weight in sheep_weights(*vertex.co).items():
            if weight > 0:
                groups[name].add([vertex.index], weight, "REPLACE")
    model.data.transform(transform)
    model.parent = rig
    model.modifiers.new("Sheep skin", "ARMATURE").object = rig

    clips = animate_sheep(rig, model, legs=legs, scale=.62, neck_pitch=1.58)
    export_rigged(destination, ("Body",))
    scale_authored_animal(destination, model, rig)
    glb, report = verify_glb(destination, TRIANGLE_LIMIT)
    validate_unit(glb, SHEEP_ID, clips, ("Body",), heraldry=False)
    print(f"{SHEEP_ID}: {report['triangles']} triangles, {', '.join(clips)}",
          flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=AUTHORING / "desktop")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    output = args.output.resolve()
    temporary = ROOT / "tmp"
    temporary.mkdir(exist_ok=True)
    with TemporaryDirectory(prefix="authored-sheep-", dir=temporary) as directory:
        stage = Path(directory)
        model = stage / f"{SHEEP_ID}.glb"
        vat = stage / "vat"
        build(RAW, model)
        bake_vat(model, vat, vat)
        destination = output / "vat" / SHEEP_ID
        destination.mkdir(parents=True, exist_ok=True)
        for name in TEXTURE_FILES:
            (vat / SHEEP_ID / name).replace(destination / name)
        model.replace(output / model.name)


if __name__ == "__main__":
    main()
