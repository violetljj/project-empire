"""Generate desktop villagers on the shared torso, hand and face rig."""

import argparse
from importlib import import_module
import json
import os
from shutil import copy2
from pathlib import Path
import struct
import sys
from tempfile import TemporaryDirectory

import bmesh
import bpy
from mathutils import Matrix, Vector


HERE = Path(__file__).resolve().parent
V2 = HERE.parent
ROOT = HERE.parents[4]
sys.dont_write_bytecode = True
sys.path[:0] = [str(V2), str(V2.parent), str(V2.parent.parent / "vat")]

from finish import pack_png_textures, verify_glb
from heraldry import TEAM_MATERIAL
from single_mesh import PILOT_IDS
from task269_atlases import combine_army_atlases
from task269_sources import CORE_BUILDERS
from units_build import bake_vat
from villagers.body import GAME_SCALE, fit, select
from villagers.garments import AXE_LENGTH, GRIP
from villagers.motion import CLIPS, MOTION_FPS, _read_clips, retarget_villager
from villagers import spearman, workwear


UNITS = {f"v2_{role}_{style}": style
         for style in ("west_europe", "steppe_nomad")
         for role in ("villager", "spearman", "shield_swordsman", "archer")}
MOUNTED = {"v2_knight_west_europe": "west_europe", "v2_steppe_mangudai_steppe_nomad": "steppe_nomad"}
UNITS.update(MOUNTED)
MOTION_SOURCES = ROOT / "packages/client/public/assets/models/v2"
AUTHORING = V2 / "authoring"


def fit_rig(body, rig):
    select(rig)
    bpy.ops.object.mode_set(mode="EDIT")
    tool = rig.data.edit_bones.new("WorkTool")
    tool.head = fit(GRIP)
    tool.tail = fit(GRIP + Vector((0, 0, .053)))
    tool.parent = rig.data.edit_bones["Hand.R"]
    bpy.ops.object.mode_set(mode="OBJECT")
    ground = min(vertex.co.z for vertex in body.data.vertices)
    sole = [vertex.co for vertex in body.data.vertices if vertex.co.z <= ground + .012]
    across, forward = (-(min(point[i] for point in sole) + max(point[i] for point in sole)) / 2
                       for i in (0, 1))
    transform = Matrix.Scale(GAME_SCALE, 4) @ Matrix.Translation((across, forward, -ground))
    for obj in (body, rig):
        obj.data.transform(transform)
    for contact in ("bow_grip_point","bow_draw_point","right_grip_point","left_grip_point"):
        if contact in rig:
            rig[contact] = tuple(transform @ Vector(rig[contact]))


def annotate_regions(path, team_region):
    raw = path.read_bytes()
    size = struct.unpack_from("<I", raw, 12)[0]
    document = json.loads(raw[20:20 + size])
    for mesh in document["meshes"]:
        for primitive in mesh["primitives"]:
            material = document["materials"][primitive["material"]]["name"]
            if material == TEAM_MATERIAL:
                region = team_region
            elif material.startswith("MAT_HERALDRY_"):
                region = "HeraldryDecals"
            else:
                region = "Clothing" if material.endswith("_equipment") else "Skin"
            primitive.setdefault("extras", {})["empireRegion"] = region
    packed = json.dumps(document, separators=(",", ":")).encode("utf-8")
    packed += b" " * (-len(packed) % 4)
    binary = raw[20 + size:]
    header = struct.pack("<4sIIII", b"glTF", 2, 20 + len(packed) + len(binary), len(packed), 0x4E4F534A)
    path.write_bytes(header + packed + binary)


def verify(path, identity, clips, team_region):
    annotate_regions(path, team_region)
    glb, report = verify_glb(path, 6000)
    if {clip["name"] for clip in glb.get("animations", [])} != set(clips):
        raise ValueError(f"{identity}: expected the established clips {clips}")
    if len(glb["meshes"]) != 1:
        raise ValueError(f"{identity}: the VAT body and shoulder must share one render mesh")
    team = []
    for primitive in glb["meshes"][0]["primitives"]:
        attrs = primitive["attributes"]
        if any(key.startswith("COLOR_") for key in attrs) or not {"JOINTS_0", "WEIGHTS_0"} <= attrs.keys():
            raise ValueError(f"{identity}: convert pigment to textures and keep skin weights")
        if glb["materials"][primitive["material"]]["name"] == TEAM_MATERIAL:
            team.append(primitive["extras"]["empireRegion"])
    if team != [team_region]:
        raise ValueError(f"{identity}: expected one independent {team_region} team primitive")
    return report


def mark_aegis_grips(rig, identity):
    from villagers.aegis_infantry_gear import palm

    rig["right_grip_point"] = tuple(palm("R"))
    if identity.startswith("v2_shield_"):
        rig["left_grip_point"] = tuple(palm("L"))


