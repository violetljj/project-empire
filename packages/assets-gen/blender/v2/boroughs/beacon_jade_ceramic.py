"""Black fired barrel mouths for the observation roof and beacon eaves."""
from math import cos, sin, tau

from east_asia_roofs import tiles


def barrel(k, centre, heading):
    """An undercut rim over the dark end of the tile, not a painted spot."""
    x, y, z = centre
    a, b = cos(heading), sin(heading)

    def section(depth, radius):
        def p(i):
            u = radius*cos(tau*i/8)
            return x+a*u+b*depth, y+b*u-a*depth, z+radius*sin(tau*i/8)
        return [p(i) for i in range(8)]

    lip = section(.026, .026)
    k.join(section(-.016, .037), lip, 'slate')
    k.panel(lip, 'coal')


def hall_tiles(k, at, w, d, rise, curl, material, detail, hip, axis='x'):
    tiles(k, at, w, d, rise, curl, material, detail=detail, axis=axis, hip=hip)
    x, y, z = at
    for side in range(4):
        a = side*tau/4
        across = side%2 == 0
        width, depth = (w, d) if across else (d, w)
        # Terminate only the raised ribs of the corresponding section.
        count = (6 if detail == 1 else 8) if across == (axis == 'x') else (2 if detail == 1 else 4)
        for j in range(1, count):
            s = 2*j/count-1
            u, v = s*width*.5, depth*.5
            barrel(k, (x+u*cos(a)+v*sin(a), y+u*sin(a)-v*cos(a), z+curl*abs(s)**3-.016), a)
