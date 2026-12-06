"""Fit the original felt caps, riding coats and line lamellar to the shared male rig."""

import bpy
from mathutils import Vector
from mathutils.geometry import convex_hull_2d

from task269_militia import strip_belt_lining
from task269_militia_steppe import riding_panels
from task269_militia_steppe_shield import shield as fitted_shield
from task269_skirmisher import javelin, spear_skin
from task269_skirmisher_livery import neutral_canvas, snip, team_face
from unit_mesh import UnitMesh
from villagers import steppe_infantry as cloth, steppe_infantry_kit as kit
from villagers.body import head_proportions, merge, shell


def leather_and_felt(brush, charts):
    obj = shell(brush.name, brush.vertices, brush.faces)
    for name, indices in brush.groups.items():
        obj.vertex_groups.new(name=name).add(indices, 1, "REPLACE")
    kit.paint(brush, obj, charts)
    return obj


def round_shield(base, palm, binding, scratch):
    """Seat a fitted plank shell under the regiment's shallow circular wicker facing."""
    (board, canvas, handle), (origin, across, high, outward) = fitted_shield(palm, binding)
    brush = UnitMesh("Line shield · the regiment's woven facing and center boss")
    charts, axes = kit.shield(brush, base, palm)
    center, right, up, normal = axes
    # Intersect each ray with the source shield's actual convex rim. The perimeter
    # changes from a heater to a circle; its thickness, board mesh and grip survive.
    plane = [Vector(((v.co-origin).dot(across), (v.co-origin).dot(high))) for v in board.data.vertices]
    hull = [plane[i] for i in convex_hull_2d(plane)]
    for part in (board, canvas):
        for v in part.data.vertices:
            p = v.co-origin
            xy = Vector((p.dot(across), p.dot(high)))
            if xy.length > .0001:
                ray = xy.normalized()
                cuts = []
                for a, b in zip(hull, hull[1:]+hull[:1]):
                    edge = b-a
                    denom = ray.cross(edge)
                    if abs(denom) > 1e-7:
                        t = a.cross(edge)/denom
                        u = a.cross(ray)/denom
                        if t > 0 and -.0001 <= u <= 1.0001:
                            cuts.append(t)
                if not cuts:
                    raise ValueError("Missing source shield boundary")
                xy *= .278/min(cuts)
            bulge = .026*(1-min(1., xy.length/.281)**2)
            v.co = center + right*xy.x + up*xy.y + normal*(bulge-.009+max(-.016,min(.001,.60*p.dot(outward))))
        part.data.update()
    # The outer wicker is continuous up to 94% of the radius. Trim only the
    # skin of the original board that is entirely covered by this fitted layer.
    buried = set()
    for f in board.data.polygons:
        p = f.center-center
        if f.normal.dot(normal) > .58 and (p-normal*p.dot(normal)).length < .246:
            buried.add(f.index)
    snip(board, buried)
    # The handle already fits the palm. The old procedural handle, rim and back
    # are discarded: the board above is the single structural body of this shield.
    bpy.data.objects.remove(canvas, do_unlink=True)
    face = leather_and_felt(brush, charts)
    keep = set(list(charts)[:1+2*24])  # woven disk and its outer woven annulus
    boss = max(charts)+1
    keep.update(range(boss, boss+16))
    snip(face, {f.index for f in face.data.polygons}-keep)
    dye = len(face.data.materials)
    face.data.materials.append(binding.data.materials["MAT_TEAM_COLOR"])
    for poly in face.data.polygons:
        # Wicker remains on the outer annulus. The dyed central field is woven
        # cloth, mounted under the boss and white clan mark.
        if poly.index <= 24:
            uv = [((.5+.95*(face.data.vertices[i].co-center).dot(right)),
                   (.5+.95*(face.data.vertices[i].co-center).dot(up))) for i in poly.vertices]
            team_face(face, poly, dye, binding, uv)
        if poly.normal.dot(normal) < 0:
            poly.flip()
    return [board, handle, face, kit.shield_mark(*axes, scratch)]


