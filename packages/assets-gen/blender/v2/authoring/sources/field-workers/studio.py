"""Create the independent, editable full-resolution sculpt inspection file."""

from pathlib import Path
import sys, struct, json
import numpy as np
import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from layout import stage as root

out = root / "orchard"
pack = np.load(out / "sculpt.npz")
p = pack["p"]
f = pack["f"]
parts = json.loads((out / "parts.json").read_text())
glb = (out / "linen.glb").read_bytes()
size = struct.unpack_from("<I", glb, 12)[0]
doc = json.loads(glb[20 : 20 + size])
data = glb[28 + size :]


def view(i):
    v = doc["bufferViews"][i]
    return data[v["byteOffset"] : v["byteOffset"] + v["byteLength"]]


(out / "atlas.png").write_bytes(view(doc["images"][0]["bufferView"]))
bpy.ops.wm.read_factory_settings(use_empty=True)
s = bpy.context.scene
s.render.engine = "CYCLES"
s.cycles.samples = 8
s.cycles.use_denoising = True
s.world = bpy.data.worlds.new("Parchment")
s.world.use_nodes = True
s.world.node_tree.nodes.get("Background").inputs[0].default_value = (0.115, 0.107, 0.099, 1)
s.view_settings.view_transform = "AgX"
s.view_settings.look = "AgX - Medium High Contrast"


def light(pos, power, tint, size):
    ob = bpy.data.objects.new("Softbox", bpy.data.lights.new("Light", "AREA"))
    s.collection.objects.link(ob)
    ob.data.energy = power
    ob.data.color = tint
    ob.data.size = size
    ob.location = pos
    ob.rotation_euler = (Vector((0, 0, 0.98)) - ob.location).to_track_quat("-Z", "Y").to_euler()


light((-3, -3, 4), 410, (1, 0.90, 0.76), 3.5)
light((2, -3, 2), 195, (0.84, 0.89, 1.0), 3)
light((2, 2, 4), 590, (1, 0.86, 0.63), 2)
cam = bpy.data.objects.new("Lens", bpy.data.cameras.new("Lens"))
s.collection.objects.link(cam)
cam.location = (1.9, -6, 1.80)
cam.rotation_euler = (Vector((0, 0, 0.873)) - cam.location).to_track_quat("-Z", "Y").to_euler()
cam.data.type = "ORTHO"
cam.data.ortho_scale = 1.98
s.camera = cam
s.render.resolution_x = 1120
s.render.resolution_y = 1450
s.render.resolution_percentage = 100
groups = {}
mats = {}
atlas = bpy.data.images.load(str(out / "atlas.png"))
atlas.pack()
colors = dict(
    skin="C58760",
    face="C58760",
    crop="3c2017",
    helix="c88d73",
    linen="eedebe",
    cuff="ebd9b7",
    olive="746e36",
    indigo="274b91",
    straw="d59633",
    braid="a56225",
    gold="dfa446",
    apron="865439",
    pocket="805034",
    welt="502c1b",
    leather="61351f",
    brass="c38b46",
    breeches="4d3a2d",
    boot="603923",
    sole="321e14",
    ash="995833",
    iron="777d84",
)


