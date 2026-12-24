"""Fitting block cut on the common hm08 edge loops. No proximity transfer."""

from collections import defaultdict

import bpy
import numpy as np

# Seams are indexed on the authoring cage, never on an evaluated subdivision.
# fmt: off
NECK = [815, 811, 813, 796, 812, 816, 3688, 931, 779, 773, 774, 759, 760, 822, 828, 834, 840, 846, 852, 1045,
        1017, 858, 7709, 7737, 7563, 7557, 7551, 7545, 7539, 7533, 7479, 7478, 7493, 7492, 7498, 7633, 10356,
        7527, 7524, 7511, 7525, 7523]
WAIST = [4367, 4366, 4365, 4369, 4364, 4363, 4368, 4397, 4398, 4399, 4395, 4396, 4400, 4394, 4391, 4189,
         4190, 4191, 4192, 4193, 4194, 4195, 10833, 10832, 10831, 10830, 10829, 10828, 11009, 11012, 11018,
         11014, 11013, 11017, 11016, 11015, 10991, 10987, 10988, 10992, 10989, 10990]
ARMS = [[8225, 8226, 8079, 8141, 8078, 8077, 8067, 8057, 10422, 8060, 8050, 8051, 8052, 8053, 8124, 8349,
        8098, 8134, 8108, 8337, 8340, 8338, 8284, 8365, 8240, 10503, 10441, 8239, 8293, 8282, 8238, 8237,
        8232, 8222, 8223, 8224], [1546, 1547, 1387, 1453, 1386, 1385, 1375, 1365, 3755, 1368, 1358, 1359,
        1360, 1361, 1436, 1677, 1410, 1446, 1420, 1665, 1668, 1666, 1612, 1693, 1562, 3837, 3774, 1561, 1621,
        1610, 1560, 1559, 1554, 1543, 1544, 1545]]
HEMS = [[11254, 11253, 11250, 11242, 11249, 11251, 11252, 11257, 11247, 11248, 11245, 11246, 11243, 11244,
        11240, 11241, 11258, 11256, 11255, 13003], [4636, 4635, 4632, 4624, 4631, 4633, 4634, 4639, 4629,
        4630, 4627, 4628, 4625, 4626, 4622, 4623, 4640, 4638, 4637, 6406]]
# fmt: on
LOOPS = [NECK, *ARMS, *HEMS]


def edges(loop):
    return zip(loop, loop[1:] + loop[:1])


class Pattern:
    def __init__(self, faces):
        adjacent = defaultdict(list)
        for i, face in enumerate(faces):
            for a, b in edges(face):
                adjacent[min(a, b), max(a, b)].append(i)
        graph = defaultdict(list)
        for edge, pair in adjacent.items():
            if len(pair) == 2:
                a, b = pair
                graph[a].append((b, edge))
                graph[b].append((a, edge))

        def panel(marker):
            blocked = {tuple(sorted(e)) for ring in [*LOOPS, WAIST] for e in edges(ring)}
            found = set()
            stack = [i for i, f in enumerate(faces) if marker in f]
            while stack:
                i = stack.pop()
                if i not in found:
                    found.add(i)
                    stack.extend(j for j, e in graph[i] if e not in blocked)
            return sorted(found)

        self.panels = [panel(4110), panel(4317)]
        assert not set(self.panels[0]).intersection(self.panels[1])
        self.quads = np.array([faces[i] for g in self.panels for i in g])
        self.ids = np.unique(self.quads)
        self.rim = np.array([i for ring in LOOPS for i in ring])
        self.a, self.b = np.array([e for q in self.quads.tolist() for e in edges(q)]).T
        self.count = np.bincount(self.a, minlength=13380)[:, None].clip(1)
        self.under = np.setdiff1d(
            self.ids, np.union1d(self.rim, self.quads[np.isin(self.quads, self.rim).any(axis=1)].ravel())
        )
        assert 1100 < len(self.ids) < 4800
        selected = set(self.panels[0] + self.panels[1])
        for ring in LOOPS:
            for a, b in edges(ring):
                assert len(set(adjacent[min(a, b), max(a, b)]) & selected) == 1

    def smooth(self, p, rounds):
        out = p.copy()
        for _ in range(rounds):
            avg = np.zeros_like(p)
            np.add.at(avg, self.a, out[self.b])
            out[self.ids] = (out[self.ids] + (avg / self.count)[self.ids]) * 0.5
            out[self.rim] = p[self.rim]
        return out


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-8)


def circle_smooth(r, rounds=1):
    for _ in range(rounds):
        r = 0.5 * r + 0.25 * (np.roll(r, 1, axis=0) + np.roll(r, -1, axis=0))
    return r


