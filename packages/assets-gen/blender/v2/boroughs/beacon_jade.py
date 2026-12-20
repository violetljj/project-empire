"""Xuanyao signals. The eight-bay watch carries a separate, open lantern storey.

Do not add a second set of field dressings. Both the mounted lantern and the
banner poles have structural supports here, on the fitted authoring mesh.
"""
from math import cos, sin, tau

from beacon_jade_ceramic import barrel
from east_asia_roofs import lamp
from fortress_relief import standard


def _point(i, r, z, along=.0):
    """Radial bay index; the first opening looks south."""
    a = tau*i/8
    return (sin(a)*r + cos(a)*along, -cos(a)*r + sin(a)*along, z)


def _body(k, levels):
    prev = None
    for z, radius, surface in levels:
        ring = [_point(i-.5, radius, z) for i in range(8)]
        if prev:
            k.join(prev, ring, surface)
        else:
            k.panel(ring[::-1], surface)
        prev = ring
    k.panel(ring, surface)


def _hook(k, corner, radius, z):
    """A rolled tile end rooted in the fascia with a short upturned beak."""
    prev = None
    for dz, dr, r in ((-.058, -.042, .047), (.033, .004, .051),
                      (.107, .026, .039), (.169, -.027, .013)):
        ring = [_point(corner, radius+r*cos(j*tau/5)+dr, z+dz, r*sin(j*tau/5))
                for j in range(5)]
        if prev:
            k.join(prev, ring, 'slate')
        else:
            k.panel(ring[::-1], 'tar')
        prev = ring
    k.panel(ring, 'slate')


def _roof(k, eave, outer, inner, rise, curl, skin):
    """Octagonal tent roof. The lower roof turns into the gallery, not a peak.

    Vary both pitch along a rafter and sweep across a bay. Close the eaves with
    a dark mouth and warm underside. The tile ridges follow the rounded hips.
    """
    def place(i, s, t, lift=.0):
        r = outer-(outer-inner)*t
        z = eave + rise*t**1.82 + curl*(1-t)**1.67*abs(s)**2.75
        return _point(i, r*cos(tau/16), z+lift, s*r*sin(tau/16))

    course = (.0, .294, .673, 1.)
    for i in range(8):
        # The transverse rolls are part of the surface, not beams painted on.
        for a, b in zip((-1., -.55, -.085, .0, .085, .55), (-.55, -.085, .0, .085, .55, 1.)):
            def tile(s, t):
                return place(i, s, t, .018*(1.-.93*t) if abs(s) in (.0, .55) else .0)
            for t, u in zip(course, course[1:]):
                k.panel([tile(a, t), tile(b, t), tile(b, u), tile(a, u)], skin)
            left, right = tile(a, .0), tile(b, .0)
            low, high = place(i, a, .0, -.057), place(i, b, .0, -.057)
            k.panel([left, low, high, right], 'tar')
            k.panel([high, low, (.0, .0, eave-.017)], 'oak')

        def hip(t):
            a, b, z = place(i, -1., t)
            ang = tau*(i-.5)/8
            dx, dy = cos(ang)*.036, sin(ang)*.036
            return [(a-dx, b-dy, z-.019), (a, b, z+.047), (a+dx, b+dy, z-.019)]

        for t, u in zip(course, course[1:]):
            a, b = hip(t), hip(u)
            for j in range(2):
                k.panel([a[j], a[j+1], b[j+1], b[j]], 'slate')
        root = hip(.0)
        k.panel(root[::-1], 'slate')
        barrel(k, place(i, .0, .0, -.016), i*tau/8)
        top = eave+curl
        _hook(k, i-.5, outer, top)
        # A hanging corner tie is visible below the lip against the sky.
        k.beam(_point(i-.5, outer*.566, eave-.112),
               _point(i-.5, outer*.963, top-.039), .066, .064, 'oxblood')
        k.beam(_point(i-.5, outer*.715, eave-.052, -.094),
               _point(i-.5, outer*.715, eave-.052, .094), .068, .069, 'cut')


