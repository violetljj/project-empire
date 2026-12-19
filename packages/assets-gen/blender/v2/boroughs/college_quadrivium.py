"""Latitude in the western quadrivium, planetary motion in the weighing guild."""
from math import cos, pi, sin, tau

from bastion_standards import standard
from college_instruments import Dial, bay, lectern, orb


def _armillary(k, x, y, h):
    c = x, y, h
    # Fixed meridian on a cleft bronze pillar. The equator, ecliptic and pole
    # have different widths and inclinations; the cut-outs are real.
    meridian = Dial(c, -.683, pi/2)
    meridian.hoop(k, .548, .086, .072, 'gold', n=36)
    meridian.marks(k, .584, .066, .039, 'tar', 48)
    axis = Dial(c, -.683, 1.017)
    axis.hoop(k, .47, .043, .067, 'copper', n=28)
    Dial(c, -.683, .221).hoop(k, .429, .044, .088, 'gold', n=28)
    Dial(c, -.683, -.555).hoop(k, .461, .039, .043, 'gold', n=28)
    Dial(c, .395, 1.217).hoop(k, .422, .041, .046, 'copper', n=24)
    k.beam(axis(0., 0., -.661), axis(0., 0., .661), .047, .051, 'iron')
    for side in (-1, 1):
        k.beam(meridian(side*.421, 0.), meridian(side*.563, 0.), .088, .082, 'gold')
        orb(k, axis(0., 0., side*.649), .062, 'gold', 7, 4)
        k.beam(meridian(side*.394, -.389, 0.), meridian(side*.192, -.681, 0.),
               .066, .066, 'copper')
    orb(k, c, .172, 'gold', 12, 7)
    axis.hoop(k, .169, .019, .046, 'turquoise', n=16)
    k.drum((x, y, h-.741), .303, .233, .109, 10, 'iron')
    k.drum((x, y, h-.65), .211, .189, .087, 10, 'gold')


def _light(k, f, u, z, w, h, mullion=True):
    """Paired leaded lancets in a dressed surround."""
    r = .5*w
    base = z+h-.68*w
    f.bar(k, u, .037, (z+base)/2, w, .069, base-z, 'shade')
    for s in (-1, 1):
        f.bar(k, u+r*s, .064, (z+base)/2, .059, .118, base-z+.062, 'quarry')
    f.bar(k, u, .064, z, w+.131, .139, .071, 'chalk')
    if mullion:
        f.bar(k, u, .083, (z+base)*.5+.028, .039, .047, base-z+.052, 'cut')
        f.bar(k, u, .074, base-.132, w, .066, .032, 'cut')
    a, b = f.axis
    def point(i, d, out):
        t = pi*i/6
        return f(u+(r+d)*cos(t), out, base+(r*1.237+d)*sin(t))
    k.panel([point(i, 0., .069) for i in range(7)], 'shade')
    for i in range(6):
        k.extrude([point(i, 0., -.008), point(i, .049, -.008),
                   point(i+1, .049, -.008), point(i+1, 0., -.008)],
                  (b*.134, -a*.134, 0.), 'quarry' if i in (0, 5) else 'chalk')


def _library(k):
    x, y = .656, .127
    k.box((x, y, .209), (1.422, 2.363, .372), 'stone')
    k.box((x, y, 1.042), (1.355, 2.292, 1.383), 'lime')
    for z, size, mat in [(.381, .083, 'quarry'), (1.646, .084, 'chalk'),
                         (1.747, .149, 'tar')]:
        k.box((x, y, z), (1.461, 2.42, size), mat)
    for X in (.017, 1.301):
        for Y in (-.974, 1.211):
            k.box((X, Y, .926), (.184, .209, 1.477), 'quarry')
            k.box((X, Y, .283), (.273, .251, .403), 'chalk')
    for u in (-.644, .116, .816):
        _light(k, bay(-.019, u, -pi/2), 0., .607, .339, .877)
        _light(k, bay(1.331, u, pi/2), 0., .609, .282, .738, False)
    _light(k, bay(x, -1.014), .0, .261, .577, 1.199, False)
    k.door(x, -1.106, .227, .535, .835)
    for j in range(3):
        k.box((x, -1.133-.112*j, .138-.034*j), (.944, .119, .204-.069*j), 'quarry')
    # Steep slate roof with projecting verges and ridge tiles.
    for s in (-1, 1):
        for j in range(5):
            def p(t, end, lift):
                return x+s*(.764*t), y+end*1.31, 2.584-.758*t-.091*t*(1-t)+lift
            a, b = j/5, (j+1)/5
            k.extrude([p(a, -1, -.031), p(b, -1, -.014), p(b, 1, -.014),
                       p(a, 1, -.031)][::s], (0., 0., .052), 'slate')
        k.box((x+s*.762, .129, 1.792), (.067, 2.638, .103), 'oak')
    for end in (-1, 1):
        Y = y+end*1.119
        k.extrude([(x-.716, Y, 1.771), (x+.716, Y, 1.771), (x, Y, 2.568)][::-end],
                  (0., .153*end, 0.), 'lime')
        for s in (-1, 1):
            k.beam((x+s*.762, Y+end*.193, 1.818), (x, Y+end*.193, 2.602),
                   .099, .088, 'chalk', True)
    k.box((x, .128, 2.59), (.107, 2.612, .088), 'coal')
    rose = Dial((x, -1.156, 2.056), 0.)
    rose.disc(k, .194, .038, 'indigo', -.017)
    rose.hoop(k, .188, .053, .092, 'chalk', n=16)
    for j in range(4):
        t = pi*j/4
        k.beam(rose.p(t, -.175, .026), rose.p(t, .175, .026), .021, .025, 'gold')
    for s in (-1, 1):
        k.drum((x, y+1.191*s, 2.577), .081, .042, .164, 8, 'gold')
    standard(k, 'west_europe', (1.133, -1.243, 1.634), .428, .847)
    k.box((1.126, -1.069, 1.635), (.562, .151, .094), 'chalk')


