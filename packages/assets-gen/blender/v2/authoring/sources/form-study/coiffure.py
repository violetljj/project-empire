"""Two linked walnut coiffures. All gradients use per-lock UVs, not external textures."""

from math import atan2, cos, exp, pi, radians, sin
from random import Random

import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from visage import HAIRLINE, Shell, pigment


def palette(female):
    base = (0.090, 0.032, 0.013) if female else (0.057, 0.023, 0.011)
    mats = []
    for i, k in enumerate((0.33, 0.48, 0.66, 0.83, 1.0, 1.2, 1.52, 1.93)):
        mat = pigment(f"Chestnut | fibre {i:02d}", [k * x for x in base], 0.63)
        mats.append(mat)
        tree = mat.node_tree
        wire = tree.links.new

        def node(kind, x, y, tree=tree):
            n = tree.nodes.new(kind)
            n.location = (x, y)
            return n

        uv = node("ShaderNodeTexCoord", -1150, 60)
        scale = node("ShaderNodeVectorMath", -950, 60)
        scale.operation = "MULTIPLY"
        scale.inputs[1].default_value = (46.0, 2.8, 1.0)
        wire(uv.outputs["UV"], scale.inputs[0])
        fibre = node("ShaderNodeTexNoise", -750, 70)
        fibre.inputs["Detail"].default_value = 2.4
        fibre.inputs["Scale"].default_value = 1.0
        wire(scale.outputs[0], fibre.inputs["Vector"])
        ramp = node("ShaderNodeValToRGB", -530, 110)
        lo, hi = ramp.color_ramp.elements
        lo.position, hi.position = 0.30, 0.73
        lo.color = (*(k * v * 0.17 for v in base), 1.0)
        hi.color = (*(k * v * 1.68 for v in base), 1.0)
        wire(fibre.outputs["Fac"], ramp.inputs[0])
        bs = tree.nodes.get("Principled BSDF")
        bs.inputs["Specular IOR Level"].default_value = 0.21
        wire(ramp.outputs[0], bs.inputs["Base Color"])
        bump = node("ShaderNodeBump", -390, -150)
        bump.inputs["Strength"].default_value = 0.22
        bump.inputs["Distance"].default_value = 0.00033
        wire(fibre.outputs["Fac"], bump.inputs["Height"])
        wire(bump.outputs[0], bs.inputs["Normal"])
    return mats


