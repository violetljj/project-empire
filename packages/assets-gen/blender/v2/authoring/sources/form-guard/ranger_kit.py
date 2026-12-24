"""Bowyer's fittings, procedural surface finishes and quiver."""

from math import cos, pi, sin, tau

import bpy
from mathutils import Vector as V

Z = V((0, 0, 1))
X = V((1, 0, 0))
Y = V((0, 1, 0))


def palette():
    colors = {
        "woad": (0.020, 0.033, 0.125),
        "velvet": (0.012, 0.028, 0.10),
        "ivory": (0.86, 0.72, 0.48),
        "brass": (0.54, 0.285, 0.066),
        "gilt": (0.86, 0.51, 0.15),
        "amber": (0.51, 0.256, 0.063),
        "doe": (0.173, 0.055, 0.024),
        "hide": (0.237, 0.076, 0.032),
        "burnt": (0.061, 0.024, 0.015),
        "flax": (0.55, 0.277, 0.105),
        "cord": (0.326, 0.131, 0.048),
        "shaft": (0.421, 0.196, 0.058),
        "plume": (0.92, 0.817, 0.655),
    }
    result = {}
    for name, c in colors.items():
        m = bpy.data.materials.new("Ranger / " + name)
        m.use_nodes = True
        m.diffuse_color = (*c, 1.0)
        bsdf = m.node_tree.nodes.get("Principled BSDF")
        bsdf.inputs["Base Color"].default_value = (*c, 1)
        metal = name in ("brass", "gilt")
        cloth = name in ("woad", "velvet", "ivory", "amber")
        m.metallic = 0.79 if metal else 0.0
        m.roughness = 0.32 if metal else 0.72 if cloth else 0.52
        bsdf.inputs["Metallic"].default_value = m.metallic
        bsdf.inputs["Roughness"].default_value = m.roughness
        if cloth:
            bsdf.inputs["Sheen Weight"].default_value = 0.055
        nodes = m.node_tree.nodes
        link = m.node_tree.links.new
        coords = nodes.new("ShaderNodeTexCoord")
        coords.location = (-1050, 0)

        def noise(size, h, nodes=nodes, link=link, coords=coords):
            n = nodes.new("ShaderNodeTexNoise")
            n.location = (-850, h)
            n.inputs["Scale"].default_value = size
            n.inputs["Detail"].default_value = 3.0
            link(coords.outputs["Object"], n.inputs["Vector"])
            return n.outputs["Fac"]

        color = nodes.new("ShaderNodeValToRGB")
        color.location = (-560, 460)
        for idx, mult in enumerate([0.68, 1.21]):
            stop = color.color_ramp.elements[idx]
            stop.position = 0.24 + 0.5 * idx
            stop.color = (*(a * mult for a in c), 1.0)
        link(noise(46 if not metal else 90, 460), color.inputs["Fac"])
        link(color.outputs[0], bsdf.inputs["Base Color"])
        bump = nodes.new("ShaderNodeBump")
        bump.location = (-520, -70)
        bump.inputs["Strength"].default_value = 0.12 if metal else 0.28
        bump.inputs["Distance"].default_value = 0.00042
        link(noise(570, -70), bump.inputs["Height"])
        link(bump.outputs[0], bsdf.inputs["Normal"])
        result[name] = m
    return result


def lin(n, lo=0.0, hi=1.0):
    return [lo + (hi - lo) * i / n for i in range(n + 1)]


class Maker:
    def __init__(self, colors):
        self.colors = colors
        self.points = []
        self.faces = []
        self.slots = []
        self.indices = []

    def grid(self, rows, material, wrap=False, caps=False):
        start = len(self.points)
        n = len(rows[0])
        for i, row in enumerate(rows):
            j = len(self.points)
            self.points.extend(row)
            if i:
                for k in range(n if wrap else n - 1):
                    a = j + k
                    b = j + (k + 1) % n
                    self.faces.append((a - n, b - n, b, a))
        if caps:
            self.faces.append(tuple(reversed(range(start, start + n))))
            self.faces.append(tuple(range(j, j + n)))
        if material not in self.slots:
            self.slots.append(material)
        self.indices.extend([self.slots.index(material)] * (len(self.faces) - len(self.indices)))

    def tube(self, path, r, m, n=6, loop=False):
        prev = None
        rows = []
        for j, p in enumerate(path):
            d = (path[min(j + 1, len(path) - 1)] - path[max(j - 1, 0)]).normalized()
            if not prev:
                prev = X if abs(d.x) < 0.8 else Z
            u = d.cross(prev).normalized()
            prev = u.cross(d)
            rows.append([p + r * (cos(a) * prev + sin(a) * u) for a in lin(n, 0, tau)[:-1]])
        if loop:
            rows.append(rows[0])
        self.grid(rows, m, True, not loop)

    def spin(self, p, axis, profile, m, n=20, caps=True):
        axis = axis.normalized()
        u = axis.orthogonal().normalized()
        v = axis.cross(u)
        self.grid(
            [
                [p + h * axis + r * (cos(a) * u + sin(a) * v) for a in lin(n, 0, tau)[:-1]]
                for h, r in profile
            ],
            m,
            True,
            caps,
        )

    def button(self, p, d, r, metal="brass"):
        self.spin(
            p,
            d,
            [(0, r * 0.85), (0.22 * r, r), (0.4 * r, r * 0.91), (0.57 * r, r * 0.46), (0.6 * r, r * 0.2)],
            metal,
        )

    def cross(self, center, w, h):
        # Four tapered arms swept over the underlying garment, never a flat decal.
        for turn in (0, pi / 2, pi, pi * 1.5):

            def pt(a, t, turn=turn):
                b = 0.215 + 0.785 * t
                k = a * (0.215 + 0.172 * t**3)
                return center((k * cos(turn) + b * sin(turn)) * w, (b * cos(turn) - k * sin(turn)) * h)

            self.grid([[pt(a, t) for a in lin(6, -1, 1)] for t in lin(10)], "ivory")
        self.grid(
            [[center(a * w, b * h) for a in lin(6, -0.215, 0.215)] for b in lin(6, -0.215, 0.215)], "ivory"
        )

    def finish(self, name):
        geo = bpy.data.meshes.new(name)
        geo.from_pydata(self.points, [], self.faces)
        for m in self.slots:
            geo.materials.append(self.colors[m])
        geo.polygons.foreach_set("material_index", self.indices)
        geo.polygons.foreach_set("use_smooth", [True] * len(self.faces))
        geo.update()
        obj = bpy.data.objects.new(name, geo)
        bpy.context.collection.objects.link(obj)
        return obj


