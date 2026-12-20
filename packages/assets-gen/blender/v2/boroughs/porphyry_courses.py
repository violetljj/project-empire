"""The Golden Gate workshops: patterned floors, fired vaults and open loggias.

Lengths are in the same orthographic city scale as the treasury and aqueduct.
The side of a barrel vault is open unless the adjoining mason closes it.
"""
from math import sin, cos, pi, tau

from bastion_standards import badge, standard
from byzantine_med import _arch
from siege_fittings import turn


STYLE = 'byzantine_med'


def crest(k, x, y, z, radius, *, field='smalt'):
    def pos(u, v, d):
        return x+radius*u, y-d*radius, z+radius*v

    def ring(r, h):
        return [pos(r*cos(i*tau/18), r*sin(i*tau/18), h) for i in range(18)]

    rim = ring(1., -.19)
    for r, h, dye in [(1.03, .03, 'bronze'), (.93, .114, 'gold'), (.837, .127, 'porcelain')]:
        row = ring(r, h)
        k.join(rim, row, dye)
        rim = row
    k.panel(rim, field)

    def mark(shape):
        k.panel([pos(.717*u, .714*v, .155) for u, v in shape], 'gold')
    badge(STYLE, mark)


def pennon(k, x, y, z, w, h, angle=0.):
    standard(k, STYLE, (x, y, z), w, h, (cos(angle), sin(angle)))


def shaft(k, x, y, z, top, r, stone='porphyry'):
    """Scotia, monolith, gilded fillet and a flared capital."""
    k.box((x, y, z+r*.407), (r*2.92, r*2.92, r*.91), 'sill')
    height = top-z
    sections = [(.84, 1.34), (1.36, 1.08), (height/r-1.57, .913),
                (height/r-1.36, 1.017), (height/r-.399, 1.462)]
    for i, ((a, w), (b, t)) in enumerate(zip(sections, sections[1:])):
        k.drum((x, y, z+r*a), w*r, t*r, r*(b-a), 8, ['chalk', stone, 'gold', 'fossil'][i])
    k.box((x, y, top-.196*r), (r*3.46, r*3.46, r*.417), 'snow')


def mosaic(k, x, y, z, r, *, petals=12):
    """A radial opus sectile floor, read as a single medallion from a distance."""
    def p(a, t, h=0.):
        return x+r*t*cos(a), y+r*t*sin(a), z+h

    k.drum((x, y, z-.013), r*1.01, r, .014, petals*2, 'fossil')
    for i in range(petals):
        a = tau*i/petals
        b = a+tau/petals
        c = (a+b)/2
        k.panel([p(a, .75, .003), p(a, .98, .003), p(b, .98, .003), p(b, .75, .003)],
                'smalt' if i % 2 else 'porphyry')
        k.panel([p(a, .4, .004), p(c, .7, .004), p(b, .4, .004), p(c, .18, .004)],
                'porphyry' if i % 2 else 'smalt')
    k.drum((x, y, z), r*.134, r*.13, .008, 12, 'gold')


def half_vault(k, x, y, z, r, w, h, *, tile='terra', ribs=5):
    """Roll a tile roof over a dark curved intrados, open ends toward the street."""
    n = 14

    def p(i, d, lift=0.):
        a = pi*i/n
        return x+(r+lift)*cos(a), y+w*d, z+(h+lift)*sin(a)

    for i in range(n):
        for sign, dye in [(1, tile), (-1, 'tar')]:
            t = 0. if sign > 0 else -.061
            k.panel([p(i, -.5, t), p(i, .5, t), p(i+1, .5, t), p(i+1, -.5, t)][::sign], dye)
        for end in (-1, 1):
            d = end*.5
            k.panel([p(i, d, -.061), p(i, d), p(i+1, d), p(i+1, d, -.061)][::-end], 'oxblood')
        for j in range(ribs):
            t = -.49+j*.98/(ribs-1)
            a, b = t-.017/w, t+.017/w
            k.panel([p(i, a, .016), p(i, b, .016), p(i+1, b, .016),
                     p(i+1, a, .016)], 'bronze' if j and j+1 < ribs else 'gold')
            k.panel([p(i, a), p(i, a, .016), p(i+1, a, .016), p(i+1, a)], 'tar')
            k.panel([p(i, b), p(i+1, b), p(i+1, b, .016), p(i, b, .016)], 'tar')
    for i in (0, n):
        k.beam(p(i, -.5, -.028), p(i, .5, -.028), .098, .093, 'oxblood', bevel=True)


