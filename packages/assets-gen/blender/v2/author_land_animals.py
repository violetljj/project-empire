"""Publish the reviewed sheep and fit and bake the other desktop animal meshes."""

import argparse
from importlib import import_module
from math import tau
from pathlib import Path
import shutil
import sys

import bpy
from mathutils import Matrix, Vector


sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path[:0] = [str(HERE), str(HERE.parent)]

from animal_predators import PROFILES as PREDATORS
from animal_scale import scale_authored_animal
from animal_surface import settle_skin, weld_skin
from author_sheep import SHEEP_ID
from author_wild_horse import HORSE_IDS, build_wild_horses
from finish import verify_glb
from land_animal_motion import graze_motion, rest_motion, walk_motion
from mesh import UV_SURFACE, activate
from sheep_motion import clear_pose
from task285_map import ANIMALS as MAP_ANIMALS, build as build_map_animal
from units_build import TEXTURE_FILES, bake_vat, export_rigged, validate_unit


ANIMALS = ("v2_ox", "v2_deer", "v2_camel", SHEEP_ID, *(f"v2_{key}" for key in PREDATORS), *HORSE_IDS, *MAP_ANIMALS)
AUTHORING = HERE / "authoring"


def import_body(source, profile):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.render.fps = 24
    bpy.ops.import_scene.gltf(filepath=str(source), merge_vertices=True)
    body, = (obj for obj in bpy.context.scene.objects if obj.type == "MESH")
    orientation = Matrix.Rotation(profile.SOURCE_YAW, 4, "Z") @ body.matrix_world
    body.parent = None
    body.matrix_world = Matrix.Identity(4)
    body.data.transform(orientation)
    body.name = "Body"
    activate(body)
    body.data.calc_loop_triangles()
    reducing = len(body.data.loop_triangles) > profile.TRIANGLE_LIMIT
    if reducing:
        weld_skin(body.data)
        body.data.calc_loop_triangles()
    reduce = body.modifiers.new("Desktop triangle budget", "DECIMATE")
    reduce.ratio = min(1.0, profile.TRIANGLE_LIMIT / len(body.data.loop_triangles))
    reduce.use_collapse_triangulate = True
    bpy.ops.object.modifier_apply(modifier=reduce.name)
    if reducing:
        settle_skin(body.data)
    for face in body.data.polygons:
        face.use_smooth = True
    body.data.uv_layers[0].name = UV_SURFACE
    return body


def bind(body, identity, profile):
    x, y, z = tuple(zip(*(vertex.co for vertex in body.data.vertices), strict=True))
    ground = min(z)
    shift = Vector((-(min(x) + max(x)) / 2, -(min(y) + max(y)) / 2, -ground))
    scale = profile.SHOULDER_HEIGHT / (profile.SOURCE_WITHERS - ground)
    transform = Matrix.Scale(scale, 4) @ Matrix.Translation(shift)
    rig = bpy.data.objects.new("Animal rig", bpy.data.armatures.new("Animal skeleton"))
    bpy.context.collection.objects.link(rig)
    activate(rig)
    bpy.ops.object.mode_set(mode="EDIT")
    bones = rig.data.edit_bones

    def add(name, pivot, parent):
        bone = bones.new(name)
        bone.head = transform @ Vector(pivot)
        bone.tail = bone.head + Vector((0, .025, 0))
        if parent:
            bone.parent = bones[parent]
        return bone.head.copy()

    for name, (pivot, parent) in profile.BONES.items():
        add(name, pivot, parent)
    legs = {}
    for name, (side, hip, hip_z, knee, knee_z, ankle, ankle_z) in profile.LEGS.items():
        upper = add(name, (side, hip, hip_z), "Torso")
        shin = add(name + "Shin", (side, knee, knee_z), name)
        hoof = add(name + "Hoof", (side, ankle, ankle_z), name + "Shin")
        legs[name] = (upper.x, upper.y, upper.z, shin.y, shin.z, hoof.y, hoof.z)
    bpy.ops.object.mode_set(mode="OBJECT")

    groups = {bone.name: body.vertex_groups.new(name=bone.name) for bone in rig.data.bones}
    soles = {leg + "Hoof": [] for leg in legs}
    for vertex in body.data.vertices:
        weights = {name: value for name, value in profile.weights(*vertex.co).items() if value > 1e-6}
        total = sum(weights.values())
        if len(weights) > 4 or abs(total - 1) > 1e-3:
            raise ValueError(f"{identity}: vertex {vertex.index} has invalid skin weights {weights}")
        for name, value in weights.items():
            groups[name].add([vertex.index], value / total, "REPLACE")
            if name in soles and value > .5:
                soles[name].append(vertex.index)
    body.data.transform(transform)
    if any(not indices for indices in soles.values()):
        raise ValueError(f"{identity}: every foot needs bound sole vertices")
    # Sample only the low side of each actual hoof so a dipped muzzle cannot lift the body.
    support = []
    heights = {}
    for foot, indices in soles.items():
        low = min(body.data.vertices[index].co.z for index in indices)
        heights[foot.removesuffix("Hoof")] = low
        support.extend(index for index in indices if body.data.vertices[index].co.z < low + .009)
    body.parent = rig
    body.modifiers.new("Animal skin", "ARMATURE").object = rig
    return rig, legs, support, heights


