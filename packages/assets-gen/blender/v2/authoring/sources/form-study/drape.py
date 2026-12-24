"""V2 hand-finished linen, breeches and harness. Follows the hm08 pattern in garment.py."""

from math import pi

import bpy
import numpy as np

from garment import HEMS, LOOPS, NECK, WAIST, Pattern, fabric, unit
from garment import dress as block


def bell(x):
    return np.exp(-(x * x))


def ease(p, pattern, s):
    """Sweep compression folds away from fixed edges and the crotch gusset."""
    size = len(pattern.ids)
    v = p[:size] / s
    x, y, z = v.T
    belt = np.searchsorted(pattern.ids, WAIST)
    waist = v[belt, 2].mean()
    h = z - waist
    knee = z - v[np.searchsorted(pattern.ids, HEMS[0]), 2].mean()
    outside = np.abs(x)
    # A slight bias across the grain, longer troughs at the sides.
    t = h + 0.034 * np.sin(x * 14 + 3 * h) + 0.009 * np.sin(30 * x - 18 * h + y * 19)
    hem = np.clip((h - 0.012) / 0.056, 0, 1)
    ripples = 0.009 * np.cos(92 * t) + 0.006 * np.sin(127 * t + 18 * x - 8 * h + 1.2) + 0.009
    ripples *= bell((h - 0.092) / 0.122) * hem
    shoulder = np.clip((v[np.searchsorted(pattern.ids, NECK), 2].min() - z - 0.025) / 0.060, 0, 1)
    tuck = bell((h - 0.205) / 0.125) * np.clip((outside - 0.033) / 0.080, 0, 1) * shoulder * hem
    tucks = (0.007 * np.cos(h * 61 + 21 * np.sin(x * 5) * np.sign(x) + y * 19) + 0.004) * tuck
    fs = (0.005 * np.sin(x * 121 + h * 23 - 28 * x * h) + 0.003) * hem * shoulder
    fs *= np.clip((outside - 0.032) / 0.064, 0, 1) * bell((h - 0.236) / 0.154)
    fall = (
        0.009 * np.sin(92 * knee + np.sin(x * 28) * 2 + 15 * y)
        + 0.009 * np.cos(127 * knee - 42 * x + 25 * y)
        + 0.017
    )
    fall *= np.clip((knee - 0.006) / 0.046, 0, 1) * bell((knee - 0.092) / 0.117)
    fall += 0.004 * bell((knee - 0.21) / 0.145) * np.cos(122 * outside + 17 * knee + 5 * np.sin(y * 11))
    fall *= np.clip((outside - 0.027) / 0.052, 0, 1) * np.clip((-h - 0.061) / 0.102, 0, 1)
    q = np.searchsorted(pattern.ids, pattern.quads)
    a, b, c, d = v[q].transpose(1, 0, 2)
    normals = np.zeros_like(v)
    np.add.at(normals, q, np.cross(c - a, d - b)[:, None, :])
    # Keep the suspended front panel quiet across the upper chest.
    upper = np.clip((h - 0.17) / 0.075, 0, 1)
    amt = (ripples * 0.84 + tucks * 0.67 + fs * 0.81) * (1.0 - 0.73 * upper) + fall * 0.80
    amt[np.searchsorted(pattern.ids, pattern.rim)] = 0.0
    p[:size] += s * amt[:, None] * unit(normals)
    # Ease dart terminations on the anterior panel, not the bindings.
    area = upper * shoulder * np.clip((-y - 0.054) / 0.05, 0, 1)
    relax = v.copy()
    for _ in range(4):
        avg = np.zeros_like(v)
        np.add.at(avg, q, np.roll(relax[q], 1, axis=1))
        relax = 0.62 * relax + 0.38 * (avg / pattern.count[pattern.ids])
    p[:size] += s * (relax - v) * area[:, None] * 0.73
    # A heavier belt profile and dyed cuff bindings.
    band = p[-12 * len(WAIST) :].reshape(12, len(WAIST), 3)
    band[:, :, 2] = band[:, :, 2] * 1.15 - band[:, :, 2].mean(0) * 0.15
    return amt


