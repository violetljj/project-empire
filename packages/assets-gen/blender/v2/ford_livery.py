"""Council cloth, bronze and enamel on the existing guild atlas.

The ward kit records individual panels for the patina bake. Rejoin the
authored grid inside each material afterwards. Continuous frames for the
fabric and turned castings, without rounding adjacent masonry or joinery.
"""
from math import cos, pi, sin

import numpy as np
from aegis_keel_dyes import INDEX


def sheet(k, warp, weft, point, material, *, lathe=None):
    u, v = np.meshgrid(warp, weft)
    grid = [[point(a, b) for a in warp] for b in weft]
    loops = []
    for j in range(len(weft) - 1):
        for i in range(len(warp) - 1):
            mat = material(i, j)
            corners = [(j, i), (j + 1, i), (j + 1, i + 1), (j, i + 1)]
            for side in ((1,) if lathe else (1, -1)):
                for row, col in corners:
                    loops.append((row, col, side, mat))
                k.panel([grid[row][col] for row, col in corners], mat)
                corners.reverse()
    if not hasattr(k, 'liveries'):
        k.liveries = []
    k.liveries.append((len(k.verts) - len(loops), u, v, loops, lathe))
    return grid


def banner(k, x, y, z, w, h):
    """Weighted point, two raised pleats and a narrow turned binding."""
    phase = 0.41 * sin(8.1 * x)

    def cut(u, v):
        t = 2. * u - 1.
        fulness = sin(pi * v * 0.79)
        pleat = cos(1.96 * pi * t + phase + 1.23 * v)
        # No wind at the rod. On the skirt, draw in the shoulders so
        # that both rows of the terminal chevron follow the same fall.
        width = 1. - 0.089 * fulness - 0.118 * v ** 5
        depth = 0.009 + v * 0.035 + w * fulness * (0.143 + 0.106 * pleat)
        fall = v + 0.028 * fulness * (1. - t * t)
        fall += max(0., (v - 0.55) / 0.45) * (1. - abs(t)) * min(0.128, 0.41 * w / h)
        return (x + 0.5 * w * width * t + 0.022 * v * sin(phase - 3. * v),
                y - depth, z - h * fall)

    def brocade(i, j):
        if i in (0, 7) or j == 6:
            return 'gold'
        return 'linen' if j == 4 else 'team'

    sheet(k, [0., .069, .23, .368, .50, .632, .77, .931, 1.],
          [0., .113, .36, .64, .821, .858, .956, 1.], cut, brocade)
    k.beam((x - .68*w, y, z), (x + .68*w, y, z), .041, .042, 'gold')
    for side in (-1, 1):
        u = x + side * w * .559
        k.beam((u, y + .097, z - .048), (u, y - .011, z + .014), .028, .033, 'tar')


def flying(k, x, y, top):
    """A longer, forked pennon reserved for the mounted royal watch."""
    # Repeat the pierced shield on the gable as inlaid linen. Shape its
    # corners in the weave itself; there is no coplanar emblem mesh.
    def brocade(i, j):
        if j in (0, 7):
            return 'gold'
        if 2 <= i <= 5 and 2 <= j <= 5 and (i in (2, 5) or j in (2, 5)):
            return 'linen'
        return 'team'

    def cut(t, u):
        if .202 <= t <= .442 and .2 <= u <= .67:
            peak = max(0., 1. - abs(t - .322) / .12)
            t += (.322 - t) * max(0., u - .3) * 1.32
            u += peak * (.122 if u > .54 else -.065 if u < .39 else .008)
        fold = sin(t * 7.04 + 1.24 * u)
        notch = max(0., 1. - 2. * abs(u - .5)) * max(0., (t - .64) / .36)
        length = t - .249 * notch
        flutter = .109 * fold + .026 * cos(14. * t - 4. * u)
        fall = .19 * length - .083 * length * sin(8. * t + u)
        return (x - 1.515 * length, y + .308 * length + t * flutter,
                top - .142 - .568 * u - fall)

    sheet(k, [0., .094, .202, .235, .322, .409, .442, .541, .64, .754, .875, .949, 1.],
          [0., .069, .224, .302, .44, .556, .645, .93, 1.], cut, brocade)


def turning(k, x, y, z, scale, section, count, *, forward=False, shape=None):
    """Closed sweep. Each profile lists radius, height, light and material."""
    def cut(t, row):
        radius, h = section[round(row * (len(section) - 1))][:2]
        a = (1. - t) * 2. * pi if t else 0.
        if shape:
            radius, h = shape(radius, h, a)
        across = x + scale*radius*cos(a)
        up, height = scale*radius*sin(a), scale*h
        return (across, y-height, z+up) if forward else (across, y+up, z+height)

    grid = sheet(k, np.linspace(0., 1., count + 1), np.linspace(0., 1., len(section)),
                 cut, lambda i, j: section[j][3], lathe=section)
    # The rim is clockwise, with a repeated vertex at the UV seam.
    k.panel(grid[0][:-1], 'shade')
    k.panel(grid[-1][-2::-1], section[-1][3])


def cask(k, x, y, z, s):
    """Bulging staves, two dark hoops, inset head."""
    turning(k, x, y, z, s, [
        (.148, .001, .55, 'oak'), (.158, .063, .79, 'tar'),
        (.162, .094, .95, 'oak'), (.17, .21, .96, 'oak'),
        (.162, .332, .83, 'tar'), (.157, .36, .89, 'oak'),
        (.149, .416, 1., 'cut'), (.13, .416, .91, 'tar'),
        (.127, .407, .72, 'oak')
    ], 14)


