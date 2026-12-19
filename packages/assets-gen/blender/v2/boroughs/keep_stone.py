"""Stonework for the seven keeps. A tier is (elevation, offset, facing).
The arrowslits are cut into the wall, not dark planks attached to it.
"""
from math import cos, pi, sin, tau


def oblong(x, y, rx, ry, corner):
    """Counter-clockwise course, corners cut to take glancing light."""
    def ring(offset, z):
        a, b = rx + offset, ry + offset
        c = corner
        return [(x + u, y + v, z) for u, v in (
            (-a+c, -b), (a-c, -b), (a, -b+c), (a, b-c),
            (a-c, b), (-a+c, b), (-a, b-c), (-a, -b+c))]
    return ring


def roundel(x, y, count):
    """Polygon with a flat facing due south; dimensions are circumradii."""
    def ring(r, z):
        return [(x+r*sin(tau*(i-.5)/count), y-r*cos(tau*(i-.5)/count), z)
                for i in range(count)]
    return ring


def courses(k, ring, tiers, *, bottom=False, top=False):
    # The underside of an overhang is part of the profile: two consecutive
    # courses at the same height make a ledge, with no coincident caps.
    z, r, m = tiers[0]
    low = ring(r, z)
    if bottom:
        k.panel(low[::-1], m or tiers[1][-1])
    for z, r, m in tiers[1:]:
        high = ring(r, z)
        k.join(low, high, m)
        low = high
    if top:
        k.panel(low, tiers[-1][-1])


def loopholes(k, ring, r, base, crown, count, width, height,
              material, bevel='quarry', throat='shade'):
    """Splayed returns narrow into an unlit shaft. Count may vary on each face."""
    low, high = ring(r, base), ring(r, crown)
    for i, a in enumerate(low):
        j = (i+1) % len(low)
        n = count if isinstance(count, int) else count[i]
        if not n:
            k.panel([a, low[j], high[j], high[i]], material)
            continue
        dx, dy = low[j][0]-a[0], low[j][1]-a[1]
        length = (dx*dx+dy*dy)**.5
        dx, dy = dx/length, dy/length
        span = length/n

        def rim(x, w, h, d):
            z = (base+crown)*.5
            return [(a[0]+dx*(x+w*u)-dy*d, a[1]+dy*(x+w*u)+dx*d, z+h*v)
                    for u, v in ((-.5, -.5), (.5, -.5), (.5, .5), (-.5, .5))]

        if width >= span or height >= crown-base:
            raise ValueError(('embrasure larger than pier', span, width, height))
        for p in range(n):
            x = span*(p+.5)
            outer = rim(x, span, crown-base, 0.)
            open_ = rim(x, width, height, 0.)
            neck = rim(x, width*.51, height*.77, .067)
            k.join(outer, open_, material)
            k.join(open_, neck, bevel)
            k.panel(neck, throat)


def port(k, x, y, z, width, shoulder, rise, stone, key, *, wood='oak', trim='iron'):
    """Rebated gate, stepped jambs, iron straps, a ring of wedge-shaped voussoirs."""
    radius = width*.5
    t = min(width*.176, .105)
    back = y-.013
    h = shoulder+z
    # Behind each board there is still a dark recess in its open joints.
    def arc(u, d, radius, height):
        return x+radius*cos(u), y-d, h+height*sin(u)

    k.panel([(x-radius, back, z), (x+radius, back, z)] +
            [arc(i*pi/10, .013, radius, rise) for i in range(11)], 'shade')
    for i in range(6):
        a = i/6-.488
        b = (i+1)/6-.512
        points = [(x+a*width, back-.008, z), (x+b*width, back-.008, z)]
        for u in [b, a]:
            points.append((x+u*width, back-.008, h+rise*(1-4*u*u)**.5-.016))
        k.panel(points, wood if i not in (1, 4) else 'tar')
    for fraction in (.21, .78):
        k.box((x, back-.02, z+shoulder*fraction), (width*.974, .023, .042), trim)
    for side in (-1, 1):
        u = x+side*(radius+t*.56)
        for i in range(4):
            k.box((u, y-.026, z+(i+.5)*shoulder*.25),
                  (t*(1.12 if i % 2 else 1.29), .161, shoulder*.25-.006),
                  key if i == 3 else stone)
    for i in range(9):
        a, b = pi*(i+.012)/9, pi*(i+.988)/9
        size = t*(1.36 if i == 4 else 1.)
        block = [arc(a, -.027, radius, rise), arc(a, -.027, radius+size, rise+size),
                 arc(b, -.027, radius+size, rise+size), arc(b, -.027, radius, rise)]
        k.extrude(block, (0, -.159 if i == 4 else -.137, 0), key if i in (1, 4, 7) else stone)


def rake(k, x, y, width, run, rise, n=4, stone='quarry', edge='chalk'):
    """Stairs northwards from the street, with capped cheek walls on both sides."""
    for j in range(n):
        h = .044+rise*(j+1)/n
        k.box((x, y+(j+.5)*run/n, h*.5), (width, run/n-.002, h), stone if j % 2 else edge)
    for s in (-1, 1):
        u = x+s*(width*.5+.046)
        points = [(u-.049, y, .019), (u-.049, y+run, .019),
                  (u-.049, y+run, rise+.118), (u-.049, y, .118)]
        k.extrude(points, (.098, 0, 0), stone)
        k.beam((u, y+.012, .122), (u, y+run, rise+.122), .122, .044, edge)
