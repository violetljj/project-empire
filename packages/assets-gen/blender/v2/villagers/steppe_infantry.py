"""Fit the three Steppe infantry roles on the settled common riding coat."""

from collections import Counter
from math import cos, pi, sin, tau
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Quaternion, Vector
from mathutils.bvhtree import BVHTree

from heraldry import TEAM_MATERIAL, make_decal
from mesh import UV_SURFACE
from pbr_craft import smooth_field
from villagers.body import body_subset, ease, head_proportions, merge, select, shell, soften_skin, transfer_weights
from villagers.cloth_fit import panel_mesh
from villagers.motion import _grip_pose
from villagers.soldier_garments import front_hit
from villagers.steppe_infantry_kit import SABRE_GRIP_AXIS, field_kit, fitted_sabre, grip_centers, shield_mark
from villagers.workwear_maps import CELL, MARGIN, SIZE, cell, linear_dye, remap
from villagers.workwear_parts import surface_tree


WARDROBE = Path(__file__).resolve().parents[1] / "authoring/desktop"
STYLE = "steppe_nomad"
TEAM_REGION = "CoatTrim"
IDS = tuple(f"v2_{role}_{STYLE}" for role in ("spearman", "shield_swordsman", "archer"))


def load_clothes(rig):
    with bpy.data.libraries.load(str(WARDROBE / "soldier-workwear.blend")) as (_, incoming):
        incoming.collections = ["04 Trousers", "05 Steppe deel"]
    trousers, coat = incoming.collections
    clothing = list(trousers.objects) + list(coat.objects)
    with bpy.data.libraries.load(str(WARDROBE / "aegis-villager-workwear.blend")) as (library, incoming):
        incoming.objects = [name for name in library.objects if name.startswith("Boot · folded leather")]
    if len(incoming.objects) != 2:
        raise ValueError("The shared wardrobe needs one fitted boot for each leg")
    for obj in (*clothing, *incoming.objects):
        bpy.context.scene.collection.objects.link(obj)
        obj.hide_render = obj.hide_viewport = False
        obj.parent = rig
        for mod in obj.modifiers:
            if mod.type == "ARMATURE":
                mod.object = rig
    return clothing, list(coat.objects), list(incoming.objects)


def cut_covered_coat(coat):
    # The cuirass encloses these faces in every pose. Keep the shoulders and wrapped skirt intact.
    edit = bmesh.new()
    edit.from_mesh(coat.data)
    inner = []
    for face in edit.faces:
        z = [vertex.co.z for vertex in face.verts]
        top = 1.366 if face.calc_center_median().y < .01 else 1.394
        if min(z) > 1.112 and max(z) < top:
            inner.append(face)
    bmesh.ops.delete(edit, geom=inner, context="FACES")
    edit.to_mesh(coat.data)
    edit.free()


def cloth_cell(obj):
    uv = obj.data.uv_layers[UV_SURFACE].data
    coordinates = Counter((int(uv[i].uv.x * SIZE / CELL), int(uv[i].uv.y * SIZE / CELL))
                          for face in obj.data.polygons for i in face.loop_indices)
    x, y = coordinates.most_common(1)[0][0]
    return y*5+x


def cloth_tones(normal, contact, sleeve):
    # Subject the fixed dye to the broad creases already baked into the shared garment.
    slope = .28*(normal[...,0]-.5) + .57*(normal[...,1]-.5)
    folds = smooth_field(smooth_field(slope, 3), 7)
    shadow = .56*np.minimum(0, smooth_field(contact, 3)-.90)
    fiber = np.clip(2.3*folds, -.17, .14)
    v = np.clip((np.arange(CELL)-MARGIN+.5)/(CELL-2*MARGIN),0,1)[:,None]
    if sleeve:
        seam = -.13*np.exp(-((v-.125)/.042)**2) + .09*np.exp(-((v-.058)/.037)**2)
    else:
        seam = -.095*np.exp(-((v-.095)/.054)**2) + .07*np.exp(-((v-.037)/.036)**2)
    return np.clip(1+fiber+shadow+seam,.74,1.18)


