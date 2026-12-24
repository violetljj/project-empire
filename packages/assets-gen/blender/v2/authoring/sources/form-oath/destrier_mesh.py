"""Constructive metrology for the bay. No linked meshes, images or add-ons."""

from math import cos, sin, tau

import bmesh
import bpy
from mathutils import Vector


def material(label, c, r=0.45, metal=0, nap=0):
    m = bpy.data.materials.new("Stud • " + label)
    m.use_nodes = True
    m.diffuse_color = (*c, 1)
    bs = m.node_tree.nodes.get("Principled BSDF")
    bs.inputs["Base Color"].default_value = m.diffuse_color
    bs.inputs["Metallic"].default_value = metal
    bs.inputs["Roughness"].default_value = r
    if nap:
        ns = m.node_tree.nodes
        link = m.node_tree.links.new
        tex = ns.new("ShaderNodeTexNoise")
        tex.location = (-540, -310)
        tex.inputs["Scale"].default_value = nap
        tex.inputs["Detail"].default_value = 2.0
        bump = ns.new("ShaderNodeBump")
        bump.location = (-240, -330)
        bump.inputs["Distance"].default_value = 0.00115
        bump.inputs["Strength"].default_value = 0.33
        link(tex.outputs["Fac"], bump.inputs["Height"])
        link(bump.outputs["Normal"], bs.inputs["Normal"])
    return m


def bay():
    m = material("Burnished bay", (0.098, 0.029, 0.012), 0.61, 0, 375)
    ns = m.node_tree.nodes
    link = m.node_tree.links.new
    bs = ns.get("Principled BSDF")
    bs.inputs["Coat Weight"].default_value = 0.055
    bs.inputs["Coat Roughness"].default_value = 0.51
    attr = ns.new("ShaderNodeVertexColor")
    attr.layer_name = "Pigment"
    attr.location = (-800, 350)
    tex = ns.new("ShaderNodeTexNoise")
    tex.location = (-820, 60)
    tex.inputs["Scale"].default_value = 34
    tex.inputs["Detail"].default_value = 5
    tex.inputs["Roughness"].default_value = 0.74
    contrast = ns.new("ShaderNodeValToRGB")
    contrast.location = (-570, 95)
    ramp = contrast.color_ramp
    ramp.elements[0].position = 0.315
    ramp.elements[0].color = (0.185, 0.16, 0.145, 1.0)
    ramp.elements[1].position = 0.72
    link(tex.outputs["Fac"], contrast.inputs[0])
    mix = ns.new("ShaderNodeMixRGB")
    mix.blend_type = "MULTIPLY"
    mix.inputs[0].default_value = 0.71
    mix.location = (-370, 200)
    link(attr.outputs["Color"], mix.inputs[1])
    link(contrast.outputs["Color"], mix.inputs[2])
    link(mix.outputs[0], bs.inputs["Base Color"])
    return m


class Sculpt:
    def __init__(self):
        self.v = []
        self.f = []
        self.materials = []
        self.index = []

    def add(self, idx, m):
        if m not in self.materials:
            self.materials.append(m)
        self.f.append(idx)
        self.index.append(self.materials.index(m))

    def link(self, rows, m, circle=True, lids=True):
        n = len(rows[0])
        for i, row in enumerate(rows):
            j = len(self.v)
            self.v.extend(row)
            if i:
                for k in range(n if circle else n - 1):
                    r = (k + 1) % n
                    self.add(
                        (j - n + k, j - n + r, j + r, j + k),
                        m(i - 1, k) if callable(m) else m,
                    )
            elif lids:
                self.add(tuple(range(j + n - 1, j - 1, -1)), m(0, 0) if callable(m) else m)
        if lids:
            self.add(tuple(range(j, j + n)), m(len(rows) - 2, 0) if callable(m) else m)

    def ring(self, fn, count, n, m):
        self.link(
            [[fn(i / count, j * tau / n) for j in range(n)] for i in range(count + 1)],
            m,
        )

    def path(self, points, r, m, n=8, initial=(1, 0, 0), profile=1.0):
        w = Vector(initial)
        rows = []
        for i, p in enumerate(points):
            t = i / (len(points) - 1)
            width = r(t) if callable(r) else r
            z = (points[min(i + 1, len(points) - 1)] - points[max(i - 1, 0)]).normalized()
            h = z.cross(w).normalized()
            w = h.cross(z).normalized()
            rows.append(
                [p + width * (w * cos(tau * j / n) + profile * h * sin(tau * j / n)) for j in range(n)]
            )
        self.link(rows, m)

    def emit(self, title):
        mesh = bpy.data.meshes.new(title)
        mesh.from_pydata(self.v, [], self.f)
        for m in self.materials:
            mesh.materials.append(m)
        mesh.polygons.foreach_set("material_index", self.index)
        recalc(mesh)
        o = bpy.data.objects.new("Destrier • " + title, mesh)
        bpy.context.scene.collection.objects.link(o)
        return o


def recalc(mesh):
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    for f in bm.faces:
        f.smooth = True
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()


def clay(o):
    # Weld the distinct axial lattices; light relaxation softens only the junctions.
    view = bpy.context.view_layer
    old = view.objects.active
    view.objects.active = o
    o.data.remesh_voxel_size = 0.0078
    o.data.remesh_voxel_adaptivity = 0.0
    o.data.use_remesh_preserve_volume = False
    try:
        bpy.ops.object.voxel_remesh()
        mod = o.modifiers.new("Fascia", "SMOOTH")
        mod.factor = 0.64
        mod.iterations = 7
        bpy.ops.object.modifier_apply(modifier=mod.name)
        for poly in o.data.polygons:
            poly.use_smooth = True
    finally:
        view.objects.active = old
    return o
