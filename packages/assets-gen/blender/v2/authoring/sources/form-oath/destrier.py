"""Warmblood conformation in metres. Local landmarks double as tack mounts."""

from math import cos, exp, pi, sin, sqrt, tau

from mathutils import Vector


# Join cross-sections with a chord-aware Hermite rather than conical frusta.
def sample(rows, t):
    j = 1
    while j < len(rows) - 1 and rows[j][0] < t:
        j += 1
    a, b, c, d = (
        rows[max(0, j - 2)],
        rows[j - 1],
        rows[j],
        rows[min(j + 1, len(rows) - 1)],
    )
    h = c[0] - b[0]
    u = min(1, max(0, (t - b[0]) / h))
    p, q = (1 - u) ** 2 * u * h / (c[0] - a[0]), -u * u * (1 - u) * h / (d[0] - b[0])
    w = u * u * (3 - 2 * u)
    return tuple(
        (1 - w) * y + w * z + p * (z - x) + q * (r - y) for x, y, z, r in list(zip(a, b, c, d))[1:]
    )


# y station, width, dorsal and ventral envelope.
BODY = [
    (-0.80, 0.011, 1.235, 1.20),
    (-0.775, 0.120, 1.315, 1.10),
    (-0.725, 0.192, 1.39, 1.012),
    (-0.63, 0.256, 1.47, 0.925),
    (-0.514, 0.288, 1.555, 0.874),
    (-0.41, 0.303, 1.60, 0.858),
    (-0.25, 0.31, 1.544, 0.835),
    (0, 0.351, 1.49, 0.82),
    (0.17, 0.36, 1.489, 0.831),
    (0.375, 0.328, 1.502, 0.88),
    (0.505, 0.333, 1.505, 0.924),
    (0.64, 0.35, 1.51, 0.941),
    (0.795, 0.328, 1.496, 0.934),
    (0.913, 0.254, 1.452, 0.939),
    (0.99, 0.17, 1.38, 1.02),
    (1.03, 0.02, 1.212, 1.185),
]


def barrel(y, a):
    x, hi, lo = sample(BODY, y)
    c = cos(a)
    f = 0.5 * (hi - lo)
    return Vector((x * sin(a) * (1 + 0.055 * c), y, hi - f * (1 - c)))


# z, width, ventral, crest. Upper section bends toward the poll.
NECK = [
    (1.15, 0.18, -0.767, -0.426),
    (1.31, 0.232, -0.802, -0.36),
    (1.42, 0.25, -0.844, -0.345),
    (1.55, 0.233, -0.894, -0.367),
    (1.66, 0.216, -0.95, -0.493),
    (1.78, 0.188, -1.018, -0.623),
    (1.91, 0.155, -1.117, -0.734),
    (2.025, 0.132, -1.188, -0.839),
    (2.098, 0.108, -1.206, -0.955),
    (2.135, 0.08, -1.185, -1.043),
    (2.151, 0.01, -1.119, -1.10),
]


def neck(z, a):
    x, front, back = sample(NECK, z)
    c = cos(a)
    u = 0.5 * (1 - c)
    # paired jugular grooves and the long diagonal strap of the shoulder
    h = z - 1.42
    w = 1 + 0.08 * cos(4 * a) * sin(a) ** 2 - 0.10 * exp(-(((u - 0.197 + 0.12 * h) / 0.051) ** 2))
    w += 0.083 * exp(-(((u - 0.47 + 0.32 * h) / 0.092) ** 2))
    w += 0.042 * exp(-(((u - 0.269 + 0.034 * h) / 0.042) ** 2))
    w -= 0.059 * exp(-(((u - 0.42 + 0.176 * h) / 0.034) ** 2))
    w += 0.022 * exp(-(((u - 0.643 + 0.26 * h) / 0.113) ** 2))
    return Vector((x * sin(a) * w, front + (back - front) * u, z))


