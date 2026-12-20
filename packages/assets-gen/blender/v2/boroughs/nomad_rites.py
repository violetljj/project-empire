"""Nomadic service plots in their deployed state (+Z up, +Y to rear).
Transport reuses the roster's wagon: never bake livestock into the paddock.
"""
from math import cos, sin, tau


def build(k, style, role):
    if style != 'steppe_nomad':
        raise ValueError(style)
    if role == 'khan_ger_fort':
        from nomad_rites_ger import encampment
        encampment(k)
    elif role == 'ovoo_pasture':
        from nomad_rites_ovoo import pasture
        pasture(k)
    else:
        raise ValueError(role)


def pole(k, sections, mat, n=7):
    """A hewn pole. A small change in axis and section at each knot."""
    last = None
    for x, y, z, r in sections:
        ring = [(x+r*cos(tau*i/n), y+r*.911*sin(tau*i/n), z) for i in range(n)]
        if last:
            k.join(last, ring, mat)
        else:
            k.panel(ring[::-1], mat)
        last = ring
    k.panel(last, 'cut' if mat in ('tar', 'oak') else mat)


def pennon(k, start, delta, width, mat, phase, edge='linen'):
    """One cloth trailing to leeward. The inner edge and tip turn over."""
    x, y, z = start
    dx, dy, dz = delta

    def at(i, j):
        u = (-.5, -.361, .078, .5)[j]
        t = i/9
        if mat == 'team':
            # A paired chevron in the weave. Share vertices with the silk so
            # a fold can never detach its embroidery.
            t = (0.,.137,.32,.388,.493,.561,.713,.812,.905,1.)[i]
            if 2 <= i <= 5:
                t += .194*(abs(u-.078)-.18)
        wave = t*8.31+phase
        fall = t + (.06+.065*cos(7.*u)) * t**5
        w = u*width*(.71+.32*sin(2.9*t))
        twist = .36+.72*sin(wave)
        return (x+dx*fall+w*.62*sin(twist),
                y+dy*t+t*.061*sin(wave+.5*u)+w*sin(twist),
                z+dz*fall-.091*sin(t*4.33)+w*cos(twist))

    for i in range(9):
        for j in range(3):
            ink = 'linen' if mat == 'team' and i in (2, 4) else mat
            k.sheet([at(i,j), at(i+1,j), at(i+1,j+1), at(i,j+1)],
                    edge if j==0 else ink)


def sward(k, x, y, w, d, h, mat):
    """Tufts spring from low hummocks and break at the edge of bare earth."""
    rim, hill = [], []
    for i in range(15):
        a = tau*i/15
        jitter = 1.+.109*cos(i*4.13+x)-.184*sin(i*1.46+y)
        rim.append((x+w*jitter*cos(a), y+d*jitter*sin(a), .021))
        hill.append((x+w*.687*jitter*cos(a), y+d*.728*jitter*sin(a), .043+h*(1.+.2*sin(i))))
    k.join(rim, hill, mat)
    for i in range(len(hill)):
        k.panel([hill[i-1], hill[i], (x, y, .04+h*1.44)], mat)


def grass(k, x, y, h):
    for i in range(7):
        a = 2.4*i+x*8.
        r = h*(.31+.2*cos(4.*i+x))
        dx, dy, dz = r*cos(a), r*sin(a), h*(.78+.21*sin(a*6.7))
        r = h*(.076+.036*sin(i*.85))
        p = (x+.044*dz+dx, y+dy, .069+dz)
        q = (x+.087*dx+r*sin(a), y+.087*dy-r*cos(a), .02)
        v = (x+.087*dx-r*sin(a), y+.087*dy+r*cos(a), .02)
        u = (x+.39*dx, y+.39*dy, .049+.734*dz)
        mat = ['leaf', 'sage', 'turf', 'straw'][i%4]
        k.sheet([q, u, v], 'turf' if i%2 else 'leaf')
        k.sheet([p, v, u], mat)
        k.sheet([p, u, q], mat)
