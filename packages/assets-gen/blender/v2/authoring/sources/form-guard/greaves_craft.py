"""Leatherwork at the cutting table: dimensions in cm, outputs in world metres."""

from math import cos, pi, sin, tau

import bpy
from mathutils import Vector as V


def interval(n, a=0, b=1):
    return [a + (b - a) * i / n for i in range(n + 1)]


def material(name, color, rough=0.49, metal=0):
    mat = bpy.data.materials.new("Girdle · " + name)
    mat.diffuse_color = (*color, 1)
    mat.use_nodes = True
    mat.roughness = rough
    mat.metallic = metal
    nt = mat.node_tree
    bs = nt.nodes.get("Principled BSDF")
    bs.inputs["Base Color"].default_value = mat.diffuse_color
    bs.inputs["Metallic"].default_value = metal
    bs.inputs["Roughness"].default_value = rough
    if rough < 0.4:
        return mat

    def node(t, x, y):
        nd = nt.nodes.new("ShaderNode" + t)
        nd.location = (x, y)
        return nd

    tc = node("TexCoord", -1150, 200)

    def grain(scale, y):
        noise = node("TexNoise", -890, y)
        noise.inputs["Scale"].default_value = scale
        noise.inputs["Detail"].default_value = 3.5
        nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])
        return noise.outputs["Fac"]

    ramp = node("ValToRGB", -560, 250)
    for stop, t, gain in zip(ramp.color_ramp.elements, [0.21, 0.79], [0.67, 1.31]):
        stop.position = t
        stop.color = (*(v * gain for v in color), 1)
    nt.links.new(grain(55, 250), ramp.inputs[0])
    nt.links.new(ramp.outputs[0], bs.inputs["Base Color"])
    bump = node("Bump", -500, -180)
    bump.inputs["Strength"].default_value = 0.24 if rough > 0.6 else 0.15
    bump.inputs["Distance"].default_value = 0.0007
    nt.links.new(grain(560, -170), bump.inputs["Height"])
    nt.links.new(bump.outputs[0], bs.inputs["Normal"])
    return mat


class Dyes:
    def __init__(self, f):
        self.blue = material("Woad", (0.020, 0.033, 0.125), 0.73)
        self.braid = material("Ochre silk", (0.54, 0.285, 0.066), 0.48, 0.2)
        self.gold = material("Buckles", (0.54, 0.285, 0.066), 0.29, 0.74)
        self.iron = material("Hauberk", (0.078, 0.066, 0.057), 0.32, 0.77)
        self.hide = material(
            "Oxblood" if f else "Chestnut", (0.227, 0.052, 0.031) if f else (0.14, 0.052, 0.022)
        )
        self.dark = material("Burnished", (0.061, 0.021, 0.012))
        self.oil = material("Waxed calf", (0.135, 0.042, 0.017))
        self.seam = material("Cut edge", (0.312, 0.12, 0.048))
        self.sole = material("Oak bark", (0.022, 0.012, 0.009), 0.59)
        self.flax = material("Flax thread", (0.51, 0.295, 0.117))
        self.linen = material("Wool", (0.072, 0.049, 0.042) if f else (0.064, 0.052, 0.045), 0.79)


class Panel:
    def __init__(self, bone, name):
        self.name = "Lower | " + bone + " | " + name
        self.vertices = []
        self.faces = []
        self.slots = []
        self.index = []

    def surface(self, m, rows, loop=False, caps=False, reverse=False):
        if m not in self.slots:
            self.slots.append(m)
        slot = self.slots.index(m)
        idx = len(self.vertices)
        n = len(rows[0])
        self.vertices.extend(tuple(c * 0.01 for c in p) for row in rows for p in row)

        def face(*f):
            self.faces.append(f[::-1] if reverse else f)
            self.index.append(slot)

        if caps:
            face(*reversed(range(idx, idx + n)))
        for j in range(len(rows) - 1):
            for a in range(n if loop else n - 1):
                b = (a + 1) % n
                face(idx + a, idx + b, idx + b + n, idx + a + n)
            idx += n
        if caps:
            face(*range(idx, idx + n))

    def pipe(self, m, path, r, n=7, closed=False):
        pts = list(map(V, path))
        rows = []
        arm = None
        for i, p in enumerate(pts):
            direction = (
                pts[(i + 1) % len(pts) if closed else min(i + 1, len(pts) - 1)]
                - pts[i - 1 if i or closed else 0]
            ).normalized()
            if arm is None:
                arm = direction.orthogonal()
            side = direction.cross(arm).normalized()
            arm = side.cross(direction)
            rows.append([p + r * (cos(a) * arm + sin(a) * side) for a in interval(n, 0, tau)[:-1]])
        self.surface(m, rows + rows[:1] if closed else rows, True, not closed)

    def stud(self, m, center, r):
        self.surface(
            m,
            [
                [
                    V(center) + r * V((cos(t) * sin(a), -cos(t) * cos(a), sin(t)))
                    for a in interval(12, 0, tau)[:-1]
                ]
                for t in interval(7, -1.49, 1.49)
            ],
            True,
            True,
        )

    def buckle(self, d, p, w, h, r):
        """Rounded forged frame. p(u,v,depth) projects to the local strap."""
        edge = []
        for i, (x, y) in enumerate([(1, 1), (-1, 1), (-1, -1), (1, -1)]):
            for a in interval(5, i * pi / 2, (i + 1) * pi / 2):
                edge.append(p(x * (w / 2 - r) + r * cos(a), y * (h / 2 - r) + r * sin(a), r))
        self.pipe(d.gold, edge, r, 10, True)
        self.pipe(d.gold, [p(-w * 0.54, 0, r * 2), p(-w * 0.42, 0, r * 2), p(0, 0, r * 0.67)], r * 0.59)
        self.stud(d.gold, p(0, 0, r * 0.63), r * 0.72)

    def finish(self):
        mesh = bpy.data.meshes.new(self.name)
        mesh.from_pydata(self.vertices, [], self.faces)
        for slot in self.slots:
            mesh.materials.append(slot)
        mesh.polygons.foreach_set("material_index", self.index)
        mesh.polygons.foreach_set("use_smooth", [True] * len(self.index))
        mesh.update()
        obj = bpy.data.objects.new(self.name, mesh)
        bpy.context.collection.objects.link(obj)
        return obj