# Distance in nasal plane, width, brow ridge, jaw. Radius measured toward poll.
SKULL = [
    (-0.046, 0.008, -0.005, -0.018),
    (-0.022, 0.069, 0.058, -0.082),
    (0.012, 0.092, 0.085, -0.112),
    (0.08, 0.114, 0.108, -0.143),
    (0.146, 0.128, 0.116, -0.176),
    (0.18, 0.127, 0.113, -0.19),
    (0.246, 0.121, 0.107, -0.189),
    (0.298, 0.101, 0.103, -0.155),
    (0.36, 0.081, 0.096, -0.106),
    (0.436, 0.081, 0.097, -0.091),
    (0.495, 0.097, 0.105, -0.091),
    (0.545, 0.101, 0.103, -0.079),
    (0.579, 0.084, 0.081, -0.068),
    (0.599, 0.065, 0.069, -0.047),
    (0.61, 0.007, 0.021, 0.007),
]
D = Vector((0, -0.5, -sqrt(0.75)))
N = Vector((0, -sqrt(0.75), 0.5))
X = Vector((1, 0, 0))
P = Vector((0, -1.17, 2.115))


def face(d, a):
    w, h, b = sample(SKULL, d)
    c = cos(a)
    # Rear jaw is deeper than the dorsum. Keep side seam near anatomical centre.
    x = w * sin(a)
    n = c * (h if c > 0 else -b)
    aa = abs((a + pi) % tau - pi)

    def roundel(u, v, r, s):
        return exp(-(((d - u) / r) ** 2) - ((aa - v) / s) ** 2)

    k = 0.012 * roundel(0.159, 1.03, 0.035, 0.29) - 0.013 * roundel(0.19, 1.1, 0.021, 0.22)
    k += 0.008 * roundel(0.139, 0.87, 0.016, 0.46) - 0.009 * roundel(0.242, 0.69, 0.052, 0.28)
    k += 0.018 * roundel(0.236, 1.93, 0.064, 0.34) + 0.006 * roundel(0.29, 1.036, 0.092, 0.094)
    k -= 0.007 * roundel(0.375, 1.4, 0.068, 0.224) + 0.005 * roundel(0.446, 0.73, 0.045, 0.32)
    k -= 0.012 * roundel(0.533, 0.968, 0.025, 0.184)
    k += 0.005 * roundel(0.532, 1.45, 0.052, 0.18)
    # Zygomatic arch, supraorbital hollow and paired veins beside the nasal bone.
    k += 0.007 * roundel(0.127, 0.83, 0.016, 0.28) - 0.006 * roundel(0.094, 0.947, 0.026, 0.146)
    k -= 0.006 * roundel(0.24, 0.59, 0.054, 0.16) + 0.005 * roundel(0.358, 1.54, 0.042, 0.235)
    k += 0.009 * roundel(0.276, 1.89, 0.046, 0.31) - 0.006 * roundel(0.286, 1.41, 0.051, 0.13)
    k += 0.003 * roundel(0.352, 0.78 + sin(d * 57) * 0.032, 0.07, 0.069)
    k -= 0.004 * roundel(0.458, 0.45, 0.043, 0.12)
    k += 0.009 * roundel(0.575, 0.575, 0.032, 0.324)
    k += 0.004 * roundel(0.59, 2.35, 0.022, 0.354)
    # Rounded masseter and the hollow between cheekbone and upper molars.
    k += 0.022 * roundel(0.253, 2.54, 0.066, 0.49) - 0.011 * roundel(0.319, 2.02, 0.024, 0.29)
    k -= 0.008 * roundel(0.264, 1.267, 0.055, 0.21) + 0.009 * roundel(0.232, 1.35, 0.017, 0.461)
    k += 0.012 * roundel(0.255, 1.099, 0.072, 0.129) + 0.004 * roundel(0.235, 0.897, 0.046, 0.161)
    k += 0.012 * roundel(0.163, 1.22, 0.013, 0.35) - 0.007 * roundel(0.20, 0.821, 0.023, 0.23)
    k += 0.013 * roundel(0.058, 1.98, 0.045, 0.18)
    k -= 0.011 * roundel(0.462, 1.414, 0.047, 0.156)
    k += 0.011 * roundel(0.505, 1.392, 0.056, 0.226)
    k += 0.016 * roundel(0.57, 2.58, 0.038, 0.311)
    k -= 0.014 * roundel(0.552, 2.06, 0.025, 0.23)
    return P + D * d + N * (n + c * k) + X * (x + sin(a) * k)