def vault_face(k, x, y, z, r, h, *, dye='fossil', crest_size=.0):
    """Closed tympanum standing just behind a rolled gable."""
    k.extrude([(x+r*cos(i*pi/14), y+.119, z+h*sin(i*pi/14)) for i in range(15)],
              (0., -.151, 0.), dye)
    if crest_size:
        crest(k, x, y-.043, z+.414*h, crest_size)


def royal_gate(k, x, y, z, gap, rise, top, depth, *, curtain=False):
    r = gap*.5
    t = gap*.114
    spring = z+rise
    _arch(k, x, y, spring, r, t, r*.927, depth, top, 12)
    for s in (-1, 1):
        u = x+s*(r+t*.86)
        shaft(k, u, y, z, spring, t*.838)
    if curtain:
        # Pull the sides apart to keep the black leaf and the brass stud visible.
        for s in (-1, 1):
            def cloth(q, t):
                scale = .23+.77*abs(2*t-1.)
                return x+s*r*(.86-scale*q*.74), y-.069+.044*sin(q*14.7), spring+.537*r-t*(rise+.42*r)
            for i in range(6):
                for j in range(4):
                    a, b, c, d = i/6, (i+1)/6, j/4, (j+1)/4
                    k.sheet([cloth(a, c), cloth(b, c), cloth(b, d), cloth(a, d)], 'purple')
            k.beam(cloth(0., .5), cloth(1., .5), .048, .039, 'gold')
    for s in (-1, 1):
        u = x+s*r*.5
        k.box((u, y+.191, z+rise*.479), (r*.979, .081, rise*.961), 'oak')
        for level in (.139, .741):
            k.box((u, y+.145, z+rise*level), (r*.967, .028, .056), 'bronze')
    arc = [(x+r*cos(i*pi/10), y+.231, spring-.061+r*.94*sin(i*pi/10)) for i in range(11)]
    k.extrude(arc, (0., -.081, 0.), 'smalt')
    crest(k, x, y+.13, spring+.242*r, r*.391)


def crescent(k, x, y, radius, width, z, bays, spread, spring, cornice,
             *, roof=True, reverses=False):
    """Sweep a covered gallery over a semi-circular court.

    The inner archivolts are true openings. Both inside and outside columns
    stand on the same radii; the tapers meet the radial rafters exactly.
    """
    delta = spread/bays
    a0 = -spread/2
    outer = radius+width
    def p(a, r, h):
        return x+r*sin(a), y+r*cos(a), h

    def band(a, b, r, q, h0, h1, dye):
        ring = [p(a, r, h0), p(b, r, h0), p(b, q, h0), p(a, q, h0)]
        k.extrude(ring, (0., 0., h1-h0), dye)

    for edge in range(bays+1):
        a = a0+delta*edge
        for r in [radius, outer]:
            u, v, _ = p(a, r, z)
            shaft(k, u, v, z, spring, .062 if radius < 1.1 else .071,
                  stone='porphyry' if r == radius else 'chalk')
        k.beam(p(a, radius-.058, cornice), p(a, outer+.074, cornice), .076, .091, 'tar')
    for i in range(bays):
        a, b, angle = a0+delta*i, a0+delta*(i+1), a0+delta*(i+.5)
        for r in (radius, outer):
            q = r*sin(delta/2)-.068
            start = len(k.verts)
            if r == radius or reverses:
                _arch(k, 0., 0., spring, q, .068, min(q*.966, cornice-spring-.11), .171, cornice, 7)
            else:
                dx = (q+.068)*2
                k.box((0., 0., (spring+cornice)*.5), (dx, .124, cornice-spring), 'brick')
                k.box((0., 0., spring+.029), (dx, .166, .069), 'chalk')
            u, v, _ = p(angle, r*cos(delta/2), z)
            turn(k, start, u, v, -angle)
        band(a, b, radius-.116, outer+.115, cornice, cornice+.084, 'fossil')
        if not roof:
            continue
        ridge = radius+width*.52
        hi = cornice+.321
        for j in range(3):
            u, v = a+delta*j/3, a+delta*(j+1)/3
            for s, eave in [(-1, radius-.118), (1, outer+.127)]:
                at = cornice+.103
                k.panel([p(u, ridge, hi), p(v, ridge, hi), p(v, eave, at), p(u, eave, at)][::s], 'terra')
                k.beam(p(u, ridge, hi), p(u, eave, at), .031, .048, 'clay')
                k.beam(p(u, eave, at), p(v, eave, at), .046, .069, 'tar')
            k.beam(p(u, ridge, hi), p(v, ridge, hi), .057, .049, 'bronze')
        if i == 0 or i == bays-1:
            edge = a if i == 0 else b
            k.sheet([p(edge, radius-.112, cornice+.091), p(edge, ridge, hi),
                     p(edge, outer+.122, cornice+.091)], 'brick')
    return cornice+(.321 if roof else .084)