def aged(obj, pattern, delta):
    """Underpaint seams/creases on the common cage, including the web preview."""
    mesh = obj.data
    palette = np.array(
        [
            (0.486, 0.326, 0.167),
            (0.030, 0.041, 0.071),
            (0.231, 0.088, 0.017),
            (0.55, 0.274, 0.078),
            (0.116, 0.035, 0.012),
            (0.016, 0.022, 0.041),
        ]
    )
    ids = np.array([p.material_index for p in mesh.polygons])
    rgb = np.zeros((len(mesh.vertices), 3))
    q = np.array([p.vertices[:] for p in mesh.polygons])
    np.add.at(rgb, q, palette[ids][:, None, :])
    rgb /= np.bincount(q.ravel())[:, None]
    v = np.array([v.co[:] for v in mesh.vertices])
    x, y, z = v.T
    w = z[np.searchsorted(pattern.ids, WAIST)].mean()
    shade = np.ones(len(v))
    shade[: len(delta)] = np.clip(0.97 + delta * 11, 0.68, 1.18)
    shade -= 0.28 * bell((z - w) / 0.036)
    shade += 0.065 * np.sin(109 * x + 33 * z) * np.sin(57 * y + 31 * x)
    shade[len(delta) :] = 1.0
    rgb *= shade[:, None]
    attr = mesh.color_attributes.new(name="Glaze", type="FLOAT_COLOR", domain="POINT")
    attr.data.foreach_set("color", np.column_stack([rgb, np.ones(len(v))]).astype("f").ravel())
    for i, mat in enumerate(mesh.materials):
        mat.diffuse_color = (*palette[i], 1.0)
        tree = mat.node_tree
        ramp = next(n for n in tree.nodes if n.type == "VALTORGB")
        for e, f in zip(ramp.color_ramp.elements, [0.15, 1.85]):
            e.color = (f, f, f, 1)
        col = tree.nodes.new("ShaderNodeVertexColor")
        col.layer_name = "Glaze"
        col.location = (-565, 485)
        mix = tree.nodes.new("ShaderNodeMixRGB")
        mix.blend_type = "MULTIPLY"
        mix.inputs[0].default_value = 0.67
        mix.location = (-185, 330)
        link = tree.links.new
        link(col.outputs[0], mix.inputs[1])
        link(ramp.outputs[0], mix.inputs[2])
        link(mix.outputs[0], tree.nodes.get("Principled BSDF").inputs["Base Color"])
        tex = next(n for n in tree.nodes if n.type == "TEX_NOISE")
        tex.inputs["Scale"].default_value = 310 if i in (0, 1) else 130
        bump = next(n for n in tree.nodes if n.type == "BUMP")
        bump.inputs["Strength"].default_value = 0.47


class Notions:
    """Swept cords and fasteners. Every pattern has the same vertex and weight order."""

    def __init__(self, s):
        self.s = s
        self.vertices = []
        self.faces = []
        self.slots = []
        self.cage = []

    def tube(self, path, radius, slot, anchor, sides=6):
        path = np.array(path)
        tangents = unit(np.gradient(path, axis=0))
        i = len(self.vertices)
        basis = np.zeros_like(path)
        basis[:, 1] = 1
        basis[abs(tangents[:, 1]) > 0.9] = [0, 0, 1]
        u = unit(np.cross(basis, tangents))
        v = np.cross(tangents, u)
        a = np.arange(sides)[:, None] * (2 * pi / sides)
        ring = (u[:, None] * np.cos(a) + v[:, None] * np.sin(a)) * (self.s * radius)
        self.vertices.extend((path[:, None] + ring).reshape(-1, 3))
        self.cage.extend(np.repeat(np.broadcast_to(anchor, (len(path),)), sides))
        for j in range(len(path) - 1):
            for k in range(sides):
                m, n = i + j * sides + k, i + j * sides + (k + 1) % sides
                self.faces.append((m, n, n + sides, m + sides))
                self.slots.append(slot)
        stop = i + (len(path) - 1) * sides
        self.faces.extend([tuple(reversed(range(i, i + sides))), tuple(range(stop, stop + sides))])
        self.slots.extend([slot, slot])

    def belt(self, v, idx):
        band = v[-12 * len(WAIST) :].reshape(12, len(WAIST), 3)
        center = band[5:7].mean(0)
        root = center[0]

        def pt(x, z, d=0):
            return root + self.s * np.array([x, -d + 0.00016 * (x * 100) ** 2, z])

        # Cast bronze, squared oval loop with pin and paired leather keepers.
        a = np.linspace(0, 2 * pi, 37)
        squircle = lambda t: np.sign(t) * abs(t) ** 0.43
        self.tube(
            [pt(0.030 * squircle(np.cos(t)), 0.024 * squircle(np.sin(t)), 0.007) for t in a],
            0.0038,
            0,
            idx,
            8,
        )
        self.tube(
            [pt(-0.030, 0, 0.007), pt(-0.018, 0, 0.009), pt(0.028, -0.001, 0.011), pt(0.033, 0, 0.008)],
            0.0021,
            0,
            idx,
        )
        for side in [-1, 1]:
            for i in range(4):
                self.tube(
                    [pt(side * (0.048 + 0.0025 * i), z, 0.005) for z in [-0.022, 0.022]], 0.0029, 2, idx
                )
        for i in [0.074, 0.092, 0.110]:
            self.tube([pt(i, 0, 0.0005), pt(i, 0, 0.003)], 0.0024, 3, idx, 8)
        for i in range(len(WAIST)):
            for j in (4, 7):
                a, b = band[j, i], band[j, i - 1]
                for t in [0, 0.5]:
                    self.tube(
                        [a + (b - a) * u for u in (0.055 + t, 0.385 + t)],
                        0.00083,
                        4,
                        len(v) - (12 - j) * len(WAIST) + i,
                        4,
                    )

    def lacing(self, p):
        # Locate the curved central warp and follow it up to the collarette.
        column = np.array([9, 143, 145, 147, 149, 58, 59, 60, 61, 93, 367, 368])
        v = p[column].copy()
        v[1:-1] = 0.25 * v[:-2] + 0.5 * v[1:-1] + 0.25 * v[2:]
        h = (v[0, 2] - v[:, 2]) / self.s

        def pt(x, z, d):
            return self.s * np.array([x, -d, -z]) + [0, np.interp(z, h, v[:, 1]), v[0, 2]]

        def ids(z):
            return column[np.abs(h - np.array(z)[..., None]).argmin(-1)]

        zs = np.linspace(0.008, 0.134, 16)
        width = lambda z: 0.004 + 0.018 * (1.0 - z / 0.14)
        for sign in [-1, 1]:
            self.tube([pt(sign * width(z), z, 0.003) for z in zs], 0.003, 1, ids(zs))
            self.tube([pt(sign * (width(z) + 0.004), z, 0.003) for z in zs], 0.0014, 4, ids(zs))
            for z in np.arange(0.011, 0.126, 0.011):
                self.tube(
                    [pt(sign * (width(u) + 0.007), u, 0.0027) for u in [z, z + 0.006]], 0.0009, 2, ids(z), 4
                )
        self.tube([pt(0, z, 0.0025) for z in zs], 0.002, 3, ids(zs))
        for k in range(4):
            z = 0.026 + 0.024 * k
            for sign in [-1, 1]:
                end = z + 0.024
                self.tube(
                    [
                        pt(sign * width(z), z, 0.005),
                        pt(0, z + 0.012, 0.008 + sign * 0.0017),
                        pt(-sign * width(end), end, 0.006),
                    ],
                    0.0023,
                    2,
                    ids([z, z + 0.012, end]),
                )
                self.tube(
                    [pt(sign * width(z), z, 0.005), pt(sign * width(z), z, 0.008)], 0.0036, 0, ids(z), 8
                )

    def stitching(self, v, size):
        start = size
        for ring in LOOPS:
            end = start + len(ring) * 9
            row = v[start:end].reshape(9, len(ring), 3)[4]
            for i, a in enumerate(row):
                b = row[i - 1]
                for j in [0, 0.5]:
                    self.tube(
                        [a + t * (b - a) for t in (j + 0.05, j + 0.39)],
                        0.001,
                        4,
                        start + 4 * len(ring) + i,
                        4,
                    )
            start = end


