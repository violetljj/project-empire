"""Running gear, distinctive side armour and free-swung silk in the carriage coordinate system."""

import itertools
from math import cos, pi, sin, tau

import numpy as np
from forge import X, Y, Z, unit

# West, steppe, eastern, oasis, northern, solar, purple, guild
STYLES = (
    "west_europe",
    "steppe_nomad",
    "east_asia",
    "desert_oasis",
    "nordic_viking",
    "meso_sun",
    "byzantine_med",
    "ironforge_guild",
)


def wheel(m, key):
    centre = m.drive(key)
    side = np.sign(centre[0])
    out = side * X
    R = centre[1]

    def ring(r1, r2, width, depth, mat, n=40):
        a = centre + out * (depth - width / 2)
        edge = min(0.002, (r2 - r1) * 0.36)
        m.turned(
            a,
            a + out * width,
            [(0, r2 - edge), (0.21, r2), (0.79, r2), (1, r2 - edge), (1, r1), (0, r1), (0, r2 - edge)],
            mat,
            n,
            caps=False,
        )

    ring(R - 0.029, R - 0.008, 0.048, 0, m.oak)
    ring(R - 0.009, R, 0.054, 0, 4)
    ring(R - 0.023, R - 0.019, 0.004, 0.025, m.alloy)
    count = (8, 10, 10, 8, 8, 6, 10, 12)[m.style]
    for i in range(count):
        t = i * tau / count
        ray = Y * cos(t) + Z * sin(t)
        m.beam(centre + 0.018 * ray, centre + (R - 0.025) * ray, 0.027, 0.019, cut=0.003, ref=out)
        c = centre + ray * (R - 0.015)
        m.rod(c + 0.023 * out, c + 0.030 * out, 0.005, m.alloy, 7)
        # Forge shoes clamp the mortise where each spoke leaves the nave.
        m.beam(centre + ray * 0.037, centre + ray * 0.046, 0.031, 0.023, 4, 0.002, ref=out)
    m.turned(
        centre - 0.037 * out,
        centre + 0.04 * out,
        [(0, 0.028), (0.1, 0.038), (0.68, 0.035), (0.94, 0.031), (1, 0.022)],
        0,
        18,
    )
    m.turned(
        centre + 0.024 * out,
        centre + 0.056 * out,
        [(0, 0.036), (0.24, 0.036), (0.48, 0.025), (0.65, 0.025), (0.79, 0.016), (1, 0.013)],
        m.alloy,
        16,
    )
    m.rod(centre + 0.053 * out, centre + 0.060 * out, 0.013, 4, 6)