def dyes(cloth, shade):
    material = cloth[0].data.materials[0]
    material.name = "Steppe fitted cloth_equipment"
    shader = material.node_tree.nodes["Principled BSDF"]
    color_node = shader.inputs["Base Color"].links[0].from_node
    normals = shader.inputs["Normal"].links[0].from_node
    channels = shader.inputs["Roughness"].links[0].from_node
    images = (color_node.image, normals.inputs["Color"].links[0].from_node.image,
              channels.inputs[0].links[0].from_node.image)
    pixels, normal, orm = [np.empty((SIZE,SIZE,4),np.float32) for _ in images]
    for image, data in zip(images, (pixels,normal,orm), strict=True):
        image.pixels.foreach_get(data.ravel())
    strength = linear_dye(shade) / linear_dye("a8997b")
    for obj in cloth:
        x, y = cell(cloth_cell(obj))
        area = np.s_[y:y+CELL,x:x+CELL]
        region = pixels[area][...,:3]
        luminance = cloth_tones(normal[area], orm[area][...,0], "sleeve" in obj.name)
        region[:] = np.clip(region*strength*luminance[...,None], 0, 1)
    dyed = bpy.data.images.new("Steppe coat pigment", width=SIZE, height=SIZE, alpha=False)
    dyed.colorspace_settings.name = "sRGB"
    dyed.pixels.foreach_set(pixels.ravel())
    dyed.pack()
    color_node.image = dyed


def gather_skirt(coat, role):
    length, flare = {"spearman": (.72, .94), "shield_swordsman": (.74, 1.06),
                     "archer": (.96, .96)}[role]
    for vertex in coat.data.vertices:
        x, y, z = vertex.co
        fall = ease(1.05, .56, z) if z < 1.05 else 0
        vertex.co.x = x * (1 + (flare-1)*fall)
        vertex.co.z = z + (1-length) * max(0, 1.05-z)
        fan = ease(1.05,.96,z)*(1-.65*fall)
        vertex.co.y += .013*fan*cos(tau*(3.5*x+.21*fall))*min(1,abs(y-.026)*5)
        if y < -.033:
            vertex.co.y -= .021*fan*ease(.034,.12,abs(x))
        if role == "archer":
            vertex.co.z += .033 * fall * (x/.30)
    coat.data.update()


def fit_riding_vents(coat):
    edit = bmesh.new()
    edit.from_mesh(coat.data)
    seams = []
    for edge in edit.edges:
        a, b = (vertex.co for vertex in edge.verts)
        if (edge.is_manifold and max(abs(a.x),abs(b.x)) < .030 and abs(a.y-.025) > .090
                and abs(a.z-b.z) > .024 and max(a.z,b.z) < .974):
            seams.append(edge)
    bmesh.ops.split_edges(edit,edges=seams)
    edit.to_mesh(coat.data)
    edit.free()
    coat.data.update()

    # Each flap follows the corresponding real thigh below the hip. Across the vent, a
    # vertex takes its side from its own faces instead of pulling with the opposite leg.
    side_faces = [[] for _ in coat.data.vertices]
    for face in coat.data.polygons:
        for index in face.vertices:
            side_faces[index].append(face.center.x)
    spine = coat.vertex_groups["Spine"]
    legs = {side: (coat.vertex_groups[f"Thigh.{side}"],coat.vertex_groups[f"Shin.{side}"])
            for side in ("L","R")}
    for vertex,faces in zip(coat.data.vertices,side_faces,strict=True):
        x, _, z = vertex.co
        if not faces or z >= 1.05:
            continue
        thigh, shin = legs["L" if (x if abs(x)>.038 else sum(faces))>0 else "R"]
        follow = .96*ease(1.05,.708,z)
        knee = .23*ease(.628,.482,z)
        for weight in list(vertex.groups):
            coat.vertex_groups[weight.group].remove([vertex.index])
        spine.add([vertex.index],1-follow,"REPLACE")
        thigh.add([vertex.index],follow*(1-knee),"REPLACE")
        if knee:
            shin.add([vertex.index],follow*knee,"REPLACE")