def fitted_gear(base, coat, binding, palms, pike, scratch):
    brush = UnitMesh("Steppe line · weighted cap and lamellar")
    role = "spearman" if pike else "shield_swordsman"
    kit.hat(brush, role)
    chart = {} if pike else kit.lamellar(brush, coat)
    armor = leather_and_felt(brush, chart)
    if not pike:
        # The shared kit painter uses a named material. Give the steel kit its own
        # name before painting the wicker, so its original metal/roughness survive.
        armor.data.materials[0].name = "Steppe line lamellar and iron_equipment"
        for i in chart:
            f = armor.data.polygons[i]
            radial = Vector((f.center.x, f.center.y-.028, 0))
            if f.normal.dot(radial) < 0:
                f.flip()
        armor.data.update()
        return armor, [*round_shield(base, palms[0], binding, scratch), kit.fitted_sabre(palms[1])]
    source = spear_skin()
    coords = source[0]
    # Keep the released spear's reach above the forward hand and fit the connected
    # hero prop along its previous axis. The lower ferrule clears the boot in run.
    coords[:, 2] *= 1.985/coords[:, 2].max()
    shaft = javelin(source, "Steppe line · source ash and steel spear", palms[1],
                    Vector((.10,-.23,.98)).normalized(), "Hand.R", .633)
    return armor, [shaft, cloth.centre_mark(coat, scratch, role)]


def prepare_legs(pieces, boots, rig):
    for side in ("L", "R"):
        leg = next(p for p in pieces if f"{side} tapered leg" in p.name)
        knee = rig.data.bones["Shin."+side].head_local
        for v in leg.data.vertices:
            fold = max(0., 1-abs(v.co.z-knee.z)/.105)
            back = min(1., max(0., (v.co.y-knee.y-.012)/.060))
            v.co.y -= .014*fold*back
        leg.data.update()
        boot = next(p for p in boots if f"leather {side}" in p.name)
        foot = boot.vertex_groups["Foot."+side]
        for v in boot.data.vertices:
            if v.co.z < .187:
                for g in list(v.groups):
                    boot.vertex_groups[g.group].remove([v.index])
                foot.add([v.index], 1., "REPLACE")


def dress(base, rig, pike, scratch):
    role = "spearman" if pike else "shield_swordsman"
    rig.data.pose_position = "REST"
    for v in base.data.vertices:
        v.co = head_proportions(v.co)
    base.data.update()
    pieces, robe, boots = cloth.load_clothes(rig)
    coat = next(p for p in robe if "riding skirts" in p.name)
    binding = next(p for p in robe if "placket" in p.name)
    sleeves = [p for p in robe if "sleeve" in p.name]
    strip_belt_lining(next(p for p in robe if "waist strap" in p.name))
    prepare_legs(pieces, boots, rig)
    neutral_canvas(binding)
    cloth.dyes([coat, *sleeves], "b09770" if pike else "836e60")
    cloth.gather_skirt(coat, role)
    cloth.fit_riding_vents(coat)
    cloth.sewn_shoulders(base, coat, sleeves)
    palms = kit.grip_centers(base, role)
    rig["right_grip_point"] = tuple(palms[1])
    if not pike:
        rig["left_grip_point"] = tuple(palms[0])
    armor, gear = fitted_gear(base, coat, binding, palms, pike, scratch)
    cloth.widen_binding(binding, coat, armor, role)
    collar = cloth.turned_neck(base, coat, binding)
    riding_panels(coat, binding)
    if pike:
        dyed = len(coat.data.materials)-1
        for f in coat.data.polygons:
            x, y, z = f.center
            if abs(x) < .157 and abs(y-.025) > .08 and 1.055 < z < 1.455:
                uv = [(.50+1.65*coat.data.vertices[i].co.x,
                       .12+1.90*(coat.data.vertices[i].co.z-1.04)) for i in f.vertices]
                team_face(coat, f, dyed, binding, uv)
    else:
        cloth.cut_covered_coat(coat)
    skin = cloth.visible_skin(base, role)
    if not pike:
        cloth.seat_sabre_fingers(skin, palms[1])
    hip = next(p for p in pieces if "gathered waist and seat" in p.name)
    garments = [p for p in pieces if p != hip]
    bpy.data.objects.remove(hip, do_unlink=True)
    bpy.data.objects.remove(base, do_unlink=True)
    extras = [armor, *gear, collar, skin]
    for p in extras:
        p.parent = rig
        if not any(mod.type == "ARMATURE" for mod in p.modifiers):
            p.modifiers.new("Anatomical donor skin", "ARMATURE").object = rig
    return merge([*garments, *boots, *extras])
