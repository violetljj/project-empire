"""Dress the supplied bare horse for the grasslands and author its missing gaits."""

from math import cos, pi, sin, tau

import bmesh
import bpy
import numpy as np
from mathutils import Vector

from animal_scale import scale_authored_animal
from finish import verify_glb
from mesh import UV_SURFACE
from sheep_motion import eased
from unit_mounted_motion import BEATS, hoof_binds, plant
from unit_motion import Pose, ground_fall
from units_build import bake_vat, export_rigged, validate_unit
from units_surface import atlas_texture
from villagers.mounted_workwear import normalize_skin, reduce


TRIANGLE_LIMIT = 2800  # The deer budget.
CLIPS = ("idle", "walk", "run", "death")
COATS = {
    "v2_wild_horse": ((1.24, 1.14, .95), (.135, .114, .074), .12),
    "v2_wild_horse_chestnut": ((1.28, .79, .60), (.056, .014, .006), .44),
    "v2_wild_horse_gray": ((.93, 1.00, 1.05), (.026, .035, .043), .08),
}
HORSE_IDS = tuple(COATS)

# Locations follow the crown and tail on Horse body in horse-base.blend.
# Every tuft starts below the source surface and follows the same local joint.
MANE = (
    ((.008, -.72, 1.39), (-.044, -.064, .017), .031),
    ((-.035, -.618, 1.35), (-.038, .042, .070), .037),
    ((-.050, -.563, 1.35), (-.065, .076, .058), .039),
    ((-.029, -.474, 1.30), (-.056, .061, .057), .032),
    ((-.012, -.417, 1.27), (.035, .085, .039), .031),
    ((-.024, -.342, 1.21), (-.057, .082, .045), .037),
    ((.009, -.258, 1.19), (-.040, .095, .021), .035),
)
TAIL = (
    ((-.032, .875, .362), (-.074, .051, -.149), .027),
    ((.008, .855, .360), (.042, .096, -.115), .033),
    ((.015, .855, .430), (.075, .063, -.145), .023),
)


def tuft(edit, uv_layer, skin, root, fly, width, influences, uv):
    across = fly.normalized().cross(Vector((0, 1, 0))).normalized()
    around = fly.normalized().cross(across)
    roots, tips, uv_at = [], [], {}
    for ring, at, size, progression in ((roots, root, width, 0),
                                         (tips, root + fly * .56 + across * width * .22, width * .52, .60)):
        for i in range(3):
            theta = tau * i / 3
            vertex = edit.verts.new(at + size * (cos(theta) * across + .54 * sin(theta) * around))
            ring.append(vertex)
            uv_at[vertex] = (uv[0] + .007 * (i - 1), uv[1] + .019 * progression + .002 * i)
    end = edit.verts.new(root + fly)
    uv_at[end] = (uv[0], uv[1] + .022)
    for vertex in (*roots, *tips, end):
        for joint, weight in influences:
            vertex[skin][joint] = weight
    faces = [edit.faces.new(tuple(reversed(roots)))]
    for i in range(3):
        j = (i + 1) % 3
        faces.append(edit.faces.new((roots[i], roots[j], tips[j], tips[i])))
        faces.append(edit.faces.new((tips[i], tips[j], end)))
    for face in faces:
        face.smooth = True
        for loop in face.loops:
            loop[uv_layer].uv = uv_at[loop.vert]
    return faces


def groom(body):
    # Protect knees, ears, muzzle and the existing tail while freeing triangles for the groom.
    reduce(body, TRIANGLE_LIMIT - 104, lambda p: .96 if p.z < .58 or p.y < -.56 or p.y > .72 else .30)
    edit = bmesh.new()
    edit.from_mesh(body.data)
    skin = edit.verts.layers.deform.verify()
    uv_layer = edit.loops.layers.uv.active
    additions = []
    for locks, uv in ((MANE, (.816, .701)), (TAIL, (.350, .350))):
        for anchor, fly, width in locks:
            point = Vector(anchor)
            found, location, normal, face = body.closest_point_on_mesh(point)
            if not found:
                raise ValueError("A wild horse tuft could not attach to the source surface")
            closest = min((body.data.vertices[i] for i in body.data.polygons[face].vertices),
                          key=lambda v: (v.co - location).length_squared)
            weights = [(g.group, g.weight) for g in closest.groups]
            additions.extend(tuft(edit, uv_layer, skin, location - normal * .016, Vector(fly), width, weights, uv))
    bmesh.ops.recalc_face_normals(edit, faces=additions)
    edit.to_mesh(body.data)
    edit.free()
    body.data.update()
    normalize_skin(body)


def retime(action, duration):
    start, end = action.frame_range
    scale = duration / (end - start)
    curves = action.layers[0].strips[0].channelbag(action.slots[0]).fcurves
    for curve in curves:
        for key in curve.keyframe_points:
            x, left, right = key.co.x, key.handle_left.x, key.handle_right.x
            key.co.x = 1 + (x - start) * scale
            key.handle_left.x = 1 + (left - start) * scale
            key.handle_right.x = 1 + (right - start) * scale
        curve.update()


