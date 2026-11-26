"""Build one faceted, rigidly weighted mesh per unit in its rest coordinate system."""

from math import cos, pi, sin

import bpy
from mathutils import Vector

from common_utils import make_pbr_material, make_team_color_material


def unit_palette():
    # Shared pigments keep the six silhouettes readable on one battlefield.
    pigments = {
        "buff": (.83, .61, .31), "linen": (.84, .72, .48), "umber": (.19, .082, .039),
        "leather": (.39, .17, .066), "ink": (.048, .038, .044), "iron": (.22, .28, .31),
        "steel": (.52, .61, .61), "brass": (.78, .49, .15), "skin": (.71, .37, .20),
        "hair": (.16, .065, .031), "sage": (.22, .32, .18), "bay": (.38, .15, .062),
        "dapple": (.42, .40, .34), "hooves": (.12, .095, .077),
    }
    palette = {}
    for name, rgb in pigments.items():
        metal = {"iron": .42, "steel": .50, "brass": .48}.get(name, 0.0)
        palette[name] = make_pbr_material("MAT_UNIT_" + name.upper(), (*rgb, 1), .52 if metal else .85, metal)
    palette["team"] = make_team_color_material()
    return palette


class UnitMesh:
    def __init__(self, name):
        self.name = name
        self.vertices = []
        self.faces = []
        self.face_materials = []
        self.groups = {}
        self.bones = {}
        self.palette = unit_palette()

    def bone(self, name, origin, parent=None):
        self.bones[name] = (Vector(origin), parent)

    def brush(self, bone, height=0):
        return Brush(self, bone, Vector((0, 0, height)))

    def assemble(self):
        """Center the bind geometry and bone pivots together before adding inverse binds."""
        bounds = list(zip(*self.vertices))
        shift = Vector((-(min(bounds[0]) + max(bounds[0])) / 2,
                        -(min(bounds[1]) + max(bounds[1])) / 2, -min(bounds[2])))
        data = bpy.data.meshes.new(self.name)
        data.from_pydata([v + shift for v in self.vertices], [], self.faces)
        data.update()
        model = bpy.data.objects.new(self.name, data)
        bpy.context.collection.objects.link(model)
        for material in dict.fromkeys(self.face_materials):
            data.materials.append(self.palette[material])
        slots = {slot.name: i for i, slot in enumerate(data.materials)}
        for face, material in zip(data.polygons, self.face_materials):
            face.material_index = slots[self.palette[material].name]
        for name, indices in self.groups.items():
            model.vertex_groups.new(name=name).add(indices, 1, 'REPLACE')

        rig = bpy.data.armatures.new(self.name + " skeleton")
        arm = bpy.data.objects.new(self.name + " rig", rig)
        bpy.context.collection.objects.link(arm)
        bpy.context.view_layer.objects.active = arm
        bpy.ops.object.mode_set(mode='EDIT')
        for name, (pivot, parent) in self.bones.items():
            bone = rig.edit_bones.new(name)
            bone.head = pivot + shift
            # Uniform local axes let animator-authored degrees refer to the model axes.
            bone.tail = bone.head + Vector((0, .045, 0))
            if parent:
                bone.parent = rig.edit_bones[parent]
        bpy.ops.object.mode_set(mode='OBJECT')
        model.parent = arm
        deform = model.modifiers.new("Rigid joints", 'ARMATURE')
        deform.object = arm
        return arm


class Brush:
    """Solids specified in the model's bind pose; each solid follows one joint."""
    def __init__(self, mesh, bone, offset):
        self.mesh, self.bone, self.offset = mesh, bone, offset

    def solid(self, vertices, faces, material):
        points = [Vector(p) + self.offset for p in vertices]
        base = len(self.mesh.vertices)
        self.mesh.vertices.extend(points)
        self.mesh.groups.setdefault(self.bone, []).extend(range(base, base + len(points)))
        # The sections below are convex. Orient caps and side panels outwards.
        center = sum(points, Vector((0, 0, 0))) / len(points)
        for face in faces:
            a, b, c = (points[i] for i in face[:3])
            outward = (b - a).cross(c - a).dot(a - center) >= 0
            loop = face if outward else reversed(face)
            self.mesh.faces.append(tuple(base + i for i in loop))
            self.mesh.face_materials.append(material)

    def sections(self, rings, material, caps=(True, True)):
        count = len(rings[0])
        faces = [tuple(range(count - 1, -1, -1))] if caps[0] else []
        for level in range(len(rings) - 1):
            for i in range(count):
                a = level * count + i
                b = level * count + (i + 1) % count
                faces.append((a, b, b + count, a + count))
        if caps[1]:
            faces.append(tuple(range((len(rings) - 1) * count, len(rings) * count)))
        self.solid([p for ring in rings for p in ring], faces, material)

    def loft(self, levels, material, sides=6, caps=(True, True)):
        # Each section stores center x/y, height, and two horizontal radii.
        rings = []
        for x, y, z, rx, ry in levels:
            rings.append([(x + rx * cos((i + .5) * 2 * pi / sides),
                           y + ry * sin((i + .5) * 2 * pi / sides), z) for i in range(sides)])
        self.sections(rings, material, caps)

    def rod(self, start, end, r0, r1, material, sides=5, caps=(True, True)):
        a, b = Vector(start), Vector(end)
        axis = (b - a).normalized()
        side = axis.cross(Vector((0, 0, 1)))
        if side.length < .001:
            side = Vector((1, 0, 0))
        side.normalize()
        up = axis.cross(side)
        rings = [[p + radius * (cos(i*2*pi/sides) * side + sin(i*2*pi/sides) * up)
                  for i in range(sides)] for p, radius in [(a, r0), (b, r1)]]
        self.sections(rings, material, caps)

    def plate(self, outline, thickness, material):
        d = Vector(thickness) / 2
        self.sections([[Vector(p) - d for p in outline], [Vector(p) + d for p in outline]], material)

    def jewel(self, center, radii, material):
        x, y, z = center
        a, b, c = radii
        self.solid([(x+a,y,z), (x,y+b,z), (x-a,y,z), (x,y-b,z), (x,y,z+c), (x,y,z-c)],
                   [(i,(i+1)%4,j) for j in [4,5] for i in range(4)], material)
