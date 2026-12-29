"""Dark-age western council: a small, working grain exchange.

The more prosperous hall replaces this bench with a public awning. Keep
the sightline through the bell, both banner rods, and the two wash pegs.
All pieces share the council's existing pages and opaque/leaf batches.
"""
from math import cos, sin

from ford_botany import card
from ford_livery import cask, turning


def lights(k, x, y, z):
    """Four leaded lights. Dark diamonds set into the existing rebate.

    x is the west face of ford_council.nave, looking into the house.
    Keep the original crossbars proud of the meeting lines.
    """
    def pane(pg, depth, key):
        k.panel([(x - depth, y + a, z + b) for a, b in pg[::-1]], key)

    for s in (-1, 1):
        axis = s*.139
        for lo, hi in [(-.296, .007), (.035, .297)]:
            # A strip of the dark reveal remains between each of the
            # small irregular panes. A worn corner catches cool sky.
            middle = lo * .47 + hi * .53
            left, right = axis-.118, axis+.117
            pane([(left, middle), (axis, lo), (right, middle), (axis, hi)],
                 .036, 'bluecloth' if hi < .1 else 'indigo')
            pane([(left, lo), (axis-.011, lo), (left, middle-.012)], .036, 'indigo')
            pane([(right, hi), (axis+.011, hi), (right, middle+.012)],
                 .036, 'jade' if s > 0 and hi > .1 else 'bluecloth')
            pane([(axis+.011, lo), (right, lo), (right, middle-.012)], .036, 'bluecloth')
            pane([(left, middle+.012), (axis-.011, hi), (left, hi)],
                 .036, 'indigo' if hi < .1 else 'bluecloth')
        # Hinge straps, with their pins on the jamb side.
        anchor = s*.306
        for level in (-.216, .153):
            k.box((x-.05, y+s*.379, z+level), (.018, .172, .026), 'shade')
            k.box((x-.064, y+anchor, z+level), (.025, .03, .067), 'tar')
            k.box((x-.061, y+s*.443, z+level), (.009, .014, .014), 'gold')
        k.box((x-.041, y+s*.283, z), (.039, .022, .657), 'tar')
    k.beam((x-.045, y-.52, z+.344), (x-.045, y+.52, z+.344), .106, .049, 'oak', True)


def weighing(k):
    """One sewn sack below the scale, and a dry measure of barley."""
    cask(k, 1.254, -.421, .076, 1.05)

    def tuck(r, h, a):
        pleat = cos(5*a + 2.1*h) + .47*sin(3*a - 1.8*h)
        gather = max(0., h-.245)
        scale = 1. + .064*cos(2*a-.6) + (.031 + .71*gather)*pleat
        return r*scale, h + .018*pleat*max(0., (h-.366)/.085)

    # The stripe is in the weave, not a second cylinder around the bag.
    turning(k, .853, -.737, .07, 1.16, [
        (.104, .000, .46, 'linen'), (.177, .052, .69, 'linen'),
        (.187, .139, .88, 'madder'), (.186, .157, .93, 'linen'),
        (.182, .183, .99, 'madder'), (.177, .197, .96, 'linen'),
        (.151, .274, .97, 'linen'), (.084, .354, .71, 'tar'),
        (.056, .382, .73, 'cut'), (.053, .397, .75, 'linen'),
        (.084, .448, .95, 'linen'), (.047, .426, .51, 'shade'),
    ], 14, shape=tuck)

    x, y = 1.191, -.981
    turning(k, x, y, .069, 1., [
        (.164, 0., .63, 'tar'), (.172, .051, .62, 'cut'),
        (.189, .208, .82, 'tar'), (.191, .232, .91, 'oak'),
        (.195, .302, .97, 'cut'), (.171, .311, 1., 'tar'),
        (.167, .277, .62, 'straw'), (.11, .313, .97, 'straw'),
        (.067, .334, 1., 'straw'),
    ], 14)
    # A boxwood scoop lodged at the back; seen below the flying standard.
    k.beam((x-.03, y, .35), (x+.061, y+.094, .461), .082, .023, 'cut', True)
    k.beam((x+.04, y+.073, .438), (x+.136, y+.172, .582), .031, .026, 'oak', True)
    for i in range(19):
        r = .142 * ((i+.63)/19)**.5
        a = 2.4*i
        u, v = x + r*cos(a), y + r*sin(a)
        h = min(.402, .413 - .397*r) - .005*abs(sin(7.13*i))
        k.panel([(u-.021, v, h-.009), (u, v-.013, h-.003), (u+.013, v+.009, h+.018)],
                ('honey', 'straw', 'linen')[i % 3])


def _sett(k, x, y, w, d, h, turn, salt):
    """A chipped paving stone. The wet return dies into the earth bank."""
    c, s = cos(turn), sin(turn)
    rim = [(-.87, -.99), (.55, -.98), (1., -.57),
           (.95, .92), (-.56, 1.), (-1., .64)]
    rise = .012 * sin(salt)
    def ring(offset, inset):
        points = []
        for i, (u, v) in enumerate(rim):
            a = (w - inset)*(u + .069*sin(i*5.1 + salt))
            b = (d - inset)*(v + .062*cos(i*2.1 + salt))
            points.append((x + c*a - s*b, y + s*a + c*b, h + offset + rise*v))
        return points

    base = ring(.024 - h, 0.)
    shoulder = ring(-.014, 0.)
    top = ring(0., .013)
    # Keep the damp edge darker than the limestone wall. The break in
    # the run beside the step is where the rainwater leaves the eave.
    for a, b, tint in [(base, shoulder, (.61, .64, .55)), (shoulder, top, (.85, .88, .78))]:
        for j in range(len(a)):
            k.harvest.append((len(k.verts), tint))
            k.panel([a[j-1], a[j], b[j], b[j-1]], 'sill')
    k.panel(top, 'sill' if cos(salt) > -.34 else 'quarry')


def drain(k):
    """An open run of paving from the wash line down to the porch."""
    if not hasattr(k, 'harvest'):
        k.harvest = []
    joints = [-1.44, -1.13, -.91, -.556, -.305, -.156, .039, .33,
              .566, .744, 1.006, 1.306, 1.497, 1.75]
    for i, (a, b) in enumerate(zip(joints, joints[1:])):
        porch = b < .05
        wide = .153 if porch else .104
        x = (-1.655 if porch else -1.732) + .018*sin(2.57*i)
        cut = .5*(b-a) - (.027 if i in (3, 4, 10) else .004)
        h = .101 + .014*sin(i*4.11) - (.015 if i == 4 else 0.)
        _sett(k, x, .5*(a+b), wide, cut, h, -.068*cos(4.57*i), i*5.89)
    _sett(k, -1.493, -1.53, .139, .133, .089, .562, .7)
    _sett(k, -1.254, -1.635, .108, .154, .096, .116, 3.7)
    _sett(k, -1.081, -1.83, .125, .092, .104, -.08, 6.5)
    for i, y in enumerate([-.981, -.358, -.281, .291, .618, 1.284, 1.542, 1.604]):
        a = 4.27*i
        card(k, (-1.818+.046*sin(a), y, .042), .174 + .044*cos(a),
             .153+.043*sin(1.21*a), -1.02+.824*cos(a), 4 if i != 4 else 7, .032, .69)