def sewn_shoulders(body, coat, sleeves):
    skin = surface_tree(body)
    bones = body.parent.data.bones
    for vertex in coat.data.vertices:
        point = vertex.co
        if not (1.374 < point.z < 1.535 and abs(point.x) > .136):
            continue
        seat, _, _, _ = skin.ray_cast(Vector((point.x,point.y,1.61)), Vector((0,0,-1)), .32)
        if seat is not None:
            side = ease(.136,.209,abs(point.x))
            point.z -= min(.026,max(0.,point.z-seat.z-.024))*side
    coat.data.update()
    for change in sleeves:
        side = "L" if " · L " in change.name else "R"
        sign = 1 if side == "L" else -1
        shoulder, elbow = (bones[f"{name}.{side}"].head_local for name in ("Arm","Fore"))
        arm = elbow-shoulder
        for vertex in change.data.vertices:
            point = vertex.co
            travel = (point-shoulder).dot(arm)/arm.length_squared
            cap = 1-ease(.02,.58,travel)
            if cap <= 0:
                continue
            axis = shoulder+arm*travel
            lift = max(0,point.z-axis.z)/.12
            point.x -= sign*(.028+.024*lift)*cap
            point.z -= .041*lift*cap
            radial = (point-axis)
            if abs(point.x) > .169 and radial.length > .032:
                normal = radial.normalized()
                sleeve_fit, _, _, _ = skin.ray_cast(axis+normal*.23,-normal,.23)
                if sleeve_fit is not None:
                    # Cloth seats against the actual upper arm. Leave space for lining and arm lift.
                    air = (point-sleeve_fit).dot(normal)
                    excess = min(.029,max(0.,air-.024))
                    point -= normal * excess * cap
            contact, normal, _, _ = skin.find_nearest(point)
            clearance = (point-contact).dot(normal)
            if clearance < .012:
                point += normal*(.012-clearance)
        change.data.update()


def turned_neck(body, coat, binding):
    target = surface_tree(body)
    neck = body.parent.data.bones["Head"].head_local
    rows = []
    sections = ((-.067,.107,.113,.087,.0),(-.045,.091,.099,.078,.0),
                (-.012,.070,.081,.072,.015),(-.012,.064,.074,.065,.009),
                (-.030,.062,.074,.065,.007))
    for row, (neck_drop,width,front,back,air) in enumerate(sections):
        rim = []
        for i in range(18):
            a = pi + tau*i/18
            lap = .012*max(0,cos(a+.28))*(.5+.5*row/4)
            origin = Vector((neck.x,neck.y,neck.z + neck_drop-lap+.003*sin(4*a+.5*row)))
            normal = Vector((sin(a),-cos(a),0))
            p = origin+Vector((width*sin(a),- (front if cos(a)>0 else back)*cos(a),0))
            if air:
                nape, _, _, _ = target.ray_cast(origin+normal*.17,-normal,.17)
                if nape is not None:
                    p = nape+normal*air
            rim.append(p)
        rows.append(rim)
    collar = panel_mesh("Deel · turned collar and neck seam", rows, closed=True)
    collar.data.materials.append(coat.data.materials[0])
    collar.data.materials.append(binding.data.materials[TEAM_MATERIAL])
    # Carry the wrap facing around the visible rise and folded lip of the collar.
    neutral = cloth_cell(coat)
    x,y = cell(neutral)
    wrap_x,wrap_y = cell(cloth_cell(binding))
    remap(collar, neutral)
    uv = collar.data.uv_layers[UV_SURFACE].data
    shift = Vector(((wrap_x-x)/SIZE,(wrap_y-y)/SIZE))
    for face in collar.data.polygons:
        if 18 <= face.index < 54:
            face.material_index = 1
            for loop in face.loop_indices:
                uv[loop].uv += shift
    transfer_weights(body, collar)
    return collar


def cuirass_surface(gear):
    armor = gear.vertex_groups["Chest"].index
    vertices = {vertex.index for vertex in gear.data.vertices
                if any(group.group == armor for group in vertex.groups)}
    plates = [tuple(face.vertices) for face in gear.data.polygons
              if all(index in vertices for index in face.vertices)]
    return BVHTree.FromPolygons([vertex.co for vertex in gear.data.vertices], plates)


def wrap_row_centers(points):
    # Keep both sides of the turned rim in the same sewn row after widening it.
    rows = []
    for index in sorted(range(len(points)), key=lambda i: points[i].z):
        if not rows or points[index].z-points[rows[-1][0]].z > .024:
            rows.append([])
        rows[-1].append(index)
    centers = [0.0]*len(points)
    for row in rows:
        x = [points[index].x for index in row]
        center = (min(x)+max(x))*.5
        for index in row:
            centers[index] = center
    return centers


