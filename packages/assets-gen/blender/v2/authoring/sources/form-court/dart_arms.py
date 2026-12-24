"""A hand-held centre-grip rotella, split ferrules and three matched darts."""

from math import cos, pi, sin

from mathutils import Vector as V
from regalia import Forge, Y, Z, angles, cloth, disk, dyes, insignia, lathe, paint, seq

from dart_socket import AXIS, GRIP, LEFT, SPARES


def emit(f, name, bone, thick=0):
    obj = f.finish(name, thick)
    obj["joint"] = bone
    return obj


def buckler():
    steel, gold, dark, bright = dyes()
    _, ivory, braid, leather = cloth()
    blue = paint("Enamel", (0.013, 0.036, 0.128), 0.24, 0.405, 191, 0.4)
    grip = V(LEFT)

    def face(x, z, d=0):
        return grip + V((x, -0.164 + 0.87 * (x * x + z * z) + 0.082 * x - d, z))

    def ring(r, d=0):
        return [face(r * cos(a), r * sin(a), d) for a in angles(80)]

    f = Forge()
    f.panel([ring(r) for r in seq(21, 0.244, 0.001)], blue)
    f.panel([ring(r, -0.014) for r in seq(19, 0.001, 0.244)], leather)
    emit(f, "Escutcheon • lacquer bowl", "prop_l", 0.0025)
    f = Forge()
    f.panel(
        [
            ring(r, d)
            for r, d in (
                (0.229, -0.017),
                (0.244, -0.017),
                (0.247, -0.014),
                (0.247, 0.001),
                (0.243, 0.005),
                (0.229, 0.005),
            )
        ],
        gold,
    )
    for r, d in ((0.244, 0.004), (0.229, 0.004), (0.211, 0.001), (0.238, -0.016)):
        f.pipe(ring(r, d), 0.0027, bright, True)
    for a in angles(22):
        f.stud(face(0.236 * cos(a), 0.236 * sin(a), 0.005), 0.0044, bright)
    emit(f, "Escutcheon • copper welt", "prop_l")
    f = Forge()
    insignia(f, lambda x, z: face(0.184 * x, 0.184 * z, 0.004), 1, ivory, braid)
    emit(f, "Escutcheon • cross pattée", "prop_l")
    f = Forge()
    c = face(0, 0, 0.008)
    disk(f, c, -Y, 0.065)
    lathe(
        f,
        c,
        -Y,
        [
            (0.012, 0.055),
            (0.021, 0.053),
            (0.033, 0.047),
            (0.046, 0.034),
            (0.055, 0.016),
            (0.057, 0.001),
        ],
        steel,
    )
    f.pipe(ring(0.056, 0.018), 0.003, bright, True)
    for a in angles(8):
        f.stud(c + V((0.059 * cos(a), -0.014, 0.059 * sin(a))), 0.0038, bright)
    emit(f, "Escutcheon • flared umbo", "prop_l")
    f = Forge()
    lathe(
        f,
        grip,
        Z,
        [(-0.115, 0.012), (-0.09, 0.014), (0.09, 0.014), (0.115, 0.012)],
        dark,
    )
    f.pipe(
        [
            grip + V((0.014 * cos(a), 0.014 * sin(a), -0.087 + 0.00127 * a))
            for a in seq(357, 0, 136)
        ],
        0.0016,
        leather,
    )
    for s in (1, -1):
        base = grip + Z * s * 0.106
        end = face(0, 0.106 * s, -0.018)
        f.pipe([base, end], 0.014, steel, n=16)
        f.stud(base, 0.016, gold)
        for u in (-0.073, 0.073):
            f.pipe([end, face(u, 0.106 * s, -0.018)], 0.012, dark)
            f.stud(face(u, 0.106 * s, -0.025), 0.009, bright)
    emit(f, "Escutcheon • wrapped handle", "prop_l")