def details(v, p, s):
    parts = Notions(s)
    parts.belt(v, np.searchsorted(p.ids, WAIST[0]))
    parts.lacing(v)
    parts.stitching(v, len(p.ids))
    return parts


def dress(body, rig):
    (obj,) = block(body, rig)
    p = Pattern([list(f.vertices) for f in body.data.polygons])
    s = max(v.co.z for v in body.data.vertices) / 1.75
    parts = []
    for key in obj.data.shape_keys.key_blocks:
        points = np.empty((len(key.data), 3), dtype="f")
        key.data.foreach_get("co", points.ravel())
        delta = ease(points, p, s)
        key.data.foreach_set("co", points.ravel())
        if not parts:
            obj.data.vertices.foreach_set("co", points.ravel())
            aged(obj, p, delta)
        parts.append(details(points, p, s))
    geo = parts[0]
    mesh = bpy.data.meshes.new("Piping")
    mesh.from_pydata(geo.vertices, [], geo.faces)
    mesh.polygons.foreach_set("use_smooth", np.ones(len(mesh.polygons), dtype=bool))
    extra = bpy.data.objects.new(body.name.split(".")[0] + ".Finish", mesh)
    extra.parent = rig
    bpy.context.collection.objects.link(extra)
    for m in [
        fabric("Cast bronze", (0.61, 0.34, 0.101), 0.37, 0.6),
        fabric("Facing", (0.24, 0.125, 0.042), 0.67),
        fabric("Hide", (0.089, 0.031, 0.009), 0.51),
        fabric("Ink", (0.024, 0.012, 0.005), 0.69),
        fabric("Flax", (0.72, 0.482, 0.202), 0.70),
    ]:
        mesh.materials.append(m)
    mesh.polygons.foreach_set("material_index", np.array(geo.slots, dtype="i"))
    for group in obj.vertex_groups:
        extra.vertex_groups.new(name=group.name)
    for i, vid in enumerate(geo.cage):
        for g in obj.data.vertices[int(vid)].groups:
            extra.vertex_groups[g.group].add([i], g.weight, "REPLACE")
    extra.shape_key_add(name="Basis")
    for key, part in zip(body.data.shape_keys.key_blocks[1:], parts[1:]):
        assert len(part.vertices) == len(geo.vertices)
        dest = extra.shape_key_add(name=key.name, from_mix=False)
        dest.data.foreach_set("co", np.array(part.vertices, dtype="f").ravel())
        dr = dest.driver_add("value").driver
        dr.type = "AVERAGE"
        target = dr.variables.new().targets[0]
        target.id_type = "KEY"
        target.id = body.data.shape_keys
        target.data_path = key.path_from_id("value")
    bind = extra.modifiers.new("Follow", "ARMATURE")
    bind.object = rig
    bind.use_deform_preserve_volume = True
    return [obj, extra]
