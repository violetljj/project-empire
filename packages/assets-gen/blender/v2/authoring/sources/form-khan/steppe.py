"""Cut the winter deel, layered scales, roll-brim caps and boot tapes at full scale."""

from math import cos, sin, pi, tau, exp
from mathutils import Vector as V
from regalia import Forge, Y, Z, angles, paint, seq, lathe
from qiang_kit import sweep


def palette():
    global felt, cream, damask, turquoise, copper, bronze, iron, dark, hide, bark, rust, sable
    felt = paint("Khan · Wool", (0.49, 0.315, 0.164), 0, 0.87, 540)
    cream = paint("Khan · Lamb", (0.81, 0.692, 0.489), 0, 0.88, 845)
    damask = paint("Khan · Team silk", (0.025, 0.15, 0.2), 0, 0.67, 475)
    turquoise = paint("Khan · Inlaid turquoise", (0.022, 0.31, 0.295), 0.17, 0.36)
    copper = paint("Khan · Hammered copper", (0.45, 0.174, 0.053), 0.68, 0.44)
    bronze = paint("Khan · Raised brass", (0.768, 0.425, 0.143), 0.76, 0.38)
    iron = paint("Khan · Dull iron", (0.127, 0.185, 0.225), 0.68, 0.44)
    dark = paint("Khan · Indigotin", (0.018, 0.046, 0.057), 0, 0.81)
    hide = paint("Khan · Cordovan", (0.175, 0.047, 0.021), 0, 0.61, 305)
    bark = paint("Khan · Harness", (0.063, 0.019, 0.011), 0, 0.65)
    rust = paint("Khan · Vermilion", (0.52, 0.058, 0.015), 0, 0.62)
    sable = paint("Khan · Sable", (0.026, 0.012, 0.007), 0, 0.72, 374)


def done(f, name, bone):
    obj = f.finish("Khan · " + name)
    obj["joint"] = bone
    return obj


def jewel(f, pos, front, scale):
    lathe(f, pos, front, [(0, scale), (0.003, scale * 1.1), (0.009, scale), (0.012, 0.001)], bronze, 12)
    lathe(
        f,
        pos + front * 0.009,
        front,
        [(0, scale * 0.72), (0.005, scale * 0.68), (0.008, 0.001)],
        turquoise,
        10,
    )


def portrait(body, r):
    # The cheek and jaw shaping leaves the V2 eyelid, pupils and fingers unchanged.
    key = body.shape_key_add(name="Orkhon · " + r.cn, from_mix=False)
    key.value = 1.0
    for ref, v in zip(body.data.shape_keys.key_blocks["Basis"].data, key.data):
        x, y, z = ref.co
        if r.role == "Archer":
            z += 0.111
        if abs(x) > 0.106 or y > -0.058 or z < 1.508:
            continue

        def curve(xc, zc, w, h):
            return exp(-(((abs(x) - xc) / w) ** 2) - ((z - zc) / h) ** 2)

        cheek = curve(0.065, 1.62, 0.038, 0.026)
        chin = curve(0.038, 1.567, 0.051, 0.035)
        nose = curve(0, 1.619, 0.017, 0.023)
        v.co += V(
            (
                x * (0.093 * cheek + (0.028 * r.armour - 0.036) * chin),
                0.004 * nose - 0.0035 * cheek,
                0.002 * chin,
            )
        )
    if not r.beard:
        return
    f = Forge()
    for sign in (-1, 1):
        for i in range(14):
            f.pipe(
                [
                    V(
                        (
                            sign * (0.002 + t * (0.04 + 0.088 * r.beard)),
                            -0.169 + 0.017 * t * t - 0.00072 * i,
                            1.596 + 0.00091 * i - 0.014 * t - (0.009 + 0.23 * r.beard) * t**3,
                        )
                    )
                    for t in seq(14)
                ],
                0.0018,
                sable,
            )
    if r.beard > 0.028:
        shape = [
            (1.548 - r.beard, 0.002, 0.003, -0.173),
            (1.548 - 0.55 * r.beard, 0.022, 0.016, -0.16),
            (1.545, 0.049, 0.035, -0.136),
            (1.563, 0.056, 0.031, -0.131),
            (1.578, 0.043, 0.016, -0.134),
        ]
        a = sweep(f, shape, sable, 0.057)
        for i in range(48):
            f.pipe([row[(i + 2 * k) % 64] for k, row in enumerate(a)], 0.0015, sable)
    done(f, "Whiskers", "head")