def dart(c, d, spare):
    c, d = V(c), V(d)
    steel, gold, dark, _bright = dyes()
    hide = cloth()[3]
    ash = paint("White ash", (0.31, 0.14, 0.046), 0, 0.45, 96, 0.46)
    x = d.orthogonal().normalized()
    y = d.cross(x)
    f = Forge()
    lathe(
        f,
        c,
        d,
        [
            (-0.64, 0.009),
            (-0.60, 0.0125),
            (-0.19, 0.014),
            (0.18, 0.014),
            (0.58, 0.011),
            (0.641, 0.01),
        ],
        ash,
        20,
    )
    lathe(f, c, d, [(-0.665, 0.001), (-0.660, 0.014), (-0.59, 0.014)], steel, 16)
    lathe(f, c, d, [(-0.112, 0.015), (0.112, 0.015)], dark, 20)
    lathe(
        f,
        c,
        d,
        [(0.549, 0.014), (0.612, 0.014), (0.632, 0.018), (0.646, 0.018)],
        steel,
        20,
    )
    for t, r in [
        (-0.62, 0.015),
        (-0.113, 0.017),
        (0.113, 0.017),
        (0.552, 0.016),
        (0.617, 0.018),
    ]:
        lathe(
            f,
            c,
            d,
            [
                (t - 0.004, r * 0.82),
                (t - 0.003, r),
                (t + 0.003, r),
                (t + 0.004, r * 0.82),
            ],
            gold,
            16,
        )
    f.pipe(
        [
            c + (0.015 * cos(a)) * x + (0.015 * sin(a)) * y + (-0.108 + 0.0015 * a) * d
            for a in seq(320, 0, 142)
        ],
        0.0015,
        hide,
    )
    # A stiff medial ridge and two ground flats lead into the socket.
    f.panel(
        [
            [
                c + t * d + u * x * r + v * y * depth
                for u, v in (
                    (1, 0),
                    (0.37, 0.64),
                    (0, 1),
                    (-0.37, 0.64),
                    (-1, 0),
                    (-0.37, -0.64),
                    (0, -1),
                    (0.37, -0.64),
                )
            ]
            for t, r, depth in (
                (0.634, 0.012, 0.011),
                (0.651, 0.024, 0.009),
                (0.681, 0.027, 0.009),
                (0.726, 0.019, 0.006),
                (0.776, 0.009, 0.004),
                (0.823, 0.0005, 0.0004),
            )
        ],
        steel,
    )
    name = "Chest | reserve darts" if spare else "Sword • throwing dart"
    obj = emit(f, name, "spine_03" if spare else "prop_r")
    for poly in list(obj.data.polygons)[-40:]:
        poly.use_smooth = False


def weapons():
    buckler()
    dart(GRIP, AXIS, False)
    for c, d in SPARES:
        dart(c, d, True)
    _, gold, dark, bright = dyes()
    hide = cloth()[3]
    f = Forge()

    def band(a, t):
        return V(
            (
                0.035 + 0.26 * t + (0.061 + 0.027 * t) * sin(a),
                0.18 + 0.14 * t - 0.042 * cos(a),
                1.158 + t - 0.016 * sin(a),
            )
        )

    for start in (-0.29, 0.007, 0.266):
        rows = [[band(a, t) for a in angles(42)] for t in seq(8, start, start + 0.047)]
        f.panel(rows, hide)
        for row in (rows[0], rows[-1]):
            f.pipe(row, 0.0025, gold, True)
        f.stud(band(pi, start + 0.018), 0.006, bright)
    f.panel(
        [[band(a, t) for a in seq(11, 2.84, 3.44)] for t in seq(25, -0.318, 0.324)],
        dark,
        False,
        True,
    )
    for t in (-0.26, 0.25):
        f.pipe([band(0, t), band(0, t) - Y * 0.082], 0.013, hide)
    emit(f, "Chest | quiver hoops", "spine_03", 0.004)