def material(m):
    if m in mats:
        return mats[m]
    mat = bpy.data.materials.new(m)
    mat.use_nodes = True
    tree = mat.node_tree
    bs = tree.nodes["Principled BSDF"]
    mat.diffuse_color = tuple((np.array(list(bytes.fromhex(colors[m]))) / 255.0) ** 2.2) + (1.0,)
    bs.inputs["Base Color"].default_value = mat.diffuse_color
    bs.inputs["Roughness"].default_value = 0.72
    if m in ["face", "crop", "helix"]:
        tex = tree.nodes.new("ShaderNodeTexImage")
        tex.image = atlas
        tex.location = (-500, 120)
        tree.links.new(tex.outputs[0], bs.inputs["Base Color"])
    else:
        tex = tree.nodes.new("ShaderNodeTexNoise")
        tex.inputs["Scale"].default_value = 96
        tex.location = (-940, 100)
        ramp = tree.nodes.new("ShaderNodeValToRGB")
        ramp.location = (-600, 120)
        for tab, amount in zip(ramp.color_ramp.elements, [0.67, 1.25]):
            tab.color = tuple(np.array(mat.diffuse_color[:3]) * amount) + (1.0,)
        tree.links.new(tex.outputs[0], ramp.inputs[0])
        tree.links.new(ramp.outputs[0], bs.inputs["Base Color"])
        bump = tree.nodes.new("ShaderNodeBump")
        bump.inputs["Distance"].default_value = 0.0013
        bump.inputs["Strength"].default_value = 0.21
        bump.location = (-280, -150)
        tree.links.new(tex.outputs[0], bump.inputs["Height"])
        tree.links.new(bump.outputs[0], bs.inputs["Normal"])
    if m in ("brass", "iron", "gold"):
        bs.inputs["Roughness"].default_value = 0.35
        bs.inputs["Metallic"].default_value = 0.76
    mats[m] = mat
    return mat


first = tri = 0
for key, m, nv, nf in parts:
    part = p[first : first + nv].copy()
    faces = (f[tri : tri + nf] - first).astype("i")
    first += nv
    tri += nf
    group = (
        "01  Head"
        if key in (0, 3, 7, 9, 16)
        else "02  Straw"
        if key == 24
        else "03  Tools"
        if key >= 371
        else "04  Arms"
        if key in (163, 170, 364, 370)
        else "05  Belt"
        if key in (177, 190, 208, 219, 225)
        else "06  Gait"
        if key == 26 or key >= 239
        else "07  Garment"
    )
    if group not in groups:
        groups[group] = bpy.data.collections.new(group)
        s.collection.children.link(groups[group])
    mesh = bpy.data.meshes.new(m)
    mesh.vertices.add(nv)
    mesh.vertices.foreach_set("co", part.ravel())
    mesh.loops.add(nf * 3)
    mesh.loops.foreach_set("vertex_index", faces.ravel())
    mesh.polygons.add(nf)
    mesh.polygons.foreach_set("loop_start", np.arange(nf, dtype="i") * 3)
    mesh.polygons.foreach_set("use_smooth", np.ones(nf, bool))
    mesh.update(calc_edges=True)
    mesh.materials.append(material(m))
    if m in ["face", "crop", "helix"]:
        x, y, z = part.T
        if m == "face":
            uv = np.stack(((x * 1000 + 96) * 1120 / 192, 1326 + (1700 - z * 1000) * 710 / 276), -1)
        if m == "crop":
            uv = np.stack((1136 + 441 * (np.arctan2(x, -y) / np.pi + 1), 1338 + (1.697 - z) * 1430), -1)
        if m == "helix":
            uv = np.stack((1848 + (y * 1000 + 10) * 4, 1885 + (1553 - z * 1000) * 4), -1)
        uv = uv / 2048.0
        uv[:, 1] = 1 - uv[:, 1]
        layer = mesh.uv_layers.new(name="Character")
        layer.data.foreach_set("uv", uv[faces.ravel()].astype("f").ravel())
    ob = bpy.data.objects.new(m, mesh)
    groups[group].objects.link(ob)
    if key in (364, 370, 371, 372, 373):
        mod = ob.modifiers.new("Edge polish", "SUBSURF")
        mod.levels = 1
        mod.render_levels = 2
s["author_triangles"] = len(f)
s["asset"] = "v2_villager_west_europe_man"
for area in bpy.context.screen.areas:
    if area.type == "VIEW_3D":
        v = area.spaces.active
        v.region_3d.view_distance = 2.9
        v.region_3d.view_location = (0, 0, 0.86)
        v.region_3d.view_rotation = cam.rotation_euler.to_quaternion()
        v.shading.color_type = "MATERIAL"
        v.overlay.show_overlays = False
s.render.filepath = str(out / "Master.png")
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(out / "Orchard.blend"), compress=True)
bpy.ops.render.render(write_still=True)
