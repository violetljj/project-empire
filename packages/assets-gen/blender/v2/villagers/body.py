"""Fit garments and tools to the shared anatomically weighted human base."""

from math import cos, sin, tau

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import barycentric_transform

from mesh import UV_SURFACE

SCALE = 1.80 / 1.9021207094
GAME_SCALE = .39
CUFF_POSITION = .59


def ease(a, b, value):
    t = max(0.0, min(1.0, (value - a) / (b - a)))
    return t * t * (3.0 - 2.0 * t)


def select(*objects):
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objects[-1]


def fit(position):
    x, y, z = position
    sign = 1 if x >= 0 else -1
    arm = ease(.26, .49, abs(x)) * ease(.72, .86, z)
    y += sign * .034 * arm
    y += .018 * ease(1.52, 1.72, z)
    if z < .64:
        shank = 1.0 - ease(.30, .64, z)
        calf = ease(.17, .32, z) * (1.0 - ease(.44, .62, z))
        center_x = sign * (.191 - .037 * ease(.12, .56, z))
        x -= sign * .012 * shank + .095 * calf * (x - center_x)
        y -= .070 * calf * (y - .080)
    return Vector(((x + .00115) * SCALE, y * SCALE, z * SCALE))


def head_proportions(point):
    x, y, z = point
    blend = ease(1.56, 1.68, z / SCALE)
    return Vector((x * (1 - .085 * blend), y * (1 - .035 * blend),
                   z - .082 * max(0, z - 1.577 * SCALE)))


def soften_skin(skin):
    for surface in set(skin.data.materials):
        bsdf = surface.node_tree.nodes.get("Principled BSDF")
        source = bsdf.inputs["Base Color"].links[0].from_node
        image = source.image
        rgba = np.empty((image.size[1], image.size[0], 4), dtype=np.float32)
        image.pixels.foreach_get(rgba.ravel())
        rgb = rgba[..., :3]
        luma = rgb @ np.array((.2126, .7152, .0722), dtype=np.float32)
        rgb[:] = np.minimum(.98, (.76 * rgb + .24 * luma[..., None]) * 1.035)
        toned = bpy.data.images.new("Villager skin pigment", *image.size, alpha=True)
        toned.colorspace_settings.name = image.colorspace_settings.name
        toned.pixels.foreach_set(rgba.ravel())
        toned.pack()
        source.image = toned


def shell(name, vertices, faces, *, bone=None, body=None, lower=False):
    data = bpy.data.meshes.new(name)
    data.from_pydata(vertices, [], faces)
    data.update()
    obj = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(obj)
    if bone:
        obj.vertex_groups.new(name=bone).add(range(len(data.vertices)), 1.0, "REPLACE")
    elif body:
        transfer_weights(body, obj, lower=lower)
    return obj


def torso_faces(vertices, faces):
    return [face for face in faces if all(abs(vertices[i].x) < .275*SCALE and vertices[i].z < 1.18*SCALE for i in face)]


def transfer_weights(source, dest, *, lower=False):
    source.data.calc_loop_triangles()
    vertex_list = [v.co for v in source.data.vertices]
    triangles_list = [tuple(f.vertices) for f in source.data.loop_triangles]
    if lower:
        triangles_list = torso_faces(vertex_list, triangles_list)
    spatial = BVHTree.FromPolygons(vertex_list, triangles_list, all_triangles=True)
    groups = [dest.vertex_groups.new(name=g.name) for g in source.vertex_groups]
    basis = (Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1)))
    for vertex in dest.data.vertices:
        mapped = vertex.co.copy()
        # The split lower panels follow the hip and upper legs, with the hem following the near thigh.
        where, _, face, _ = spatial.find_nearest(mapped)
        indices = triangles_list[face]
        weights = [max(0., w) for w in barycentric_transform(where, *(vertex_list[i] for i in indices), *basis)]
        totals = {}
        for index, weight in zip(indices, weights, strict=True):
            for item in source.data.vertices[index].groups:
                totals[item.group] = totals.get(item.group, 0.) + weight * item.weight
        selected = sorted(totals, key=totals.get, reverse=True)[:4]
        mass = sum(totals[k] for k in selected)
        for idx in selected:
            if totals[idx] > 0:
                groups[idx].add([vertex.index], totals[idx] / mass, "REPLACE")


def fit_lower_tunic(body, points):
    body.data.calc_loop_triangles()
    verts = [v.co for v in body.data.vertices]
    faces = torso_faces(verts, [tuple(t.vertices) for t in body.data.loop_triangles])
    surface = BVHTree.FromPolygons(verts, faces, all_triangles=True)
    adjusted = []
    for point in points:
        placed = fit(point)
        center = fit((0., .018, point[2]))
        outward = placed - center
        ray = outward.normalized()
        front = center + ray * .6
        hit, _, _, _ = surface.ray_cast(front, -ray, .61)
        clearance = .011 + .032*(1-ease(.86,1.10,point[2]))
        if hit is not None and (hit - center).dot(ray) > outward.length - clearance:
            placed = hit + clearance * ray
        adjusted.append(placed)
    return adjusted


def arm_section(x):
    sign = 1 if x > 0 else -1
    shoulder = Vector((sign*.226,.042,1.463))
    elbow = Vector((sign*.338,.042,1.217))
    wrist = Vector((sign*.459,.001,1.007))
    return shoulder, elbow, wrist