def cut(pattern, points):
    p = points.copy()
    s = p[:, 2].max() / 1.75
    waist = p[WAIST, 2].mean()
    p[WAIST, 2] = 0.74 * waist + 0.26 * p[WAIST, 2]
    for ring in LOOPS:
        p[ring] = 0.33 * p[ring] + 0.67 * circle_smooth(p[ring], 3)
    a, b, c, d = p[pattern.quads].transpose(1, 0, 2)
    norm = np.zeros_like(p)
    np.add.at(norm, pattern.quads, np.cross(c - a, d - b)[:, None, :])
    norm = unit(pattern.smooth(unit(norm), 2))
    for ring in LOOPS:
        norm[ring] = unit(circle_smooth(norm[ring], 2))

    # Soften the body contours into cloth, concentrate folds near fastenings.
    pos = pattern.smooth(p, 4)
    x, y, z = (p / s).T
    dz = z - waist / s
    lower = dz < -0.025
    knee = z - p[HEMS[0], 2].mean() / s
    fold = 0.004 * np.sin(112 * x + 17 * y + 8 * z) * np.exp(-(((dz - 0.088) / 0.1) ** 2))
    fold += 0.003 * np.sin(139 * z + 28 * x - 22 * y) * np.exp(-(((knee - 0.052) / 0.055) ** 2))
    fold += 0.002 * np.cos(43 * z + 32 * x + 13 * y)
    pad = 0.010 + 0.006 * lower + 0.006 * np.exp(-(((dz - 0.048) / 0.045) ** 2))
    room = np.maximum(np.sum((p - pos) * norm, axis=1), 0)
    # Keep the shell open at the elbows, avoid inflated inner thighs.
    inside = (np.abs(x) < 0.05) & lower & (np.abs(norm[:, 0]) > 0.68)
    pad[inside] = 0.004
    pad[pattern.rim] = 0.008
    pad[WAIST] = 0.009
    fold[pattern.rim] = 0
    fold[WAIST] = 0
    pos += norm * (room + (fold + pad) * s)[:, None]

    # A suspended front panel spans the chest instead of following every
    # recessed body contour. The support plane is fitted on every shape key.
    chest = (z > 1.235) & (z < 1.322) & (abs(x) < 0.14)
    front = np.clip((-y - 0.055) / 0.047, 0, 1) * np.exp(-(((z - 1.276) / 0.085) ** 2))
    front *= np.clip((0.164 - abs(x)) / 0.034, 0, 1)
    reach = np.percentile(pos[chest, 1], 4)
    board = reach + s * (0.026 * (x / 0.13) ** 4 - 0.003)
    pos[:, 1] += front * (board - pos[:, 1])
    # Lay down drape folds between iliac crest and ribs.
    cutline = np.clip((dz - 0.011) / 0.047, 0, 1) * np.clip((0.228 - dz) / 0.097, 0, 1)
    back = np.clip((y + 0.08) / 0.15, 0, 1)
    fold = 0.011 * np.sin(109 * dz + 3.2 * np.sin(13 * x + 31 * dz) + 4 * back)
    fold += 0.008 * np.cos(78 * dz - 26 * x + back * 1.81)
    fold += 0.009 * np.cos(126 * dz + 23 * x + back * 2.25)
    fold += 0.012 * np.exp(-(((dz - 0.06) / 0.049) ** 2))
    pos += (s * cutline * fold * 0.62)[:, None] * norm
    # Ease across the seat and side darts, gather breeches below the knee.
    fall = np.exp(-(((dz + 0.135) / 0.073) ** 2)) * np.clip((y + 0.014) / 0.079, 0, 1)
    pos[:, 1] += 0.013 * s * fall * np.exp(-((x / 0.057) ** 2))
    darts = np.exp(-(((z - 1.26) / 0.115) ** 2)) * np.clip((-y - 0.023) / 0.047, 0, 1)
    pos += (pattern.smooth(pos, 12) - pos) * darts[:, None] * 0.92
    # Tension at the underarm is carried vertically into the waist.
    shelf = np.exp(-(((z - 1.226) / 0.087) ** 2)) * np.clip((-y - 0.026) / 0.069, 0, 1)
    shelf *= np.clip((0.151 - abs(x)) / 0.048, 0, 1)
    pos[:, 1] += shelf * (reach + 0.019 * s + 0.063 * s * (x / 0.164) ** 4 - pos[:, 1]) * 0.87
    # Release point tension where the front darts end.
    side = np.exp(-(((z - 1.235) / 0.067) ** 2) - ((abs(x) - 0.105) / 0.058) ** 2)
    pleat = np.exp(-(((dz - 0.060) / 0.036) ** 2) - (x / 0.034) ** 2)
    ease = np.clip((side + pleat) * 1.4, 0, 1) * np.clip((-y - 0.028) / 0.064, 0, 1)
    pos += (pattern.smooth(pos, 11) - pos) * ease[:, None]
    breeches = np.exp(-(((knee - 0.057) / 0.059) ** 2)) * np.clip(knee / 0.042, 0, 1)
    pos += norm * (s * breeches * (0.007 + 0.009 * np.cos(127 * z - 24 * x + 22 * y)))[:, None]
    # The linen hangs over the navel, not inside it. Ease the centre front
    # without softening the side creases or the belt edge.
    lift = np.exp(-((x / 0.051) ** 2 + ((dz - 0.083) / 0.065) ** 2))
    lift *= np.clip((-y - 0.045) / 0.058, 0, 1)
    relaxed = pattern.smooth(pos, 22)
    pos[:, 1] += lift * (relaxed[:, 1] - pos[:, 1] - 0.007 * s)
    # Stretch the armbinding smoothly across the stepped edge path.
    for ring in ARMS:
        i = np.asarray(ring)
        anchor = pos[i].copy()
        anchor[:, 0] = circle_smooth(anchor, 13)[:, 0]
        anchor[:, 1:] = circle_smooth(anchor, 2)[:, 1:]
        pos[i] = anchor + 0.001 * s * norm[i]
    cage = pattern.ids.tolist()
    ids = dict(zip(cage, range(len(cage))))
    verts = list(pos[cage])
    faces = [[ids[i] for i in q] for q in pattern.quads]
    slots = [0] * len(pattern.panels[0]) + [1] * len(pattern.panels[1])

    def add(ring, coords):
        seq = list(range(len(verts), len(verts) + len(ring)))
        cage.extend(ring)
        verts.extend(coords)
        return seq

    def bridge(left, right, slot):
        for i in range(len(left)):
            faces.append([left[i - 1], left[i], right[i], right[i - 1]])
            slots.append(slot)

    for ring in LOOPS:
        n = norm[ring]
        edge = pos[ring]
        tan = np.roll(edge, -1, axis=0) - np.roll(edge, 1, axis=0)
        inward = unit(np.cross(n, tan))
        reverse = (ring[0], ring[1]) not in set(zip(pattern.a, pattern.b))
        if reverse:
            inward *= -1
        # Bound edges: a tucked return, woven braid, single brass thread.
        width = 0.022 if ring in HEMS else 0.014
        prev = None
        for t, h, slot in [
            (-0.0005, -0.004, 2),
            (0, 0.0024, 2),
            (0.001, 0.003, 2),
            (0.003, 0.003, 3),
            (0.004, 0.003, 2),
            (width - 0.004, 0.002, 2),
            (width - 0.003, 0.002, 3),
            (width - 0.001, 0.002, 2),
            (width, -0.003, 2),
        ]:
            seq = add(ring, edge + s * (inward * t + n * h))
            if prev is not None:
                bridge(
                    prev[::-1] if reverse else prev,
                    seq[::-1] if reverse else seq,
                    5 if ring in HEMS else slot,
                )
            prev = seq

    belt = pos[WAIST].copy()
    belt[:, 2] = p[WAIST, 2]
    n = norm[WAIST].copy()
    n[:, 2] = 0
    n = unit(circle_smooth(n))
    up = np.array([0, 0, s])
    taper = (0.38 - 0.27 * np.clip(-n[:, 1], 0, 1))[:, None]
    prev = None
    for h, r, slot in [
        (-0.022, -0.001, 4),
        (-0.022, 0.008, 4),
        (-0.021, 0.009, 4),
        (-0.018, 0.009, 4),
        (-0.017, 0.009, 3),
        (-0.016, 0.009, 4),
        (0.016, 0.009, 4),
        (0.017, 0.009, 3),
        (0.018, 0.009, 4),
        (0.021, 0.009, 4),
        (0.022, 0.008, 4),
        (0.022, -0.001, 4),
    ]:
        seq = add(WAIST, belt + up * h * 0.84 + s * n * (r + 0.004 - h * taper))
        if prev is not None:
            bridge(prev[::-1], seq[::-1], slot)
        prev = seq
    return np.array(verts), cage, faces, slots