# Metacarpal and hock rhythm; height, side, projection, coronal and sagittal radius.
FORE = [
    (0.076, 0.178, -0.571, 0.050, 0.057),
    (0.125, 0.178, -0.544, 0.047, 0.048),
    (0.172, 0.178, -0.521, 0.051, 0.056),
    (0.196, 0.178, -0.514, 0.050, 0.059),
    (0.241, 0.177, -0.514, 0.034, 0.044),
    (0.32, 0.176, -0.52, 0.03, 0.042),
    (0.401, 0.175, -0.524, 0.036, 0.046),
    (0.446, 0.174, -0.534, 0.048, 0.055),
    (0.489, 0.174, -0.525, 0.057, 0.063),
    (0.522, 0.175, -0.515, 0.05, 0.051),
    (0.589, 0.175, -0.514, 0.054, 0.057),
    (0.678, 0.176, -0.505, 0.069, 0.081),
    (0.773, 0.176, -0.496, 0.085, 0.104),
    (0.86, 0.176, -0.488, 0.097, 0.122),
    (0.933, 0.174, -0.46, 0.109, 0.145),
    (1.014, 0.167, -0.511, 0.116, 0.174),
    (1.13, 0.157, -0.565, 0.139, 0.176),
    (1.225, 0.152, -0.567, 0.133, 0.172),
    (1.347, 0.135, -0.497, 0.118, 0.167),
    (1.5, 0.119, -0.377, 0.067, 0.114),
    (1.552, 0.122, -0.37, 0.005, 0.015),
]
HIND = [
    (0.076, 0.174, 0.695, 0.053, 0.054),
    (0.109, 0.174, 0.713, 0.047, 0.049),
    (0.161, 0.174, 0.742, 0.05, 0.056),
    (0.19, 0.174, 0.752, 0.054, 0.066),
    (0.224, 0.174, 0.757, 0.044, 0.051),
    (0.289, 0.174, 0.762, 0.034, 0.045),
    (0.402, 0.174, 0.769, 0.035, 0.051),
    (0.482, 0.175, 0.769, 0.045, 0.064),
    (0.545, 0.175, 0.763, 0.064, 0.086),
    (0.574, 0.176, 0.752, 0.063, 0.087),
    (0.613, 0.176, 0.713, 0.057, 0.078),
    (0.709, 0.178, 0.664, 0.076, 0.108),
    (0.808, 0.182, 0.611, 0.096, 0.127),
    (0.893, 0.183, 0.56, 0.114, 0.143),
    (0.94, 0.181, 0.561, 0.125, 0.175),
    (1.048, 0.175, 0.654, 0.149, 0.28),
    (1.163, 0.16, 0.697, 0.18, 0.297),
    (1.285, 0.159, 0.68, 0.177, 0.288),
    (1.39, 0.145, 0.664, 0.156, 0.245),
    (1.468, 0.138, 0.644, 0.115, 0.159),
    (1.51, 0.124, 0.644, 0.018, 0.015),
]


def axes(leg, s, z):
    x, y, w, l = sample(leg, z)
    # Slight contrapposto, not an interpolated stride.
    drift = (-0.103 if leg is FORE else -0.076) * s
    return (
        Vector((s * (x + 0.016 * max(0, 1 - z)), y + drift * max(0, 1 - z / 1.08), z)),
        w,
        l,
    )


def limb(leg, s, z, a):
    pos, w, l = axes(leg, s, z)
    c = cos(a)
    if z < 0.55:
        bulge = 1 - 0.105 * exp(-(((c + 0.35) / 0.20) ** 2) - ((z - 0.325) / 0.146) ** 2)
    else:
        t = (z - 0.7) * 4.8
        bulge = 1 + 0.031 * cos(4 * a + t) - 0.06 * exp(-(((c - 0.27 - 0.21 * t) / 0.089) ** 2))
        if leg is FORE:
            bulge += 0.055 * exp(-(((c + 0.26 + t * 0.22) / 0.134) ** 2))
    return pos + Vector((s * w * sin(a), -l * c, 0)) * bulge