def cloth_turnbacks(body, tunic):
    body.data.calc_loop_triangles()
    surface = BVHTree.FromPolygons([v.co for v in body.data.vertices],
                                  [p.vertices for p in body.data.loop_triangles], all_triangles=True)
    parts = []
    sides = 10
    for sign in (1,-1):
        shoulder, elbow, wrist = arm_section(sign)
        for title, center, axis, shell_radius, profile, tag in (
            ("Outer sleeve facing", shoulder.lerp(elbow,.60), (elbow-shoulder).normalized(), .067,
             ((-.029,.004),(.010,.013),(.022,.004)), tunic),
            ("Rolled linen cuff", elbow.lerp(wrist,CUFF_POSITION),
             (wrist-elbow).normalized(), .053, ((-.028,.004),(.003,.015),(.025,.005)), "linen_edge"),
            ("Folded boot rim", Vector((sign*.180,.075,.291)), Vector((0,0,1)), .065,
             ((-.022,.007),(-.005,.014),(.015,.005)), "boot_edge"),
        ):
            basis_a = axis.cross(Vector((0,1,0))).normalized()
            basis_b = axis.cross(basis_a).normalized()
            pts, faces, chart = [], [], []
            for row,(shift,margin) in enumerate(profile):
                origin = fit(center+shift*axis)
                for j in range(sides):
                    angle = tau*j/sides
                    radial = cos(angle)*basis_a+sin(angle)*basis_b
                    hit,_,_,_ = surface.ray_cast(origin+radial*.105,-radial,.108)
                    span = (hit-origin).dot(radial) if hit is not None else shell_radius*SCALE
                    span = max(shell_radius*.64*SCALE,min(shell_radius*1.25*SCALE,span))
                    pts.append(origin+radial*(span+margin*SCALE))
                    if row < len(profile)-1:
                        a,b = row*sides+j,row*sides+(j+1)%sides
                        faces.append((a,b,b+sides,a+sides))
                        u0,u1 = j/sides,(j+1)/sides
                        v0,v1 = row/(len(profile)-1),(row+1)/(len(profile)-1)
                        chart.append(((u0,v0),(u1,v0),(u1,v1),(u0,v1)))
            obj = shell(title, pts, faces, body=body)
            parts.append((obj, [tag]*len(faces), "sleeve", chart))
    return parts


def adapt_boots(body):
    # Compress the outline between the individual toes into a continuous leather last.
    neighbors = [[] for _ in body.data.vertices]
    for edge in body.data.edges:
        a, b = edge.vertices
        neighbors[a].append(b)
        neighbors[b].append(a)
    for _ in range(3):
        old = [v.co.copy() for v in body.data.vertices]
        for v, adjacent in zip(body.data.vertices, neighbors, strict=True):
            _, y, z = v.co / SCALE
            weight = .44 * (1 - ease(.038, .108, z)) * (1 - ease(-.067, -.009, y))
            if weight > 0 and adjacent:
                target = sum((old[i] for i in adjacent), Vector()) / len(adjacent)
                v.co = v.co.lerp(target, weight)
                if old[v.index].z < .002:
                    v.co.z = old[v.index].z

    # Keep an actual leather last and cuff at the ankle instead of a tight return over the toes.
    for v in body.data.vertices:
        x,y,z = v.co / SCALE
        if z < .31:
            sign = 1 if x > 0 else -1
            width = .089 * (1 - ease(.23, .31, z))
            center = sign * .178 * SCALE
            v.co.x += (v.co.x - center) * width
            v.co.y += (v.co.y - .051 * SCALE) * (.068 * (1 - ease(.10, .26, z)))
        if abs(x) < .288 or not 1.01 < z < 1.44:
            continue
        shift = 1 if x > 0 else -1
        shoulder = Vector((shift*.226,.041,1.464))
        wrist = Vector((shift*.459,.001,1.007))
        arm = wrist - shoulder
        t = (Vector((x,y,z))-shoulder).dot(arm) / arm.length_squared
        radius = v.co - SCALE * (shoulder + t*arm)
        wrist_fold = sum(.0046*max(0,1-abs(t-b)/.09)**2 for b in (.57,.76,.90))
        v.co += radius.normalized() * (wrist_fold * SCALE)


def body_tags(obj, tunic):
    for polygon in obj.data.polygons:
        point = polygon.center / SCALE
        x, _, z = point
        shoulder, elbow, wrist = arm_section(x)
        sleeve_border = shoulder.lerp(elbow,.63)
        wrist_border = elbow.lerp(wrist, CUFF_POSITION)
        is_arm = abs(x) > .24 and z > .72
        if (z > 1.564 and abs(x) < .13) or (is_arm and (point-wrist_border).dot(wrist-elbow) > 0):
            yield None
        elif z <= .293:
            yield "sole" if z < .052 else "boot"
        elif z < .988:
            yield "smoke"
        elif is_arm and (point-sleeve_border).dot(elbow-shoulder) > 0:
            yield "linen"
        elif tunic == "steppe_tunic" and point.y < -.035 and 1.14 < z < 1.49 and abs(x + 1.08*(z - 1.34)) < .022:
            yield "steppe_binding"
        else:
            yield tunic


def body_subset(obj, tags, *, skin):
    part = obj.copy()
    part.data = obj.data.copy()
    part.name = "Skin" if skin else "Fitted linen and boots"
    bpy.context.collection.objects.link(part)
    work = bmesh.new()
    work.from_mesh(part.data)
    remove = [face for face, tag in zip(work.faces, tags, strict=True) if (tag is None) != skin]
    bmesh.ops.delete(work, geom=remove, context="FACES")
    work.to_mesh(part.data)
    work.free()
    part.data.update()
    if not skin:
        part.data.materials.clear()
        for uv in list(part.data.uv_layers):
            part.data.uv_layers.remove(uv)
    else:
        part.data.uv_layers[0].name = UV_SURFACE
    return part


def merge(objects):
    select(*objects)
    if len(objects) > 1:
        bpy.ops.object.join()
    return objects[-1]
