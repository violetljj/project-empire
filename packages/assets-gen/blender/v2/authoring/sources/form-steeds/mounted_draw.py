"""Recurve on horseback • anatomical right hand draws under the cheek.
Metres, Z up, -Y forward. One string contact, four brace phases and a true
saddle knot; the left hand is not asked to hold a rein while extending.
"""

from math import cos, pi, sin

import canter
import numpy as np
from cavalier_motion import ARMS, GRIP, NECK, REIN, SEAT, SHAFT
from motion_math import Bone, V, X, Y, Z, chain, mix, rx, ry, rz, smooth, unit

seconds = canter.seconds
BOW, STRING, ARROW = ["Lance • shaft " + s for s in ("Horn", "Cord", "Dart")]
SPAN, BRACE, OFFSET = 0.579, 0.181, 0.071
REST = REIN + BRACE * Y + OFFSET * Z
ANCHOR = V([0.051, -0.201, 1.714])


def bow_model(wood, brass, iron, dark, red):
    from mathutils import Vector
    from regalia import Forge, angles, lathe, seq

    x, y, z, p, nock = map(Vector, (X, Y, Z, REIN, REST))
    f = Forge()
    lathe(
        f,
        p,
        z,
        [
            (-0.091, 0.022),
            (-0.072, 0.02),
            (-0.047, 0.016),
            (0.047, 0.016),
            (0.066, 0.022),
            (0.093, 0.021),
        ],
        dark,
    )
    for side in (-1, 1):

        def at(t, side=side):
            return (
                p
                + y
                * (
                    0.17 * (0.5 - 0.5 * cos(1.15 * pi * t))
                    + 0.036 * sin(t * pi)
                    + 0.015 * t**8
                )
                + z * side * (0.071 + (SPAN - 0.071) * t)
            )

        rows = []
        for t in seq(74):
            r = 0.022 - 0.013 * t + 0.005 * sin(t * 2 * pi)
            q = at(t)
            rows.append(
                [q + x * r * cos(a) + side * y * r * 0.707 * sin(a) for a in angles(18)]
            )
        f.panel(rows, wood)
        for j in [5, 12]:
            f.pipe([row[j] for row in rows], 0.0025, brass)
        for j in [5, 8, 50, 52, 66, 69]:
            f.pipe(rows[j], 0.0028, red if j < 10 else brass, True)
        f.stud(at(1), 0.011, iron)
    f.finish(BOW)["joint"] = "hand_l"
    f = Forge()
    for side in [-1, 1]:
        f.pipe([p + y * BRACE + z * SPAN * side, nock], 0.0022, dark, n=8)
    f.finish(STRING)["joint"] = "hand_l"
    f = Forge()
    lathe(
        f,
        nock,
        -y,
        [(-0.017, 0.004), (0, 0.0055), (0.68, 0.005), (0.719, 0.004)],
        wood,
        12,
    )
    lathe(
        f,
        nock,
        -y,
        [(0.701, 0.008), (0.727, 0.008), (0.742, 0.016), (0.788, 0.0007)],
        iron,
        6,
    )
    for a in angles(3):
        d = x * cos(a) + z * sin(a)
        f.panel(
            [
                [
                    nock - y * (t + 0.027 * u) + d * (0.004 + 0.018 * u)
                    for t in seq(8, 0.033, 0.132)
                ]
                for u in [0, 1]
            ],
            red,
            False,
        )
    f.finish(ARROW)["joint"] = "hand_r"


