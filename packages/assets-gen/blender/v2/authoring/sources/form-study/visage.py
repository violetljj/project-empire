"""Modular coiffures and eyes. MPFB topology, Z up, metric units."""

from math import atan2, cos, exp, pi, radians, sin
from random import Random

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree


def pigment(label, color, rough=0.52):
    mat = bpy.data.materials.new(label)
    mat.diffuse_color = (*color, 1)
    mat.roughness = rough
    mat.use_nodes = True
    shader = mat.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = mat.diffuse_color
    shader.inputs["Roughness"].default_value = rough
    shader.inputs["Specular IOR Level"].default_value = 0.27
    return mat


class Shell:
    def __init__(self, materials):
        self.v, self.f, self.ids, self.uv = [], [], [], []
        self.materials = materials

    def strip(self, rows, material=0, closed=False, flip=False):
        offset = len(self.v)
        for i, row in enumerate(rows):
            n = len(row)
            self.v.extend(row)
            self.uv.extend((k / (n - 1), i / max(len(rows) - 1, 1)) for k in range(n))
            if i:
                for k in range(n if closed else n - 1):
                    a, b = offset + k, offset + (k + 1) % n
                    face = (a - n, b - n, b, a)
                    self.f.append(face[::-1] if flip else face)
                    self.ids.append(material(i, k) if callable(material) else material)
            offset += n

    def make(self, name, rig, thickness=0):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(self.v, [], self.f)
        for m in self.materials:
            mesh.materials.append(m)
        mesh.polygons.foreach_set("material_index", np.asarray(self.ids, np.int32))
        mesh.polygons.foreach_set("use_smooth", np.ones(len(self.ids), dtype=bool))
        mesh.update()
        if "flow" in name:
            uv = mesh.uv_layers.new(name="Root to tip")
            xy = np.asarray(self.uv, dtype=np.float32)
            loops = np.empty(len(mesh.loops), dtype=np.int32)
            mesh.loops.foreach_get("vertex_index", loops)
            uv.data.foreach_set("uv", xy[loops].ravel())
        obj = bpy.data.objects.new(name, mesh)
        bpy.context.collection.objects.link(obj)
        obj.vertex_groups.new(name="head").add(list(range(len(self.v))), 1.0, "REPLACE")
        obj.parent = rig
        obj.modifiers.new("Cranium", "ARMATURE").object = rig
        if thickness:
            mod = obj.modifiers.new("Root depth", "SOLIDIFY")
            mod.thickness = thickness
        return obj


def gaze(p, female, unit):
    eyes = Shell(
        [
            pigment("Iris | carbon", (0.009, 0.005, 0.004), 0.30),
            pigment("Iris | chestnut", (0.085, 0.036, 0.012), 0.33),
            pigment("Iris | amber", (0.152, 0.067, 0.022), 0.33),
            pigment("Sclera | warm", (0.55, 0.44, 0.34), 0.43),
            pigment("Eye | softbox", (0.98, 0.89, 0.73), 0.18),
        ]
    )
    brows = Shell([pigment("Brow | umber", (0.045, 0.018, 0.009)), pigment("Lid", (0.022, 0.009, 0.005))])

    def eye(s):

        def side(v):
            return (s * v.x, v.y, v.z)

        center = (p[6785] + p[13370]) * 0.5
        center.z += 0.8 * unit
        center.y = p[6785].y + (0.46 if female else 0.75) * unit

        def cornea(x, z, bias=0):
            # Centered on the lid opening, gently swept back towards the temple.
            return side(center + unit * Vector((x, 0.14 * x + x * x * 0.044 + z * z * 0.075 + bias, z)))

        radii = [0.01, 2.6, 4.0, 5.0, 5.6, 7.0, 9.0, 11.0, 13.0, 16.0, 19.0]

        def eye_tone(i, j):
            if i < 2 or i == 4:
                return 0
            if i < 4:
                return 2 if sin((j + 0.5) * pi / 24) < -0.15 and (j + i) % 4 else 1
            return 3

        eyes.strip(
            [[cornea(r * cos(a), r * sin(a)) for a in np.arange(48) * pi / 24] for r in radii],
            eye_tone,
            True,
            s == 1,
        )
        eyes.strip(
            [
                [cornea(-1.65 * s + r * cos(a), 1.48 + r * sin(a), -0.17) for a in np.arange(12) * pi / 6]
                for r in [0.01, 0.69]
            ],
            4,
            True,
            s == 1,
        )
        points = [p[i] for i in [6984, 6983, 6980, 6979, 6981, 6982, 7024]]
        points[0] = points[0].lerp(points[1], 0.58)
        turns = [-1.0, 0.55, 1.6, 2.8, 3.7, 3.1, -0.7]
        widths = [0.16, 2.05, 2.6, 2.55, 2.1, 1.55, 0.09]

        def arched(i, t):
            a = points[i]
            return side(
                a
                + Vector((0, -1.1 - 1.0 * (1 - t * t), turns[i] + t * widths[i] * (0.76 if female else 1)))
                * unit
            )

        brows.strip(
            [[arched(i, t) for t in (-1.0, -0.45, 0.35, 1.0)] for i in range(len(points))], flip=s == 1
        )
        lids = [6848, 6845, 6842, 11483, 11465, 11466, 11467, 11468, 11469, 11470, 11471, 11472]
        brows.strip(
            [[side(p[i] + unit * Vector((0, -0.28, t * 0.48))) for t in [-1.0, 1.0]] for i in lids],
            1,
            flip=s == 1,
        )

    eye(-1)
    eye(1)
    return eyes, brows


