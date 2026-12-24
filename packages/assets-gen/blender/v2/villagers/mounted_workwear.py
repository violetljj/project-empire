"""Seat the authored human on the authored horse and export their shared VAT mesh."""

from math import radians, sqrt
from pathlib import Path
import json
import struct

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

from finish import glb_document, pack_png_textures, verify_glb
from heraldry import TEAM_MATERIAL
from mesh import UV_SURFACE, activate
from units_motion import animate
from units_surface import atlas_texture
from villagers.body import GAME_SCALE, body_subset, head_proportions, merge, soften_skin
from villagers.mounted_workwear_motion import fit_bow_draw
from villagers.mounted_workwear_tack import fit_saddle, horse_tack, measure_boots, rider_kit
from villagers.workwear_parts import surface_tree


AUTHORING = Path(__file__).resolve().parents[1] / "authoring"
KNIGHT = "v2_knight_west_europe"
MANGUDAI = "v2_steppe_mangudai_steppe_nomad"
IDS = (KNIGHT, MANGUDAI)
CLIPS = {"idle", "walk", "run", "attack", "death"}
REGIONS = {"Caparison", "Shield", "Placket", "ManePennant"}


def append_objects(file, wanted):
    with bpy.data.libraries.load(str(AUTHORING / file), link=False) as (source, imported):
        imported.objects = [name for name in source.objects if wanted(name)]
    for obj in imported.objects:
        bpy.context.scene.collection.objects.link(obj)
        obj.hide_render = False
        obj.hide_viewport = False
        obj.hide_set(False)
    return imported.objects


def reduce(obj, target, protection=None):
    obj.data.calc_loop_triangles()
    count = len(obj.data.loop_triangles)
    if count <= target:
        return
    activate(obj)
    decimate = obj.modifiers.new("Retain the finished silhouette", "DECIMATE")
    decimate.ratio = target / count
    decimate.use_collapse_triangulate = True
    if protection is not None:
        keep = obj.vertex_groups.new(name="Reduction priorities")
        for vertex in obj.data.vertices:
            keep.add([vertex.index], protection(vertex.co), "REPLACE")
        decimate.vertex_group = keep.name
        decimate.vertex_group_factor = 5.0
    bpy.ops.object.modifier_apply(modifier=decimate.name)
    if protection is not None:
        obj.vertex_groups.remove(obj.vertex_groups["Reduction priorities"])


def trim_faces(obj, keep):
    edit = bmesh.new()
    edit.from_mesh(obj.data)
    hidden = [face for face in edit.faces if not keep(face.calc_center_median())]
    bmesh.ops.delete(edit, geom=hidden, context="FACES")
    edit.to_mesh(obj.data)
    edit.free()
    obj.data.update()


def detach(obj):
    obj.parent = None
    obj.matrix_world = Matrix.Identity(4)
    for modifier in list(obj.modifiers):
        if modifier.type == "ARMATURE":
            obj.modifiers.remove(modifier)


def dun_coat(horse):
    """Bake a dun pigment variant of the same groom, retaining the coat landmarks."""
    material = horse.data.materials[0]
    material.name = "Steppe dun · dark points"
    bsdf = material.node_tree.nodes.get("Principled BSDF")
    node = bsdf.inputs["Base Color"].links[0].from_node
    original = node.image
    w, h = original.size[:]
    pixels = np.empty((h, w, 4), dtype=np.float32)
    original.pixels.foreach_get(pixels.ravel())
    rgb = pixels[..., :3]
    luma = rgb @ np.array((.2126, .7152, .0722), dtype=np.float32)
    pale = np.clip((luma - .08) / .35, 0, 1)
    rgb[:] = np.clip((.36*rgb + .64*luma[..., None]) * np.array((1.04, 1.07, .91)) +
                    pale[..., None] * np.array((.067, .046, .018)), 0, 1)
    node.image = atlas_texture("Dun variants on the supplied horse atlas", pixels, color=True)