def solve(side, chest, target, pole, axis):
    """A rigid-length lower arm with the centre of the fist as its endpoint.
    Axis fixes the roll without breaking the wrist."""
    a, b, c = ARMS[side]
    g = GRIP if side < 0 else REIN
    start = chest(a)
    d = np.linalg.norm(c - b) + np.linalg.norm(g - c)
    length = np.linalg.norm(b - a)
    v = target - start
    t = np.linalg.norm(v)
    w = unit(v)
    h = (t * t + length * length - d * d) / (2 * t)
    elbow = (
        start
        + h * w
        + np.sqrt(max(0, length * length - h * h)) * unit(pole - (pole @ w) * w)
    )
    if side < 0:
        f = unit(target - elbow)
        axis = unit(axis - f * (f @ axis))
    axis0 = SHAFT if side < 0 else Z
    hand0 = unit(g - c - axis0 * ((g - c) @ axis0))
    hand1 = unit(target - elbow - axis * ((target - elbow) @ axis))
    r = V([hand1, np.cross(axis, hand1), axis]).T @ V(
        [hand0, np.cross(axis0, hand0), axis0]
    )
    hand = Bone(g, target, r)
    arm, fore = chain(ARMS[side], start, hand(c), pole, chest.r)
    return arm, fore, hand


def frame(a):
    a.aim = (
        a.pulse(0.005, 0.461, 0.614, 0.978)
        if a.attack
        else 0.10 * a.fast + 0.058 * a.walk
    )
    aim, wave = a.aim, sin(a.wave)
    a.release = a.pulse(0.552, 0.643, 0.736, 0.941) if a.attack else 0.0
    a.pull = a.pulse(0.043, 0.476, 0.551, 0.592) if a.attack else 0.0
    lean = 0.11 * a.lean + 0.16 * a.fall + 0.045 * a.fast
    chest = Bone(
        SEAT,
        a.back(SEAT) + Z * (0.009 * a.fast * (1 + wave)),
        a.back.r @ rz(-0.37 - 0.627 * aim + 0.032 * wave) @ rx(lean) @ ry(0.047 * aim),
    )
    head = Bone(
        NECK,
        chest(NECK),
        a.back.r
        @ rz(-0.04 - 0.04 * aim + 0.027 * wave)
        @ rx(0.18 * lean + 0.015 * wave),
    )
    # Tip out to the rider's left: the lower limb must never enter the mane.
    yaw = 1.155 * (1 - aim) + 0.168 * aim
    cant = -0.57 - 0.049 * aim - 0.12 * a.fast
    direction = rz(yaw) @ rx(-0.013 + 0.21 * (1 - aim)) @ ry(cant)
    grip = mix(V([0.226, -0.430, 2.003]), V([-0.052, -0.703, 2.312]), aim)
    grip += V(
        [
            0,
            0.039 * a.fast - 0.016 * wave,
            0.014 * wave - 0.043 * a.fall + 0.023 * a.fast,
        ]
    )
    if getattr(a, "padded", False):
        # The horn tip must miss the thicker Ordos deel and saddle nose during a charge.
        grip += (1.0 - aim) * V(
            [0.009 + 0.037 * a.fast, -0.022 - 0.061 * a.fast, 0.008]
        )
    wrist = a.back(grip)
    bow = Bone(REIN, wrist, a.back.r @ direction)
    nock = bow(REST) + (0.482 * a.pull) * bow.r[:, 1]
    a.nock = nock
    draw = (
        bow(REST)
        + (0.482 * aim + 0.019 * a.release) * bow.r[:, 1]
        - bow.r[:, 2] * 0.035
        - bow.r[:, 0] * (0.013 + 0.081 * a.release)
    )
    if a.attack and a.t <= 0.552:
        draw = nock - bow.r[:, 2] * 0.035 - bow.r[:, 0] * 0.013
    right = solve(
        -1, chest, draw, a.back.r @ V([-1, 0.6, -0.78 + 0.942 * aim]), bow.r[:, 2]
    )
    left = solve(
        1, chest, wrist, a.back.r @ V([1.0, 0.15, 0.318 + 0.158 * aim]), bow.r[:, 2]
    )
    return chest, head, right, left, bow


