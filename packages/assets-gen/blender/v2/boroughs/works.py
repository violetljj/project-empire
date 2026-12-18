"""Tooling for the eight makers' yards. Dimensions are in plot metres."""
from math import cos, sin, tau

from book import plus


def lathe(at, axis):
    x, y, z = at
    if axis == 'x':
        return lambda u, v, a: (x+a, y+u, z+v)
    if axis == 'y':
        return lambda u, v, a: (x+u, y-a, z+v)
    raise ValueError(axis)


def spindle(k, at, r, depth, mat, axis, ends=None, n=10):
    proj = lathe(at, axis)

    def end(h):
        return [proj(r*cos(i*tau/n), r*sin(i*tau/n), h) for i in range(n)]

    low, high = end(-depth/2), end(depth/2)
    k.panel(low[::-1], ends or mat)
    k.panel(high, ends or mat)
    k.join(low, high, mat)


def wheel(k, at, r, depth=.064, n=12, mat='oak', rim='cut', axis='y', teeth=False):
    proj = lathe(at, axis)
    spindle(k, at, r*.195, depth*1.9, mat, axis, 'iron', 8)
    half = depth/2

    def point(i, length, h=0.):
        a = tau*i/n
        return proj(r*length*cos(a), r*length*sin(a), h)

    for i in range(n):
        flags = (point(i, .80, -half), point(i, 1., -half),
                 point(i+1, 1., -half), point(i+1, .80, -half))
        far = (point(i, .80, half), point(i, 1., half),
               point(i+1, 1., half), point(i+1, .80, half))
        k.panel(flags[::-1], rim)
        k.panel(far, rim)
        k.panel([flags[1], flags[2], far[2], far[1]], mat)
        k.panel([flags[3], flags[0], far[0], far[3]], mat)
        if teeth:
            k.beam(point(i+.5, .965), point(i+.5, 1.083),
                   r*2.3/n, depth*.78, rim)
    for i in range(6):
        k.beam(point(n*i/6, .094), point(n*i/6, .89), r*.11, depth*.72, mat)


def logs(k, at, length=.74, r=.078, rows=2, axis='x'):
    for row in range(rows):
        for j in range(rows-row):
            across = (2*j-rows+row+1)*1.02*r
            offset = (0., across) if axis == 'x' else (across, 0.)
            centre = plus(at, (*offset, r*(.985+row*1.737)))
            spindle(k, centre, r, length*(1.-.027*((row+2*j) % 3)),
                    'tar' if (row+j) % 3 else 'oak', axis, 'cut', 8)


def planks(k, at, length=.71, width=.27, count=4, axis='x'):
    for i in range(count):
        size = (length*(1.-.045*(i % 3)), width)
        k.box(plus(at, (0., 0., .023+i*.046)), (*(size if axis == 'x' else size[::-1]), .044),
              ('oak', 'cut', 'cut')[i % 3])


def winch(k, at, radius=.10, length=.34, axis='x'):
    proj = lathe(at, axis)
    spindle(k, at, radius*.94, length, 'cut', axis)
    for i in range(5):
        centre = proj(0., 0., length*(i-2)/5.)
        spindle(k, centre, radius, length*.17, 'straw', axis)
    for side in (-1, 1):
        spindle(k, proj(0., 0., side*(length/2+.018)), radius*1.25, .036, 'oak', axis)
        spindle(k, proj(0., 0., side*(length/2+.043)), radius*.42, .018, 'iron', axis)


def boulder(k, at, r, mat='stone'):
    shift = at[0]*13-at[1]*5
    def roundel(height, radius, dx):
        return [plus(at, (dx*r + radius*r*cos(i*tau/8+shift),
                          radius*r*.91*sin(i*tau/8+shift), height*r)) for i in range(8)]
    low = roundel(.007, .74, .11)
    ridge = roundel(.63, .99, 0.)
    top = roundel(1.55, .64, -.21)
    k.join(low, ridge, mat)
    k.join(ridge, top, mat)
    k.panel(top, mat)
    k.panel(low[::-1], mat)
