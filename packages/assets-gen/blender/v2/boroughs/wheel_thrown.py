"""Throw a round vessel in the final local frame of a rotated stall.

The small crock in a kit has three drums. Recover the transformed foot,
equator and mouth so a row of rotated water jars can be refined without
introducing a new attachment transform, or moving the ground contact.
"""
from math import cos, dist, sin, tau


def centre(ring):
    return tuple(sum(a)/len(ring) for a in zip(*ring))


def dimensions(kit, first, end):
    def ring(i):
        return [kit.verts[j] for j in kit.faces[i]]

    start = centre(ring(first))
    middle = ring(first+1)
    rim = centre(ring(end-6))
    axis = tuple(a-b for a, b in zip(rim, start))
    core = centre(middle)
    u = tuple(a-b for a, b in zip(middle[0], core))
    phi = tau/len(middle)
    v = tuple((a-b-d*cos(phi))/sin(phi) for a, b, d in zip(middle[1], core, u))
    size = dist(middle[0], core)
    return start, u, v, axis, size, dist(start, rim)


def choose(kit, allowance):
    plans = {}
    scored = []
    for first, end in kit.pots:
        axes = dimensions(kit, first, end)
        radius, height = axes[-2:]
        scored.append((radius*(height+.064), first, end, axes))
    for _, i, end, frame in sorted(scored, reverse=True):
        n = 12 if frame[-2] >= .108 else 10
        # Nine strips, a closed sole and the recessed bottom of the mouth.
        extra = 20*n-4-64
        if allowance >= extra:
            plans[i] = end, frame, n, kit.mats[i]
            allowance -= extra
    return plans, allowance


def turn(k, frame, n, mat):
    base, a, b, c, r, h = frame
    phase = .27*sin(base[0]*8.11+base[1]*4.9)

    def ring(size, level):
        def at(angle):
            u, v = size*cos(angle), size*sin(angle)
            return tuple(p+i*u+j*v+d*level for p, i, j, d in zip(base, a, b, c))

        return [at(tau*i/n+phase) for i in range(n)]

    slip = {'jade': 'celadon', 'turquoise': 'celadon', 'sand': 'slip',
            'terra': 'potsherd', 'brick': 'potsherd', 'clay': 'unglazed',
            'slate': 'sill'}.get(mat, mat)
    neck = .38 if h > 2.*r else .50
    shoulder = .59 if h > 2.*r else .49
    row = ring(.55, .0)
    k.panel(row[::-1], slip)
    for t, size, colour in [
            (.163, .804, slip), (shoulder, .968, slip), (.731, .861, slip),
            (.872, neck+.049, slip), (.944, neck, slip),
            (.961, neck+.079, 'potsherd'), (1., neck+.091, slip),
            (1., neck-.079, slip), (.824, neck-.107, 'shade')]:
        rim = ring(size, t)
        k.join(row, rim, colour)
        row = rim
    k.panel(row, 'shade')