def fabric(name, rgb, rough, metal=0.0):
    name = "Swatch · " + name
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*rgb, 1)
    mat.roughness = rough
    mat.metallic = metal
    mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    bs = nodes.get("Principled BSDF")
    bs.inputs["Roughness"].default_value = rough
    bs.inputs["Metallic"].default_value = metal
    bs.inputs["Sheen Weight"].default_value = 0.12 if rough > 0.65 else 0.0
    tex = nodes.new("ShaderNodeTexCoord")
    tex.location = -1040, 100
    fine = nodes.new("ShaderNodeTexNoise")
    fine.location = -790, 100
    fine.inputs["Scale"].default_value = 440 if rough > 0.65 else 130
    fine.inputs["Detail"].default_value = 2.0
    fine.inputs["Roughness"].default_value = 0.6
    links.new(tex.outputs["UV"], fine.inputs["Vector"])
    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.location = -530, 190
    for e, f in zip(ramp.color_ramp.elements, [0.59, 1.34]):
        e.color = (*(k * f for k in rgb), 1)
    links.new(fine.outputs["Fac"], ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], bs.inputs["Base Color"])
    bump = nodes.new("ShaderNodeBump")
    bump.location = -480, -140
    bump.inputs["Distance"].default_value = 0.00045
    bump.inputs["Strength"].default_value = 0.28
    links.new(fine.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], bs.inputs["Normal"])
    return mat


