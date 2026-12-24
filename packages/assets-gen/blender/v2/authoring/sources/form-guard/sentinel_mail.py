"""Swept panels, rolled edges and woven link bands for the Aegis infantry."""

from math import cos, sin, tau

import bpy
import numpy as np
from mathutils import Vector


def paint(name, color, metal=0, rough=0.55, grain=210, variation=0.23):
    key = "Guard / " + name
    if key in bpy.data.materials:
        return bpy.data.materials[key]
    m = bpy.data.materials.new(key)
    m.diffuse_color = (*color, 1)
    m.metallic = metal
    m.roughness = rough
    m.use_nodes = True
    t = m.node_tree
    bs = t.nodes.get("Principled BSDF")
    for k, v in [("Base Color", (*color, 1)), ("Metallic", metal), ("Roughness", rough)]:
        bs.inputs[k].default_value = v

    def node(s, x, y):
        n = t.nodes.new("ShaderNode" + s)
        n.location = x, y
        return n

    coord = node("TexCoord", -1090, 120)

    def noise(freq, y):
        n = node("TexNoise", -840, y)
        n.inputs["Scale"].default_value = freq
        n.inputs["Detail"].default_value = 3.5
        t.links.new(coord.outputs["Object"], n.inputs["Vector"])
        return n.outputs["Fac"]

    dye = node("ValToRGB", -560, 170)
    for e, k in zip(dye.color_ramp.elements, (-1, 1)):
        e.color = (*(v * (1 + k * variation) for v in color), 1)
        e.position = 0.5 + 0.25 * k
    t.links.new(noise(grain * 0.11, 200), dye.inputs[0])
    t.links.new(dye.outputs["Color"], bs.inputs["Base Color"])
    bump = node("Bump", -490, -160)
    bump.inputs["Distance"].default_value = 0.00038
    bump.inputs["Strength"].default_value = 0.21 if metal < 0.6 else 0.095
    t.links.new(noise(grain, -150), bump.inputs["Height"])
    t.links.new(bump.outputs["Normal"], bs.inputs["Normal"])
    return m


class Forge:
    def __init__(self):
        self.v = []
        self.f = []
        self.indices = []
        self.m = []

    def panel(self, rows, mat, wrap=True, reverse=False):
        n = len(rows[0])
        off = len(self.v)
        if mat not in self.m:
            self.m.append(mat)
        for i, row in enumerate(rows):
            self.v.extend(row)
            if i:
                for j in range(n if wrap else n - 1):
                    a = off + n * (i - 1) + j
                    b = off + n * (i - 1) + (j + 1) % n
                    f = (a, b, b + n, a + n)
                    self.f.append(f[::-1] if reverse else f)
                    self.indices.append(self.m.index(mat))
        return self

    def pipe(self, pts, r, mat, loop=False, n=8):
        p = list(map(Vector, pts))
        rows = []
        for i, q in enumerate(p):
            d = (
                p[(i + 1) % len(p) if loop else min(i + 1, len(p) - 1)] - p[i - 1 if loop or i else i]
            ).normalized()
            if i == 0:
                x = d.orthogonal().normalized()
            y = d.cross(x).normalized()
            x = y.cross(d).normalized()
            rows.append([q + r * (x * cos(tau * j / n) + y * sin(tau * j / n)) for j in range(n)])
        if loop:
            k = min(range(n), key=lambda j: (rows[-1][0] - rows[0][j]).length)
            rows.append(rows[0][k:] + rows[0][:k])
        return self.panel(rows, mat)

    def stud(self, q, r, mat):
        rows = []
        for phi in (-1.55, -0.98, -0.48, 0, 0.48, 0.98, 1.55):
            rows.append(
                [
                    Vector(q) + r * Vector((cos(a) * cos(phi), sin(a) * cos(phi), sin(phi)))
                    for a in angles(12)
                ]
            )
        return self.panel(rows, mat)

    def finish(self, name, thick=0):
        return mesh(name, self.v, self.f, self.m, self.indices, thick)


def mesh(name, v, f, m, indices=None, thick=0):
    geo = bpy.data.meshes.new(name)
    geo.from_pydata(v, [], f)
    for mat in m:
        geo.materials.append(mat)
    if indices is not None:
        geo.polygons.foreach_set("material_index", np.asarray(indices, "i"))
    geo.polygons.foreach_set("use_smooth", np.ones(len(geo.polygons), bool))
    o = bpy.data.objects.new(name, geo)
    bpy.context.collection.objects.link(o)
    if thick:
        mod = o.modifiers.new("Lining", "SOLIDIFY")
        mod.thickness = thick
    return o


def angles(n):
    return [i * tau / n for i in range(n)]


def mail(name, rows, closed=True):
    """Alternating ring inclinations in the local drape frame, at ~11 x 7.5 mm pitch."""
    p = np.array(rows)

    def unit(v):
        return v / np.maximum(1e-9, np.linalg.norm(v, axis=-1, keepdims=True))

    u = unit(np.roll(p, -1, axis=1) - np.roll(p, 1, axis=1)) if closed else unit(np.gradient(p, axis=1))
    w = unit(np.cross(u, np.gradient(p, axis=0)))
    v = unit(np.cross(w, u))
    signs = np.where(np.arange(len(p)) % 2, 1, -1)[:, None, None]
    p = p + w * 0.0026
    if closed:
        p = p + u * 0.00265 * signs
    axis = unit(w + signs * v * 0.74)
    v = np.cross(axis, u)
    a = np.arange(12) * tau / 12
    b = np.arange(5) * tau / 5
    spoke = u[..., None, :] * np.cos(a)[:, None] + v[..., None, :] * np.sin(a)[:, None]
    wire = 0.0013
    verts = (
        p[..., None, None, :]
        + spoke[..., None, :] * (0.0059 + wire * np.cos(b)[:, None])
        + axis[..., None, None, :] * wire * np.sin(b)[:, None]
    )
    i = np.arange(verts.size // 3).reshape(-1, len(a), len(b))
    j = np.roll(i, -1, 1)
    faces = np.stack((i, j, np.roll(j, -1, 2), np.roll(i, -1, 2)), axis=-1)
    return mesh(
        name,
        verts.reshape((-1, 3)),
        faces.reshape((-1, 4)),
        [paint("Burnished mail", (0.24, 0.218, 0.2), 0.77, 0.39)],
    )
