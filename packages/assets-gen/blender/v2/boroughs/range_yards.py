"""Seven 3 x 3 ranges: the target, the line of fire, the stop and a local school.

Use Front along each butt: positive 'out' points back towards the archer.
The western guild already has a dedicated street lot.
"""
from math import cos, sin, tau

from bastion_battery import Front


def line(x, y, yaw=0.):
    a, b = cos(yaw), sin(yaw)
    return Front((x-a, y-b), (x+a, y+b))


def _track(k, f, u, length, width, mark):
    """Leave a clear line of sight; concentrate wear at the shooting step."""
    if mark in ('mosaic', 'sun'):
        # Real inlaid tesserae. The two courts lay different numbers of rays.
        n = 9 if mark == 'mosaic' else 7
        colours = ('brick', 'plaster') if mark == 'mosaic' else ('turquoise', 'sand')

        def tile(j, t):
            a = tau*.5*j/n
            return f(u+width*t*cos(a), length-.078-width*t*sin(a), .028)

        for i in range(n):
            a, b = i+.046, i+.954
            k.extrude([tile(a, .58), tile(a, .96), tile(b, .96), tile(b, .58)],
                      (0., 0., .029), colours[i % 2])
    elif mark in ('stone', 'iron'):
        for i in range(3):
            x = u+(i-1)*width*.616
            f.bar(k, x, length-.226, .041, width*.589, .345, .046,
                  'sill' if mark == 'iron' else 'quarry')
            if mark == 'iron':
                k.drum(f(x, length-.273, .063), .029, .023, .012, 6, 'iron')
    else:
        # Irregular patches of compacted earth, never a solid painted stripe.
        for j, (start, breadth, run) in enumerate([
                (.157, .925, .237), (.463, .522, .101), (.732, .272, .058)]):
            edge = []
            for i in range(10):
                a = i*tau/10.
                d = .78+.212*sin(i*2.493+u)
                x = width*(cos(a)*d*breadth+.093*j*sin(4.61*j))
                edge.append(f(u+x, length-start-sin(a)*d*run, .028))
            k.extrude(edge, (0., 0., .021-.003*j), 'loam' if j != 2 else 'sill')
    f.bar(k, u, length, .07, width*2.064, .091, .066, 'oak')
    for side in (-1, 1):
        f.bar(k, u+width*side, length, .087, .069, .127, .142, 'cut')


def _bolt(k, f, u, h, reach, offset):
    """Embedded tips disappear into the braid. Split flights remain at the nock."""
    def p(t, a=0., b=0.):
        return f(u+a+offset*t, reach*t, h+b-.072*t)
    k.beam(p(0.), p(1.), .019, .018, 'oak')
    for s in (-1, 1):
        k.sheet([p(.69), p(.84, s*.019, s*.028), p(.982, s*.021, s*.032), p(.965)],
                'linen' if s == 1 else 'cut')


def butt(k, f, u, z, r, length, *, tilt=.383, rim='reed', eye='madder',
         floor=.02, hang=None, hits=1, n=20, mark='earth'):
    """Bound sheaf, white scoring rings and a dark impact band on a raked face.

    No stacked coplanar discs. The binding wraps all the way around the
    linen. Two legs lean into the kickstand, or straps carry the full weight.
    """
    c, s = cos(tilt), sin(tilt)

    def point(a, b, d):
        return f(u+a*r, (c*d-s*b)*r, z+(c*b+s*d)*r)

    def ring(rad, depth):
        return [point(rad*cos(i*tau/n), rad*sin(i*tau/n), depth) for i in range(n)]

    ring0 = ring(.902, -.207)
    k.panel(ring0[::-1], 'oak')
    for rad, depth, mat in [(1., -.133, 'cut'), (1., .021, rim), (1.018, .068, 'tar'),
                            (.98, .146, 'straw'), (.858, .155, rim), (.685, .16, 'linen'),
                            (.527, .162, 'shade'), (.353, .157, 'linen'), (.207, .163, eye)]:
        ring1 = ring(rad, depth)
        k.join(ring0, ring1, mat)
        ring0 = ring1
    k.panel(ring0, eye)
    for side in (-1, 1):
        if hang is None:
            k.beam(f(u+side*r*.646, .085, floor), point(side*.319, .422, -.159),
                   r*.171, r*.182, 'tar')
        else:
            k.beam(point(.396*side, .832, .02), f(u+.489*r*side, -.168, hang),
                   .038, .028, 'oak')
    if hang is None:
        k.beam(f(u, -.363, floor), point(0., .487, -.182), .077, .079, 'oak')
        k.beam(point(-.709, -.463, -.227), point(.709, -.463, -.227), .091, .116, 'cut')
    if hits:
        _bolt(k, f, u-.09*r, z+.063*r, .492, -.073)
    if hits > 1:
        _bolt(k, f, u+.46*r, z+.144*r, .441, .026)
    _track(k, f, u, length, min(.335, .84*r), mark)


def build(k, style):
    if style in ('steppe_nomad', 'east_asia'):
        from range_fields import steppe, xuanyao
        return (steppe if style == 'steppe_nomad' else xuanyao)(k)
    if style in ('desert_oasis', 'byzantine_med'):
        from range_shade import oasis, straits
        return (oasis if style == 'desert_oasis' else straits)(k)
    if style == 'meso_sun':
        from range_terraces import sun
        return sun(k)
    from range_workbenches import iron, fjord
    return {'nordic_viking': fjord, 'ironforge_guild': iron}[style](k)
