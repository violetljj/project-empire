"""Distinct mechanisms. Keep muzzle, work station, recoil and support-leg sockets in world scale."""

import itertools
from math import cos, sin, tau

import numpy as np
from forge import X, Y, Z, basis, unit


def harness(m, a, b, radius, turns, mat=8):
    u, v, _d = basis(b - a)
    m.cord(
        [
            a + (b - a) * t + radius * (u * cos(t * tau * turns) + v * sin(t * tau * turns))
            for t in np.linspace(0, 1, turns * 14 + 1)
        ],
        min(0.006, np.linalg.norm(b - a) / turns * 0.49),
        mat,
    )


def axle(m, pivot, size):
    # Axle turns inside two stationary bearing cups.
    m.rod(pivot - 0.212 * X, pivot + 0.212 * X, size, 4, 18)
    for side in (-1, 1):
        s = side * X
        at = pivot + s * 0.132
        m.turned(at, at + s * 0.058, [(0, 0.034), (0.12, 0.051), (0.6, 0.051), (0.74, 0.037), (1, 0.035)], 7)
        m.rod(at + 0.049 * s, at + 0.062 * s, 0.031, 13, 14)
        m.rod(at + 0.061 * s, at + 0.069 * s, 0.016, 4, 8)


def sling(m, high):
    p = m.centres["Mechanism"]
    style = m.style
    for side in (-1, 1):
        s = side * X
        q = p + s * 0.15
        foot = q * 0 + s * 0.164 + 0.24 * Y
        rear = foot - Z * (0.33 if high else 0.238)
        front = foot + Z * (0.346 if high else 0.263)
        for a in [rear, front]:
            m.beam(a, q, 0.046, 0.052, ref=X)
            m.beam(a - 0.004 * Y, a + 0.23 * (q - a), 0.052, 0.06, 4, ref=X)
            m.rod(a + s * 0.022 + 0.12 * (q - a), a + s * 0.034 + 0.12 * (q - a), 0.011, 6, 8)
        if high:
            m.beam(rear + 0.4 * (q - rear), front + 0.4 * (q - front), 0.029, 0.032, 3, ref=X)
            for offset in (-0.046, 0.046):
                m.cord([rear + 0.046 * Y + offset * Z, q - 0.015 * Y + 0.03 * s], 0.005)
            # Decorative crest cut differently for the eight workshops.
            peak = q + 0.068 * Y
            if style in (2, 5, 7):
                m.beam(q, peak, 0.045, 0.048, 2 if style == 2 else 4)
                for i in range(3):
                    end = 0.047 + 0.016 * (2 - i)
                    m.beam(
                        peak + 0.015 * i * Y - end * Z,
                        peak + 0.015 * i * Y + end * Z,
                        0.018,
                        0.063,
                        6 if i == 1 else m.oak,
                    )
            else:
                m.turned(
                    q,
                    q + (0.115 if style in (0, 6) else 0.093) * Y,
                    [(0, 0.028), (0.36, 0.016), (0.48, 0.029), (0.64, 0.024), (1, 0.003)],
                    m.alloy,
                    12,
                )
        for l in (-1, 1):
            m.rod(
                q + 0.018 * s + l * 0.016 * Z - 0.043 * Y,
                q + 0.035 * s + l * 0.016 * Z - 0.043 * Y,
                0.009,
                6,
                9,
            )
        # Frame for the separate in-game winding handle.
        m.beam(foot - 0.035 * Z, foot - 0.035 * Z + 0.165 * Y, 0.047, 0.041, ref=X)
        m.rod((0.153 * side, 0.406, -0.035), (0.224 * side, 0.406, -0.035), 0.023, 7)
        m.beam(foot - 0.167 * Z, foot - 0.035 * Z + 0.148 * Y, 0.028, 0.032, 3, ref=X)
    cross = p - 0.102 * Y
    m.beam(cross - 0.163 * X, cross + 0.163 * X, 0.035, 0.04, 3)
    axle(m, p, 0.026)
    if high:
        # Return tackle stays outboard of the path of the sling.
        m.rod((-0.181, 0.31, -0.277), (0.186, 0.31, -0.277), 0.023, 3)
        harness(m, np.array([-0.119, 0.31, -0.277]), np.array([0.119, 0.31, -0.277]), 0.028, 20)
        for side in (-1, 1):
            m.beam((side * 0.151, 0.242, -0.277), (side * 0.151, 0.331, -0.277), 0.03, 0.039, 4)
    m.drive("Mechanism")
    tilt = unit(np.array([0.0, -0.205 if high else -0.104, 1.0]))
    end = p - tilt * (0.557 if high else 0.417)
    tip = p + tilt * (0.217 if high else 0.104)
    m.beam(end, tip, 0.051, 0.053, 0, 0.006, ref=X)
    for at in [end + 0.025 * tilt, p - 0.098 * tilt, tip - 0.03 * tilt]:
        m.beam(at - 0.011 * tilt, at + 0.011 * tilt, 0.061, 0.064, 4, ref=X)
    harness(m, p - 0.048 * tilt, p + 0.043 * tilt, 0.037, 8)
    if high:
        # Brass-strapped counterbox on the short lever, hide pouch on the long one.
        c = tip - 0.087 * Y
        for s in (-1, 1):
            m.beam(tip + 0.02 * s * X, c + 0.039 * s * X, 0.017, 0.021, 4)
            m.beam(
                c + 0.037 * s * Z - 0.055 * X,
                c + 0.037 * s * Z + 0.055 * X,
                0.09,
                0.022,
                2 if m.style == 2 else 3,
            )
        for i in range(6):
            z = (i - 2.5) * 0.018
            m.beam(c - 0.048 * Y + z * Z, c + 0.05 * Y + z * Z, 0.102, 0.018, 0, ref=X)
        for x in (-0.037, 0.037):
            m.beam(c - 0.054 * Y + x * X, c + 0.054 * Y + x * X, 0.014, 0.108, m.alloy, 0.002, ref=X)
        seat = end + 0.116 * Y + 0.066 * Z
        for sign in (-1, 1):
            m.cord([end, end + 0.04 * Y + sign * 0.032 * X, seat + sign * 0.044 * X], 0.005)
    else:
        seat = end + 0.029 * Y
        for side in (-1, 1):
            m.beam(end + tilt * 0.118, end + side * 0.054 * X + 0.019 * Y, 0.015, 0.024, 4)
    rad = 0.057 if high else 0.075
    m.turned(
        seat - 0.022 * Y,
        seat + 0.015 * Y,
        [(0, rad * 0.56), (0.2, rad * 0.81), (0.68, rad), (1, rad), (0.96, 0.87 * rad), (0.45, 0.7 * rad)],
        9,
        24,
    )
    m.rod(seat + 0.005 * Y, seat + 0.012 * Y, rad * 1.03, m.alloy, 24)
    m.turned(
        seat - 0.008 * Y,
        seat + rad * Y,
        [(0, rad * 0.68), (0.35, rad * 0.9), (0.71, rad * 0.72), (1, 0.016)],
        10,
        10,
    )
    m.drive(None)