def flex(a, g, r):
    k = g == BOW
    p = a.p[k] - REIN
    z = p[:, 2]
    weight = np.clip((abs(z) - 0.074) / (SPAN - 0.074), 0, 1)
    p[:, 1] += 0.327 * a.pull * weight**1.64
    p[:, 2] -= 0.0212 * a.pull * np.sign(z) * weight**2
    a.u[k] = r(p + REIN)
    a.v[k] = a.n[k] @ r.r.T
    k = g == STRING
    p = a.p[k] - REST
    z = p[:, 2]
    d = SPAN * np.sign(z) - OFFSET
    ratio = np.clip(z / d, 0, 1)
    p[:, 1] += 0.482 * a.pull - 0.155 * a.pull * ratio
    p[:, 2] -= 0.0212 * a.pull * np.sign(z) * ratio
    a.u[k] = r(p + REST)
    a.v[k] = a.n[k] @ r.r.T
    k = g == ARROW
    visibility = 1.0
    if a.attack:
        visibility = 1 - 0.997 * a.pulse(0.570, 0.598, 0.84, 0.92)
    a.u[k] = a.nock + ((a.p[k] - REST) @ r.r.T) * visibility
    a.v[k] = a.n[k] @ r.r.T


def dress(a, g):
    a.padded = "Lower | Latch" in g
    chest, head, right, left, bow = frame(a)
    a.apply(a.ispart("chest"), chest)
    m = a.ispart("belt", "skirt")
    w = smooth(1.688, 1.866, a.p[m, 2])
    a.blend(m, [a.back, chest], [1 - w, w])
    # The belt can shear under torso rotation, but its cast horn clasp cannot.
    # Fit one orthogonal frame to both attachment points at belt mid-height.
    clasp = g == "Lower | Latch"
    if clasp.any():
        c = np.array([0.0, -0.205, 1.792])
        k = smooth(1.688, 1.866, c[2])
        u, _, vt = np.linalg.svd(mix(a.back.r, chest.r, k))
        a.apply(clasp, Bone(c, mix(a.back(c), chest(c), k), u @ vt))
    # A split, unarmoured deel bunches underneath the belt on a full draw.
    # Take in only the hidden upper facing; plate tassets retain their flare.
    if "Skirts • Split deel" in g:
        lining = a.ispart("skirt")
        rise = smooth(1.657, 1.748, a.p[lining, 2]) * (0.15 + 0.16 * a.aim)
        centre = chest(np.array([0.0, 0.018, 1.735]))
        a.u[lining, :2] += (centre[:2] - a.u[lining, :2]) * rise[:, None]
    a.apply(a.ispart("helmet", "crest"), head)
    for s, (arm, fore, hand) in [(-1, right), (1, left)]:
        side = a.p[:, 0] * s > 0
        m = side & a.ispart("upper", "elbow")
        j, k, _ = ARMS[s]
        w = smooth(-0.069, 0.059, (a.p[m] - j) @ unit(k - j))
        a.blend(m, [chest, arm], [1 - w, w])
        a.apply(side & a.ispart("bracer"), fore)
        a.apply(side & a.ispart("skin", "gauntlet"), hand)
    flex(a, g, bow)
    a.apply(a.ispart("bridle"), a.muzzle)
    m = np.char.startswith(g, "Bridle • Lead") | np.char.startswith(g, "Bridle • Hand")
    y = a.p[m, 1]
    w = smooth(-1.193, -0.507, y)
    a.blend(m, [a.muzzle, a.back], [1 - w, w])
    a.u[m] += smooth(-0.752, -0.466, y)[:, None] * ((ANCHOR - REIN) @ a.back.r.T)
    a.u[m, 2] += 0.072 * w * (1 - w) * sin(a.wave)


def pose(p, n, groups, role, clip, t):
    if t >= 1 and clip not in ("death", "recoil"):
        t = 0
    a = canter.Canter(p, n, groups, clip, t)
    a.apply(slice(None), a.back)
    a.horse()
    canter.canter_legs.skin(a)
    a.cloth()
    dress(a, groups)
    if a.death:
        a.drop()
    return a.u, unit(a.v)
