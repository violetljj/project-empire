"""A recessed, striated iris, lid line, lashes and individual brow hairs."""

import math
from random import Random

import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

import coiffure
from visage import Shell, pigment


def gaze(p, female, u):
    deep = (0.014, 0.031, 0.024) if female else (0.041, 0.018, 0.008)
    fleck = (0.094, 0.124, 0.095) if female else (0.174, 0.077, 0.020)
    iris = [
        pigment("Iris / pupil", (0.004, 0.002, 0.002), 0.27),
        pigment("Iris / rim", (0.014, 0.010, 0.007), 0.28),
        pigment("Sclera / warm", (0.529, 0.467, 0.397), 0.37),
        pigment("Eye / window", (0.99, 0.95, 0.85), 0.1),
        pigment("Iris / shade", (0.014, 0.009, 0.005), 0.35),
    ]
    for i in range(7):
        iris.append(pigment("Iris / rays", tuple(a + (b - a) * i / 6 for a, b in zip(deep, fleck)), 0.29))
    eyes = Shell(iris)
    rng = Random(897)

    def eye(sign):
        mid = (p[6785] + p[13370]) * 0.5
        mid.y = p[6785].y + (0.88 if female else 0.75) * u
        mid.z += u * (0.69 if female else 0.42)

        def cornea(x, z, bias=0):
            y = 0.148 * x + 0.045 * x * x + 0.076 * z * z + bias
            return (sign * (mid.x + x * u), mid.y + y * u, mid.z + z * u)

        def ring(radius, steps=100, x=0, z=0, bias=0):
            return [
                cornea(x + math.cos(a) * radius, z + math.sin(a) * radius, bias)
                for a in np.arange(steps) * math.tau / steps
            ]

        fibers = [rng.randint(-1, 2) for _ in range(100)]

        def tone(i, j):
            if i <= 2:
                return 0
            if i == 8:
                return 1
            if i > 8:
                return 2
            light = -math.sin(math.tau * (j + 0.5) / 100)
            return 5 + max(0, min(6, int(2.4 + light * 2.2 + fibers[j] + rng.uniform(-0.85, 0.85))))

        radii = [0.001, 1.72, 2.43, 2.80, 3.48, 4.33, 4.75, 5.08, 5.58, 6.1, 7.3, 9, 11, 13, 15, 17, 19]
        eyes.strip([ring(r) for r in radii], tone, True, sign == 1)
        for x, z, r in [(-1.86, 1.52, 0.68), (-0.72, 1.81, 0.23), (2.54, -1.82, 0.18)]:
            eyes.strip([ring(rt, 16, x * sign, z, -0.14) for rt in (0.001, r)], 3, True, sign == 1)

    eye(1)
    eye(-1)
    return eyes


def brow(p, body, female, u):
    rng = Random(660)
    tree = BVHTree.FromPolygons(p, [q.vertices[:] for q in body.data.polygons])
    hair = Shell(
        [
            pigment("Brow / roots", (0.082, 0.034, 0.014), 0.62),
            pigment("Brow / soot", (0.020, 0.009, 0.004), 0.57),
            pigment("Brow / sun", (0.099, 0.042, 0.018), 0.56),
            pigment("Brow / mass", (0.066, 0.032, 0.015), 0.69),
            pigment("Lashes", (0.012, 0.005, 0.003), 0.53),
        ]
    )

    def arch(side):

        def trace(x, z, d):
            pos = tree.ray_cast(Vector((side * x, -0.29, z)), Vector((0, 1, 0)), 0.23)[0]
            if pos is None:
                raise ValueError("Brow outside head")
            pos.y -= d * u
            return pos

        start = p[6984].x * 0.58 + p[6983].x * 0.42
        end = p[7024].x + u * 1.8

        def point(t, w, depth):
            x = start + (end - start) * t
            thick = (
                (2.55 if female else 3.8)
                * (0.89 + 0.11 * math.sin(t * 3.4))
                * min(1.0, 0.19 + 5.8 * t)
                * (1.0 - t**2.8)
            )
            peak = math.sin(math.pi * (t**1.18)) ** 2
            rise = (-0.24 if female else -0.66) + peak * (3.7 if female else 2.35) - t**4 * 3.1
            rise += t * 1.21 * side + 0.34 * math.sin(4.6 * t)
            z = p[6980].z + (rise + w * thick) * u
            return trace(x, z, depth)

        hair.strip(
            [
                [point(t, w * 0.69, 0.42) for w in [-1.0, -0.4, 0.44, 1.0]]
                for t in np.linspace(0.043, 1, 32)
            ],
            3,
            flip=side == 1,
        )
        for j in range(199):
            root = rng.uniform(0.0, 0.95)
            w = rng.uniform(-1.0, 0.95)
            endt = min(1.0, root + rng.uniform(0.066, 0.175) * (0.38 + 0.62 * min(1.0, root * 4)))
            endw = min(1.18, w * 0.83 + rng.uniform(0.25, 1.19) * (1.0 - root * 1.06))

            def segment(a, root=root, endt=endt, w=w, endw=endw):
                t = root + (endt - root) * a
                center = point(
                    t,
                    w + (endw - w) * a + math.sin(math.pi * a) * 0.11,
                    0.72 + 0.46 * math.sin(a * 2.8) + rng.random() * 0.14,
                )
                angle = Vector((-0.65 * side * (1 - t) ** 3, 0, 1)).normalized()
                size = u * (0.112 if female else 0.148) * (1 - a * 0.92)
                return [center + angle * size, center - angle * size]

            hair.strip([segment(k / 4) for k in range(5)], rng.choice([0, 1, 1, 1, 2, 3]))
        lid = [6848, 6845, 6842, 11483, 11465, 11466, 11467, 11468, 11469, 11470, 11471]

        def eyelid(a):
            i = min(len(lid) - 2, int(a))
            v = p[lid[i]].lerp(p[lid[i + 1]], a - i)
            v.x *= side
            v.y -= 0.25 * u
            return v

        hair.strip(
            [
                [eyelid(a) + Vector((0, -0.18, t * (0.64 if female else 0.45))) * u for t in (-1.0, 1.0)]
                for a in range(len(lid))
            ],
            4,
            flip=side == 1,
        )
        for j in range(62):
            a = rng.uniform(0.78, 9.4)
            root = eyelid(a)
            size = (1 if female else 0.65) * rng.uniform(0.48, 1.1)

            def lash(k, a=a, root=root, size=size):
                v = root + Vector((side * (a - 3) * 0.42 * k, -3.1 * k, 2.45 * k * k)) * u * size
                return [v + Vector((s * 0.11 * (1.0 - k * 0.93) * u, 0, 0)) for s in (1, -1)]

            hair.strip([lash(k / 4) for k in range(5)], 4)

    arch(1)
    arch(-1)
    return hair


def finish(body, rig, female):
    p = [v.co.copy() for v in body.data.vertices]
    unit = (p[251].z - p[6785].z) / 55.0
    scalp, locks = coiffure.hair(p, body, female, unit)
    return [
        gaze(p, female, unit).make("Iris", rig),
        brow(p, body, female, unit).make("Brow", rig),
        scalp.make("Chestnut | cap", rig, unit * 1.15),
        locks.make("Chestnut | flow", rig, unit * 0.17),
    ]