def roof(m):
    style = m.style
    # Profile at eaves, ridge. Individual boards, removable scale courses and finials.
    h = (0.736, 0.68, 0.705, 0.721, 0.752, 0.691, 0.733, 0.68)[style]
    for z in (-0.274, 0.232):
        for side in (-1, 1):
            p = np.array([side * 0.182, 0.224, z])
            m.beam(p, p + 0.32 * Y, 0.047, 0.054, ref=X)
            m.beam(p + Z * np.sign(z) * -0.16, p + 0.255 * Y, 0.036, 0.031, ref=X)
            m.beam(p + 0.263 * Y, p + 0.315 * Y, 0.055, 0.062, 4, ref=X)
        m.beam((-0.227, 0.538, z), (0.227, 0.538, z), 0.044, 0.059)
    for side in (-1, 1):
        s = side * X
        eave = 0.507 if style != 2 else 0.555
        a = s * 0.27 + eave * Y
        b = h * Y
        n = unit(0.27 * Y + (h - eave) * s)
        for j in range(8):
            pt = a + (b - a) * (j + 0.5) / 8
            lift = 0.041 * (1 - j / 7) ** 2 if style in (2, 3, 4) else 0
            pt += lift * Y
            m.beam(
                pt - 0.41 * Z,
                pt + 0.406 * Z,
                np.linalg.norm(b - a) / 8 + 0.003,
                0.022,
                3 if j % 3 else m.oak,
                ref=unit(b - a),
            )
            # Overlap the shingle tails. Narrow forge panels vs broad oiled hides.
            num = 10 if style in (0, 2, 5, 6, 7) else 6
            for i in range(num):
                width = 0.814 / num
                p = pt + (0.014 + 0.001 * j) * n + (i * width - 0.409) * Z
                dye = (4, 9, 2, 7, 3, 7, 5, 4)[style] if j not in (1, 6) else m.alloy
                m.beam(
                    p,
                    p + Z * (width - 0.002),
                    np.linalg.norm(b - a) / 8 + 0.003,
                    0.011,
                    dye,
                    0.0018,
                    ref=unit(b - a),
                )
        m.beam(a - 0.42 * Z, a + 0.414 * Z, 0.037, 0.042, 0)
        for z in (-0.407, 0.406):
            m.beam(a + z * Z, b + z * Z, 0.045, 0.035, m.alloy, ref=Z)
            if style in (2, 4, 6):
                m.beam(a + z * Z, a + z * 1.133 * Z + 0.072 * Y, 0.028, 0.029, m.alloy)
        for j in range(5):
            p = side * 0.195 * X + 0.49 * Y + (-0.34 + 0.17 * j) * Z
            m.beam(p, p - 0.149 * Y, 0.15, 0.026, 9, ref=Z)
            m.strip(
                np.array(
                    [[p - 0.069 * Z, p + 0.069 * Z], [p - 0.134 * Y - 0.069 * Z, p - 0.134 * Y + 0.069 * Z]]
                )[:, ::side]
                + side * 0.014 * X,
                15,
            )
    m.rod((0, h, -0.428), (0, h, 0.425), 0.024, 4, 12)
    for j in range(5):
        p = h * Y + (j - 2) * 0.176 * Z
        m.rod(p - 0.015 * Z, p + 0.015 * Z, 0.029, m.alloy)
    p = m.drive("Mechanism") - 0.154 * Y
    m.rod(p - 0.36 * Z, p + 0.509 * Z, 0.057, m.oak, 24)
    for z in (-0.308, -0.199, 0.164, 0.33, 0.411):
        q = p + z * Z
        m.rod(q - 0.013 * Z, q + 0.013 * Z, 0.063, 4, 18)
        if z in (-0.199, 0.164):
            for s in [-1, 1]:
                m.cord(
                    [q + 0.059 * s * X, q + 0.109 * Y + 0.052 * s * X, q + 0.153 * Y + s * 0.044 * X], 0.008, 4
                )
    m.turned(
        p + 0.385 * Z, p + 0.563 * Z, [(0, 0.062), (0.17, 0.082), (0.4, 0.072), (0.8, 0.088), (1, 0.052)], 5, 12
    )
    m.rod(p + 0.459 * Z, p + 0.47 * Z, 0.079, 6, 18)
    for s in [-1, 1]:
        m.cord(
            [
                p + 0.045 * s * X + 0.422 * Z,
                p + 0.092 * s * X + 0.058 * Y + 0.453 * Z,
                p + 0.056 * s * X + 0.115 * Y + 0.419 * Z,
                p + 0.038 * s * X + 0.101 * Y + 0.375 * Z,
            ],
            0.014,
            m.alloy,
        )
    m.drive(None)


