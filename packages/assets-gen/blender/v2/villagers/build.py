"""Generate desktop villagers on the shared torso, hand and face rig."""

import argparse
import json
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
sys.path[:0] = [str(V2), str(V2.parent)]

from finish import pack_png_textures, verify_glb
from heraldry import TEAM_MATERIAL
from units_build import bake_vat
from villagers.body import (
    GAME_SCALE, SCALE, adapt_boots, body_subset, body_tags, cloth_turnbacks, fit, head_proportions,
    merge, select, shell, soften_skin,
)
from villagers.cowl import hood, shoulder_cloth
from villagers.garments import AXE_LENGTH, GRIP, apron, fitted_kit, tunic_panels
from villagers.motion import CLIPS, MOTION_FPS, _read_clips, retarget_villager
from villagers import spearman, workwear
from villagers.textiles import assign_atlas, bake_joined, make_atlas


UNITS = {f"v2_villager_{style}": style for style in ("west_europe", "steppe_nomad")}
UNITS[spearman.ID] = spearman.WEST
MOTION_SOURCES = ROOT / "packages/client/public/assets/models/v2"
AUTHORING = V2 / "authoring"


def clothing(parts, identity, scratch, *, mesh_occlusion=True):
    material, cells = make_atlas(identity, {tag for _, tags, _, _ in parts for tag in tags})
    for obj, tags, kind, charts in parts:
        assign_atlas(obj, tags, charts, kind, cells, [vertex.co / SCALE for vertex in obj.data.vertices])
    result = merge([obj for obj, _, _, _ in parts])
    if mesh_occlusion:
        bake_joined(result, material, scratch / "outfit-occlusion.png")
    else:
        # The VAT vertex layout binds only Surface UVs. The material has its own AO on that layout.
        result.data.materials.append(material)
    return result


def shoulders(body, identity, steppe):
    xyz, faces, tags, charts = shoulder_cloth(steppe)
    neutral, dyed = [], []
    for face, tag, uv in zip(faces, tags, charts, strict=True):
        (dyed if tag == "team" else neutral).append((face, tag, uv))
    vertices = [fit(point) for point in xyz]
    fixed_faces, fixed_tags, fixed_uv = zip(*neutral, strict=True)
    team_faces, team_tags, team_uv = zip(*dyed, strict=True)
    shawl = shell("Turned team edge on the shoulder cloth", vertices, team_faces, body=body)
    swatch, cells = make_atlas(identity, team_tags, team=True)
    shawl.data.materials.append(swatch)
    assign_atlas(shawl, team_tags, team_uv, "", cells)
    collar = shell("Folded shoulder cloth and collar", vertices, fixed_faces, body=body)
    return (collar, fixed_tags, "cowl", fixed_uv), shawl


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


def existing_costume(body, identity, scratch, soldier):
    steppe = UNITS[identity] == "steppe_nomad"
    tunic = "steppe_tunic" if steppe else "tunic"
    adapt_boots(body)
    for vertex in body.data.vertices:
        vertex.co = head_proportions(vertex.co)
    body.data.update()
    tags = list(body_tags(body, tunic))
    if soldier:
        tags = spearman.uniform_tags(tags)
    skin = body_subset(body, tags, skin=True)
    soften_skin(skin)
    outfit = body_subset(body, tags, skin=False)
    base_outfit = (outfit,[tag for tag in tags if tag is not None],"sleeve",None)
    if soldier:
        trims, tabard, badge = spearman.coat_panels(body,identity,scratch)
        textiles = [base_outfit,trims,spearman.kettle_hat(),spearman.waist_kit(body),spearman.spear(),
                    *cloth_turnbacks(body,"mail")]
        painted = [skin,tabard,badge]
    else:
        xyz, surfaces, hood_tags, chart = hood(steppe)
        hat = shell("Open draped work hood", [head_proportions(fit(point)) for point in xyz], surfaces, bone="Head")
        collar, shawl = shoulders(body, identity, steppe)
        textiles = [*tunic_panels(body, steppe, tunic), apron(body, steppe), fitted_kit(steppe),
                    (hat, hood_tags, "hood", chart), collar, base_outfit, *cloth_turnbacks(body, tunic)]
        painted = [skin,shawl]
    bpy.data.objects.remove(body, do_unlink=True)
    fitted = clothing(textiles, identity, scratch, mesh_occlusion=not soldier)
    return merge([*painted,fitted])


def build(identity, destination, motion_sources, scratch):
    soldier = identity == spearman.ID
    names = spearman.CLIPS if soldier else CLIPS
    team_region = "Surcoat" if soldier else "ShoulderCloth"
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
    if identity == workwear.IDENTITY:
        joined = workwear.dress(body, rig, scratch / workwear.LIBRARY)
    else:
        joined = existing_costume(body, identity, scratch, soldier)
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
    desktop_vat = args.desktop_vat.resolve() if args.desktop_vat else output / "vat"
    output.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="villager-build-", dir=output.parent) as directory:
        stage = Path(directory)
        for identity in args.ids:
            path = stage / f"{identity}.glb"
            build(identity, path, args.motion_sources.resolve(), stage)
            bake_vat(path, args.archive.resolve(), desktop_vat)
            path.replace(output / path.name)
            if identity == workwear.IDENTITY:
                (stage / workwear.LIBRARY).replace(output / workwear.LIBRARY)


if __name__ == "__main__":
    main()