def build(identity, destination, motion_sources, scratch):
    if identity in MOUNTED:
        from villagers import mounted_workwear
        mounted_workwear.build(identity, destination, motion_sources, scratch)
        return
    soldier = not identity.startswith("v2_villager_")
    names = spearman.CLIPS if soldier else CLIPS
    steppe = UNITS[identity] == "steppe_nomad"
    if not soldier:
        team_region = "ShoulderCloth"
    elif steppe:
        team_region = "CoatBinding"
    elif identity.startswith("v2_shield_"):
        team_region = "ShieldFace"
    else:
        team_region = "Surcoat"
    bpy.ops.wm.open_mainfile(filepath=str(AUTHORING / "human-base-male.blend"))
    scene = bpy.context.scene
    scene.render.threads_mode = "FIXED"
    scene.render.threads = 2
    scene.render.fps = MOTION_FPS
    body = bpy.data.objects["Human base surface"]
    rig = bpy.data.objects["Human base rig"]
    rig.animation_data_clear()
    for action in list(bpy.data.actions):
        bpy.data.actions.remove(action)
    motions = motion_sources / f"{identity}.glb"
    clips = _read_clips(motions, scene, names=names, feet_only=soldier)
    scene.frame_set(1)
    if soldier and not steppe and not identity.startswith("v2_archer_"):
        mark_aegis_grips(rig,identity)
    if soldier and steppe:
        from villagers import steppe_infantry
        joined = steppe_infantry.dress(body, rig, identity, scratch)
    elif soldier:
        from villagers import aegis_infantry
        joined = aegis_infantry.dress(body, rig, identity, scratch)
    else:
        joined = workwear.dress(body, rig, scratch / workwear.LIBRARIES[identity], steppe=steppe)
    joined.name = identity
    mesh = bmesh.new()
    mesh.from_mesh(joined.data)
    bmesh.ops.triangulate(mesh, faces=[face for face in mesh.faces if len(face.verts) > 3])
    mesh.to_mesh(joined.data)
    mesh.free()
    joined.data.update()
    joined.parent = rig
    if not any(modifier.type == "ARMATURE" for modifier in joined.modifiers):
        joined.modifiers.new("Villager skin", "ARMATURE").object = rig
    fit_rig(joined, rig)
    retarget_villager(rig, joined, motions, clips=clips, names=names, feet_only=soldier)
    scene.frame_set(1)
    scene.render.engine = "BLENDER_WORKBENCH"
    select(joined, rig)
    pack_png_textures(1024)
    bpy.ops.export_scene.gltf(filepath=str(destination), export_format="GLB", use_selection=True,
                              export_vertex_color="NONE", export_tangents=True, export_yup=True,
                              export_skins=True, export_force_sampling=True, export_animation_mode="ACTIONS")
    report = verify(destination, identity, names, team_region)
    if not soldier:
        report["axeHandleMeters"] = AXE_LENGTH
    print("[blender-gen] " + json.dumps(report), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=AUTHORING / "desktop")
    parser.add_argument("--motion-sources", type=Path, default=MOTION_SOURCES)
    parser.add_argument("--archive", type=Path, default=ROOT / "tmp/blackwood-unit-vat")
    parser.add_argument("--desktop-vat", type=Path)
    parser.add_argument("ids", choices=tuple(UNITS), nargs="+")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    output = args.output.resolve()
    motion_sources = args.motion_sources.resolve()
    # buildVerticalSlice passes its configured browser asset root as the donor directory.
    asset_root = os.environ.get("EMPIRE_ASSET_ROOT")
    desktop_sources = (Path(asset_root) / "models/v2").resolve() if asset_root else MOTION_SOURCES
    desktop_vat = args.desktop_vat.resolve() if args.desktop_vat else output / "vat"
    output.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="villager-build-", dir=output.parent) as directory:
        stage = Path(directory)
        for identity in args.ids:
            path = stage / f"{identity}.glb"
            default_motions = motion_sources in (MOTION_SOURCES, desktop_sources)
            library = workwear.LIBRARIES.get(identity)
            if default_motions and library:
                from task269_b3 import build_packed
                build_packed(identity, stage, threads=2)
                bake_vat(path, args.archive.resolve(), desktop_vat)
                path.replace(output / path.name)
                # This pass retains the released clothing library rather than re-authoring it.
                source = AUTHORING / "desktop" / library
                if source.resolve() != (output / library).resolve():
                    copy2(source, output / library)
                continue
            if identity in CORE_BUILDERS and default_motions:
                # The desktop rebuild uses the polished army rig and its archived actions.
                # Keep the original retargeting path for callers supplying custom action donors.
                raw = import_module(CORE_BUILDERS[identity]).build(stage / "source", threads=2)
                raw.replace(path)
            else:
                build(identity, path, motion_sources, stage)
            if identity in PILOT_IDS:
                report = combine_army_atlases(identity, path, path)
                print("[vat-atlas] " + json.dumps({"id": identity, **report}), flush=True)
            bake_vat(path, args.archive.resolve(), desktop_vat)
            path.replace(output / path.name)
            if library := workwear.LIBRARIES.get(identity):
                (stage / library).replace(output / library)


if __name__ == "__main__":
    main()