def dress(body, rig):
    """Fit a swatch, bind it to the existing action and follow the body controls."""
    p = Pattern([list(f.vertices) for f in body.data.polygons])
    keys = body.data.shape_keys.key_blocks
    coords = np.empty((13380, 3), dtype=np.float32)
    keys[0].data.foreach_get("co", coords.ravel())
    pts, cage, faces, slots = cut(p, coords)
    mesh = bpy.data.meshes.new(body.name + ".Drape")
    mesh.from_pydata(pts.tolist(), [], faces)
    obj = bpy.data.objects.new(body.name.split(".")[0] + ".Tailoring", mesh)
    bpy.context.collection.objects.link(obj)
    obj.parent = rig
    obj["cut"] = "hm08 · 01"
    mesh.polygons.foreach_set("use_smooth", np.ones(len(faces), dtype=bool))
    for mat in (
        fabric("Oat flax", (0.60, 0.439, 0.260), 0.78),
        fabric("Indigo twill", (0.036, 0.050, 0.084), 0.77),
        fabric("Ochre tape", (0.34, 0.159, 0.044), 0.68),
        fabric("Antique braid", (0.635, 0.37, 0.105), 0.47, 0.34),
        fabric("Harness", (0.174, 0.064, 0.024), 0.54),
        fabric("Folded cuff", (0.024, 0.032, 0.058), 0.72),
    ):
        mesh.materials.append(mat)
    mesh.polygons.foreach_set("material_index", np.array(slots, dtype="i"))
    uv = mesh.uv_layers.new(name="Swatch")
    src = body.data.uv_layers[0].data
    tex = np.zeros((len(mesh.loops), 2), dtype="f")
    n = 0
    for f in p.panels[0] + p.panels[1]:
        for i in body.data.polygons[f].loop_indices:
            tex[n] = src[i].uv
            n += 1
    for ring, depth in zip([*LOOPS, WAIST], [8, 8, 8, 8, 8, 11]):
        for j in range(depth):
            for i in range(len(ring)):
                tex[n : n + 4] = [
                    [(i + a) * 0.006, (j + b) * 0.002] for a, b in [(0, 0), (1, 0), (1, 1), (0, 1)]
                ]
                n += 4
    assert n == len(mesh.loops)
    uv.data.foreach_set("uv", tex.ravel())
    for group in body.vertex_groups:
        obj.vertex_groups.new(name=group.name)
    for i, vid in enumerate(cage):
        for g in body.data.vertices[vid].groups:
            obj.vertex_groups[g.group].add([i], g.weight, "REPLACE")
    obj.shape_key_add(name=keys[0].name)
    for key in list(keys)[1:]:
        key.data.foreach_get("co", coords.ravel())
        shaped = cut(p, coords)[0]
        dest = obj.shape_key_add(name=key.name, from_mix=False)
        dest.data.foreach_set("co", shaped.astype("f").ravel())
        dr = dest.driver_add("value").driver
        dr.type = "AVERAGE"
        target = dr.variables.new().targets[0]
        target.id_type = "KEY"
        target.id = body.data.shape_keys
        target.data_path = key.path_from_id("value")
    mod = obj.modifiers.new("Motion", "ARMATURE")
    mod.object = rig
    mod.use_deform_preserve_volume = True
    sub = obj.modifiers.new("Fitted weave", "SUBSURF")
    sub.levels = 1
    sub.render_levels = 2
    solid = obj.modifiers.new("Fold allowance", "SOLIDIFY")
    solid.thickness = 0.002
    solid.offset = -1
    group = body.vertex_groups.new(name="Tailoring · hidden")
    group.add(p.under.tolist(), 1.0, "REPLACE")
    mask = body.modifiers.new("Tailoring · lining", "MASK")
    mask.vertex_group = group.name
    mask.invert_vertex_group = True
    return [obj]