def cap(r):
    f = Forge()
    soldier = r.cap in ("铁盔", "钵盔", "高缨")
    silk = r.cap in ("祭冠", "毡帽")
    high = r.cap in ("高缨", "金顶", "祭冠")
    tall = 0.145 if r.cap in ("羊皮", "钵盔") else 0.194 if high else 0.175
    colour = iron if soldier else bronze if r.cap == "金顶" else damask if silk else felt
    for idx in range(2):
        rows = []
        for t in seq(32):
            row = []
            for a in angles(96):
                if idx == 0:
                    # Tapered cone with convex base and slightly swept peak.
                    w = 0.118 * (1 - t**1.63) ** 0.74 + 0.002
                    z = 1.678 + t * tall
                    cy = -0.047 + 0.033 * t**2
                    relief = 0.0019 * sin(8 * a + t)
                else:
                    w = 0.122 + (0.009 if soldier else 0.021) * sin(pi * t)
                    z = (
                        1.669
                        + 0.023 * cos(a)
                        + t * (0.032 if soldier else 0.052)
                        + 0.010 * sin(a) ** 2 * t
                    )
                    cy = -0.047
                    relief = (0.0007 if soldier else 0.003) * sin(37 * a + t)
                row.append(V(((w + relief) * sin(a), cy - (w * 1.259 + relief) * cos(a), z)))
            rows.append(row)
        f.panel(rows, colour if idx == 0 else iron if soldier else sable if high else cream)
        for k in (0, -1):
            f.pipe(rows[k], 0.0041, bronze if soldier or high else hide, True)
        if idx == 0:
            for k in range(0, 96, 12):
                f.pipe([row[k] for row in rows], 0.0035, bronze if high else copper if soldier else bark)
        elif not soldier:
            for k in range(96):
                f.pipe([row[k] for row in rows[::4]], 0.0023, sable if high else cream)
    jewel(
        f, V((0, -0.047 - (0.131 if soldier else 0.143) * 1.259, 1.716)), -Y, 0.017 if not high else 0.023
    )
    top = V((0, -0.014, 1.674 + tall))
    lathe(f, top, Z, [(0, 0.022), (0.012, 0.024), (0.017, 0.012), (0.023, 0.005)], bronze, 24)
    done(f, "Roll brim", "head")
    f = Forge()
    # Soft ear-lappets continue around the nape. Leave eyes and jawline free.
    rows = []
    for t in seq(22):
        row = []
        for a in seq(72, 0.99, tau - 0.99):
            length = 0.144 + (0.10 if soldier else 0.045) * sin(a) ** 2
            row.append(
                V(
                    (
                        (0.117 + 0.010 * t) * sin(a),
                        -0.042 - (0.143 + 0.010 * t) * cos(a),
                        1.694 - length * (1 - t),
                    )
                )
            )
        rows.append(row)
    f.panel(rows, bark if soldier else sable, False)
    for edge in (rows[0], [row[0] for row in rows], [row[-1] for row in rows]):
        f.pipe(edge, 0.0043, copper if soldier else hide)
    for i in range(1, 72):
        f.pipe([row[i] for row in rows], 0.0035 if soldier else 0.0025, iron if soldier else sable)
    done(f, "Nape", "head")
    if high:
        f = Forge()
        for i, a in enumerate(angles(22)):
            rows = []
            for t in seq(22):
                if r.cap == "祭冠":
                    c = top + V(((1 if i % 2 else -1) * t * 0.124, 0.026 * t, 0.024 + 0.156 * t))
                else:
                    c = top + V((0, 0.044 * t + 0.072 * t * t, 0.017 + 0.21 * t - 0.174 * t * t))
                width = 0.005 + 0.02 * sin(pi * t) + 0.008 * t
                h = c + width * V((sin(a), cos(a) * 0.66, -0.71 * t * cos(a)))
                rows.append(
                    [h + (0.004 * (1 - 0.8 * t)) * V((sin(b), cos(b), -t * cos(b))) for b in angles(8)]
                )
            f.panel(rows, rust if i % 4 and r.cap != "祭冠" else cream, True, True)
        done(f, "Tug", "head")
    if r.role == "Archer":
        f = Forge()
        for side in (-1, 1):
            for i in range(3):
                for off in (-0.002, 0, 0.002):
                    line = []
                    for t in seq(64):
                        a = 2 * pi * (i / 3 + 3 * t)
                        line.append(
                            V(
                                (
                                    side * (0.106 + 0.012 * cos(a) + 0.015 * t),
                                    0.009 + 0.008 * sin(a) + off + 0.148 * t * t,
                                    1.605 - 0.276 * t,
                                )
                            )
                        )
                    f.pipe(line, 0.008, sable)
            for n in range(4):
                lathe(
                    f,
                    V((side * 0.12, 0.136, 0.356 + 1)),
                    Z,
                    [(n * 0.006, 0.021), (n * 0.006 + 0.0055, 0.021)],
                    bronze,
                    16,
                )
        done(f, "Twin braids", "head")


