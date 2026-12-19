"""Fletching, staves, arrow tubs, and straw catchers for the archery schools."""
from math import cos, sin, tau


def quiver(k, at, r=.139, arrows=6, trim='madder'):
    x, y, z = at
    # Banded split wicker tapering towards its foot.
    k.drum(at, r*.724, r, .297, 8, 'reed')
    k.drum((x, y, z+.073), r*.83, r*.841, .035, 8, 'tar')
    k.drum((x, y, z+.262), r*1.068, r*1.07, .041, 8, trim)
    k.drum((x, y, z+.302), r*.832, r*.84, .009, 8, 'shade')
    for i in range(arrows):
        angle = i*tau/arrows
        a, b = r*cos(angle), r*sin(angle)
        down = (x+a*.508, y+b*.508, z+.284)
        h = z+.61+.054*cos(i*2.5)
        up = (x+a, y+b, h)
        k.beam(down, up, .021, .021, 'oak')
        for s in (-1, 1):
            k.sheet([(x+a*.826, y+b*.826, h-.147),
                     (x+a*.931+s*.027, y+b*.931, h-.081),
                     (x+a+s*.031, y+b, h-.026),
                     (x+a*.982, y+b*.982, h-.018)], 'linen' if i % 2 else trim)


def bows(k, f, z, count=3, *, width=.71, high=.979, mat='cut'):
    """Laminated recurves rest between two chocks on a common trestle."""
    for s in (-1, 1):
        a = width*.441*s
        f.bar(k, a, .0, z+.035, .095, .313, .072, 'tar')
        f.bar(k, a, .0, z+high*.377, .062, .077, high*.733, 'oak')
        k.beam(f(a, -.119, z+.053), f(a, 0., z+.387*high), .055, .048, 'cut')
    f.bar(k, 0., .0, z+.109, width, .116, .113, 'oak')
    f.bar(k, 0., .0, z+high*.685, width, .134, .094, 'cut')
    for j in range(count):
        u = width*((j+.5)/count-.5)*.91
        tips = []
        for s in (-1, 1):
            pt = None
            for r, d, w in [(0, .041, .045), (.136, .055, .041), (.318, .11, .035),
                            (.398, .165, .027), (.465, .131, .023)]:
                nxt = f(u+s*r*.134, d, z+high*(.565+r*s))
                if pt is not None:
                    k.beam(pt, nxt, w, w, mat if r != .136 else 'tar')
                pt = nxt
            tips.append(pt)
        k.beam(*tips, .009, .009, 'linen')


def bank(k, f, width, height, *, base=.018, mat='reed', stop=-.406, uprights=4):
    """A row of straw fascines held by stakes and a cross-laced rear frame."""
    y = stop
    for j in range(8):
        f.bar(k, 0., y, base+height*(j+.5)/8, width-.016, .193,
              height*.124, mat if j % 3 else 'cut')
    for j in range(uprights):
        u = (width-.095)*(j/(uprights-1)-.5)
        f.bar(k, u, y, base+height*.518, .091, .252, height*1.036, 'tar')
        f.bar(k, u, y, base+height+.056, .111, .263, .071, 'oak')
        if j:
            for s in (-1, 1):
                k.beam(f(prev, y-.113+s*.012, base+height*(.5-.422*s)),
                       f(u, y-.113+s*.012, base+height*(.5+.422*s)), .042, .066, 'oak')
        prev = u
    f.bar(k, 0., y, base+height-.013, width+.071, .233, .079, 'cut')