def load_horse(west):
    horse, donor = sorted(append_objects("horse-base.blend", lambda n: n in
                          ("Horse body", "Horse / bare locomotion")), key=lambda o: o.type == "ARMATURE")
    detach(horse)
    # Preserve the facial silhouette, knees and thin hooves when cutting hidden body area.
    def protection(point):
        if point.y < -.54 or point.z < .48:
            return .98
        if point.z < .72 or point.y > .70:
            return .63
        return .06 if west else .30

    reduce(horse, 2740 if west else 2720, protection)
    scale = .538 if west else .522

    def horse_point(point):
        x, y, z = point
        if west:
            return Vector((scale*x, scale*y, scale*z))
        # Distal height is 10% shorter. The barrel keeps depth and gains breadth.
        return Vector((scale*1.14*x, scale*.95*y, scale*(z - .10*min(z, .86))))

    names = {"Head": "HorseHead", "Neck": "HorseNeck"}
    bind = {names.get(b.name, b.name):
            (horse_point(b.head_local), names.get(b.parent.name, b.parent.name) if b.parent else None)
            for b in donor.data.bones}
    for group in horse.vertex_groups:
        group.name = names.get(group.name, group.name)
    for vertex in horse.data.vertices:
        vertex.co = horse_point(vertex.co)
    horse.data.uv_layers[0].name = UV_SURFACE
    horse.data.update()
    if west:
        horse.data.materials[0].name = "Aegis chestnut · supplied coat"
    else:
        dun_coat(horse)
    bpy.data.objects.remove(donor, do_unlink=True)
    return horse, bind, horse_point


def wardrobe(donor, west):
    def requires(name):
        if name.startswith("Trousers ·") and "tapered leg" in name:
            return True
        if west:
            return name.startswith(("Surcoat · slit", "Surcoat · cinched", "Mail · L sleeve", "Mail · R sleeve",
                                    "Mail · ring", "Gambeson · L sleeve", "Gambeson · R sleeve"))
        return name.startswith(("Deel · wool wrap", "Deel · L sleeve", "Deel · R sleeve", "Deel · narrow", "Deel · cinched"))

    parts = append_objects("desktop/soldier-workwear.blend", requires)
    parts += append_objects("desktop/aegis-villager-workwear.blend", lambda n: n.startswith("Boot ·"))
    for obj in parts:
        for material in obj.data.materials:
            if material.name == "Soldier fitted cloth and iron":
                # Saddle cloth bakes use the same library shader, with their own packed image.
                material.name = "Mounted rider · draped cloth and iron"
    for obj in parts:
        detach(obj)
        if "tapered leg" in obj.name:
            trim_faces(obj, lambda p: p.z > .255)
            reduce(obj, 178)
        elif obj.name.startswith("Boot ·"):
            reduce(obj, 178)
        elif "waist strap" in obj.name:
            reduce(obj, 76)
        elif "ring hauberk" in obj.name:
            trim_faces(obj, lambda p: p.z > 1.39 or (p.z > 1.26 and abs(p.x) > .147))
            reduce(obj, 132)
        elif obj.name.startswith("Gambeson ·"):
            side = "L" if "L sleeve" in obj.name else "R"
            elbow = donor.data.bones[f"Fore.{side}"].head_local
            wrist = donor.data.bones[f"Hand.{side}"].head_local
            forearm = wrist - elbow
            # Only the section from inside the mail cuff to the gauntlet is exposed.
            trim_faces(obj, lambda point: (point-elbow).dot(forearm) > -.16*forearm.length_squared)
            reduce(obj, 104)
        elif "slit dyed" in obj.name or "wrap and riding" in obj.name:
            # Riding coats open above the cantle so the skirt follows the split thighs.
            trim_faces(obj, lambda p: p.z > (.788 if west else .69))
            reduce(obj, 465 if west else 404)
        elif "sleeve" in obj.name:
            reduce(obj, 146 if west else 155)
        for i, material in enumerate(obj.data.materials):
            if not material.name.startswith(TEAM_MATERIAL):
                continue
            if west:
                obj.data.materials[i] = obj.data.materials[0]
            else:
                obj.data.materials[i] = material.copy()
                obj.data.materials[i].name = f"{TEAM_MATERIAL}_Placket"
    return parts