def hair(p, body, female, unit):
    bvh = BVHTree.FromPolygons(p, [list(f.vertices) for f in body.data.polygons])
    center = Vector((0, (p[955].y + p[251].y) * 0.5, p[6785].z - 3 * unit))
    width = max(a.x for a in p if center.z + 14 * unit < a.z < center.z + 31 * unit)
    rng = Random(503 if female else 793)
    materials = palette(female)
    cap = Shell([pigment("Chestnut | shadow", materials[0].diffuse_color[:3], 0.73)])
    flow = Shell(materials)
    hx, hy = zip(*HAIRLINE)

    def rim(a):
        q = abs(atan2(sin(a), cos(a)))
        fore = exp(-q * q * 1.45)
        return radians(
            np.interp(q * 180 / pi, hx, hy)
            + (0.7 if female else 4.6) * fore
            + (0.45 * sin(9 * a) + 0.45 * sin(5 * a + 0.3))
        )

    def ray(a, b):
        return Vector((cos(b) * sin(a), -cos(b) * cos(a), sin(b)))

    def scalp(d, extra):
        hit, _, _, distance = bvh.ray_cast(center, d, unit * 180)
        if not hit:
            raise ValueError("Head surface not found")
        if abs(d.x) > 0.79 and d.z < 0.38:
            edge = width * (1 - 0.070 * max(0.0, -d.z))
            hit = center + d * min(distance, edge / abs(d.x))
        return hit + d * extra * unit

    def relief(d):
        return 2.4 + 3 * d.z + max(0, -d.y) * max(0, d.z) * (3 if female else 9)

    def crown(a, t):
        lower = rim(a) - 0.032
        d = ray(a, lower * (1 - t) + (pi * 0.5 - 0.0001) * t)
        return scalp(d, relief(d) * min(1, t * 25) + 0.46)

    cap.strip([[crown(a, t) for a in np.arange(132) * pi / 66] for t in np.linspace(0, 1, 35)], closed=True)

    # Moving transverse frames make a twisted band with a soft, broken crest.
    def lock(pts, normals, radius, depth, tone, fuzz=1, wrap=False):
        frames = []
        for i, (point, n) in enumerate(zip(pts, normals)):
            t = i / (len(pts) - 1)
            tangent = (pts[min(i + 1, len(pts) - 1)] - pts[max(0, i - 1)]).normalized()
            across = tangent.cross(n).normalized()
            if frames and across.dot(frames[-1][1]) < 0:
                across.negate()
            normal = across.cross(tangent).normalized()
            f = (0.06 + 0.94 * sin(pi * t) ** 0.46) if not wrap else 1.0
            frames.append((point, across, normal, f))

        def path(i, k):
            pt, edge, n, f = frames[i]
            q = 0.5 + 0.5 * cos(pi * (k + 0.06 * sin(6 * pi * i / len(pts))))
            return pt + unit * f * (k * radius * edge + depth * (q - 0.28) * n)

        flow.strip(
            [[path(i, k) for k in (-1.0, -0.56, -0.15, 0.18, 0.52, 1.0)] for i in range(len(pts))],
            lambda i, j: max(0, min(7, tone + (-2, -1, 0, 0, -1)[j])),
        )
        for _ in range(fuzz):
            k = rng.uniform(-0.82, 0.82)
            phase = rng.random() * pi * 2
            rows = []
            for i, (_, edge, n, f) in enumerate(frames):
                u = i / (len(pts) - 1)
                q = k + 0.12 * sin(3 * pi * u + phase)
                v = path(i, q) + unit * n * (0.45 + 0.45 * sin(pi * u))
                rows.append([v + unit * edge * (d * 0.34 * f) for d in [-1.0, 1.0]])
            flow.strip(rows, min(tone + 2, 7))

    pole = Vector((0.01, 1.0, -0.15) if female else (0.30, 0.68, 0.91)).normalized()

    def stroke(a, radius, offset, len_frac, amp, tone, detail=1):
        d0 = ray(a, rim(a) + offset)
        q = abs(atan2(sin(a), cos(a)))
        phase = rng.random() * 2 * pi
        pts, ns = [], []
        for t in np.linspace(0, 1, 23):
            u = t * len_frac
            d = d0.slerp(pole, u)
            # A short side part; the two sections are combed in opposing directions.
            drift = -0.34 if a < 0.43 else 0.24
            if female:
                drift = -0.10 if a < 0 else 0.10
            d.x += drift * exp(-q * q * 0.94) * sin(pi * u) * 1.3
            curl = sin(pi * t) ** 0.55
            d += (
                Vector((cos(a), sin(a), 0.22))
                * sin(4 * pi * u + phase)
                * curl
                * (0.028 if female else 0.056)
            )
            d.z += curl * (0.08 if female else 0.115) * sin(3 * pi * u + phase * 0.26)
            if not female:
                d += pole.cross(d) * (0.75 * u**3)
            d.normalize()
            if female:
                # Lift the locks at the temples and keep them off the pinna.
                a2 = abs(atan2(d.x, -d.y))
                d.z = max(d.z, 1.04 * exp(-(((a2 - 1.59) / 0.52) ** 4)) - 0.8)
                d.normalize()
            pad = (relief(d) + amp * (0.46 + 0.35 * cos(3 * pi * u + phase * 0.31))) * min(1, t * 8) * (
                1 - t**6
            ) - 0.6
            pts.append(scalp(d, pad))
            ns.append(d)
        lock(pts, ns, radius, amp * 0.72, tone, detail)

    for j in range(-36, 36):
        a = (j + rng.uniform(-0.29, 0.29)) * pi / 36
        r = rng.uniform(6.0, 9.0) if female else rng.uniform(7.0, 12.0)
        stroke(
            a,
            r,
            rng.uniform(0.016, 0.060),
            rng.uniform(0.93, 1.04),
            rng.uniform(4, 7) if female else rng.uniform(7, 13),
            rng.choice([3, 4, 4, 5, 6]),
        )
    for j in range(-16, 17):
        a = j * 0.077 + rng.uniform(-0.025, 0.025)
        stroke(
            a,
            rng.uniform(1.6, 4.2),
            rng.uniform(-0.008, 0.035),
            rng.uniform(0.30, 0.61),
            rng.uniform(6.0, 9.0) if female else rng.uniform(11.0, 18.0),
            rng.choice([3, 5, 5, 6]),
        )
    # Fill the part with a separate combing field. On the rear dome a polar
    # fan leaves voids, so this layer uses longitudinal contours instead.
    for j in range(-19, 20):
        pts, ns = [], []
        c = j * 0.042
        for t in np.linspace(0, 1, 23):
            b = 0.556 + t * (2.90 if female else 2.60)
            u = sin(pi * t) ** 0.7
            spread = (0.07 if female else 0.16) * sin(2 * pi * t)
            x = c * (1 - 0.7 * t * t) + u * spread + 0.033 * sin(6 * pi * t + j * 0.3) * u
            if not female:
                x += 0.21 * sin(2 * pi * t) * u * (1 - c * c)
            x = max(-0.96, min(0.96, x))
            d = Vector((x, -cos(b) * (1 - x * x) ** 0.5, sin(b) * (1 - x * x) ** 0.5))
            pad = (relief(d) + 3.4 + 2 * sin(j * 1.5 + 2 * t)) * min(1, t * 13) * (1 - t**10) - 0.5
            pts.append(scalp(d, pad))
            ns.append(d)
        lock(pts, ns, 7.8, 5.8, 3 + j % 3, 0)
    if female:
        # Two interlaced plaits converge above the nape, wound into a low chignon.
        for sign in [-1, 1]:
            for lane in range(3):
                pts, ns = [], []
                for t in np.linspace(0, 1, 102):
                    theta = 11 * pi * t + lane * 2 * pi / 3
                    a = sign * (0.68 + 2.37 * t)
                    b = 0.38 - 0.62 * t + 0.19 * sin(pi * t) + 0.074 * cos(theta) * sin(pi * t) ** 0.31
                    d = ray(a, b)
                    pts.append(scalp(d, (10 + 4 * sin(2 * theta)) * min(1, 12 * t)))
                    ns.append(d)
                lock(pts, ns, 7.0, 6.0, 4 + lane, 0)
        back = scalp(pole, 17)
        up = Vector((0, 0.15, 1)).normalized()
        axis = Vector((1, 0, 0))

        def ring(a):
            return cos(a) * axis + sin(a) * up

        cap.strip(
            [
                [
                    back + unit * (33 * sin(t) * pole + 38 * cos(t) * ring(a))
                    for a in np.arange(42) * pi / 21
                ]
                for t in np.linspace(-1.569, 1.569, 22)
            ],
            closed=True,
            flip=True,
        )
        for j in range(13):
            pts, ns = [], []
            for t in np.linspace(0.03, 1.0, 22):
                a = j * 2 * pi / 13 + 1.76 * t
                b = -1.0 + 2.5 * t
                d = ring(a) * cos(b) + pole * sin(b)
                pts.append(back + unit * ((39 + 2 * sin(4 * t + j)) * d))
                ns.append(d)
            lock(pts, ns, 13, 6, rng.choice([3, 4, 5, 6]))
    # Broken hairline: alternating short and long fine tapered filaments set
    # in front of the cap, not one sawtooth per primary lock.
    for j in range(-99, 100):
        a = (j + rng.uniform(-0.3, 0.3)) * 0.012
        side = 1 if a > (0.08 if female else 0.42) else -1
        lift = rng.uniform(0.16, 0.24)
        start = rng.uniform(-0.060, -0.024)
        spread = rng.uniform(0.055, 0.153)
        rows = []
        for t in np.linspace(0, 1, 8):
            q = a + side * t * spread
            d = ray(q, rim(a) + start + lift * t)
            pt = scalp(d, 0.20 + sin(pi * t * 0.78) * (8.0 if female else 12.0))
            w = unit * (0.1 + sin(pi * t) ** 0.8 * rng.uniform(0.28, 0.85))
            rows.append([pt + Vector((cos(q), sin(q), 0)) * (w * x) for x in (-1, 1)])
        flow.strip(rows, rng.choice([2, 3, 4, 5]))
    for side in [-1, 1]:
        for j in range(4):
            pts, ns = [], []
            for t in np.linspace(0, 1, 14):
                a = side * (1.21 - 0.09 * sin(pi * t) + 0.022 * j + 0.026 * sin(t * 9 + j * 0.38))
                b = 0.285 - ((0.50 if female else 0.61) - 0.048 * j) * t
                d = ray(a, b)
                pt = scalp(d, 3 + 3 * t) + Vector((side * 1.4, -1.4, 0)) * unit
                pts.append(pt)
                ns.append(d)
            lock(pts, ns, (1.1 if female else 2.3) + 0.09 * j, 1.25, 4 + j % 2, 0)

    if not female:
        # Forelock rising out of the part, arching toward the left temple.
        for j, root in enumerate((0.33, 0.08, -0.19, -0.44)):
            pts, ns = [], []
            for t in np.linspace(0, 1, 30):
                a = root - 0.74 * t + 0.15 * sin(pi * 2 * t + j * 0.31)
                b = rim(root) + 0.016 + 0.64 * sin(pi * t * 0.88) + 0.10 * sin(3 * pi * t + 0.3 * j)
                d = ray(a, b)
                depth = 2 + (26.0 - j * 2.7) * sin(pi * t) ** 0.64
                pts.append(scalp(d, depth))
                ns.append(d)
            lock(pts, ns, 15.0 - 1.2 * j, 7.7, 5 - j % 2, 5)
    return cap, flow