def artillery(m, organ):
    pivot = m.centres["Mechanism"]
    for s in (-1, 1):
        q = pivot + X * 0.145 * s
        for z in (-0.17, 0.175):
            m.beam(q + z * Z - 0.124 * Y, q, 0.06, 0.058, ref=X)
        m.beam(q - 0.118 * Y, q + 0.018 * Y, 0.065, 0.091, ref=X)
        m.rod(q + 0.026 * s * X, q + 0.041 * s * X, 0.035, m.alloy, 18)
    m.drive("Mechanism")
    m.rod(pivot - 0.159 * X, pivot + 0.159 * X, 0.023, 4)
    if organ:
        for z in (-0.05, 0.202):
            m.beam((-0.254, 0.371, z), (0.254, 0.371, z), 0.041, 0.056, 0)
            m.beam((-0.26, 0.444, z), (0.26, 0.444, z), 0.016, 0.03, 5)
            for sign in (-1, 1):
                m.beam((sign * 0.249, 0.37, z), (sign * 0.249, 0.467, z), 0.02, 0.021, 6)
        for i in range(-4, 5):
            a = np.array([i * 0.054, 0.402, -0.112])
            b = np.array([i * 0.056, 0.414, 0.434 - 0.009 * abs(i)])
            m.turned(
                a,
                b,
                [
                    (0, 0.013),
                    (0.06, 0.026),
                    (0.19, 0.025),
                    (0.89, 0.019),
                    (0.92, 0.026),
                    (0.97, 0.026),
                    (1, 0.023),
                    (1, 0.014),
                    (0.81, 0.014),
                ],
                5 if i % 2 else 4,
                16,
            )
            m.rod(a + 0.136 * Z, a + 0.157 * Z, 0.027, 6)
            m.rod(b - 0.019 * Z, b - 0.012 * Z, 0.027, 6)
            m.cord([a, a - 0.029 * Z + 0.012 * Y, pivot - 0.18 * Z + 0.032 * Y], 0.003, 9)
    else:
        axis = unit(Z + 0.196 * Y)
        a, b = pivot - 0.294 * axis, pivot + 0.478 * axis
        # Cast breech, reinforce, chase and flared open muzzle with a black throat.
        m.turned(
            a,
            b,
            [
                (0, 0.023),
                (0.038, 0.066),
                (0.083, 0.088),
                (0.252, 0.082),
                (0.39, 0.078),
                (0.465, 0.073),
                (0.785, 0.059),
                (0.895, 0.069),
                (0.945, 0.085),
                (0.99, 0.085),
                (1, 0.078),
                (1, 0.049),
                (0.825, 0.049),
            ],
            7 if m.style in (1, 3, 6) else 4,
            32,
        )
        m.rod(b - 0.135 * axis, b - 0.1 * axis, 0.0495, 12, 24)
        m.turned(
            a - 0.044 * axis,
            a + 0.009 * axis,
            [(0, 0.01), (0.3, 0.026), (0.59, 0.025), (0.75, 0.014), (1, 0.021)],
            6,
            16,
        )
        for j, (t, r) in enumerate(
            [
                (0.098, 0.092),
                (0.19, 0.088),
                (0.32, 0.086),
                (0.44, 0.082),
                (0.727, 0.067),
                (0.86, 0.075),
                (0.948, 0.089),
            ]
        ):
            p = a + t * (b - a)
            m.turned(
                p - 0.013 * axis,
                p + 0.013 * axis,
                [(0, r - 0.005), (0.2, r), (0.8, r), (1, r - 0.005)],
                6 if j % 2 == 0 else 5,
                24,
            )
        for s in (-1, 1):
            m.cord(
                [
                    pivot - 0.147 * axis + s * 0.049 * X + 0.059 * Y,
                    pivot - 0.14 * axis + s * 0.06 * X + 0.104 * Y,
                    pivot - 0.085 * axis + s * 0.055 * X + 0.102 * Y,
                    pivot - 0.08 * axis + s * 0.05 * X + 0.054 * Y,
                ],
                0.008,
                6,
            )
        for i in range(12):
            ray = cos(tau * i / 12) * X + sin(tau * i / 12) * unit(Y - 0.196 * Z)
            m.cord(
                [a + t * (b - a) + ray * r for t, r in [(0.45, 0.075), (0.63, 0.065), (0.78, 0.058)]], 0.003, 7
            )
    m.drive(None)