def widen_binding(binding, coat, gear, role):
    surface = surface_tree(coat)
    cuirass = cuirass_surface(gear) if role == "shield_swordsman" else None
    coordinates = [vertex.co.copy() for vertex in binding.data.vertices]
    centers = wrap_row_centers(coordinates) if role == "archer" else None
    for vertex, (x,y,z) in zip(binding.data.vertices,coordinates,strict=True):
        if centers is None:
            points = [point.x for point in coordinates if abs(point.z-z) < .003]
            seam = (min(points)+max(points))*.5
        else:
            seam = centers[vertex.index]
        center = seam * .71
        width = 2.1 + 2.6*ease(1.515,1.392,z)
        span = center + width*(x-seam)
        origin = Vector((span,-.55,z))
        forward = Vector((0,1,0))
        hit, _, _, _ = surface.ray_cast(origin, forward, .58)
        if hit is None and centers is not None:
            span = center + .80*(span-center)
            origin.x = span
            hit, _, _, _ = surface.ray_cast(origin,forward,.58)
        if hit is not None:
            offset = y-front_hit(surface,x,z,0)[1]
            if centers is None:
                clearance = min(-.009, offset)
            else:
                clearance = offset - .005 - .005*ease(1.51,1.31,z)
            facing = hit.y + clearance
            if cuirass is not None:
                plate, _, _, _ = cuirass.ray_cast(origin, forward, .58)
                if plate is not None:
                    # Seat the textile facing on the overlapping metal ridges, separate from the shield.
                    facing = min(facing, plate.y + clearance - .019)
            vertex.co = (span, facing, z)
    binding.data.update()
    if role == "archer":
        # The wider facing follows the actual coat when the shoulders lift into a draw.
        binding.vertex_groups.clear()
        transfer_weights(coat, binding)


def visible_skin(body, role):
    bones = body.parent.data.bones
    arms = {side: (bones[f"Fore.{side}"].head_local,bones[f"Hand.{side}"].head_local)
            for side in ("L","R")}
    steel = role == "shield_swordsman"
    tags = []
    for face in body.data.polygons:
        p = face.center
        fore, wrist = arms["L" if p.x > 0 else "R"]
        forearm = wrist-fore
        hand = abs(p.x) > .29 and p.z > .72 and (p-fore).dot(forearm) > .79*forearm.length_squared
        # Retain the forehead below the raised brow, and trim the covered back under the helm curtain.
        cutoff = 1.736 if p.y < -.039 else 1.686
        head = 1.505 < p.z < cutoff and (not steel or p.y < .020 or p.z < 1.552)
        tags.append(None if head or hand else "covered")
    skin = body_subset(body, tags, skin=True)
    soften_skin(skin)
    return skin


def seat_sabre_fingers(skin, grip):
    fingers = skin.parent.data.bones["Fingers.R"]
    group = skin.vertex_groups["Fingers.R"].index
    reach = (fingers.tail_local-fingers.head_local).normalized()
    fold_axis = reach.cross(grip-fingers.head_local).normalized()
    hinge = fingers.head_local + .023*reach
    fist = _grip_pose(skin.parent, "attack")[fingers.name]
    unpose = fist.inverted()
    # The existing finger joint closes the knuckles. Bend the tips around the round grip.
    for vertex in skin.data.vertices:
        depth = (vertex.co - fingers.head_local).dot(reach)
        if depth <= .023:
            continue
        weight = next((item.weight for item in vertex.groups if item.group == group), 0)
        bend = .77*ease(.023,.070,depth)*min(1,1.4*weight)
        fitted = hinge + Quaternion(fold_axis,bend) @ (vertex.co - hinge)
        closed = fingers.head_local + fist @ (fitted-fingers.head_local)
        offset = closed-grip
        radial = offset-SABRE_GRIP_AXIS*offset.dot(SABRE_GRIP_AXIS)
        excess = max(0,radial.length-.026)
        pull = min(.033,excess)*ease(.034,.071,depth)*weight
        vertex.co = fitted - unpose @ (radial.normalized()*pull)
    skin.data.update()