def deel(r):
    """The decorative scale strips, closures and piping transfer to a single projection cage."""
    knight = r.armour >= 3
    rich = r.cap == "金顶"
    work = r.part in ("field_pioneer", "petard", "militia")
    bone = "spine_02"
    coat = hide if work else cream if r.armour == 0 else damask
    f = Forge()

    def point(a, t, d=0):
        height = 1.00 + 0.485 * t
        w = 0.174 + (0.057 if knight else 0.042) * sin(pi * 0.76 * t) - 0.008 * sin(2 * pi * t)
        dep = 0.141 + 0.031 * sin(pi * 0.85 * t)
        fold = 0.0031 * cos(12 * a + t * 4) + 0.0023 * sin(32 * t + 3 * a)
        return V(
            (
                (w + fold + d) * sin(a),
                -0.03 - 0.012 * t - (dep + fold + d) * cos(a),
                height - 0.05 * t**3 * sin(a) ** 2,
            )
        )

    f.panel([[point(a, t) for a in angles(96)] for t in seq(60)], coat)
    if r.armour:
        for k in range(r.armour):
            lo = 0.115 + 0.176 * k
            for j in range(28):

                def tile(u, v):
                    a = tau / 28 * (j + 0.02 + 0.96 * u + 0.12 * k)
                    return point(
                        a,
                        lo + 0.177 * v + 0.021 * abs(2 * u - 1) ** 3 * (1 - v),
                        0.006 + 0.003 * (1 - v) + 0.002 * sin(pi * u),
                    )

                f.panel(
                    [[tile(u, v) for u in seq(6)] for v in seq(7)],
                    iron if knight and k >= 2 else bark if j % 2 else hide,
                    False,
                )
                for u in (0.24, 0.76):
                    f.pipe([tile(u, v) for v in (0.23, 0.43, 0.74)], 0.0029, copper)
                f.pipe([tile(u, 0) for u in seq(8)], 0.0028, bronze if rich else copper)
    for j, a in enumerate((-1, 1)):
        # Wrap the right lapel over the left one; buttons live on the upper edge.
        def fold(t, w):
            return point(a * (1.22 * t - 0.41) + w, 0.958 - 0.47 * t, 0.014 + j * 0.008)

        ts = seq(48, 0, 0.41 if j == 0 else 1)
        f.panel(
            [[fold(t, w) for w in seq(10, -0.112, 0.112)] for t in ts], bark if work else damask, False
        )
        for w in (-0.112, 0.112):
            f.pipe([fold(t, w) for t in ts], 0.004, bronze if rich else felt)
        if j:
            for t in (0.46, 0.69, 0.92):
                jewel(f, fold(t, 0), V((sin(t), -cos(t), 0)), 0.011)
    done(f, "Deel", bone)
    f = Forge()
    rings = sweep(
        f,
        [
            (1.437, 0.157, 0.108, -0.043),
            (1.474, 0.19, 0.14, -0.044),
            (1.497, 0.163, 0.137, -0.05),
            (1.51, 0.127, 0.125, -0.05),
            (1.548, 0.116, 0.114, -0.05),
            (1.565, 0.105, 0.108, -0.05),
        ],
        sable if rich else dark if knight else damask,
        0.028,
    )
    for i, row in enumerate(rings[1:5]):
        f.pipe(row, 0.005, bronze if rich else felt if i == 1 else damask, True)
    done(f, "Cowl", "spine_03")
    f = Forge()
    base = [
        (1.009, 0.196, 0.162, -0.033),
        (1.024, 0.197, 0.17, -0.033),
        (1.057, 0.202, 0.172, -0.033),
        (1.084, 0.211, 0.177, -0.033),
        (1.087, 0.197, 0.161, -0.033),
    ]
    rings = sweep(f, base, bark)
    for row in rings[1:4:2]:
        f.pipe(row, 0.0047, bronze if rich else copper, True)
    for i in range(18):
        a = i * tau / 18
        jewel(
            f,
            V((0.203 * sin(a), -0.034 - 0.174 * cos(a), 1.05)),
            V((sin(a), -cos(a), 0)),
            0.031 if not i else 0.011 if rich else 0.008,
        )
    done(f, "Harness", "pelvis")
    f = Forge()

    def drape(a, t, w=0):
        h = r.length + (1.053 - r.length) * t
        extra = 0.008 * sin(11 * a + 0.14 * sin(3 * a)) * (1 - t) + w
        return V(
            (
                (0.191 + 0.07 * (1 - t) + extra) * sin(a),
                -0.025 - (0.163 + 0.05 * (1 - t) + extra) * cos(a),
                h + 0.023 * (1 - t) ** 2 * cos(3 * a),
            )
        )

    rows = [[drape(a, t) for a in angles(120)] for t in seq(32)]
    f.panel(rows, damask)
    for t in (0, 0.066, 0.119):
        f.pipe(
            [drape(a, t) for a in angles(120)], 0.005 if t == 0 else 0.003, bronze if rich else felt, True
        )
    for j in range(24):

        def step(u, h):
            return drape((j + u) * tau / 24, 0.036 + 0.024 * h, 0.002)

        f.pipe(
            [
                step(u, v)
                for u, v in [
                    (0, 0),
                    (0.48, 0),
                    (0.48, 1),
                    (0.24, 1),
                    (0.24, 2),
                    (0.7, 2),
                    (0.7, 0),
                    (1, 0),
                ]
            ],
            0.0023,
            cream,
        )
    done(f, "Flare", "pelvis")
    f = Forge()
    for a in (0, pi) if not knight else (0, pi, -1.56, 1.56):

        def apron(t, u):
            return drape(
                a + u * (0.34 + 0.042 * t), t + 0.10 * (1 - t) * u * u, 0.012 + 0.005 * cos(pi * u)
            )

        row = [[apron(t, u) for u in seq(24, -1, 1)] for t in seq(30, 0.03, 0.913)]
        f.panel(row, hide if work or knight else dark, False)
        f.pipe(
            [rr[0] for rr in reversed(row)] + row[0][1:-1] + [rr[-1] for rr in row],
            0.0047,
            bronze if rich else felt,
        )
        f.pipe(
            [apron(t, u) for t, u in ((0.23, 0), (0.42, -0.6), (0.61, 0), (0.42, 0.6))],
            0.006,
            copper,
            True,
        )
        jewel(f, apron(0.42, 0), V((sin(a), -cos(a), 0)), 0.023)
    done(f, "Pendant", "pelvis")