def _shoe(k):
    _body(k, [(.023, .866, 'sill'), (.126, .851, 'quarry'), (.231, .693, 'stone'),
              (.294, .742, 'chalk'), (.356, .709, 'quarry')])
    for j in range(3):
        high = .126+.099*j
        k.box((.0, -.838+.087*j, (.033+high)/2), (.602-.024*j, .195, high-.033), 'chalk')
    _body(k, [(.343, .572, 'stone'), (.523, .556, 'sill'), (1.285, .515, 'plaster'),
              (1.404, .549, 'oxblood')])
    _body(k, [(1.317, .601, 'oak'), (1.405, .667, 'oxblood'), (1.518, .788, 'tar')])
    # Dark timber door behind a pair of independent jambs and step cheeks.
    k.box((.0, -.538, .801), (.374, .074, .936), 'tar')
    for s in (-1, 1):
        k.box((s*.094, -.574, .818), (.173, .028, .839), 'oxblood')
        k.box((s*.195, -.564, .811), (.061, .111, .924), 'oak')
        k.box((s*.037, -.602, .834), (.034, .031, .102), 'gold')
        k.beam((s*.274, -.892, .152), (s*.274, -.654, .417), .087, .093, 'quarry', True)
    k.box((.0, -.574, 1.279), (.463, .167, .098), 'cut')
    for i in range(8):
        j = i-.5
        k.drum(_point(j, .611, .348), .09, .073, .159, 6, 'chalk')
        k.drum(_point(j, .611, .49), .054, .046, .857, 7, 'oxblood')
        k.beam(_point(j, .566, 1.301), _point(j, .79, 1.422), .098, .081, 'oxblood')
        if not i:
            continue
        if i % 2:
            a = i*tau/8
            standard(k, 'east_asia', _point(i, .677, 1.353), .365, .58, (cos(a), sin(a)))
        else:
            for d in (-.066, .066):
                k.beam(_point(i, .511, .68, d), _point(i, .486, 1.165, d), .067, .05, 'shade')
            for r, z in ((.516, .676), (.498, 1.142)):
                k.beam(_point(i, r, z, -.182), _point(i, r, z, .182), .066, .049, 'oak')


def _bow(k, i):
    """A paired bolt bed between the posts of one open-sided bay."""
    k.drum(_point(i, .391, 2.051), .066, .046, .312, 6, 'oxblood')
    k.beam(_point(i, .312, 2.327), _point(i, .685, 2.438), .089, .078, 'oak')
    for s in (-1, 1):
        k.beam(_point(i, .668, 2.438), _point(i, .609, 2.482, s*.176), .045, .051, 'cut')
        k.beam(_point(i, .609, 2.482, s*.176), _point(i, .503, 2.497, s*.263), .027, .032, 'tar')
        k.beam(_point(i, .363, 2.409, s*.027), _point(i, .803, 2.533, s*.027), .019, .024, 'iron')


def _gallery(k):
    _body(k, [(1.89, .426, 'tar'), (1.983, .705, 'oxblood'), (2.07, .716, 'cut')])
    # Air all round the one caged signal lamp. Its hue belongs to the paper,
    # not an emissive effect, so the battlements still read in winter.
    _body(k, [(2.045, .201, 'tar'), (2.238, .277, 'oxblood'), (2.281, .273, 'gold'),
              (2.364, .303, 'honey'), (2.741, .29, 'amber'), (2.803, .248, 'honey'),
              (2.869, .273, 'gold'), (3.097, .209, 'tar')])
    for i in range(8):
        j = i-.5
        k.beam(_point(j, .291, 2.239), _point(j, .281, 2.86), .027, .036, 'oak')
        k.drum(_point(j, .514, 2.047), .048, .043, .814, 6, 'oxblood')
        k.beam(_point(j, .437, 2.822), _point(j, .714, 2.95), .089, .11, 'cut')
        k.beam(_point(i, .49, 2.85, -.245), _point(i, .49, 2.85, .245), .098, .09, 'oxblood')
        k.beam(_point(j, .66, 2.06), _point(j, .66, 2.359), .065, .067, 'oxblood')
        for z, width, mat in ((2.112, .094, 'tar'), (2.321, .044, 'cut')):
            k.beam(_point(j, .661, z), _point(j+1, .661, z), .061, width, mat)
        if not i % 2:
            _bow(k, i)
        else:
            k.beam(_point(i, .608, 2.079), _point(i, .608, 2.312), .036, .056, 'oxblood')
            lamp(k, *_point(j, .829, 3.068), .307)


def _spire(k):
    _shoe(k)
    _roof(k, 1.531, .988, .405, .507, .171, 'coal')
    _gallery(k)
    _roof(k, 2.976, .88, .109, .618, .145, 'moss_tile')
    # Bronze collar, flared lotus and a small turned pearl on the lightning rod.
    _body(k, [(3.506, .129, 'tar'), (3.624, .154, 'copper'), (3.673, .081, 'gold'),
              (3.746, .114, 'gold'), (3.805, .067, 'gold'), (3.843, .084, 'copper'),
              (3.914, .092, 'gold'), (3.975, .043, 'gold'), (4.142, .009, 'gold')])


def build(k, style, role):
    if style != 'east_asia':
        raise KeyError(style)
    if role == 'imperial_academy':
        from beacon_jade_observatory import observatory
        observatory(k)
    elif role == 'pagoda_beacon':
        _spire(k)
    else:
        raise KeyError(role)