def visible_skin(body, west):
    for vertex in body.data.vertices:
        vertex.co = head_proportions(vertex.co)
    body.data.update()
    joints = body.parent.data.bones
    arms = {side: (joints[f"Fore.{side}"].head_local, joints[f"Hand.{side}"].head_local)
            for side in ("L", "R")}
    tags = []
    for face in body.data.polygons:
        point = face.center
        elbow, wrist = arms["L" if point.x > 0 else "R"]
        hand = abs(point.x) > .27 and point.z > .72 and (point-elbow).dot(wrist-elbow) > .75*(wrist-elbow).length_squared
        face_open = not west and point.z > 1.525 and point.y < .107
        tags.append(None if hand or face_open else "under clothes")
    exposed = body_subset(body, tags, skin=True)
    detach(exposed)
    if west:
        material = exposed.data.materials[0].copy()
        material.name = "Lance and rein gauntlets · dark hide"
        exposed.data.materials[0] = material
        shader = material.node_tree.nodes.get("Principled BSDF")
        source = shader.inputs["Base Color"].links[0].from_node
        image = source.image
        w, h = image.size[:]
        pixels = np.empty((h, w, 4), dtype=np.float32)
        image.pixels.foreach_get(pixels.ravel())
        leather = (.50+.75*pixels[..., :3].mean(axis=-1))[..., None]
        pixels[..., :3] = leather * np.array((.101,.065,.051))
        source.image = atlas_texture("Aegis gauntlets · sewn leather", pixels, color=True)
    else:
        soften_skin(exposed)
    reduce(exposed, 285 if west else 635)
    return exposed


def point_bone(bone, direction):
    rotation = (bone.tail - bone.head).rotation_difference(direction)
    result = (rotation @ bone.matrix.to_quaternion()).to_matrix().to_4x4()
    result.translation = bone.head.copy()
    bone.matrix = result
    bpy.context.view_layer.update()


def reach(rig, names, endpoint, pole):
    """Pose a limb without changing the lengths of the source skeleton's bones."""
    proximal, distal = [rig.pose.bones[name] for name in names]
    origin = proximal.head.copy()
    ray = (endpoint-origin).normalized()
    upper, lower = proximal.length, distal.length
    span = min(upper + lower - .003, max(abs(upper - lower) + .003, (endpoint-origin).length))
    along = (span*span + upper*upper - lower*lower) / (2*span)
    outward = pole - ray * pole.dot(ray)
    joint = origin + along*ray + sqrt(max(0, upper*upper - along*along))*outward.normalized()
    point_bone(proximal, joint-origin)
    point_bone(distal, origin + span*ray - distal.head)


def rotate_bone(bone, rotation):
    result = (rotation @ bone.matrix.to_quaternion()).to_matrix().to_4x4()
    result.translation = bone.head.copy()
    bone.matrix = result
    bpy.context.view_layer.update()


def seat_rider(rig, west):
    rig.data.pose_position = "POSE"
    for bone in rig.pose.bones:
        bone.matrix_basis = Matrix.Identity(4)
    bpy.context.view_layer.update()
    rotate_bone(rig.pose.bones["Spine"], Quaternion((1, 0, 0), radians(6 if west else 18)))
    rotate_bone(rig.pose.bones["Neck"], Quaternion((1, 0, 0), radians(-3 if west else -13)))
    for sign, side in ((-1,"R"), (1,"L")):
        foot = Vector((sign*(.405 if west else .43), -.023 if west else -.070, .255 if west else .355))
        reach(rig, (f"Thigh.{side}", f"Shin.{side}"), foot, Vector((.45*sign, -1, -.08)))
        point_bone(rig.pose.bones[f"Foot.{side}"], Vector((.07*sign, -1, -.49)))
        if west:
            hand = Vector((-.325,-.485,1.203) if side == "R" else (.227,-.467,1.192))
        else:
            hand = Vector((.012,-.481,1.232) if side == "R" else (.312,-.449,1.291))
        reach(rig, (f"Arm.{side}", f"Fore.{side}"), hand, Vector((.55*sign, .33, -1)))
        point_bone(rig.pose.bones[f"Hand.{side}"], Vector((-.13*sign, -.84, -.55)))
        fingers = rig.pose.bones[f"Fingers.{side}"]
        thumb = rig.pose.bones[f"Thumb.{side}"]
        digit = (fingers.tail-fingers.head).normalized()
        grip = (thumb.head-fingers.head).normalized()
        point_bone(fingers, digit*.76 + grip*.58)
        overlap = (fingers.head+.53*(fingers.tail-fingers.head))-thumb.head
        point_bone(thumb,(thumb.tail-thumb.head).normalized()*.55+overlap.normalized()*.45)


