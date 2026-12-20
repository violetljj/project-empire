"""Great White Ordu. A stepped stone drum, a shadowed vestibule, and a ring
of guests under the smoke crown. The stairs cut into the hill rather than
sitting on top of it. +Y is away from the door, +Z up.
"""
from math import cos, sin, tau

from wonder_felt_hall import audience, doorway
from wonder_felt_court import retinue, standards


def shore(k):
    """An apron of worn soil defines the surveyed lot, not a square plinth."""
    n = 64
    rim, upper = [], []
    for i in range(n):
        a = tau*i/n
        r = 3.5 if i % 16 == 0 else 3.373+.078*sin(2.8*i)+.046*cos(4.6*i)
        rim.append((r*sin(a), -r*cos(a), 0.))
        upper.append(((r-.033)*sin(a), -(r-.033)*cos(a), .022+.011*cos(i)))
    k.join(rim, upper, 'loam')
    for j in range(n):
        k.panel([upper[j-1], upper[j], (0., 0., .041)], 'loam')


def hill(k):
    """Splayed bank retained by angled boulders, a cap of split slabs."""
    n = 56

    def edge(i, r, z):
        a = tau*i/n
        return r*sin(a), -r*cos(a), z

    def polygon(r, z, jitter):
        arc = [edge(i, r+jitter*sin(i*4.82), z) for i in range(3, n-2)]
        return [(.816, -2.303, z), *arc, (-.816, -2.303, z)]

    rings = [polygon(*args) for args in [(3.243, .011, .046), (3.15, .389, .036),
                                         (3.033, .578, .024), (3.068, .632, .0)]]
    for low, high, mat in zip(rings, rings[1:], ['sill', 'quarry', 'sill']):
        k.join(low, high, mat)
    for i, p in enumerate(rings[-1]):
        k.panel([rings[-1][i-1], p, (0., .173, p[2])], 'loam')
    def joint(i, row):
        if i in (3, n-3):
            return i
        return i+.367*row+.162*cos(2.16*i+.49*row)+.04*sin(4.41*i)

    for i in range(3, n-3):
        for row in range(2):
            # Break joint across the two lifts. Each piece is a fieldstone,
            # so the atlas must not stamp extra brick courses on its surface.
            a, b = joint(i,row), joint(i+1,row)-.019
            z = .012 if not row else .286+.057*cos(3.3*i)
            h = .319+.048*cos(3.5*i) if not row else .524+.038*sin(i)
            r = 3.189 if row else 3.327
            t = .064+sin(i*3.71)*.031
            span = (a+.04, a+.16, b-.22, b, b-.083, a+.104)
            reach = (-.084, -.008, 0., -.092, -.285, -.284)
            foot = [edge(x, r+d, z) for x, d in zip(span, reach)]
            bevel = [edge(x, r-t+d, h-.023*cos(.62*x)) for x, d in zip(span, reach)]
            k.join(foot, bevel, ('sill','quarry','sill','quarry','sill','fossil')[(i+row*3) % 6])
            k.panel(bevel, 'quarry')
        p = edge(i+.04, 3.143+.029*sin(i*8), .66+.025*cos(i))
        q = edge(i+.97, 3.138+.021*cos(i*5), .661+.018*sin(i))
        cap = [p, q, edge(i+.92, 2.898, q[2]-.013), edge(i+.01, 2.887, p[2]-.009)]
        k.join([(x, y, .483) for x, y, _ in cap], cap, 'sill')
        k.panel(cap, 'quarry' if i % 4 else 'chalk')


def steps(k):
    """A low procession stair in an actual cut through the stone revetment."""
    n = 7
    for j in range(n):
        y, h = -3.289+.15*j, .041+.085*(j+1)
        w = 1.737+.019*cos(1.3*j)
        k.box((0, y, h*.5), (w, .168, h), 'quarry' if j % 4 else 'stone')
        # The runner laps the riser; its edges are bound in saffron braid.
        for x, width, mat in [(0., .674, 'wine'), (-.359, .044, 'honey'), (.359, .044, 'honey')]:
            k.panel([(x-width*.5, y-.088, h+.005), (x+width*.5, y-.088, h+.005),
                     (x+width*.5, y+.062, h+.005), (x-width*.5, y+.062, h+.005)], mat)
            k.panel([(x-width*.5, y-.088, h-.08), (x+width*.5, y-.088, h-.08),
                     (x+width*.5, y-.088, h+.005), (x-width*.5, y-.088, h+.005)], mat)
            if j == n-1:
                k.panel([(x-width*.5, y+.062, h+.005), (x+width*.5, y+.062, h+.005),
                         (x+width*.5, y+.069, h-.051), (x-width*.5, y+.069, h-.051)], mat)
    for s in (-1, 1):
        for j in range(3):
            y = -3.125+.405*j
            k.box((s*.863, y, .215+.171*j), (.169, .203, .412+.113*j), 'tar')
            k.box((s*.863, y, .364+.224*j), (.18, .214, .052), 'cut')
            k.beam((s*.862, y, .329+.235*j),
                   (s*.844, y, .738+.235*j), .082, .086, 'oak', True)
        k.beam((s*.844, -3.211, .681), (s*.844, -2.224, 1.257), .095, .089, 'cut', True)
        k.beam((s*.844, -3.128, .195), (s*.844, -2.228, .707), .136, .158, 'tar')
    # Entrance platform. Shorter split-plank steps sit on top of the stone flight.
    for j in range(3):
        k.box((0., -2.218+j*.167, .658+.045*j),
              (1.829+.044*j, .18, .098+.09*j), 'cut' if j == 0 else 'oak')
    k.box((0, -1.587, .752), (2.008, .51, .254), 'tar')
    for j in range(-5, 6):
        k.box((.18*j, -1.584, .885), (.171, .515, .058), 'cut' if j % 3 else 'oak')


def build(k, style):
    if style != 'steppe_nomad':
        raise ValueError(style)
    start = len(k.verts)
    hill(k)
    steps(k)
    audience(k)
    doorway(k)
    retinue(k)
    standards(k)
    # Open the court towards the view, while retaining the full cross-fall of
    # the roof at the default 45-degree angle. The soil rim stays world-aligned.
    a = .386
    k.verts[start:] = [(x*cos(a)-y*sin(a), y*cos(a)+x*sin(a), z)
                       for x, y, z in k.verts[start:]]
    shore(k)