def sheaf(k, x, y, z, scale, mat='linen'):
    """Gravity draws the weight down; the gathers return at the cord."""
    def gather(radius, h, a):
        fold = cos(5.*a + h*3.2 + 5.*x)
        asymmetry = .037*sin(2.*a + .83) + .023*sin(3.*a + h)
        pinch = .024 + .14*max(0., (h-.239)/.18)
        return (radius*(1. + asymmetry + pinch*fold),
                h + .016*fold*max(0., (h-.353)/.066))

    turning(k, x, y, z, scale, [
        (.12, 0., .43, mat), (.168, .063, .64, mat),
        (.181, .158, .82, mat), (.154, .26, .97, mat),
        (.088, .311, .83, mat), (.055, .341, .72, 'tar'),
        (.049, .361, .69, mat), (.075, .416, 1., mat),
        (.041, .405, .57, 'shade')
    ], 12, shape=gather)


def shield_rim(k, x, y, z, r, field):
    """A turned wood backing, rolled brass edge and inset enamel."""
    turning(k, x, y, z, 1., [
        (.93*r, 0., .56, 'cut'), (r, .065, .74, 'gold'),
        (.963*r, .102, 1., 'gold'), (.849*r, .117, .88, 'gold'),
        (.817*r, .107, .5, field)
    ], 20, forward=True)


def bell(k, x, y, bottom, s):
    """Cast bronze with a hollow mouth, raised cords and an oxidised groove.
    Continuous normals around each ring keep the high light off panel seams.
    """
    from ford_spur_wood import pier

    turning(k, x, y, bottom, s, [
        (.135, .155, .21, 'tar'), (.294, .064, .30, 'tar'),
        (.388, .006, .59, 'gold'),
        (.436, .04, 1., 'gold'), (.428, .07, .80, 'gold'),
        (.355, .132, .59, 'jade'),
        (.343, .164, .75, 'gold'), (.341, .175, 1., 'gold'),
        (.325, .197, .77, 'gold'), (.294, .321, .79, 'gold'),
        (.271, .489, .76, 'gold'), (.279, .537, .93, 'gold'),
        (.266, .557, .65, 'gold'), (.254, .634, .78, 'gold'),
        (.216, .696, .85, 'gold'),
        (.077, .747, .6, 'gold'),
    ], 18)
    # The tongue continues beyond the mouth into the crown of the bell.
    turning(k, x, y, bottom, s, [
        (.021, -.081, .44, 'gold'), (.059, -.043, .66, 'gold'),
        (.051, .014, .58, 'tar'), (.034, .039, .7, 'tar'),
        (.045, .17, .5, 'tar'),
    ], 9)
    pier(k, x, y, bottom + .691*s, .22*s, .16*s, .154*s, 'gold')
    k.box((x, y, bottom + .898*s), (.482*s, .216*s, .124*s), 'tar')


def lance(k, x, y, z, top):
    """Bronze leaf on a bound blackwood pole at the watch."""
    h = top - z
    turning(k, x, y, z, 1., [
        (.041, -.083, .47, 'tar'), (.039, .179, .84, 'gold'),
        (.052, .197, 1., 'gold'), (.043, .234, .74, 'tar'),
        (.035, h-.772, .78, 'gold'), (.046, h-.748, 1., 'gold'),
        (.035, h-.702, .61, 'tar'), (.034, h-.16, .83, 'gold'),
        (.048, h-.122, 1., 'gold'), (.032, h-.078, .64, 'gold'),
        (.055, h-.027, 1., 'gold'), (.049, h+.015, .93, 'gold'),
        (.007, h+.133, .84, 'gold'),
    ], 10)


def unit(values):
    return values / np.linalg.norm(values, axis=-1, keepdims=True)


def settle(k, verts, triangles, colours):
    """Keep different vertex IDs for the reverse and the metallic selvedge.
    Corner positions are read *after* the kit's ground and centring transforms.
    The existing GLB writer removes the unreferenced face-corner records.
    """
    remap = np.arange(len(verts), dtype=triangles.dtype)
    for first, u, v, loops, lathe in k.liveries:
        points = np.empty(u.shape + (3,))
        for n, (j, i, _, _) in enumerate(loops, first):
            points[j, i] = verts[n, :3]
        down, across = np.gradient(points, v[:, 0], u[0], axis=(0, 1))
        if lathe:
            # Both sides of the texture seam use the same grazing normal.
            across[:, 0] = across[:, -1] = points[:, 1] - points[:, -2]
        normal = unit(np.cross(down, across))
        tangent = unit(across)
        if lathe:
            # A work-darkened waist and sun on the proud edges of cast bronze.
            tone = np.array([row[2] for row in lathe])[:, None]
            tone = tone * (.933 + .051*np.sin(6.*pi*u + 3.*v) + .015*np.sin(10.*pi*u))
        else:
            # Only modulate the light. The actual dye comes from the player.
            tone = .76 + .12*np.cos(4.*pi*u + 1.2*v) - .20*np.exp(-v*13.)
            tone -= .135*np.exp(-((v - .86) / .071)**2)
        seam = {}
        for n, key in enumerate(loops, first):
            j, i, side, colour = key
            remap[n] = seam.setdefault(key, n)
            tile = INDEX[colour]
            uv = ((tile % 6 + .14 + .72 * u[j, i]) / 6,
                  (tile // 6 + .09 + .82 * v[j, i]) / 6)
            verts[n, 3:6] = side * normal[j, i]
            verts[n, 6:10] = (*uv, *uv)
            verts[n, 10:14] = (*tangent[j, i], -side)
            value = tone[j, i]
            if not lathe and colour != 'team':
                value = .72 + .26*value
            colours[n, :3] = value
    return remap[triangles]