def bow(m):
    p = m.centres["Mechanism"]
    for s in (-1, 1):
        m.beam((s * 0.171, 0.23, -0.105), (s * 0.12, 0.387, 0.135), 0.038, 0.04)
        m.beam((s * 0.16, 0.23, 0.242), (s * 0.12, 0.387, 0.135), 0.038, 0.04)
        m.beam((s * 0.168, 0.25, -0.073), (s * 0.184, 0.406, -0.035), 0.035, 0.046)
    axle(m, p, 0.022)
    m.drive("Mechanism")
    d = unit(Z + 0.16 * Y)
    m.beam(p - 0.43 * d, p + 0.329 * d, 0.066, 0.052, 3, ref=X)
    for y in [-0.052, 0.059]:
        centre = p + 0.211 * d + y * Y
        m.beam(centre - 0.183 * X, centre + 0.183 * X, 0.024, 0.061, 0)
    for s in (-1, 1):
        m.beam(
            p - 0.406 * d + s * 0.023 * X + 0.03 * Y,
            p + 0.32 * d + s * 0.023 * X + 0.03 * Y,
            0.013,
            0.017,
            6,
            ref=X,
        )
        q = p + 0.211 * d + s * 0.135 * X
        m.rod(q - 0.055 * Y, q + 0.077 * Y, 0.036, 3)
        harness(m, q - 0.041 * Y, q + 0.061 * Y, 0.037, 10)
        for y in [-0.052, 0.059]:
            m.rod(q + y * Y, q + (y + 0.017) * Y, 0.046, 4)
        pts = [
            q + s * X * x + Z * z
            for x, z in [(0, 0), (0.061, 0.009), (0.115, -0.025), (0.156, -0.09), (0.2, -0.113)]
        ]
        for a, b in itertools.pairwise(pts):
            m.beam(a, b, 0.032, 0.021, m.oak, 0.004, ref=Y)
        m.cord([pts[-1], p - 0.241 * d + 0.043 * Y], 0.003)
        m.rod(pts[-1] - 0.018 * Y, pts[-1] + 0.018 * Y, 0.014, 6)
    m.rod(p - 0.278 * d + 0.047 * Y, p + 0.314 * d + 0.047 * Y, 0.011, 1)
    m.turned(
        p + 0.289 * d + 0.047 * Y, p + 0.377 * d + 0.047 * Y, [(0, 0.013), (0.28, 0.027), (1, 0.002)], 5, 6
    )
    m.drive(None)


def equip(m, role):
    if role in ("trebuchet", "mangonel"):
        sling(m, role == "trebuchet")
    elif role == "battering_ram":
        roof(m)
    elif role == "springald":
        bow(m)
    else:
        artillery(m, role == "organ_gun")