def bake_seat(rig, parts, saddle):
    transform = Matrix.Translation((0, saddle.y - .044*GAME_SCALE, saddle.z - .852*GAME_SCALE)) @ Matrix.Scale(GAME_SCALE, 4)
    bind = {b.name: (transform @ b.head, b.parent.name if b.parent.name != "Root" else "Withers")
            for b in rig.pose.bones if b.parent}
    deps = bpy.context.evaluated_depsgraph_get()
    pose_frames = {n: transform @ rig.pose.bones[n].matrix.copy() @ rig.pose.bones[n].bone.matrix_local.inverted()
                   for n in ("Head", "Chest", "Hand.L", "Hand.R", "Foot.L", "Foot.R")}
    for obj in parts:
        obj.modifiers.new("Seated garment fit", "ARMATURE").object = rig
        bpy.context.view_layer.update()
        baked = bpy.data.meshes.new_from_object(obj.evaluated_get(deps), preserve_all_data_layers=True, depsgraph=deps)
        detach(obj)
        obj.data = baked
        obj.data.transform(transform)
    bpy.data.objects.remove(rig, do_unlink=True)
    return bind, pose_frames


def exposed_horse(horse, blanket):
    """Cut the barrel faces that remain beneath the long caparison in every pose."""
    cloth = surface_tree(blanket)
    def covered(point):
        x,y,z = point
        if not (-.204 < y < .316 and z > .405):
            return False
        side = 1 if x > 0 else -1
        for along, vertical in ((-.009,-.009),(0,0),(.009,.009)):
            window = Vector((side*.33,y+along,z+vertical))
            hit,_,_,_ = cloth.ray_cast(window,Vector((-side,0,0)),.33)
            if hit is None:
                return False
        return True

    edit = bmesh.new()
    edit.from_mesh(horse.data)
    hidden = [face for face in edit.faces if all(covered(vertex.co) for vertex in face.verts)]
    bmesh.ops.delete(edit, geom=hidden, context="FACES")
    edit.to_mesh(horse.data)
    edit.free()
    horse.data.update()


def normalize_skin(obj):
    """Keep the already-authored weights within the four-joint desktop allowance."""
    for vertex in obj.data.vertices:
        if len(vertex.groups) <= 4:
            continue
        ordered = sorted(((item.group,item.weight) for item in vertex.groups), key=lambda item: -item[1])
        total = sum(weight for _,weight in ordered[:4])
        for group,weight in ordered[:4]:
            obj.vertex_groups[group].add([vertex.index],weight/total,"REPLACE")
        for group,_ in ordered[4:]:
            obj.vertex_groups[group].remove([vertex.index])


def mount_rig(identity, bind, obj):
    data = bpy.data.armatures.new(f"{identity} joints")
    rig = bpy.data.objects.new(f"{identity} mounted rig", data)
    bpy.context.scene.collection.objects.link(rig)
    activate(rig)
    bpy.ops.object.mode_set(mode="EDIT")
    for name, (pivot, parent) in bind.items():
        bone = data.edit_bones.new(name)
        bone.head = pivot
        bone.tail = pivot + Vector((0, .040, 0))
        if parent:
            bone.parent = data.edit_bones[parent]
    bpy.ops.object.mode_set(mode="OBJECT")
    obj.parent = rig
    obj.modifiers.new("Horse and rider skin", "ARMATURE").object = rig
    return rig


def finish_regions(path):
    raw = path.read_bytes()
    size = struct.unpack_from("<I", raw, 12)[0]
    document = json.loads(raw[20:20+size])
    region_by_material = {}
    material_indices = []
    materials = []
    team_index = None
    for index, material in enumerate(document["materials"]):
        name = material["name"]
        if name.startswith(TEAM_MATERIAL + "_"):
            region_by_material[index] = name.removeprefix(TEAM_MATERIAL + "_")
            if team_index is None:
                team_index = len(materials)
                material["name"] = TEAM_MATERIAL
                materials.append(material)
            material_indices.append(team_index)
        else:
            if name.startswith("MAT_HERALDRY_"):
                region_by_material[index] = "HeraldryDecals"
            material_indices.append(len(materials))
            materials.append(material)
    for primitive in document["meshes"][0]["primitives"]:
        material = primitive["material"]
        primitive.setdefault("extras", {})["empireRegion"] = region_by_material.get(material, "Body")
        # Keep separate draws while making every dyed part resolve through the same Bevy handle.
        primitive["material"] = material_indices[material]
    document["materials"] = materials
    block = json.dumps(document, separators=(",", ":")).encode("utf-8")
    block += b" " * (-len(block) % 4)
    binary = raw[20+size:]
    path.write_bytes(struct.pack("<4sIIII", b"glTF", 2, 20+len(block)+len(binary), len(block), 0x4E4F534A) + block + binary)
    return set(region_by_material.values()) & REGIONS


