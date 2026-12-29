"""The winter plum beside the bell. Folded petals, not rods with painted caps."""
from math import cos, sin, tau

from book import cross, factor, plus, unit


def basis(normal):
    side = unit(cross(normal, (0., 1., 0.)))
    return side, cross(normal, side)


def spray(k, pivot, aim, phase, radius, white):
    u, v = basis(aim)

    def at(angle, r, lift):
        spoke = plus(factor(u, cos(angle)*r), factor(v, sin(angle)*r))
        return plus(pivot, factor(plus(spoke, factor(aim, lift)), radius))

    # Thin dished fans. Two shoulders and a rounded lip keep the winter
    # flowers distinct from the sharp young leaves at the fork.
    for i in range(5):
        turn = phase + tau*i/5.
        tip = 1.+.101*cos(turn*3.+phase)
        rim = .32+.137*sin(phase+i)
        colour = 'blossom' if white else 'rose'
        left = at(turn-.578, .65*tip, rim+.082)
        lip = at(turn-.302, .921*tip, rim+.058)
        top = at(turn+.023, tip, rim-.021)
        end = at(turn+.342, .92*tip, rim+.039)
        right = at(turn+.553, .68*tip, rim+.141)
        k.panel([pivot, left, lip, top], colour)
        k.panel([pivot, top, end, right], 'oxblood' if not white and i == 2 else colour)
        if not white and i in (1, 4):
            k.panel([left, lip, at(turn-.35, .783*tip, -.022)], 'oxblood')
    k.panel([at(phase+tau*j/5., .279, .216) for j in range(5)], 'gold')


def plum(k, x, y):
    def at(a, b, h):
        return (x+a, y+b, h)

    def limb(a, b, r, tip, sides=5):
        axis = unit(tuple(q-p for p,q in zip(a,b)))
        u, v = basis(axis)

        def ring(pivot, rad):
            return [plus(pivot, plus(factor(u,rad*cos(i*tau/sides)),
                                     factor(v,rad*sin(i*tau/sides)))) for i in range(sides)]
        low, high = ring(a,r), ring(b,tip)
        for i in range(sides):
            k.panel([low[i-1],low[i],high[i],high[i-1]], 'oak' if i == 2 else 'tar')

    crook = at(-.079, -.043, .318)
    joint = at(.027, -.052, .499)
    # Seat the sloping heel in the plinth; a tilted base below z=0
    # would cause the exporter to lift the entire belfry instead.
    limb(at(0., 0., .028), crook, .072, .041, 7)
    limb(crook, joint, .047, .031, 6)
    # Two spreading boughs and a higher, thinner one against the wall.
    for i, (p, q, h, rake) in enumerate([(-.194,.071,.516,2.67),
                                         (.159,.097,.677,.49),(-.077,-.119,.837,4.16)]):
        fork = crook if i == 0 else joint
        tip = at(p, q, h)
        mid = at(p*.58-.04, q*.59-.021, h-.079)
        limb(fork, mid, .029, .021)
        limb(mid, tip, .023, .009)
        for j in range(5):
            a = rake + 2.419*j
            rise = .099-.031*j + .021*sin(1.21*a)
            r = .118 + .022*cos(a+3.7)
            stem = tip if j < 3 else mid
            bud = plus(stem, (r*cos(a), r*sin(a), rise))
            limb(stem, bud, .012, .006, 3)
            aim = unit((.36*cos(a), .53*sin(a)-.49, .77+.231*sin(a)))
            radius = .065 + .031*(.5+.5*cos(a+3.))
            spray(k, bud, aim, a, radius, (i+j)%3 == 0)
            # The outer buds are further apart than the leaves at the fork.
            for sign in (-1, 1):
                b = a+.728*sign
                end = plus(stem, (.132*cos(b), .132*sin(b), rise*.5))
                base = plus(stem, (.059*cos(b), .059*sin(b), rise*.5+.014))
                side = (-.034*sin(b), .034*cos(b), .006)
                k.panel([stem, plus(base, factor(side,-1.)), end], 'leaf')
                k.panel([stem, end, plus(base,side)], 'sage')
