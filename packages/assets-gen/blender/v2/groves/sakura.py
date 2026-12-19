"""Mountain cherries: a folded bank tree, a high fork and a wind-pruned one."""

from math import cos, radians, sin, tau
from random import Random

import numpy as np

from sakura_bark import Heartwood
from sakura_flowers import foliage
from sakura_paths import high_wind, old_bank, snow_fork


UP = np.array((0., 0., 1.))


def heading(a):
    return np.array((cos(a), sin(a), 0.))


def spray(g, p, yaw, pitch, roll, reach, width, row, column, lod=False, small=False):
    """Roll a stem outward, raise the spine and let both edges sag slightly.

    The branch in the texture joins the physical twig at (u=.50, v=.97).
    A lower-detail strip keeps the same axial samples and endpoint.
    """
    out = heading(yaw)
    side = heading(yaw + tau/4)
    axial = out*cos(pitch) + UP*sin(pitch)
    normal = UP*cos(pitch) - out*sin(pitch)
    across = side*cos(roll) + normal*sin(roll)
    high = normal*cos(roll) - side*sin(roll)
    rows = (1., 0.) if small and lod else (1., .5, 0.)
    columns = (-1., 1.) if lod else (-1., 0., 1.)
    grid = []
    for y in rows:
        t = y - .03
        spine = p + reach*(t*axial + .46*t*(.97-t)*high)
        edge = across*(.35 + .19*t) + high*(.12*t)
        drop = high*(.19*t)
        grid.append([spine + width*(x*edge - drop*(x*x if not lod else .60)) for x in columns])
    g.patch(grid, (.25*column, .25*row, .25*(column+1), .25*(row+1)))


class Cherry:
    def __init__(self, g, variant, lod):
        self.g = g
        self.lod = lod
        self.variant = variant
        # Bark details must never advance the generator for the crown.
        self.wood = Heartwood(g, variant, lod)
        self.tips = Random(6229 + variant*547)
        self.bloom = Random(23017 + variant*109)

    def leader(self, stem, az, span, lift):
        points = self.wood.leader(stem)
        self.fan(points[-1], az, span, lift)
        return points

    def scar(self, origin, end, radius):
        self.wood.scar(origin, end, radius)

    def spent(self, origin, elbow, tip):
        """Dry fork poking out of the bloom."""
        mid, end = np.asarray([elbow, tip])*.01
        self.g.twig([origin, mid, end], [.036, .020, .004], "#362524", 3 if self.lod else 5)
        if not self.lod:
            side = heading(self.tips.uniform(0, tau))
            self.g.twig([mid, mid+.10*side+.075*UP, mid+.16*side+.079*UP],
                        [.016, .009, .003], "#48302b", 4)

    def arm(self, at, radius, knots, az, span, lift):
        points = self.wood.limb(at, radius, knots)
        self.fan(points[-1], az, span, lift)
        if not self.lod:
            self.lateral(points[-2], radians(az))
        return points

    def lateral(self, at, yaw):
        """A few smaller, more leafy shoots in the crotch of a bough."""
        rng = self.tips
        az = yaw + rng.choice((-1, 1))*rng.uniform(.8, 1.7)
        mid = at + .16*heading(az) + rng.uniform(.01, .14)*UP
        end = mid + .12*heading(az+.43) + .11*UP
        self.g.twig([at, mid, end], [.019, .011, .004], "#4c2c2c", 4)
        for sign in (-1, 1):
            spray(self.g, end, az+sign*.52, rng.uniform(-.4, .91),
                  rng.uniform(-.73, .73), rng.uniform(.23, .35), .21,
                  3 if sign > 0 else (1, 0, 2)[self.variant-1], 3)

    def fan(self, p, azimuth, length, rise):
        # Fan out from a single woody elbow, not from the centre of a ball.
        # One tip leads, two hang over the rim, two reach back into the crown.
        rng = self.bloom
        palette = ((1, 1, 1, 0, 0, 2), (0, 0, 0, 0, 0, 1), (2, 2, 2, 1, 1, 2))
        for i, (turn, lift, span) in enumerate(((-59, -14, .82), (5, 3, 1.),
                                               (58, 12, .86), (110, -3, .69),
                                               (-120, 26, .68), (-24, 34, .76))):
            yaw = radians(azimuth + turn + rng.uniform(-14, 14))
            pitch = radians(rise + lift + rng.uniform(-9, 9))
            roll = rng.uniform(-.67, .67)
            reach = .01*span*length*rng.uniform(.90, 1.06)
            width = reach*rng.uniform(.84, 1.21)
            row = rng.choice(palette[self.variant-1])
            if i == 3 and rng.random() < (.56, .25, .93)[self.variant-1]:
                row = 3
            if self.variant == 3 and i == 4 and row == 1:
                row = 3
            col = rng.choice((0, 0, 1, 1, 2)) if i < 3 else rng.choice((0, 1, 2, 3))
            small = i >= (2 if self.variant == 2 else 4)
            spray(self.g, p, yaw, pitch, roll, reach, width, row, col, self.lod, small)


def build(g, variant, lod):
    (old_bank, snow_fork, high_wind)[variant-1](Cherry(g, variant, lod))