def build(identity, destination, motion_sources, scratch):
    west = identity == KNIGHT
    role = "knight" if west else "steppe_mangudai"
    reference = glb_document(motion_sources / f"{identity}.glb")
    if {clip["name"] for clip in reference["animations"]} != CLIPS:
        raise ValueError(f"{identity}: mounted clips must match the established unit")
    bpy.ops.wm.open_mainfile(filepath=str(AUTHORING / "human-base-male.blend"), load_ui=False)
    scene = bpy.context.scene
    scene.render.threads_mode = "FIXED"
    scene.render.threads = 2
    human = bpy.data.objects["Human base surface"]
    donor = human.parent
    donor.animation_data_clear()
    for obj in list(scene.objects):
        if obj not in (human, donor):
            bpy.data.objects.remove(obj, do_unlink=True)
    rider = wardrobe(donor, west) + [visible_skin(human, west)]
    bpy.data.objects.remove(human, do_unlink=True)
    horse, bind, horse_point = load_horse(west)
    for action in list(bpy.data.actions):
        bpy.data.actions.remove(action)
    seat_rider(donor, west)
    saddle, saddle_width = fit_saddle(horse, bind)
    human_bind, pose_frames = bake_seat(donor, rider, saddle)
    bind.update(human_bind)
    stirrups = measure_boots(rider)
    print(f"[mounted] {identity} back top={saddle.z-.025:.3f} m, saddle width={2*saddle_width:.3f} m,"
          f" pelvis={human_bind['Pelvis'][0].z:.3f} m, shoulder span="
          f"{(human_bind['Arm.L'][0]-human_bind['Arm.R'][0]).length:.3f} m,"
          f" boot tread widths={[round(2*stirrups[side][1],3) for side in ('L','R')]}", flush=True)
    tack = horse_tack(horse, horse_point, saddle, saddle_width, stirrups, bind, pose_frames, west, scratch)
    if west:
        exposed_horse(horse,tack[0])
    equipment, palms = rider_kit(bind, pose_frames, west, scratch)
    parts = [*rider, *tack, *equipment, horse]
    for part in parts:
        part.data.calc_loop_triangles()
        print(f"[mounted] {part.name}: {len(part.data.loop_triangles)} triangles", flush=True)
    obj = merge(parts)
    obj.name = identity
    normalize_skin(obj)
    mesh = bmesh.new()
    mesh.from_mesh(obj.data)
    bmesh.ops.triangulate(mesh, faces=[face for face in mesh.faces if len(face.verts) > 3])
    mesh.to_mesh(obj.data)
    mesh.free()
    if len(obj.data.polygons) > 6000:
        print(f"[art-review] {identity}: {len(obj.data.polygons)} triangles before export")
    rig = mount_rig(identity, bind, obj)
    animate(rig, role, saddle.z, palms, Vector((0, 0, -saddle.z)))
    if not west:
        fit_bow_draw(rig,palms)
    activate(obj, rig)
    pack_png_textures(1024)
    bpy.ops.export_scene.gltf(filepath=str(destination), export_format="GLB", use_selection=True,
                              export_vertex_color="NONE", export_tangents=True, export_yup=True,
                              export_skins=True, export_force_sampling=True, export_animation_mode="ACTIONS")
    regions = finish_regions(destination)
    glb, report = verify_glb(destination, 6000)
    expected = {"Caparison", "Shield"} if west else {"Placket", "ManePennant"}
    if regions != expected or len(glb["meshes"]) != 1 or {c["name"] for c in glb["animations"]} != CLIPS:
        raise ValueError(f"{identity}: expected one weighted mesh, five clips and the color regions {expected}")
    for primitive in glb["meshes"][0]["primitives"]:
        attrs = primitive["attributes"]
        if "COLOR_0" in attrs or not {"JOINTS_0","WEIGHTS_0"} <= attrs.keys():
            raise ValueError(f"{identity}: keep joint weights and bake pigments into textures")
    print(f"[mounted] {identity}: {report['triangles']} triangles, {report['uvSets']} UV set(s), {sorted(regions)}", flush=True)