def plaque(m, centre, side, half, height):
    """Small shield in the well BETWEEN the two wheels; crest and boss stand proud."""
    c = centre
    s = side * X
    a = m.style
    # Specific profiles, from tapered heater to sun steps, riveted boilerplate and kite.
    outlines = [
        [(-1, 0.66), (-0.67, 0.91), (0, 1), (0.67, 0.91), (1, 0.66), (0.81, -0.54), (0, -1.2), (-0.81, -0.54)],
        [(-1, -0.66), (-1, 0.28), (-0.57, 0.78), (0, 1.17), (0.57, 0.78), (1, 0.28), (1, -0.66), (0, -0.86)],
        [(-1, 0.91), (-0.55, 0.75), (0, 1), (0.55, 0.75), (1, 0.91), (0.87, -0.8), (0, -1), (-0.87, -0.8)],
        [
            (-1, -0.78),
            (-1, 0.28),
            (-0.74, 0.6),
            (-0.32, 0.74),
            (0, 1.12),
            (0.32, 0.74),
            (0.74, 0.6),
            (1, 0.28),
            (1, -0.78),
            (0, -1),
        ],
        [(sin(i * tau / 24), cos(i * tau / 24)) for i in range(24)],
        [
            (-1, -0.54),
            (-1, 0.54),
            (-0.56, 0.54),
            (-0.56, 0.93),
            (0.56, 0.93),
            (0.56, 0.54),
            (1, 0.54),
            (1, -0.54),
            (0.56, -0.54),
            (0.56, -0.93),
            (-0.56, -0.93),
            (-0.56, -0.54),
        ],
        [
            (-1, 0.42),
            (-0.68, 0.86),
            (0, 1.1),
            (0.68, 0.86),
            (1, 0.42),
            (0.76, -0.42),
            (0, -1.22),
            (-0.76, -0.42),
        ],
        [(-1, 0.54), (-0.7, 0.9), (0.7, 0.9), (1, 0.54), (1, -0.54), (0.7, -0.9), (-0.7, -0.9), (-1, -0.54)],
    ]
    outline = np.asarray(outlines[a])
    pts = c + outline[:, 0:1] * Z * half + outline[:, 1:2] * Y * height
    if side < 0:
        pts = pts[::-1]
    rim = np.vstack([pts, pts[0]])
    for i in range(len(pts)):
        edge = rim[i : i + 2]
        m.strip(np.stack([edge - 0.016 * s, edge]), 4)
    m.cap(pts[::-1] - 0.016 * s, 9)
    axis = c + 0.017 * s
    uv = np.stack(
        [0.5 + side * (pts[:, 2] - c[2]) / (2.1 * half), 0.5 + (pts[:, 1] - c[1]) / (2.5 * height)], 1
    )
    m.patch(
        np.vstack([pts, axis]),
        np.stack(
            [np.arange(len(pts)), (np.arange(len(pts)) + 1) % len(pts), np.full(len(pts), len(pts))], axis=1
        ),
        np.vstack([uv, [0.5, 0.5]]),
        15,
    )
    for p, q in itertools.pairwise(rim):
        m.rod(p, q, 0.005, m.alloy, 7)
    for pt in pts[:: max(1, len(pts) // 8)]:
        at = c + (pt - c) * 0.84
        m.rod(at, at + 0.009 * s, 0.0045, 6, 7)
    if a == 4:
        m.turned(
            axis - 0.004 * s,
            axis + 0.028 * s,
            [(0, 0.036), (0.19, 0.036), (0.31, 0.027), (0.8, 0.018), (1, 0.009)],
            5,
            18,
        )


def base(m, role):
    for key in m.keys:
        if key.startswith("Wheel"):
            wheel(m, key)
    m.drive(None)
    for pair in ("WheelFront", "WheelRear"):
        pos = m.centres[pair + ".L"]
        m.rod(pos, pos - 0.536 * X, 0.032, 4)
        for s in [-1, 1]:
            pt = pos.copy()
            pt[0] = s * 0.173
            m.beam(pt - 0.027 * Y, pt + Y * (0.222 - pt[1]), 0.094, 0.078, 3, ref=X)
            m.rod(pt + s * 0.031 * X, pt + s * 0.061 * X, 0.041, 7)
    for s in [-1, 1]:

        def rail(y, z, side=s):
            return np.array([side * 0.173, y, z])

        m.beam(rail(0.212, -0.415), rail(0.212, 0.42), 0.077, 0.074, ref=X)
        for z in (-0.369, -0.18, 0.013, 0.19, 0.362):
            m.beam(rail(0.211, z - 0.012), rail(0.211, z + 0.012), 0.084, 0.083, 4, ref=X)
            m.rod(rail(0.211, z) + s * 0.04 * X, rail(0.211, z) + s * 0.047 * X, 0.009, m.alloy, 8)
        # Surface above the wheel trough. Deck ends below the moving throwing arm.
        m.beam(rail(0.25, -0.36), rail(0.25, 0.367), 0.056, 0.026, 9)
        m.beam(rail(0.266, -0.15), rail(0.313, 0.11), 0.042, 0.039, ref=X)
        m.beam(rail(0.27, 0.11), rail(0.314, -0.15), 0.042, 0.039, ref=X)
        for z in (-0.068, 0.043):
            m.beam(rail(0.261, z), rail(0.294, z) + s * 0.052 * X, 0.031, 0.038, 4)
        plaque(m, rail(0.286, -0.014) + s * 0.057 * X, s, 0.116, 0.093)
    for z in [-0.367, 0.32]:
        m.beam((-0.211, 0.21, z), (0.211, 0.21, z), 0.058, 0.068, 3)
    for i in range(-2, 3):
        x = i * 0.052
        m.beam((x, 0.209, -0.345), (x, 0.209, 0.298), 0.051, 0.03, 0 if i % 2 else m.oak, 0.002, ref=X)
    for s in [-1, 1]:
        m.beam((s * 0.146, 0.242, 0.374), (s * 0.146, 0.242, -0.36), 0.012, 0.012, m.alloy, 0.001)
        m.rod((s * 0.172, 0.21, -0.441), (s * 0.172, 0.21, -0.408), 0.022, 4)
    # Banded towing eyes on each end of the rear crossmember.
    for s in (-1, 1):
        hub = np.array([s * 0.172, 0.208, -0.448])
        m.cord([hub + 0.018 * (Y * cos(t) + Z * sin(t)) for t in np.linspace(0, tau, 18)], 0.0045, 5)


def banner(m, role):
    key = "Flag" if "Flag" in m.keys else "Pennant"
    anchor = m.centres[key]
    side = np.sign(anchor[0])
    # Flag pivot stays riveted to the pole; extension above the roof clears the ram.
    attach = np.array([side * 0.18, 0.232, anchor[2]])
    top = anchor + Y * (0.205 if role == "battering_ram" else 0.102)
    m.rod(attach, anchor - 0.03 * Y, 0.021, 7)
    m.rod(anchor - 0.055 * Y, top + 0.034 * Y, 0.011, 3, 14)
    m.turned(
        top + 0.006 * Y,
        top + 0.09 * Y,
        [(0, 0.015), (0.16, 0.02), (0.32, 0.012), (0.52, 0.024), (1, 0.0025)],
        m.alloy,
        12,
    )
    m.drive(key)
    u = np.linspace(0, 1, 17)[None, :]
    v = np.linspace(0, 1, 10)[:, None]
    g = m.style in (2, 6, 7)
    length = 0.154 if g else 0.194
    tail = (0.27 if m.style in (0, 2, 4, 7) else 0.08) * (u**4) * (1 - abs(2 * v - 1))
    h = 0.215 if g else 0.141
    notch = 0.16 * u**4 * (np.cos(v * pi * (4 if g else 2)) + 0.4) if m.style in (1, 3, 5) else 0
    pts = (
        top
        + (side * X) * ((u * 0.019 + 0.003) * np.sin(7 * u + 1.6 * v))[..., None]
        - Z * (length * u * (1 - tail + notch))[..., None]
        - Y * (h * (v + 0.115 * u**2 + 0.05 * np.sin(5 * u)))[..., None]
    )
    m.strip(pts, 15)
    m.strip(pts[:, ::-1] + 0.0015 * X, 15)
    m.cord(pts[0], 0.0035, m.alloy)
    m.cord(pts[-1], 0.003, 11)
    if m.style in (1, 2, 3, 5, 7):
        for row in [0, -1]:
            start = pts[row, -1]
            m.cord([start, start - 0.036 * Z - 0.012 * Y, start - 0.062 * Z - 0.045 * Y], 0.005, 9)
            m.rod(start - 0.062 * Z - 0.035 * Y, start - 0.062 * Z - 0.066 * Y, 0.008, 6)
    m.drive(None)


def tradition(m, role):
    """Profiles around the transverse bed: each defence is fixed to a real sill."""
    style = m.style
    for side in (-1, 1):
        s = X * side
        base = s * 0.172 + Y * 0.215 + Z * 0.396
        foot = s * 0.168 + Y * 0.26 - Z * 0.308
        if style == 0:  # Iron corner bindings, trefoil on the post, ribbed front fender
            for i in range(4):
                q = base + 0.031 * Z - i * 0.043 * s
                m.beam(q - 0.054 * Y, q + 0.052 * Y, 0.041, 0.018, 0, 0.003, ref=X)
            for k in (-1, 1):
                q = base + 0.043 * Z + k * 0.039 * Y
                m.beam(q + s * 0.028, q - s * 0.153, 0.018, 0.014, 4)
            for i in range(3):
                q = base + 0.051 * Z + (0.017 * i - 0.017) * s + (0.017 if i == 1 else 0.002) * Y
                m.rod(q, q + 0.01 * Z, 0.012, 6)
        elif style == 1:  # Curved horn finials and a rolled felt storm cover
            m.cord(
                [
                    base,
                    base + 0.046 * Y + 0.043 * Z,
                    base + 0.093 * Y + 0.047 * Z + 0.025 * s,
                    base + 0.127 * Y + 0.026 * Z + 0.042 * s,
                ],
                0.014,
                11,
            )
            at = foot + 0.024 * Y
            m.rod(at + 0.036 * Z, at - 0.082 * Z, 0.046, 11, 18)
            for z in (-0.06, 0.012):
                m.rod(at + z * Z, at + (z + 0.016) * Z, 0.049, 9)
        elif style == 2:  # Lacquered winglets, gold blade and suspended crimson knots
            for i in range(3):
                p = base + i * 0.029 * s + (0.049 + i * i * 0.009) * Y + 0.018 * Z
                m.beam(p - 0.039 * s, p + 0.032 * s + 0.019 * Y, 0.071, 0.019, 2, ref=Z)
                m.beam(p - 0.026 * s - 0.006 * Y, p + 0.022 * s + 0.003 * Y, 0.075, 0.01, 6, ref=Z)
            m.beam(base, base + 0.051 * Y, 0.036, 0.032, 3)
            at = base + 0.064 * Y + 0.057 * Z
            m.turned(
                at, at - 0.144 * Y, [(0, 0.004), (0.33, 0.005), (0.42, 0.015), (0.53, 0.008), (1, 0.018)], 2, 10
            )
        elif style == 3:  # Porter's arched brass bottle cage, scalloped leather
            q = base + 0.058 * Y + 0.014 * Z
            m.turned(
                base - 0.032 * Y,
                q + 0.062 * Y,
                [(0, 0.023), (0.33, 0.04), (0.51, 0.04), (0.78, 0.018), (1, 0.012)],
                7,
                16,
            )
            m.rod(q + 0.014 * Y, q + 0.028 * Y, 0.03, 6)
            m.cord(
                [q + 0.056 * Y + 0.025 * (cos(t) * s + sin(t) * Y) for t in np.linspace(0, pi, 10)], 0.005, 6
            )
            for j in range(4):
                at = base - 0.045 * j * s + 0.034 * Z
                m.beam(at + 0.013 * Y, at - 0.053 * Y, 0.042, 0.016, 9, 0.004, ref=X)
                m.rod(at + 0.007 * Z, at + 0.016 * Z, 0.009, 6)
        elif style == 4:  # Paired carved prows with forged beaks
            horn = [
                base,
                base + 0.07 * Y + 0.036 * Z,
                base + 0.152 * Y + 0.021 * Z,
                base + 0.185 * Y + 0.048 * Z,
                base + 0.181 * Y + 0.087 * Z,
            ]
            for i, (p, q) in enumerate(itertools.pairwise(horn)):
                m.beam(
                    p - 0.01 * unit(q - p),
                    q + 0.009 * unit(q - p),
                    0.048 - i * 0.004,
                    0.044,
                    3 if i != 3 else 5,
                    ref=X,
                )
            m.rod(horn[-2], horn[-2] + 0.024 * s, 0.009, 6)
            m.beam(horn[-2], horn[-2] + 0.043 * Y - 0.052 * Z, 0.016, 0.017, 4)
        elif style == 5:  # Stepped mask at the headboard and swept quetzal fans
            for i in range(3):
                at = base + 0.024 * i * Y
                m.beam(at - 0.159 * s, at + s * (0.022 - 0.023 * i), 0.029, 0.064, 7 if i == 1 else 10)
            for i in range(5):
                at = foot + 0.017 * i * Z
                d = Y * (0.102 + 0.028 * (2 - abs(i - 2))) + 0.036 * s + Z * (i - 2) * 0.03
                m.turned(at, at + d, [(0, 0.005), (0.6, 0.016), (1, 0.002)], (2, 6, 5, 6, 2)[i], 7)
        elif style == 6:  # Gilt open arches, terrazzo keystone
            for i in range(2):
                at = base - 0.09 * i * s - 0.033 * s + 0.026 * Z
                pts = [at + s * 0.042]
                pts.extend(at + 0.05 * Y + 0.042 * (cos(t) * s + sin(t) * Y) for t in np.linspace(0, pi, 10))
                m.cord([*pts, at - 0.042 * s], 0.009, 6)
                m.beam(at + 0.046 * Y, at + 0.097 * Y, 0.019, 0.023, 2)
        else:  # Bolted guild bracket and exposed toothed crane wheel
            m.beam(base - 0.052 * Y, base + 0.068 * Y, 0.065, 0.061, 4)
            at = base + 0.035 * Z
            m.rod(at, at + 0.018 * Z, 0.067, 7, 20)
            m.rod(at + 0.017 * Z, at + 0.023 * Z, 0.053, 4, 20)
            for i in range(10):
                v = cos(tau * i / 10) * s + sin(tau * i / 10) * Y
                q = at + 0.01 * Z
                m.beam(q + 0.059 * v, q + 0.076 * v, 0.023, 0.018, 5, 0.002, ref=Z)
                m.rod(q + 0.042 * v, q + 0.042 * v + 0.017 * Z, 0.006, 6, 7)
            m.rod(at + 0.018 * Z, at + 0.032 * Z, 0.024, 5, 8)