def quiver(colors):
    q = Maker(colors)
    base = V((0.054, 0.119, 0.961))
    axis = V((-0.424, 0.124, 0.906)).normalized()
    u = Y.cross(axis).normalized()
    v = axis.cross(u)

    # Rear-facing panel and burnished mouth, with rolled interior.
    def point(t, a, h=0):
        return base + axis * t + (0.049 + 0.035 * t + h) * (cos(a) * u + sin(a) * v)

    def band(lo, hi, h, m):
        q.grid(
            [
                [point(t, a, k) for a in lin(48, 0, tau)[:-1]]
                for t, k in [(lo, 0), (lo + 0.002, h), (hi - 0.002, h), (hi, 0)]
            ],
            m,
            True,
        )

    q.spin(
        base,
        axis,
        [
            (0, 0.048),
            (0.005, 0.049),
            (0.462, 0.065),
            (0.48, 0.066),
            (0.483, 0.062),
            (0.48, 0.060),
            (0.34, 0.055),
        ],
        "doe",
        48,
    )
    band(0.0, 0.021, 0.004, "burnt")
    band(0.006, 0.015, 0.005, "brass")
    band(0.195, 0.398, 0.002, "woad")
    for s in (0.19, 0.384, 0.452, 0.467):
        band(s, s + 0.014, 0.005, "brass" if s < 0.4 else "burnt")
        band(s + 0.004, s + 0.008, 0.0058, "gilt" if s < 0.4 else "cord")
    for s in (0.197, 0.391):
        for a in lin(18, 0, tau)[:-1]:
            q.button(point(s, a, 0.005), point(s, a, 1) - base - s * axis, 0.0022, "brass")
    q.cross(lambda x, z: point(0.295 + z, pi / 2 + x / 0.06, 0.0034), 0.048, 0.065)
    for sign in (-1, 1):
        q.tube([point(0.019 + t * 0.166, pi / 2 + sign * 0.151, 0.001) for t in lin(12)], 0.0016, "burnt")
    for i in range(6):
        a = pi / 2 + (-1) ** i * 0.14
        q.tube(
            [point(0.027 + i * 0.024 + t * 0.024, a * (1 - t) + (pi - a) * t, 0.0025) for t in lin(5)],
            0.0021,
            "cord",
        )
    # Individual ash shafts splay outwards. Two-tone vanes and two serving bands.
    for i in range(10):
        a = tau * i / 8
        r = 0.043 if i < 8 else 0.014
        p = base + 0.34 * axis + 0.49 * r * (cos(a) * u + sin(a) * v)
        d = (axis + r * 3.52 * (cos(a) * u + sin(a) * v)).normalized()
        top = p + (0.284 + 0.049 * (0.5 + 0.5 * sin(i * 7.76))) * d
        q.spin(top, d, [(-0.304, 0.0042), (-0.012, 0.0042), (-0.009, 0.0054), (0, 0.0054)], "shaft", 10)
        for h in (-0.014, -0.112):
            q.spin(top, d, [(h - 0.005, 0.0048), (h, 0.0048)], "velvet", 10)
        for turn in range(3):
            side = d.orthogonal().normalized()
            edge = side * cos(i + tau * turn / 3) + d.cross(side) * sin(i + tau * turn / 3)

            def feather(t, k, top=top, d=d, edge=edge):
                span = 0.0143 * (1 - (1 - t) ** 3) * (1 - 0.19 * t**5)
                return (
                    top
                    + d * (-0.109 + 0.087 * t + 0.009 * k)
                    + edge * (0.0035 + span * k)
                    + d.cross(edge) * (0.003 * k * k * t)
                )

            for i in range(18):
                # The fine leading serrations are visible against the sky.
                m = "cord" if i in (12, 14) else "plume"
                q.grid(
                    [
                        [feather(t, 0), feather(t, 0.53), feather(t + edge_bias, 1)]
                        for t, edge_bias in [(i / 18, 0.005), ((i + 1) / 18, -0.004)]
                    ],
                    m,
                )
    q.finish("Ranger | quiver • packed")["joint"] = "spine_03"
