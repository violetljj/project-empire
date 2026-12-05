"""Dress the shared male body as an unarmed Khanate medic and bake the six desktop VAT clips."""

import argparse
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import bmesh
import bpy
import numpy as np

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent), str(HERE.parents[1] / "vat")]
from finish import attach_geometry_ao, bake_scene_geometry, pack_png_textures, verify_glb
from single_mesh import combine
from task264_land_output import publish
from task264_medic_gear import gear
from task264_medic_motion import CLIPS, animate
from vat_bake import run as bake_vat
from villagers.body import fit, head_proportions, merge, select
from villagers.build import fit_rig
from villagers.garments import GRIP
from villagers.steppe_infantry import cloth_cell
from villagers.workwear import exposed_skin
from villagers.workwear_maps import CELL, SIZE, cell


ID = "v2_hospitaller_standard_steppe_nomad"
AUTHORING = HERE / "authoring"
SCRATCH = HERE.parents[3] / "tmp/task-264/medic-rework"


def workwear(rig):
    # The occupational saddlebags replace the civilian pouch; no axe or military kit is imported.
    with bpy.data.libraries.load(str(AUTHORING / "desktop/steppe-villager-workwear.blend")) as (library, dst):
        dst.objects = [name for name in library.objects if name.startswith(
            ("Cap ·", "Mantle ·", "Deel ·", "Tunic ·", "Boot ·",
             "Belt · split leather strap", "Belt · forged brass fittings"))]
    for obj in dst.objects:
        bpy.context.scene.collection.objects.link(obj)
        obj.hide_render = obj.hide_viewport = False
        obj.parent = rig
        for modifier in obj.modifiers:
            if modifier.type == "ARMATURE":
                modifier.object = rig
        # Spend the infantry triangle budget on the hands and the medical kit,
        # rather than on the interior folds of the boots and the civilian belt.
        if obj.name.startswith(("Boot ·", "Belt · split leather strap")):
            select(obj)
            lod = obj.modifiers.new("RTS leather folds", "DECIMATE")
            lod.ratio = .72
            bpy.ops.object.modifier_move_to_index(modifier=lod.name, index=0)
            bpy.ops.object.modifier_apply(modifier=lod.name)

    # Dye just the coat and sleeve panels. Keep the authored weave, seams, roughness and lining.
    cloth = [obj for obj in dst.objects if obj.name.startswith(("Deel · gathered", "Tunic · wool"))]
    shader = cloth[0].data.materials[0].node_tree.nodes["Principled BSDF"]
    node = shader.inputs["Base Color"].links[0].from_node
    pigment = np.empty((SIZE, SIZE, 4), dtype=np.float32)
    node.image.pixels.foreach_get(pigment.ravel())
    for panel in {cloth_cell(obj) for obj in cloth}:
        x, y = cell(panel)
        region = pigment[y:y+CELL, x:x+CELL, :3]
        region[:] = np.clip(region * (1.55, 1.03, .55), 0, 1)
    dye = bpy.data.images.new("Medic ochre wool", SIZE, SIZE, alpha=False)
    dye.colorspace_settings.name = node.image.colorspace_settings.name
    dye.pixels.foreach_set(pigment.ravel())
    dye.pack()
    node.image = dye
    return dst.objects


def dress(rig, base, *, identity=ID, steppe=True, wardrobe=workwear, equipment=gear):
    # Retain the original weighted head, forearms and hands inside the fitted wardrobe.
    for vertex in base.data.vertices:
        vertex.co = head_proportions(vertex.co)
    base.data.update()
    skin = exposed_skin(base, steppe=steppe)
    for obj in tuple(bpy.context.scene.objects):
        if obj not in (rig, skin):
            bpy.data.objects.remove(obj, do_unlink=True)
    clothing = wardrobe(rig)
    body = merge([*equipment(rig), *clothing, skin])
    body.name = identity
    body.parent = rig
    if not any(modifier.type == "ARMATURE" for modifier in body.modifiers):
        body.modifiers.new("Shared human skin", "ARMATURE").object = rig
    mesh = bmesh.new()
    mesh.from_mesh(body.data)
    bmesh.ops.triangulate(mesh, faces=[f for f in mesh.faces if len(f.verts) > 3])
    mesh.to_mesh(body.data)
    mesh.free()
    body.data.update()
    return body


def build_medic(output_dir: Path, *, identity, scratch, dress_body, animate_body, threads):
    output_dir = Path(output_dir).resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    scratch.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=str(AUTHORING / "human-base-male.blend"), load_ui=False)
    scene = bpy.context.scene
    scene.render.threads_mode = "FIXED"
    scene.render.threads = threads
    rig = bpy.data.objects["Human base rig"]
    rig.animation_data_clear()
    for action in list(bpy.data.actions):
        bpy.data.actions.remove(action)
    rig.data.pose_position = "REST"
    rig["right_grip_point"] = tuple(fit(GRIP))
    body = dress_body(rig, bpy.data.objects["Human base surface"])
    fit_rig(body, rig)
    with TemporaryDirectory(dir=scratch) as work:
        stage = Path(work)
        mask = stage / "medic-ao.png"
        bake_scene_geometry(body, mask, resolution=512, ao_strength=.65)
        attach_geometry_ao(body, mask)
        for mat in body.data.materials:
            mat.use_backface_culling = True
        rig.data.pose_position = "POSE"
        animate_body(rig, body)
        select(body, rig)
        pack_png_textures(768)
        raw = stage / (identity + "-raw.glb")
        bpy.ops.export_scene.gltf(filepath=str(raw), export_format="GLB", use_selection=True,
                                  export_vertex_color="NONE", export_tangents=True, export_yup=True,
                                  export_skins=True, export_force_sampling=True, export_animation_mode="ACTIONS")
        packed = stage / (identity + ".glb")
        report = combine(raw, packed, density=.8)
        doc, counts = verify_glb(packed, 6000)
        primitive, = doc["meshes"][0]["primitives"]
        if ({a["name"] for a in doc["animations"]} != set(CLIPS) or counts["uvSets"] != 2
                or report["teamTriangles"] == 0 or primitive["extras"].get("empireTeamColorAttribute") != "COLOR_0.r"):
            raise ValueError(f"{identity}: six clips, double UV or packed team colour lost")
        baked = stage / "vat" / identity
        bake_vat(packed, baked, 30, False)
        publish(packed, baked, output_dir)
        print(f"{identity}: {counts}, team triangles={report['teamTriangles']}", flush=True)
    return output_dir / (identity + ".glb")


def build(output_dir: Path, *, threads=2):
    return build_medic(output_dir, identity=ID, scratch=SCRATCH, dress_body=dress, animate_body=animate, threads=threads)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=AUTHORING / "desktop")
    parser.add_argument("--threads", type=int, default=2)
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    build(args.output, threads=args.threads)