def foot(ob, leg, s, wall, horn, rim):
    base = axes(leg, s, 0.076)[0]
    base.z = 0
    rows = []
    # crescents of a slanting hoof wall, growth ridges and coronet
    for z, y, w, h in [
        (0, -0.027, 0.074, 0.099),
        (0.009, -0.028, 0.075, 0.1),
        (0.012, -0.028, 0.075, 0.1),
        (0.015, -0.028, 0.073, 0.098),
        (0.024, -0.026, 0.072, 0.096),
        (0.031, -0.024, 0.072, 0.093),
        (0.052, -0.014, 0.068, 0.084),
        (0.072, -0.007, 0.064, 0.076),
        (0.076, -0.006, 0.064, 0.074),
        (0.085, -0.003, 0.063, 0.072),
        (0.093, 0, 0.061, 0.067),
        (0.105, 0.006, 0.055, 0.057),
        (0.117, 0.015, 0.046, 0.044),
    ]:
        pts = []
        for j in range(56):
            a = tau * j / 56
            dz = z if z < 0.025 else z * (0.91 + 0.10 * cos(a))
            pts.append(base + Vector((s * w * sin(a) * (1 + 0.146 * cos(a)), y - h * cos(a), dz)))
        rows.append(pts)
    ob.link(rows, lambda i, j: rim if i < 2 else wall if i < 8 else horn)


def definition(mesh):
    """Deltoid, pectoral notch, throat folds, cannon tendons and orbit after welding."""
    normals = [v.normal.copy() for v in mesh.vertices]
    for v, normal in zip(mesh.vertices, normals):
        x, y, z = v.co
        s = 1 if x > 0 else -1
        x = abs(x)
        shift = 0.0

        def form(u, r, h, t):
            return exp(-((u / r) ** 2) - (h / t) ** 2)

        if z > 1.22 and -1.14 < y < -0.392:
            # Cremaster folds where the head flexes. Sweep each fold back under the crest.
            axis = y + 1.019 + 0.394 * (z - 1.9)
            shift += 0.010 * form(axis, 0.044, z - 1.842, 0.105)
            shift -= 0.015 * form(axis - 0.045, 0.019, z - 1.866, 0.086)
            shift += 0.008 * form(axis - 0.063, 0.014, z - 1.88, 0.084)
            shift -= 0.006 * form(axis - 0.084, 0.011, z - 1.89, 0.074)
            shift += 0.004 * form(axis - 0.11, 0.029, z - 1.90, 0.086)
            # Brachiocephalic tendon and fan of neck muscles.
            band = y + 0.836 + 0.693 * (z - 1.644)
            shift -= 0.007 * form(band - 0.09, 0.024, z - 1.6, 0.203)
            shift += 0.007 * form(band - 0.125, 0.018, z - 1.567, 0.241)
            shift += 0.006 * form(band - 0.174, 0.061, z - 1.591, 0.146)
            shift -= 0.009 * form(band - 0.245, 0.037, z - 1.536, 0.151)
        if 0.70 < z < 1.598 and y < -0.188:
            # Broad descending pectorals with a shallow central notch.
            shift -= 0.023 * form(x, 0.033, z - 1.11, 0.176) * exp(-(((y + 0.769) / 0.135) ** 2))
            shift += 0.014 * form(x - 0.086, 0.055, z - 1.103, 0.147) * exp(-(((y + 0.718) / 0.121) ** 2))
            axis = y + 0.524 - (z - 1.214) * 0.632
            f = min(1, x * 4.8)
            shift += f * (
                0.012 * form(axis, 0.073, z - 1.25, 0.184)
                - 0.013 * form(axis - 0.093, 0.031, z - 1.245, 0.14)
            )
            shift += f * (
                0.013 * form(axis - 0.151, 0.046, z - 1.176, 0.19)
                - 0.011 * form(axis + 0.124, 0.025, z - 1.17, 0.132)
            )
            shift += f * 0.009 * form(y + 0.559 + 0.21 * (z - 0.92), 0.032, z - 0.85, 0.139)
        if 0.895 < z < 1.48 and y > 0.373:
            axis = y - 0.61 - (z - 1.056) * 0.58
            shift += 0.013 * form(axis, 0.064, z - 1.115, 0.218)
            shift -= 0.012 * form(axis - 0.109, 0.046, z - 1.088, 0.144)
            shift += 0.015 * form(axis - 0.199, 0.058, z - 1.146, 0.194)
        if 0.178 < z < 0.83 and x > 0.078:
            front = y < 0
            yy = y + (0.103 if front else 0.076) * s * max(0, 1 - z / 1.08)
            if front:
                axis = yy + 0.518
                shift -= 0.005 * form(axis - 0.021, 0.009, z - 0.326, 0.107)
                shift += 0.004 * form(axis - 0.036, 0.010, z - 0.33, 0.111)
                shift += 0.006 * form(axis - 0.002, 0.022, z - 0.656, 0.087)
                shift -= 0.005 * form(axis + 0.024, 0.011, z - 0.655, 0.073)
                shift += 0.007 * form(axis + 0.057, 0.019, z - 0.48, 0.033)
            else:
                axis = yy - 0.763
                shift += 0.005 * form(axis - 0.041, 0.012, z - 0.37, 0.115)
                shift -= 0.005 * form(axis - 0.023, 0.009, z - 0.366, 0.121)
                shift += 0.007 * form(axis + 0.009, 0.022, z - 0.53, 0.05)
                shift -= 0.007 * form(axis + 0.016 + 0.899 * (z - 0.67), 0.015, z - 0.695, 0.083)
        if shift:
            v.co += normal * shift
    mesh.update()


