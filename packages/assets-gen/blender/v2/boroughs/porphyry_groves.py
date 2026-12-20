"""Olive presses and dry-stone vine terraces under the cistern ward."""
from math import cos, sin, tau

from bastion_standards import standard
from meso_sun_stone import taper


def wood(k, path, radii, twist=0., n=7):
    """An oval, fluted trunk in rising sections; expose the end of a pollard."""
    prior = None
    for j, ((x, y, z), r) in enumerate(zip(path, radii)):
        def offset(i):
            a = tau*i/n+twist+.11*j
            d = r*(1.+.117*sin(4*a+j*.652))
            return x+cos(a)*d, y+.904*sin(a)*d, z

        ring = [offset(i) for i in range(n)]
        if prior:
            for i in range(n):
                k.panel([prior[i-1], prior[i], ring[i], ring[i-1]],
                        'olive_bark')
        prior = ring
    k.panel(prior, 'cut')


def pollard(k, at, lean, phase):
    """A turned pollard with five uneven root flares continuous with the bark."""
    rootward = [phase+.19, phase+1.46, phase+2.3, phase+3.56, phase+5.11]
    profile = ((0., 0., -.043, .151, .185), (.006, .0, .032, .149, .115),
               (lean*.53, -.022, .116, .115, .053), (lean, -.037, .211, .097, .014),
               (lean*.43-.036, .006, .328, .102, 0.), (-.074, .061, .487, .119, 0.),
               (-.011, .075, .618, .107, 0.), (.057, .057, .742, .083, 0.),
               (.013, -.011, .918, .046, 0.))
    for j, (x, y, z, width, flare) in enumerate(profile):
        ring = []
        for i in range(28):
            a = tau*i/28+phase+.106*j
            # Old roots at the edge of the raised bed stay inside the kerb.
            weight = max((.77+.23*sin(7*b))*max(0., cos(a-b))**19 for b in rootward)
            t = width*(1.+.099*sin(6*a+.39*j)+.148*cos(3*a-.87*j))+flare*weight
            notch = .027*sin(4*a+phase) if 1 < j < 8 else .005*sin(3*a)
            ring.append(at(x+cos(a)*t, y+.89*sin(a)*t, z+notch))
        if j:
            k.join(low, ring, 'olive_bark')
        low = ring
    k.panel(low, 'cut')


def frond(k, x, y, z, angle, span, reach, rise, dye):
    # Every sprig forks at a real stem; a mixture of drooping, level and
    # upright sprays lets the sun through between branches.
    a, b = cos(angle), sin(angle)
    def p(i, t):
        u, v = reach*t, span*i
        return x+a*u-b*v, y+b*u+a*v, z+t*rise+i*.048*sin(4*angle)

    k.sheet([p(-.836, -.29), p(.836, -.29), p(1., .94), p(-1., 1.)], dye)


def olive(k, x, y, z, size, phase):
    def at(u, v, h):
        return x+size*u, y+size*v, z+size*h

    def bough(points, radii, yaw, n=7):
        wood(k, points, [v*size for v in radii], yaw, n)

    lean = .086*cos(phase)
    pollard(k, at, lean, phase)
    for j in range(5):
        a = phase+j*2.4
        u, v = cos(a), sin(a)
        back = at(lean*.42-.036-.03*sin(j*1.1), .022+.014*j, .35+.081*j)
        bend = at(u*.153, v*.143, .641+.08*j)
        tip = at(u*.284, v*.266, .81+.096*j)
        bough([back, bend, tip], [.084, .058, .02], a)
        for s in (-1, 1):
            theta = a+s*.73
            far = at(.306*cos(theta)+.046*u, .292*sin(theta)+.054*v,
                     .998+.092*j+.058*s)
            bough([bend, far], [.042, .016], theta, 5)
            for i in range(6):
                direction = theta+2.421*i
                length = size*(.243+.038*cos(i+j))
                drop = size*(.19-.056*i+.049*sin(theta))
                tint = 'olive_silver' if (i+j*s) % 3 else 'olive_green'
                frond(k, *far, direction, .209*size, length, drop, tint)
        for i in range(3):
            frond(k, *tip, a+i*2.227, .195*size, .237*size, -.116*size, 'olive_green')
    # Younger tufts close to the heart, not a flat octagonal cap.
    for i in range(8):
        frond(k, *at(.023, .034, .896), phase+i*2.38, .197*size, .302*size,
              (.215+.138*sin(i))*size, 'olive_silver')