def animate(rig, body, legs, support, heights, identity, profile, predator):
    scene = bpy.context.scene
    pose = rig.pose.bones
    for bone in pose:
        bone.rotation_mode = "XYZ"
    rig.animation_data_create()
    idle = getattr(profile, "idle", None)
    walk = getattr(profile, "walk", walk_motion)
    graze = getattr(profile, "graze", None)
    clips = profile.clips if predator else {"idle": 60, "walk": profile.WALK_FRAMES, "gather": 88}
    for name, length in clips.items():
        action = bpy.data.actions.new(name)
        action.use_fake_user = True
        rig.animation_data.action = action
        correction = 0.
        for sample in range(length + 1):
            t = sample / length
            clear_pose(pose)
            if predator:
                profile.animate(pose, name, t, legs, heights)
            elif name == "idle":
                if idle:
                    idle(pose, t, legs, profile.WALK_SCALE)
                else:
                    rest_motion(pose, tau * t)
            elif name == "walk":
                walk(pose, t, legs, profile.WALK_SCALE)
            elif graze:
                graze(pose, t, legs, profile.WALK_SCALE)
            else:
                graze_motion(pose, t, profile.NECK_PITCH)
            bpy.context.view_layer.update()
            mesh = body.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
            low = (min(vertex.co.z for vertex in mesh.vertices) if name == "death"
                   else min(mesh.vertices[index].co.z for index in support))
            pose["Torso"].location.z -= low
            correction = max(correction, abs(low))
            frame = sample + 1
            for bone in pose:
                bone.keyframe_insert("rotation_euler", frame=frame, group=bone.name)
                bone.keyframe_insert("location", frame=frame, group=bone.name)
            pose["Torso"].keyframe_insert("scale", frame=frame, group="Torso")
        print(f"{identity} {name}: largest floor adjustment {correction * 1000:.1f} mm", flush=True)
    rig.animation_data.action = None
    clear_pose(pose)
    scene.frame_set(1)
    return tuple(clips)


def publish_reviewed_sheep(output, model_only):
    reviewed = AUTHORING / "desktop"
    files = [Path(f"{SHEEP_ID}.glb")]
    if not model_only:
        files.extend(Path("vat") / SHEEP_ID / name for name in TEXTURE_FILES)
    for file in files:
        source = reviewed / file
        if not source.is_file():
            raise FileNotFoundError(f"Missing reviewed sheep asset: {source}")
        if reviewed.resolve() != output.resolve():
            target = output / file
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
    print(f"[blender-gen] {SHEEP_ID}: using the reviewed GLB and its matching VAT", flush=True)


def build(identity, sources, output, archive, model_only):
    if identity in MAP_ANIMALS:
        build_map_animal(identity,output,model_only)
        return
    if identity == SHEEP_ID:
        publish_reviewed_sheep(output, model_only)
        return
    animal = identity.removeprefix("v2_")
    predator = animal in PREDATORS
    profile = PREDATORS[animal] if predator else import_module(f"animal_{animal}")
    body = import_body(sources / animal / "raw.glb", profile)
    rig, legs, support, heights = bind(body, identity, profile)
    clips = animate(rig, body, legs, support, heights, identity, profile, predator)
    destination = output / f"{identity}.glb"
    export_rigged(destination, ("Body",), texture_size=2048)
    scale_authored_animal(destination, body, rig)
    glb, report = verify_glb(destination, profile.TRIANGLE_LIMIT)
    validate_unit(glb, identity, clips, ("Body",), heraldry=False)
    print(f"[blender-gen] {identity}: {report['triangles']} tris, {report['uvSets']} UV, {', '.join(clips)}", flush=True)
    if not model_only:
        bake_vat(destination, archive=archive, desktop=output / "vat")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=AUTHORING / "desktop")
    parser.add_argument("--sources", type=Path, default=AUTHORING / "sources")
    parser.add_argument("--archive", type=Path, default=ROOT / "tmp/blackwood-animal-vat")
    parser.add_argument("--model-only", action="store_true")
    parser.add_argument("ids", choices=ANIMALS, nargs="+")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    args.output.mkdir(parents=True, exist_ok=True)
    for identity in args.ids:
        if identity not in HORSE_IDS:
            build(identity, args.sources, args.output, args.archive, args.model_only)
    horses = [identity for identity in args.ids if identity in HORSE_IDS]
    if horses:
        build_wild_horses(AUTHORING / "horse-base.blend", args.output, args.archive, args.model_only, horses)


if __name__ == "__main__":
    main()
