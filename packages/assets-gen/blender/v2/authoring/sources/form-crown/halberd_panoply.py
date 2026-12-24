"""Crown atelier • torso, tassets, gauntlets and articulated legs."""

from math import cos, pi, sin, tau

from mathutils import Vector as V


def panoply(forms, materials):
    panel, rim, stud, seq = forms
    steel, gold, dark, blue, linen, blade = materials
    angles = seq(120, -pi, pi)[:-1]

    def breast(a, t, extra=0):
        s, c = sin(a), cos(a)
        swell = sin(pi * t * 0.87)
        pleat = (0.0042 * cos(19 * a + 0.04 * sin(t * 6)) + 0.0012 * cos(38 * a)) * (0.5 + 0.5 * swell)
        width = 0.165 + 0.056 * sin(pi * t**1.5 * 0.82) - 0.106 * t**9 + pleat + extra
        depth = 0.106 + 0.024 * sin(pi * t**1.5) - 0.064 * t**8 + pleat + extra
        return V(
            (
                width * s,
                -0.012
                - 0.015 * t
                + 0.001 * sin(t * tau)
                - depth * c
                - 0.011 * max(0, c) ** 2 * sin(pi * t**1.7),
                1.062 + 0.403 * t,
            )
        )

    panel(
        "Cuirass",
        "spine_03",
        steel,
        [[breast(a, t) for a in angles] for t in seq(36)],
        (14, 67),
        True,
        thick=0.004,
    )
    for k in [-1, 1]:
        for j in [2, 3, 4, 5, 6, 7]:
            rim(
                "Flute",
                "spine_03",
                gold if j == 2 else blade,
                [breast(k * j * tau / 19 * (0.82 + 0.18 * t), t, 0.002) for t in seq(28, 0.09, 0.911)],
                0.0025,
                10,
            )
    for t in [0.084, 0.181]:
        rim("Waist", "spine_03", gold, [breast(a, t) for a in angles], 0.004, 32, True)
    for back in [0, pi]:

        def band(u, t, e=0, back=back):
            a = u * (0.492 + 0.088 * t)
            return breast(a + back, t, 0.009 + e + 0.002 * sin(u * 9 + t * 4))

        panel(
            "Gonfalon",
            "spine_03",
            blue,
            [[band(u, t) for u in seq(40, -1, 1)] for t in seq(36, 0.059, 0.866)],
            (12, 14),
            thick=0.004,
        )
        for s in [-1, 1]:
            rim(
                "Guard lace", "spine_03", gold, [band(s, t, 0.001) for t in seq(38, 0.061, 0.866)], 0.0055, 13
            )
        for j in range(4):
            a = pi * 0.5 * j

            def cross(t, u, a=a, band=band):
                x = t * 0.089
                y = u * (0.021 + 0.02 * t**3)
                return band((x * cos(a) - y * sin(a)) * 8.4, 0.509 + (x * sin(a) + y * cos(a)) * 2.54, 0.005)

            panel(
                "Cross",
                "spine_03",
                linen,
                [[cross(t, u) for u in seq(10, -1, 1)] for t in seq(20)],
                (6, 5),
                flip=True,
                thick=0.002,
            )
    # Floating tassets share the skirt field, not the chest, at the hip seam.
    for side, sign in [("_l", 1), ("_r", -1)]:
        for j in range(3):

            def hip(u, t, sign=sign, j=j):
                z = 1.048 - 0.044 * j - 0.073 * t + 0.025 * u
                a = sign * (0.147 + 1.86 * u)
                radius = 0.179 + 0.010 * j + 0.017 * t + 0.003 * cos(12 * a)
                return V(
                    (
                        radius * sin(a),
                        -0.019 - 0.004 * j - 0.011 * t - 0.005 * sign * (j + t) - (radius * 0.782) * cos(a),
                        z,
                    )
                )

            panel(
                "Tasset",
                "skirt",
                steel,
                [[hip(u, t) for u in seq(50)] for t in seq(7)],
                (4, 19),
                flip=sign > 0,
                thick=0.004,
            )
            rim("Tasset roll", "skirt", gold, [hip(u, 1) for u in seq(50)], 0.0038, 16)
            rim("Tasset edge", "skirt", gold, [hip(0, t) for t in seq(8)], 0.0035, 3)
            for u in [0.05, 0.61]:
                stud("Clasp", "skirt", hip(u, 0.758), 0.0058)

        def poleyn(a, t, sign=sign):
            r = 0.068 + 0.015 * sin(t * pi) + 0.018 * max(0, sin(a) * sign) ** 4
            return V(
                (
                    0.12 * sign + r * sin(a),
                    -0.043 - (r + 0.012) * cos(a),
                    0.469 + 0.125 * t + 0.026 * sin(a) ** 2 * (1 - t) + 0.015 * cos(3 * a) * t,
                )
            )

        calf = "calf" + side
        panel(
            "Knee", calf, steel, [[poleyn(a, t) for a in angles] for t in seq(20)], (6, 20), True, thick=0.004
        )
        for t in [0, 1]:
            rim("Knee roll", calf, gold, [poleyn(a, t) for a in angles], 0.004, 18, True)
        stud("Knee pin", calf, poleyn(sign * 1.21, 0.48), 0.013)

        def leg(a, t, sign=sign):
            r = 0.050 + 0.025 * sin(t * pi * 0.67) ** 2.2 + 0.003 * cos(a * 12)
            return V(
                (
                    (0.137 - 0.017 * t) * sign + r * sin(a),
                    -0.029 - 0.011 * t - (r + 0.009) * cos(a),
                    0.052 + t * 0.433,
                )
            )

        panel(
            "Greave", calf, steel, [[leg(a, t) for a in angles] for t in seq(32)], (8, 26), True, thick=0.004
        )
        for t in [0.061, 0.823, 0.888]:
            rim(
                "Greave edge", calf, gold if t < 0.88 else dark, [leg(a, t) for a in angles], 0.0036, 19, True
            )
        for a in [-0.53, 0.53]:
            rim("Greave chasing", calf, blade, [leg(a, t) for t in seq(15, 0.061, 0.823)], 0.0022, 7)
        for j in range(4):

            def boot(a, u, j=j, sign=sign):
                y = -0.061 - 0.045 * j - 0.062 * u
                h = 0.111 - 0.015 * j - 0.014 * u
                return V(((0.139 - 0.068 * y + (0.059 + 0.003 * j) * sin(a)) * sign, y, 0.013 + h * cos(a)))

            panel(
                "Sabaton",
                "foot" + side,
                steel,
                [[boot(a, u) for a in seq(33, -1.42, 1.42)] for u in seq(4)],
                (3, 12),
                flip=sign > 0,
                thick=0.004,
            )
            rim("Shoe piping", "foot" + side, dark, [boot(a, 1) for a in seq(36, -1.42, 1.42)], 0.003, 9)

        def toe(a, t, sign=sign, boot=boot):
            p = boot(a, 1)
            v = cos(1.559 * t)
            x = (0.139 - 0.068 * p.y) * sign
            return V((x + (p.x - x) * v, p.y - 0.029 * sin(1.559 * t), 0.024 + (p.z - 0.024) * v))

        panel(
            "Toe",
            "foot" + side,
            steel,
            [[toe(a, t) for a in seq(33, -1.42, 1.42)] for t in seq(14)],
            (6, 12),
            flip=sign > 0,
            thick=0.002,
        )

        # The gauntlet flares back at the wrist; fingers stay in the original grip.
        elbow, wrist = [
            V(q)
            for q in (
                [[0.2589, 0.0099, 1.1797], [0.3125, -0.0501, 0.9242]]
                if sign > 0
                else [[-0.2729, -0.0003, 1.1827], [-0.3697, -0.2484, 1.1542]]
            )
        ]
        axis = (wrist - elbow).normalized()
        tangent = axis.orthogonal().normalized()
        lateral = axis.cross(tangent)

        def cuff(a, t, wrist=wrist, axis=axis, tangent=tangent, lateral=lateral):
            return (
                wrist
                + axis * (0.041 - 0.138 * t)
                + (tangent * cos(a) + lateral * sin(a)) * (0.053 + 0.024 * t * t + 0.0027 * cos(13 * a))
            )

        joint = "lowerarm" + side
        panel(
            "Gauntlet",
            joint,
            gold,
            [[cuff(a, t) for a in angles] for t in seq(11)],
            (5, 26),
            True,
            flip=True,
            thick=0.003,
        )
        for t in [0.03, 0.38, 1]:
            rim("Cuff piping", joint, dark, [cuff(a, t) for a in angles], 0.003, 16, True)
