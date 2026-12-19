"""Fluted heartwood and short, transverse lenticels on the mature cherries."""

from math import cos, exp, sin, tau
from random import Random

import numpy as np

from bough import linear, unit


UP = np.array((0., 0., 1.))
# Around each foot: angular station (in eighths), extra reach, spread and
# height of a buttress. The prevailing slope differs on the three banks.
FLARES = (
    ((0, .17, .47, .49), (2, .11, .51, .33), (5, .21, .57, .54), (6, .072, .42, .22)),
    ((1, .09, .57, .29), (3, .18, .45, .38), (4, .11, .63, .50), (7, .21, .47, .36)),
    ((0, .19, .64, .49), (3, .11, .83, .45), (5, .12, .50, .32), (7, .15, .47, .23)),
)
SMOKE = ("#2a2020", "#332528", "#23191e", "#392728", "#302223")
TWIG = ("#452a26", "#4c302a", "#462728", "#55342f")
GRAIN = ("#251c19", "#38281e", "#322321", "#281b20", "#362529",
         "#2d2022", "#362326", "#302021", "#362224", "#392624", "#402728")


def transport(points):
    segments = [unit(d) for d in np.diff(points, axis=0)]
    axis = np.eye(3)[np.argmin(np.abs(segments[0]))]
    for i in range(len(points)):
        path = unit(segments[max(0, i-1)] + segments[min(i, len(points)-2)])
        axis = unit(axis - path*np.dot(axis, path))
        yield axis, np.cross(path, axis)


def bark(g, points, radii, tones, sides, phase, bank=0):
    """Sweep lobes continuously up through the trunk, dark in the furrows.

    Roots aren't separate cones: irregular buttresses run right up into
    the cheeks of the trunk. Sink the entire bottom ring into the ground.
    """
    vertices, rgb = [], []
    for j, (u, v) in enumerate(transport(points)):
        centre = points[j]
        depth = centre[2] if bank else j*.27
        tint = linear(tones[j])
        twist = phase + .35*depth + .18*sin(4.1*depth)
        for i in range(sides):
            a = i*tau/sides + twist
            n = u*cos(a) + v*sin(a)
            roll = .065*sin(a*3 + phase+depth*1.7) + .046*cos(5*a-depth)
            ridge = .048*sin(a*7+phase+1.3*depth)
            r = radii[j]*(1.+roll+ridge)
            if bank and depth < .56:
                for station, length, spread, height in FLARES[bank-1]:
                    distance = (a-phase-station*tau/8 + .52*depth + tau*.5) % tau - tau*.5
                    q = (distance/(spread*.84))**2
                    h = max(0., 1.-max(depth, -.015)/height)
                    r += 1.12*length*(1.+.40*q)*exp(-q)*h**1.48
            vertices.append(centre + n*r)
            rgb.append(tint * (1.+1.74*roll + 4.6*ridge + .117*sin(2*a+5.7*depth)))
    g.wood.sweep(vertices, rgb, sides)
    g.face(vertices[:sides][::-1], tones[0])
    g.face(vertices[-sides:], tones[-1])


class Heartwood:
    def __init__(self, g, variant, lod):
        self.g = g
        self.variant = variant
        self.lod = lod
        self.rng = Random(8431 + variant*401)

    def leader(self, stem):
        original = np.asarray(stem)*.01
        # Tuck the low ring under the soil before the bent trunk begins.
        original[0, 2] = -.087
        original[0, 3] *= .75
        original[1:, 3] *= .94
        extra = {0: .50} if self.lod else {0: .45, 1: .43, 3: .53, 5: .48}
        stations = []
        for i, sample in enumerate(original):
            stations.append(sample)
            if i in extra:
                t = extra[i]
                swell = sample*(1.-t) + original[i+1]*t
                swell[3] *= (1.06 if i == 3 else .94)
                stations.append(swell)
        phase = (.46, -.25, .18)[self.variant-1]
        path = np.asarray(stations)
        colours = [GRAIN[0]]
        for i in range(10):
            if i in extra:
                colours.append(("#392820", "#3f2b23", "#25191f", "#261a1c")[i % 4])
            colours.append(GRAIN[i+1])
        # Lenticels are in the bark map. Putting their triangles into the
        # actual silhouette instead avoids floating slivers along a bent root.
        sides = 8 if self.lod else 36
        bark(self.g, path[:, :3], path[:, 3], colours, sides, phase, self.variant)
        return original[:, :3]

    def limb(self, at, radius, knots):
        path = np.asarray(knots)*.01
        points = np.vstack((at, path[:, :3]))
        radii = np.r_[radius*.01, path[:, 3]]
        colours = [self.rng.choice(SMOKE) for _ in radii]
        colours[-1] = self.rng.choice(TWIG)
        phase = self.rng.uniform(0., tau)
        thick = radius > 7
        if self.lod:
            self.g.twig(points, radii, colours, 3 + thick)
        else:
            # The buried start expands into a collar where the limb
            # leaves the parent. No sawn end-cap sticks through the crotch.
            collar = at*.58 + points[1]*.42
            flare = (radii[0]*.56 + radii[1]*.44)*(.95 if radius > 10 else 1.06)
            radii[0] *= .61
            # A co-dominant stem stays in view even below the canopy.
            leader = len(knots) > 5
            sides = 10 if leader else 5 + thick + (radius > 10)
            bark(self.g, np.insert(points, 1, collar, axis=0), np.insert(radii, 1, flare),
                 [colours[0], "#362426", *colours[1:]], sides, phase)
        return points[1:]

    def scar(self, origin, end, radius):
        base = np.asarray(end)*.01
        tip = unit(base-origin)
        self.g.twig([origin, .62*base+.38*origin, base, base+.015*tip, base+.022*tip],
                    radius*np.array([.010, .011, .0086, .0074, .0051]),
                    ["#352629", "#3d2725", "#241918", "#935932", "#5f3e2e"],
                    4 if self.lod else 8)