def press(k, x, y, z):
    """A screw press: winding helix, head beam, stack of mats, oil crock."""
    for s in (-1, 1):
        u = x+s*.319
        taper(k, u, y, z, .174, .263, .177, 'sill', .019, .024)
        k.box((u, y, z+.577), (.107, .126, .944), 'oak')
        k.box((u, y, z+.783), (.13, .144, .073), 'iron')
        k.beam((u, y+.263, z+.056), (u, y, z+.624), .064, .065, 'cut')
    k.box((x, y, z+.94), (.801, .168, .132), 'tar')
    k.box((x, y, z+.988), (.836, .186, .044), 'cut')
    k.drum((x, y, z+.553), .058, .059, .674, 9, 'tar')
    for i in range(42):
        a, b = i*.744, (i+1)*.744
        j = z+.591+i*.012
        k.panel([(x+.046*cos(a), y+.046*sin(a), j-.029),
                 (x+.046*cos(b), y+.046*sin(b), j-.017),
                 (x+.086*cos(b), y+.086*sin(b), j+.012),
                 (x+.086*cos(a), y+.086*sin(a), j)], 'cut')
    k.beam((x-.291, y-.151, z+1.168), (x+.291, y+.151, z+1.168), .054, .049, 'cut')
    k.drum((x, y, z), .271, .22, .18, 14, 'quarry')
    k.drum((x, y, z+.159), .247, .262, .098, 14, 'fossil')
    for i in range(5):
        k.drum((x, y, z+.245+.059*i), .212, .198, .063, 12, 'reed' if i % 2 else 'cut')
    k.drum((x, y, z+.533), .222, .216, .081, 12, 'tar')
    k.beam((x, y-.205, z+.229), (x, y-.358, z+.197), .092, .056, 'copper')
    k.drum((x, y-.38, z), .082, .133, .119, 11, 'clay')
    k.drum((x, y-.38, z+.115), .106, .107, .008, 11, 'honey')


def estate(k):
    # A dry wall separates the roots and the working face of the press.
    taper(k, -.069, .343, .027, 1.646, .997, .133, 'quarry', .029, .13)
    taper(k, -.069, .343, .143, 1.584, .941, .061, 'loam', .026, .104)
    olive(k, -.407, .331, .197, .934, 1.724)
    olive(k, .388, .419, .203, .722, .631)
    press(k, .369, -.342, .037)
    for i, (u, v) in enumerate([(-.733, -.593), (-.429, -.713), (-.303, -.517)]):
        k.pot(u, v, .036, .154-.017*i, .317+.049*cos(2*i), ('clay', 'sand', 'copper')[i])
    k.beam((-.611, -.328, .03), (-.596, -.328, 1.053), .051, .051, 'oak')
    k.beam((-.811, -.32, .615), (-.594, -.328, .845), .034, .034, 'tar')
    k.box((-.608, -.328, .854), (.441, .065, .057), 'cut')
    standard(k, 'byzantine_med', (-.6, -.407, .86), .373, .391)
    k.drum((-.596, -.328, 1.048), .059, 0., .11, 7, 'gold')
    for i in range(4):
        k.shrub(-.448+i*.252, .801, .178, .111, 'blossom')


