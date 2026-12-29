"""Fit the image-to-3D ewe to the sheep rig and publish its desktop GLB and VAT."""

import argparse
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

import bmesh
import bpy
from mathutils import Matrix, Vector

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(HERE), str(HERE.parent)]

from animal_scale import scale_authored_animal
from animal_surface import weld_skin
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
    # Carry the base of the neck down through the brisket. Ending its
    # influence wherever the first leg weight appears pinches the whole
    # ring in two when grazing, even for a leg weight as low as 0.01.
    neck = eased((-y - .252 + (z - .72) * .28) / .262) * eased((z - .51) / .28)
    if z < .65:
        leg = ("Fore" if y < .12 else "Hind") + side
        _, hip, _, _, knee_z, ankle, _ = SOURCE_LEGS[leg]
        join = eased((z - .32) / .22)
        thigh = (1 - eased((abs(y - hip) - .10) / .18)) * eased((abs(x) - .012) / .055)
        strength = (1 - join + join * thigh) * (1 - eased((z - .44) / .21))
        if strength > 0:
            hoof = 1 - eased((z - .022) / .15)
            shin = 1 - eased((z - knee_z + .075) / .15)
            trunk = (1 - strength) * (1 - tail)
            return {"Torso": trunk * (1 - neck), "Neck": trunk * neck, "Tail": (1 - strength) * tail,
                    leg: strength * (1 - shin),
                    leg + "Shin": strength * shin * (1 - hoof), leg + "Hoof": strength * shin * hoof}

    if tail > 0:
        return {"Torso": 1 - tail, "Tail": tail}
    head = neck * eased((-y - .516 + (z - 1.10) * .26) / .230)
    ear = eased((z - 1.208) / .079) * eased((abs(x - .042) - .083) / .092)
    jaw = eased((-y - .720) / .134) * (1 - eased((z - 1.017) / .055))
    ear_side = "L" if x < .042 else "R"
    return {"Torso": 1 - neck, "Neck": neck - head, "Head": head * (1 - ear) * (1 - jaw),
            "Ear" + ear_side: head * ear, "Jaw": head * (1 - ear) * jaw}


# Reserve small rings where a silhouette matters. The broad woolly body
# needs fewer triangles than the nose, four cloven feet and two cupped ears.
RIM_EDGES = 60


def rim_edges(skin):
    ears = [[], []]
    lips, toes = [], []
    for edge in skin.edges:
        a, b = edge.verts
        x, y, z = (a.co + b.co) * .5
        across = .964 * (x - .042) + .266 * (y + .64)
        facing = .266 * (x - .042) - .964 * (y + .64)
        curve = 1. - a.normal.dot(b.normal)
        score = edge.calc_length() * (.3 + curve)
        item = (score, edge.index, edge)
        if z > 1.17 and abs(across) > .081 and -.046 < facing < .119:
            ears[int(across > 0)].append(item)
        elif facing > .18 and z > .96:
            lips.append(item)
        elif z < .105:
            toes.append(item)

    def best(items, count):
        return [e for _, _, e in sorted(items, reverse=True)[:count]]

    chosen = best(ears[0], 18) + best(ears[1], 18) + best(lips, 12)
    return chosen + best(toes, RIM_EDGES - len(chosen))