def shade(mesh):
    attr = mesh.color_attributes.new(name="Pigment", type="BYTE_COLOR", domain="POINT")
    colors = []
    for v in mesh.vertices:
        p = v.co
        d = (p - P).dot(D)
        # The nose is cool slate, the leg points black; tan accents on flanks.
        lip = min(1, max(0, (d - 0.420) * 9)) * min(1, max(0, (-p.y - 1.245) * 10))
        dark = min(1, max(0, (0.735 - p.z - 0.038 * sin(31 * p.x + 14 * p.y)) * 3.6))
        highlight = exp(-(((p.y - 0.38) / 0.29) ** 2) - ((p.z - 0.91) / 0.099) ** 2)
        # Countershading and orbital points. Keep the barrel's oxide-red undertone.
        orbital = (
            exp(-(((d - 0.18) / 0.059) ** 2) - ((abs(p.x) - 0.112) / 0.042) ** 2) if p.y < -1.175 else 0.0
        )
        factor = 0.83 + 0.17 * sin(p.z * 5.4 + 0.24) + 0.16 * min(1, max(0, (p.z - 1.36) * 6))
        f = (1 - dark * 0.838) * (1 - 0.72 * lip) * (1 - 0.78 * orbital) * factor
        warm = exp(-(((d - 0.403) / 0.094) ** 2)) * max(0, min(1, (-p.y - 1.10) * 5))
        colors.extend(
            (
                0.117 * f + 0.066 * highlight + 0.062 * warm,
                0.034 * f + 0.025 * highlight + 0.024 * warm + 0.009 * lip + 0.004 * dark,
                0.016 * f + 0.012 * highlight + 0.013 * warm + 0.016 * lip + 0.006 * dark,
                1,
            )
        )
    attr.data.foreach_set("color", colors)


def build():
    import destrier_hair
    import destrier_head
    from destrier_mesh import Sculpt, bay, clay, material

    body = Sculpt()
    feet = Sculpt()
    hide = bay()
    wall = material("Horn • smoke", (0.061, 0.043, 0.030), 0.46, 0, 145)
    horn = material("Coronets", (0.009, 0.006, 0.006), 0.62)
    rim = material("Blue steel", (0.14, 0.112, 0.098), 0.45, 0.71)
    body.ring(lambda t, a: barrel(-0.8 + 1.83 * t, a), 88, 72, hide)
    body.ring(lambda t, a: neck(1.15 + 1.001 * t, a), 69, 56, hide)
    body.ring(lambda t, a: face(-0.046 + 0.656 * t, a), 67, 56, hide)
    for s in (-1, 1):
        for leg in (FORE, HIND):
            body.ring(
                lambda t, a, s=s, leg=leg: limb(leg, s, 0.076 + (leg[-1][0] - 0.076) * t, a),
                93,
                36,
                hide,
            )
            foot(feet, leg, s, wall, horn, rim)
    horse = clay(body.emit("Anatomy & coat"))
    definition(horse.data)
    shade(horse.data)
    feet.emit("Hooves & shoes")
    destrier_head.build()
    destrier_hair.build()