def terrace(k, row, y, height):
    """Follow the slope with one long curved, battered dry wall."""
    def edge(j, d, z):
        u = j/10
        return -1.273+2.12*u, y+d+.143*(u-.43)**2+.039*cos(5.37*u+row), z

    lower = .026
    for j in range(10):
        a, b, c, d = edge(j, -.265, lower), edge(j+1, -.265, lower), edge(j+1, .418, lower), edge(j, .418, lower)
        top = [edge(j, -.225, height), edge(j+1, -.225, height),
               edge(j+1, .411, height), edge(j, .411, height)]
        k.panel([a, b, top[1], top[0]], 'quarry' if (j+row) % 3 else 'sill')
        k.panel([c, d, top[3], top[2]], 'quarry')
        k.panel(top, 'loam')
        if j == 0:
            k.panel([d, a, top[0], top[3]], 'sill')
        if j == 9:
            k.panel([b, c, top[2], top[1]], 'sill')
        k.beam(edge(j, -.213, height), edge(j+1, -.213, height+.007*cos(j)),
               .137, .072, ('sill', 'chalk', 'quarry')[(j+row) % 3])
    for i in range(4):
        u, v, z = edge(i*3+.5, .015, height)
        k.beam((u, v, z-.032), (u+.026*sin(i), v, z+.714), .051, .049, 'oak')
        k.box((u, v, z+.561), (.064, .378, .057), 'cut')
        # A pollarded vine rising on one crooked foot.
        wood(k, [(u+.065, v+.056, z-.025), (u-.013, v+.031, z+.243),
                 (u+.084, v+.032, z+.51)], [.052, .04, .026], u, 6)
        for s in (-1, 1):
            k.beam((u+.03, v+.03, z+.353), (u+.127*s, v-.083, z+.51), .022, .028, 'tar')
    for i in range(3):
        grapes(k, *edge(i*3+1.58+.48*sin(5*i+row), -.205, height+.405), .76*i)
        for side in (-1, 1):
            k.beam(edge(i*3+.5, .161*side, height+.559), edge(i*3+3.5, .161*side, height+.559),
                   .038, .041, 'tar')
        for j in range(5):
            x, v, z = edge(i*3+.526+j*.612, .018, height+.55)
            u = sin(12.41*x+3.42*v)
            tone = 'vine_green' if (i+j+row) % 4 else 'vine_ochre'
            # Loops trained round both rails, not vertical slabs of foliage.
            for side in (-1, 1):
                out = .191*side
                dx, dz = .051*u, .091*u
                k.sheet([(x-.201+dx, v+out, z-.281+dz), (x+.176+dx, v+out, z-.233),
                         (x+.212, v+out*.58, z+.113), (x-.151, v+out*.63, z+.142)], tone)
            k.sheet([(x-.192, v-.303, z+.039+dz), (x+.212, v-.216, z+.126),
                     (x+.213+dx, v+.246, z+.053), (x-.186, v+.297, z+.121+dz)], tone)


def grapes(k, x, y, z, offset):
    """A few bunches under the curls, with a thread going back to the cane."""
    k.beam((x, y+.111, z+.077), (x, y, z-.031), .014, .017, 'oak')
    for j in range(9):
        a = 2.39996*j+offset
        r = .054-.005*j
        u, v = x+cos(a)*r, y+sin(a)*r
        w = z-.016*j
        k.drum((u, v, w-.043), 0., .038, .045, 6, 'indigo')
        k.drum((u, v, w+.002), .038, 0., .039, 6, 'indigo' if j%5 else 'herb')


def vineyard(k):
    for i in range(3):
        y, h = -.631+.628*i, .239+.268*i
        terrace(k, i, y, h)
        taper(k, 1.066, y+.168, .024, .506, .200, h-.043, 'quarry', .017, .035)
        for j in range(3):
            top = h-.016-.089*(2-j)
            k.box((1.06, y-.299+j*.211, top*.5+.006), (.481, .229, top-.012), 'fossil')
            k.box((1.064, y-.307+j*.211, top-.019), (.503, .241, .044), 'chalk')
            k.box((1.312, y-.291+j*.211, top*.5+.04), (.098, .216, top+.047), 'quarry')
        k.beam((1.307, y-.372, max(.086, h-.18)), (1.307, y+.279, h+.081),
               .092, .084, 'fossil', bevel=True)
    # A short receiving yard with a full treading tub and two amphorae.
    k.drum((.491, -1.165, .03), .187, .237, .292, 12, 'oak')
    for z, r in ((.095, .211), (.26, .241)):
        k.drum((.491, -1.165, z), r, r+.008, .037, 12, 'iron')
    k.drum((.491, -1.165, .319), .221, .219, .019, 12, 'wine')
    for i in range(7):
        a = i*2.4
        k.drum((.491+.132*cos(a), -1.165+.132*sin(a), .334), .058, .034, .049, 6, 'indigo')
    for i in range(2):
        k.pot(-.133-.311*i, -1.167+.028*i, .036, .161, .359+.081*i, 'clay')
    k.beam((-.945, -1.091, .02), (-.929, -1.091, 1.196), .062, .062, 'oak')
    k.box((-.938, -1.089, 1.126), (.492, .069, .051), 'cut')
    standard(k, 'byzantine_med', (-.936, -1.167, 1.127), .447, .573)


def build(k, style, role):
    assert style == 'byzantine_med'
    {'olive_estate': estate, 'terraced_vineyard': vineyard}[role](k)