def centre_mark(coat, scratch, role):
    # The tamga is dyed onto a small sewn field beside the wrap, not into the seat-colour atlas.
    surface = surface_tree(coat)
    x, z = (-.100,1.377) if role == "spearman" else (-.097,1.357)
    span, steps = .050, 5
    vertices = [front_hit(surface, x+span*(dx-2)*.5, z+span*(dz-2)*.5, .014)
                for dz in range(steps) for dx in range(steps)]
    faces = [(i,i+1,i+steps+1,i+steps) for i in range(steps*(steps-1)) if i%steps != steps-1]
    mark = shell("Steppe · embroidered tamga", vertices, faces, bone="Chest")
    mark.data.materials.append(make_decal(STYLE, scratch / f"{role}-tamga.png"))
    uv = mark.data.uv_layers.new(name=UV_SURFACE)
    for loop in mark.data.loops:
        y,x = divmod(loop.vertex_index, steps)
        uv.data[loop.index].uv = (x/(steps-1),y/(steps-1))
    return mark


def bowstring_bones(rig, anchors):
    select(rig)
    bpy.ops.object.mode_set(mode="EDIT")
    center = anchors[2]
    for name, tip in zip(("UpperString", "LowerString"), anchors[:2], strict=True):
        string = rig.data.edit_bones.new(name)
        string.head = tip
        string.tail = center
        string.parent = rig.data.edit_bones["Hand.L"]
    bpy.ops.object.mode_set(mode="OBJECT")


def dress(body, rig, identity, scratch):
    role = identity.removeprefix("v2_").removesuffix("_steppe_nomad")
    scene = bpy.context.scene
    rig.data.pose_position = "REST"
    for vertex in body.data.vertices:
        vertex.co = head_proportions(vertex.co)
    body.data.update()

    clothing, robe, boots = load_clothes(rig)
    coat = next(obj for obj in robe if "riding skirts" in obj.name)
    sleeves = [obj for obj in robe if "sleeve" in obj.name]
    binding = next(obj for obj in robe if "placket" in obj.name)
    dyes([coat, *sleeves], {"spearman":"b09770", "shield_swordsman":"836e60", "archer":"95916b"}[role])
    gather_skirt(coat, role)
    fit_riding_vents(coat)
    sewn_shoulders(body, coat, sleeves)
    palms = grip_centers(body, role)
    gear, shield, string = field_kit(body, coat, role, palms)
    widen_binding(binding, coat, gear, role)
    if role in ("archer", "shield_swordsman"):
        rig["left_grip_point"] = tuple(palms[0])
    rig["right_grip_point"] = tuple(palms[1])
    if string:
        bowstring_bones(rig, string)
        rig["bow_grip_point"] = tuple(palms[0])
        rig["bow_draw_point"] = tuple(palms[1])
    collar = turned_neck(body, coat, binding)
    badge = shield_mark(*shield, scratch) if shield else centre_mark(coat, scratch, role)
    equipment = [gear,badge,collar]
    if role == "archer":
        from villagers.steppe_bow_source import fitted_bow
        equipment.append(fitted_bow(palms[0]))
    elif role == "shield_swordsman":
        equipment.append(fitted_sabre(palms[1]))
        cut_covered_coat(coat)
    skin = visible_skin(body, role)
    if role == "shield_swordsman":
        seat_sabre_fingers(skin, palms[1])
    bpy.data.objects.remove(body, do_unlink=True)
    garment_parts = [obj for obj in clothing if "gathered waist and seat" not in obj.name]
    for obj in clothing:
        if obj not in garment_parts:
            bpy.data.objects.remove(obj, do_unlink=True)
    for obj in (*equipment, skin):
        obj.parent = rig
        if not any(mod.type == "ARMATURE" for mod in obj.modifiers):
            obj.modifiers.new("Anatomical donor skin", "ARMATURE").object = rig
    model = merge([*garment_parts, *boots, *equipment, skin])
    model.data.calc_loop_triangles()
    print(f"[steppe-infantry] {identity}: {len(model.data.loop_triangles)} triangles in {len(model.data.uv_layers)} UV set",flush=True)
    scene.frame_set(1)
    rig.data.pose_position = "POSE"
    return model