def erle(k):
    x, y = -.718, .732
    for z, r, t, height, mat in [
        (.019, .691, .689, .213, 'quarry'), (.224, .657, .579, .263, 'stone'),
        (.469, .582, .582, 1.651, 'snow'), (.556, .615, .603, .076, 'quarry'),
        (1.213, .623, .621, .091, 'quarry'), (1.314, .598, .598, .053, 'lime'),
        (2.078, .59, .672, .119, 'quarry'), (2.189, .679, .683, .08, 'chalk'),
        (2.269, .605, .619, .091, 'slate'), (2.349, .437, .404, .103, 'chalk')]:
        k.drum((x, y, z), r, t, height, 10, mat)
    for j in range(6):
        a = tau*(j+2.5)/10
        f = bay(x+.536*cos(a), y+.536*sin(a), a+pi/2)
        _light(k, f, 0., 1.444, .153, .507, False)
    _armillary(k, x, y, 3.156)
    _library(k)
    # Low cloister bridge and a public reading ledge in the open corner.
    k.box((-.108, .699, .748), (.515, 1.112, 1.448), 'stone')
    k.box((-.128, .703, 1.503), (.64, 1.171, .099), 'chalk')
    k.box((-.71, .102, 1.24), (.533, .14, .092), 'quarry')
    standard(k, 'west_europe', (-.708, -.007, 1.236), .453, .749)
    k.box((-.732, -.743, .112), (1.281, 1.206, .172), 'quarry')
    k.box((-.712, -.732, .213), (1.329, 1.236, .063), 'chalk')
    lectern(k, (-.749, -.73, .232), .941)
    k.shrub(-1.23, -.217, .217, .158, 'sage')


def _gear(k, d, r, teeth, mat):
    """Axle and open spoked wheel, alternating flat and pointed tooth beds."""
    d.hoop(k, .832*r, .226*r, .084, mat, n=teeth*2)
    for j in range(teeth):
        a, b = tau*j/teeth, tau/teeth
        k.extrude([d.p(a+b*offset, t*r, -.035)
                   for offset, t in [(-.302, .903), (-.202, 1.084),
                                     (.202, 1.084), (.302, .903)]],
                  tuple(v*.07 for v in d.n), mat)
    for j in range(3):
        a = j*pi/3
        k.beam(d.p(a, -.794*r), d.p(a, .794*r), .042, .044, 'cut')
    d.disc(k, .279*r, .126, 'iron', -.063, 10)
    d.disc(k, .158*r, .038, 'gold', .052, 8)