# Angle around the crown, elevation above eye level. Careful cut around ears.
HAIRLINE = [
    (0, 25),
    (9, 26),
    (23, 25),
    (34, 21),
    (43, 14),
    (50, 14),
    (56, 13),
    (62, 5),
    (67, -6),
    (70, -12),
    (73, -6),
    (75, 6),
    (83, 14),
    (94, 15),
    (106, 10),
    (116, -4),
    (119, -17),
    (126, -31),
    (137, -39),
    (160, -40),
    (180, -41),
]


def hair(p, body, female, unit):
    bvh = BVHTree.FromPolygons(p, [list(f.vertices) for f in body.data.polygons])
    center = Vector((0.0, (p[955].y + p[251].y) * 0.5, p[6785].z - 3 * unit))
    width = max(a.x for a in p if center.z + unit * 14 < a.z < center.z + unit * 31)
    rng = Random(127 if female else 871)
    color = (0.060, 0.026, 0.013) if female else (0.051, 0.021, 0.010)
    mats = [
        pigment(f"Walnut | {i:02d}", [j * k for j in color], 0.51)
        for i, k in enumerate([0.60, 0.75, 0.93, 1.1, 1.24, 1.43, 1.54])
    ]
    scalp = Shell([mats[0].copy()])
    for mat in mats:
        tree = mat.node_tree
        nodes, wire = tree.nodes, tree.links.new
        coord = nodes.new("ShaderNodeTexCoord")
        coord.location = (-1070, 200)
        scale = nodes.new("ShaderNodeVectorMath")
        scale.location = (-860, 200)
        scale.operation = "MULTIPLY"
        scale.inputs[1].default_value = (73, 4, 1)
        wire(coord.outputs["UV"], scale.inputs[0])
        noise = nodes.new("ShaderNodeTexNoise")
        noise.location = (-660, 200)
        noise.inputs["Scale"].default_value = 1.0
        noise.inputs["Detail"].default_value = 2.0
        wire(scale.outputs[0], noise.inputs["Vector"])
        dye = nodes.new("ShaderNodeValToRGB")
        dye.location = (-390, 270)
        low, high = dye.color_ramp.elements
        low.position, high.position = 0.30, 0.74
        low.color = (*(v * 0.31 for v in mat.diffuse_color[:3]), 1.0)
        high.color = (*(v * 1.42 for v in mat.diffuse_color[:3]), 1.0)
        wire(noise.outputs["Fac"], dye.inputs["Fac"])
        tint = nodes.get("Principled BSDF")
        tint.inputs["Specular IOR Level"].default_value = 0.18
        wire(dye.outputs[0], tint.inputs["Base Color"])
        bump = nodes.new("ShaderNodeBump")
        bump.location = (-390, -20)
        bump.inputs["Strength"].default_value = 0.32
        bump.inputs["Distance"].default_value = 0.00037
        wire(noise.outputs["Fac"], bump.inputs["Height"])
        wire(bump.outputs[0], tint.inputs["Normal"])
    locks = Shell(mats)
    x, y = zip(*HAIRLINE)

    def ray(a, b):
        return Vector((sin(a) * cos(b), -cos(a) * cos(b), sin(b)))

    def rim(a):
        q = abs(atan2(sin(a), cos(a)))
        return radians(
            np.interp(q * 180 / pi, x, y)
            + (0.72 * sin(17 * a) + 0.23 * sin(41 * a))
            + (2 if not female else -2) * exp(-q * q * 2)
        )

    def surface(d, pad):
        hit, _, _, distance = bvh.ray_cast(center, d, unit * 175)
        if hit is None:
            raise ValueError("Missing scalp intersection")
        if abs(d.x) > 0.80 and d.z < 0.38:
            # Do not stretch locks to the ears.
            side = abs(d.x)
            max_width = width * (1 - 0.070 * max(0.0, -d.z))
            hit = center + d * min(distance, max_width / side)
        return hit + d * (pad * unit)

    def volume(d):
        w = max(0, d.z + 0.10)
        return 2.6 + 3 * w + (2 if female else 13) * max(0, -d.y) * w

    def cap(a, t):
        b = rim(a)
        d = ray(a, b + (pi / 2 - 0.0001 - b) * t)
        return surface(d, volume(d) * min(1, t * 17))

    scalp.strip([[cap(a, t) for a in np.arange(168) * pi / 84] for t in np.linspace(0, 1, 44)], closed=True)
    pole = Vector((0.03, 1.0, 0.16) if female else (-0.28, 0.72, 1.1)).normalized()

    def stream(a, t):
        d = ray(a, rim(a))
        sweep = -0.22 if female else -0.46
        q = abs(atan2(sin(a), cos(a)))
        v = d.slerp(pole, t)
        if not female:
            v = v.lerp(pole, 0.15 * t * t) + pole.cross(v) * (0.75 * t**3)
        v.x += sweep * sin(pi * t) * exp(-q * q * 1.3)
        v.x += (0.013 if female else 0.047) * sin(3 * pi * t) * sin(6 * a)
        v.z += (0.009 if female else 0.038) * sin(4 * pi * t) * cos(5 * a)
        v.z += sin(pi * t) * (0.045 + 0.05 * cos(2 * a))
        return v.normalized()

    def strand(angle, width, t0, t1, thick, wave, side):
        rows = []
        for t in np.linspace(0.0, 1.0, 23):
            u = t0 + (t1 - t0) * t
            bulge = sin(pi * t) ** 0.52
            a = angle + (0.065 * sin(2 * pi * t + wave) + 0.027 * sin(4 * pi * t + wave)) * bulge
            row = []
            for r in (-1.0, -0.72, -0.32, 0.08, 0.46, 0.76, 1.0):
                d = stream(a + r * width * (0.03 + 0.97 * min(1.0, bulge * 1.35)), u)
                base = volume(d) * min(1, max(0, u) * 27)
                w = 0.50 + 0.50 * cos(r * pi)
                lift = thick * bulge * (0.16 + 0.84 * w) - 0.60
                row.append(surface(d, base + lift))
            rows.append(row)
        locks.strip(rows, side)

    for j in range(60):
        a = (j + rng.uniform(-0.2, 0.2)) * pi / 30
        strand(
            a,
            rng.uniform(0.066, 0.121),
            rng.uniform(-0.020, 0.006),
            rng.uniform(0.76 if female else 0.91, 1.01),
            rng.uniform(3, 6) if female else rng.uniform(3.5, 8),
            rng.random() * 6,
            rng.choice([1, 2, 2, 3, 4]),
        )
    # Flyaway ribbons interrupt the uniform helmet line, especially at the part.
    for j in range(25):
        a = (j - 12) * 0.085 + rng.uniform(-0.035, 0.035)
        strand(
            a,
            rng.uniform(0.012, 0.039),
            rng.uniform(-0.034, 0.018),
            rng.uniform(0.24, 0.62),
            rng.uniform(3.0, 6.3),
            rng.uniform(-1.0, 1.0),
            rng.choice([2, 3, 4, 5]),
        )
    if female:
        # Low coiled knot. A dark core is visible between overlapping twist lobes.
        back = surface(pole, 6) + Vector((0, 0, -unit * 14))
        axis = Vector((0, 1, 0.26)).normalized()
        u, v = Vector((1, 0, 0)), Vector((0, 0.26, -1)).normalized()
        for j in range(11):
            rows = []
            for r in np.linspace(-0.45, pi + 0.6, 24):
                row = []
                for t in (-1.0, -0.75, -0.45, -0.1, 0.21, 0.57, 0.8, 1.0):
                    a = (j + t * 0.64) * pi / 5.5 + 0.56 * r
                    reach = 21 + 18 * sin(r) + 2.7 * cos(t * pi)
                    row.append(
                        back + unit * ((15 + 25 * cos(r)) * axis + reach * (cos(a) * u + sin(a) * v))
                    )
                rows.append(row)
            locks.strip(rows, rng.choice([2, 2, 3, 4]), flip=True)
        scalp.strip(
            [
                [
                    back + unit * (35 * sin(t) * axis + 32 * cos(t) * (cos(a) * u + sin(a) * v))
                    for a in np.arange(48) * pi / 24
                ]
                for t in np.linspace(-1.569, 1.569, 26)
            ],
            closed=True,
        )
    return scalp, locks


def finish(body, rig, female):
    p = [v.co.copy() for v in body.data.vertices]
    unit = (p[251].z - p[6785].z) / 55.0
    eyes, brows = gaze(p, female, unit)
    scalp, locks = hair(p, body, female, unit)
    return [
        eyes.make("Iris", rig),
        brows.make("Brow", rig, unit * 0.4),
        scalp.make("Walnut | cap", rig, unit * 1.6),
        locks.make("Walnut | flow", rig, unit * 0.5),
    ]