def canter(pose):
    pose.begin("run")
    hoof = hoof_binds(pose)
    for step in range(25):
        frame = step + 1
        t = (step % 24) / 24
        phase = tau * t
        pitch = -7 * cos(phase - .42)
        surge = -.026 * sin(phase)
        height = -.045 + .032 * (1 - cos(phase))
        airborne = .060 * sin(pi * (t - .84) / .16) ** 2 if t > .84 else 0
        pose.move("Root", frame, z=airborne)
        pose.move("Withers", frame, y=surge, z=height)
        pose.turn("Withers", frame, pitch, 1.25 * sin(phase))
        pose.turn("Neck", frame, 8.5 * sin(phase - .67), 0, 1.25 * sin(phase))
        pose.turn("Head", frame, -5.5 * sin(phase - .30))
        pose.turn("Tail", frame, -8 - 13 * cos(phase - .77), 0, 19 * sin(phase - .84))
        pose.turn("TailTip", frame, -14 * cos(phase - 1.11), 5 * sin(phase - 1.40), 14 * sin(phase - 1.35))
        for name, beat in BEATS:
            u = (t - beat) % 1
            support = .31
            swing = max(0, (u - support) / (1 - support))
            lift = sin(pi * swing) ** 2
            sweep = -cos(pi * u / support) if u < support else cos(pi * swing)
            depth = hoof[name][-1]
            hinge = (3 + 51 * lift) if name.startswith("Front") else (-4 - 42 * lift)
            plant(pose, name, frame, hoof[name], pitch, surge, height, .32 * depth * sweep, .19 * depth * lift, hinge)
    pose.ease()


def fall(pose):
    pose.begin("death")
    for step in range(39):
        frame = step + 1
        t = step / 38
        buckle = eased(t / .43)
        roll = eased((t - .17) / .65)
        settle = sin(tau * (t - .68) / .32) * (1 - t) if t > .68 else 0
        pose.move("Root", frame, x=.23 * roll, y=-.104 * buckle)
        pose.turn("Root", frame, 16 * buckle - 8 * roll, -84 * roll + 5 * settle, 16 * roll)
        pose.turn("Withers", frame, 11 * buckle - 12 * roll, -6 * roll)
        pose.turn("Neck", frame, 22 * buckle - 15 * roll, 5 * roll, -10 * roll)
        pose.turn("Head", frame, -10 * buckle + 6 * roll, 3 * roll, -4 * roll)
        pose.turn("Tail", frame, -19 * buckle + 7 * roll, 0, 24 * roll)
        pose.turn("TailTip", frame, 24 * buckle - 15 * roll, 10 * roll)
        for (name, _), amount in zip(BEATS, (.76, 1., .79, .94), strict=True):
            fold = eased((t - (.03 if name.startswith("Front") else .12)) / .44)
            fore = name.startswith("Front")
            pose.turn(name, frame, (29 if fore else -25) * fold * amount - 7 * roll)
            pose.turn(name + ".lower", frame, (83 if fore else -64) * fold * amount)
    pose.ease()
    ground_fall(pose.rig, 39)


def pigment(source, identity):
    w, h = source.size[:]
    pixels = np.empty((h, w, 4), dtype=np.float32)
    source.pixels.foreach_get(pixels.ravel())
    rgb = pixels[..., :3]
    luma = rgb @ np.asarray((.2126, .7152, .0722), dtype=np.float32)
    body = np.clip((luma - .11) / .27, 0., 1.)
    body = body * body * (3 - 2 * body)
    gain, sand, tint = COATS[identity]
    rgb[:] = np.clip(luma[..., None] * gain + body[..., None] * sand + tint * (rgb - luma[..., None]), 0., 1.)
    return atlas_texture(identity + " coat pigment", pixels, color=True)


def prepare(source):
    bpy.ops.wm.open_mainfile(filepath=str(source.resolve()), load_ui=False)
    body = bpy.data.objects["Horse body"]
    rig = body.parent
    rig.animation_data.action = None
    for obj in list(bpy.context.scene.objects):
        if obj not in (body, rig):
            bpy.data.objects.remove(obj, do_unlink=True)
    for action in list(bpy.data.actions):
        if action.name not in ("idle", "walk"):
            bpy.data.actions.remove(action)
    pose = Pose(rig)
    pose.clear()
    bpy.context.view_layer.update()
    body.name = "Body"
    rig.name = "Wild horse rig"
    body.data.uv_layers[0].name = UV_SURFACE
    groom(body)
    for name, frames in (("idle", 60), ("walk", 33)):
        action = bpy.data.actions[name]
        action.use_fake_user = True
        retime(action, frames)
    canter(pose)
    fall(pose)
    pose.clear()
    bpy.context.scene.render.fps = 24
    bpy.context.scene.frame_set(1)
    material, = body.data.materials
    material.name = "Wild horse coat"
    material.use_backface_culling = True
    shader = next(node for node in material.node_tree.nodes if node.type == "BSDF_PRINCIPLED")
    return body, rig, shader.inputs["Base Color"].links[0].from_node


def build_wild_horses(source, output, archive, model_only, identities):
    body, rig, albedo = prepare(source)
    original = albedo.image
    for identity in identities:
        destination = output / (identity + ".glb")
        albedo.image = pigment(original, identity)
        export_rigged(destination, ("Body",), texture_size=2048)
        scale_authored_animal(destination, body, rig)
        document, report = verify_glb(destination, TRIANGLE_LIMIT)
        validate_unit(document, identity, CLIPS, ("Body",), heraldry=False)
        if len(document["meshes"][0]["primitives"]) != 1 or len(document["materials"]) != 1:
            raise ValueError(f"{identity}: a neutral horse must export one mesh and one material")
        print(f"{identity}: {report['triangles']} triangles, {', '.join(CLIPS)}", flush=True)
    if not model_only:
        for identity in identities:
            bake_vat(output / (identity + ".glb"), archive=archive, desktop=output / "vat")