def _planetarium(k):
    # The sun, the world, its moon, and the slower outer planet. All the
    # moving arms stand clear of the raised ticks and the fixed dial beneath.
    c = -.432, .427, 2.717
    d = Dial(c, -.781, 1.306)
    d.disc(k, .789, .115, 'tar', -.174, 32)
    d.disc(k, .73, .049, 'indigo', -.062, 32)
    d.hoop(k, .755, .129, .178, 'copper', z=-.066, n=32)
    d.hoop(k, .796, .04, .194, 'gold', z=-.065, n=32)
    d.marks(k, .766, .068, .03, 'linen', 48)
    for r in (.65, .452, .272):
        d.hoop(k, r, .018, .043, 'gold', z=-.011, n=24)
    # The spokes are offset in depth so one planet can pass another.
    for i, (a, r, size, mat) in enumerate(((.35, .634, .106, 'madder'),
                                            (2.324, .459, .145, 'turquoise'),
                                            (4.528, .299, .066, 'plaster'))):
        h = .087+i*.086
        p = d.p(a, r, h)
        k.beam(d.p(a, -.211, h), p, .054, .05, 'gold')
        orb(k, p, size, mat, 9, 5)
        if i == 1:
            moon = d.p(a-.481, .497, h+.033)
            k.beam(p, moon, .031, .038, 'quarry')
            orb(k, moon, .062, 'snow', 7, 4)
        k.drum(d.p(a, -.217, h-.027), .069, .069, .068, 8, 'iron')
    d.disc(k, .119, .351, 'iron', -.021)
    orb(k, d(0., 0., .311), .219, 'gold', 12, 7)
    # Two narrower counting wheels under the dial. A rear spindle passes
    # through the oak sleeper into each one.
    lower = bay(c[0], c[1], -.781)
    for u, z, r in ((-.227, 1.764, .243), (.199, 1.662, .173)):
        k.beam(lower(u, -.163, z), lower(u, .303, z), .11, .113, 'iron')
        _gear(k, Dial(lower(u, .265, z), -.781), r, 12, 'gold' if r > .19 else 'copper')
    for sign in (-1, 1):
        for out in (-.321, .146):
            u = sign*(.542 if out < 0 else .635)
            k.beam(lower(u*1.122, out, .22), lower(sign*.497, -.143, 2.51),
                   .127, .124, 'tar')
        lower.bar(k, .603*sign, -.103, 1.251, .273, .559, .107, 'iron')
        k.beam(lower(.549*sign, -.129, 1.609), d(sign*.723, -.271, -.123),
               .118, .111, 'oak')
        k.beam(lower(.538*sign, -.216, .817), lower(0., -.216, 1.672),
               .074, .094, 'oak')
    lower.bar(k, 0., -.117, 1.689, 1.319, .188, .329, 'oak')
    lower.bar(k, 0., -.012, 1.426, 1.495, .343, .113, 'iron')
    lower.bar(k, 0., -.144, 2.249, 1.299, .208, .196, 'tar')
    lower.bar(k, 0., -.017, .19, 1.895, 1.011, .336, 'brick')
    lower.bar(k, 0., -.017, .374, 1.944, 1.037, .061, 'quarry')


def guild(k):
    from ironforge_guild_works import bank, hood
    _planetarium(k)
    bank(k, .861, .172, .966, 2.273, 1.64, 'brick')
    hood(k, .818, .138, 1.64, 1.213, 2.586, .778, cross=True,
         tile='coal', patched=True)
    # Two broad casements under the pitched roof and a high timber walkway.
    k.door(.857, -.987, .198, .524, .977)
    k.window(.857, -.992, 1.213, .456, .242)
    for y in (-.577, .228, .87):
        k.box((.363, y, .868), (.08, .452, .701), 'shade')
        k.box((.317, y, 1.195), (.094, .512, .084), 'cut')
        for off in (-.136, .0, .136):
            k.box((.306, y+off, .854), (.046, .043, .679), 'oak')
    for i in range(3):
        k.box((.849, -1.047-.139*i, .119-.026*i), (.749, .142, .179-.053*i), 'sill')
    k.box((.299, -.672, 1.572), (.154, .721, .164), 'oak')
    standard(k, 'ironforge_guild', (.172, -.623, 1.564), .493, .837, (0., -1.))
    k.box((-.747, -.451, 1.402), (.878, .143, .104), 'iron')
    k.beam((-1.112, -.452, .063), (-1.112, -.452, 1.472), .128, .137, 'tar')
    k.beam((-1.112, -.452, 1.042), (-.768, -.454, 1.406), .077, .064, 'cut')
    standard(k, 'ironforge_guild', (-.994, -.573, 1.412), .427, .813)
    k.box((-.456, -.931, .098), (1.411, .862, .128), 'brick')
    k.box((-.453, -.929, .187), (1.446, .888, .061), 'quarry')
    lectern(k, (-.417, -.978, .211), .795, yaw=-.061, chart=True)
    for y in (-.481, .315, .932):
        k.box((1.35, y, .919), (.081, .362, .566), 'tar')
        for j in range(4):
            k.box((1.397, y, .726+.122*j), (.083, .306, .076), 'oak')
        k.box((1.418, y, 1.221), (.107, .463, .067), 'cut')