def round_fleece(mesh):
    """Round off angular tips without adding to the animal's draw budget."""
    skin = bmesh.new()
    try:
        skin.from_mesh(mesh)
        skin.normal_update()
        skin.edges.index_update()
        # A cut in one shared edge costs two triangles on a closed skin.
        bmesh.ops.subdivide_edges(skin, edges=rim_edges(skin), cuts=1,
                                  smooth=.51, use_grid_fill=True)
        bmesh.ops.triangulate(skin, faces=[face for face in skin.faces if len(face.verts) > 3])
        bmesh.ops.smooth_vert(skin, verts=list(skin.verts), factor=.18,
                              use_axis_x=True, use_axis_y=True, use_axis_z=True)
        for v in skin.verts:
            x, y, z = v.co
            across = .964 * (x - .042) + .266 * (y + .64)
            facing = .266 * (x - .042) - .964 * (y + .64)
            # A shallow concha and tapered pinna, not a flat tab. Shape
            # both sides in the head's own oblique frame.
            rim = eased((z - 1.152) / .077) * eased((abs(across) - .085) / .087)
            if -.046 < facing < .119 and rim:
                side = 1. if across > 0. else -1.
                tip = eased((abs(across) - .144) / .075)
                length = side * (.018 + .029 * tip)
                curl = (.034 - facing) * (.27 + .44 * tip)
                lift = (.008 - .016 * side - .034 * tip
                        + (1.286 - z) * (.09 + .64 * tip))
                v.co += rim * Vector((.964 * length + .266 * curl,
                                      .266 * length - .964 * curl, lift))
        skin.normal_update()
        skin.to_mesh(mesh)
    finally:
        skin.free()
    mesh.update()


def bind_fleece(mesh, groups):
    """Soften pinches between the moving shoulders and the still ribcage."""
    weights = [sheep_weights(*v.co) for v in mesh.vertices]
    near = [[] for _ in mesh.vertices]
    for edge in mesh.edges:
        a, b = edge.vertices
        near[a].append(b)
        near[b].append(a)
    for v, adjacent in zip(mesh.vertices, near, strict=True):
        own = weights[v.index]
        blend = dict(own)
        if .14 < v.co.z < .94:
            # Diffuse only along the surface, never across adjacent legs.
            for i in adjacent:
                for name, w in weights[i].items():
                    blend[name] = blend.get(name, 0.) + .92 * w / len(adjacent)
        active = sorted(blend.items(), key=lambda kv: -kv[1])[:4]
        total = sum(w for _, w in active)
        for name, w in active:
            if w > 0.:
                groups[name].add([v.index], w / total, "REPLACE")


def build(source, destination):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.render.fps = 24
    bpy.ops.import_scene.gltf(filepath=str(source), merge_vertices=True)
    model, = (obj for obj in bpy.context.scene.objects if obj.type == "MESH")
    model.name = "Body"
    activate(model)
    weld_skin(model.data)
    model.data.calc_loop_triangles()
    decimate = model.modifiers.new("Sheep triangle budget", "DECIMATE")
    decimate.ratio = (TRIANGLE_LIMIT - 2 * RIM_EDGES) / len(model.data.loop_triangles)
    decimate.use_collapse_triangulate = True
    bpy.ops.object.modifier_apply(modifier=decimate.name)
    round_fleece(model.data)
    for face in model.data.polygons:
        face.use_smooth = True

    xyz = tuple(zip(*(vertex.co for vertex in model.data.vertices), strict=True))
    ground = min(xyz[2])
    center = (-(min(xyz[0]) + max(xyz[0])) / 2, -(min(xyz[1]) + max(xyz[1])) / 2, -ground)
    scale = SHOULDER_HEIGHT / (SOURCE_WITHERS - ground)
    transform = Matrix.Scale(scale, 4) @ Matrix.Translation(center)
    rig, legs = fit_rig(transform)
    groups = {bone.name: model.vertex_groups.new(name=bone.name) for bone in rig.data.bones}
    bind_fleece(model.data, groups)
    model.data.transform(transform)
    model.parent = rig
    model.modifiers.new("Sheep skin", "ARMATURE").object = rig

    clips = animate_sheep(rig, model, legs=legs, scale=.62, neck_pitch=1.58)
    export_rigged(destination, ("Body",))
    scale_authored_animal(destination, model, rig)
    # The material is authored against the final tangent basis. Build it
    # once, before the VAT writer fingerprints the packed file.
    subprocess.run([shutil.which("python") or "python", "-B", str(RAW.with_name("fleece.py")),
                    str(destination)], check=True)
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
