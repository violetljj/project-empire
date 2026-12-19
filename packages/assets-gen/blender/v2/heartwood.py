"""Continuous trunk flares for the Blackwood set.

The section through the soil is part of the leader, not a ring of cones.
Keep every junction on the same centreline at edge and interior resolution.
"""
from math import cos, exp, sin, tau
from random import Random

from mathutils import Vector

from mesh import UV_SURFACE, mesh


def interpolate(path, z):
    for a, b in zip(path, path[1:]):
        if b.z >= z:
            return a.lerp(b, max(0, (z-a.z)/(b.z-a.z)))
    return path[-1].copy()


def sections(kind, height, radius, interior):
    # (height in stem radii, mean radius, spread of the load-bearing ridges)
    # The buried ring is narrower than the root plate. No flat cap sits in
    # the same plane as the terrain, and no needle points end above the soil.
    low = [(-.83, 1.09, 1.03), (-.09, 1.11, 1.01), (.092, 1.08, .86),
           (.33, 1.04, .69), (.78, .97, .41), (1.34, .94, .21)]
    if kind == "oak":
        low[0:3] = [(-.52, 1.08, 1.14), (-.12, 1.09, 1.11), (.082, 1.07, 1.05)]
        if not interior:
            low.insert(3, (.192, 1.065, .91))
    elif kind == "birch":
        low = [(-1.38, 1.06, 1.04), (-.12, 1.11, 1.14), (.09, 1.11, .88),
               (.43, 1.05, .58), (.87, 1.01, .32), (1.42, .98, .15)]
    if interior:
        low = [low[0], low[3]]
    foot = [(z*radius, r*radius, flare) for z, r, flare in low]
    if kind == "oak":
        top = [(.43, .96), (.56, .88), (.72, .89), (.86, .77),
               (1.08, .74), (1.24, .64), (1.42, .57), (1.60, .43),
               (1.76, .36), (1.93, .24), (2.2, .067)]
        if interior:
            top = [top[i] for i in (2, 6, 10)]
    elif kind == "birch":
        top = [(.23, 1.01), (.36, 1.04), (.51, .90), (.77, .85),
               (height*.35, .78), (height*.51, .63), (height*.68, .49),
               (height*.82, .34), (height, .15)]
        if interior:
            top = [top[i] for i in (1, 4, 5, 6, 8)]
    else:
        top = [(height*t, r) for t, r in ((.08, .98), (.13, .95), (.21, .88), (.31, .82),
                                          (.43, .71), (.57, .56), (.74, .35), (.90, .15), (1., .03))]
        if interior:
            top = [top[i] for i in (3, 5, 8)]
    return foot + [(z, r*radius, .60*exp(-3.26*z)) for z, r in top]


def wrapped(label, rings, surface, heights):
    """Unwrap along each longitudinal rib, including where the trunk bends."""
    points = [p for row in rings for p in row]
    sections = [(j, i) for j, ring in enumerate(rings) for i in range(len(ring))]
    faces = []
    start = 0
    for lower, upper in zip(rings, rings[1:]):
        n, m = len(lower), len(upper)
        assert n == m or n == 2*m
        for i in range(m):
            a, b = start+i*n//m, start+(i+1)*n//m % n
            c, d = start+n+(i+1) % m, start+n+i
            if n == m:
                faces.append((a, b, c, d))
            else:
                # Spend twice as many edges on the shoulders as on the leader.
                # Each pair of flutes closes into a single ridge without T joints.
                faces.extend(((a, a+1, d), (a+1, c, d), (a+1, b, c)))
        start += n
    faces.extend([tuple(reversed(range(len(rings[0])))), tuple(range(start, len(points)))])
    data = mesh(label, points, faces, surface, smooth=True, auto_uv=False).data
    uv = data.uv_layers.new(name=UV_SURFACE)
    # Below the knees the longest ribs run nearly horizontally. Measuring
    # bark by Z here stretches it to a smear right at the foot. Walk each
    # rib down to the soil and unwrap the widened circumference by arc length.
    grid = []
    for level, ring in enumerate(rings):
        count = len(ring)
        arc = [0.]
        for i in range(count):
            arc.append(arc[-1]+(ring[(i+1) % count]-ring[i]).length)
        grid.append([[.68*arc[i]/arc[-1]+.32*i/count, heights[level]] for i in range(count)])
    for j in reversed(range(len(rings)-1)):
        if heights[j+1] - heights[0] > .75:
            continue
        n, m = len(rings[j]), len(rings[j+1])
        for i, p in enumerate(rings[j]):
            k = i*m//n
            l = (k+1) % m if i*m % n else k
            above = (rings[j+1][k]+rings[j+1][l])*.5
            v = .5*(grid[j+1][k][1]+grid[j+1][l][1])
            grid[j][i][1] = v - (above-p).length*1.12
    for face in data.polygons:
        cap = len(face.vertices) > 4
        if cap:
            face.use_smooth = False
        seam = any(grid[j][i][0] > .67 for j, i in (sections[v] for v in face.vertices))
        for loop in face.loop_indices:
            index = data.loops[loop].vertex_index
            level, side = sections[index]
            if cap:
                a = side*tau/len(rings[level])
                uv.data[loop].uv = (.22*cos(a), .22*sin(a))
            else:
                u, v = grid[level][side]
                uv.data[loop].uv = (1. if side == 0 and seam else u, v)


def centreline(spine, z):
    # Soften elbows without moving the fixed ends carrying the upper sprays.
    centre = interpolate(spine, z)
    if .15 < z < spine[-1].z-.16:
        left = interpolate(spine, z-.14)
        right = interpolate(spine, z+.14)
        centre = centre*.40 + (left+right)*.30
    centre.z = z
    return centre


def leader(species, variant, interior, spine, radius, surface):
    """Torsion, one-sided buttressing and the transition from soil to bole."""
    rng = Random(19417 + variant*103 + {"oak": 7, "pine": 31, "birch": 79}[species])
    height = spine[-1].z
    layers = sections(species, height, radius, interior)
    phase = rng.random()*tau
    # Wide load-bearing shoulders, narrow fissures, and a quiet side.
    ridges = [(phase+a+rng.uniform(-.18, .18), w, strength, rng.uniform(-.35, .27))
              for a, w, strength in [(0., .262, .92), (.84, .23, .51),
                                     (2.52, .35, .91), (3.92, .26, .38), (4.91, .23, .63)]]
    rows, heights = [], []
    for j, (z, size, flare) in enumerate(layers):
        count = 24 if j < 3 else 12
        if species == "pine":
            count = 48 if j < 3 else 24 if j < 6 else 12
        if species == "oak":
            count = 48 if j < 7 else 24
        if interior:
            count = 8
        anchor = centreline(spine, z)
        row = []
        for i in range(count):
            a = tau*i/count + phase + .19*sin(z*2.5+phase) + .084*z
            # Every buttress terminates *below* the same contour. Widen and
            # drift each flute as it climbs into the bark instead of pushing
            # a detached tapered cylinder through the side of the stem.
            lift = max(0., z/radius)
            climb = min(1., lift)
            rib = run = 0.
            for axis, spread, k, bend in ridges:
                delta = a-axis-bend*climb
                shoulder = .015 if species != "oak" else -.041
                u = (1.-cos(delta))/(spread+shoulder+.088*climb)**2
                rib += k*exp(-u)*(.89+.23*u)
                # A handful of ribs sweep forward under the leaf litter. Shift
                # the arc at the knee; the tips disappear back into the buried
                # ring rather than hanging off the bole as separate cones.
                toe = delta + bend*(.61 - 1.9*min(.32, lift))
                knee = exp(-(1.-cos(toe))/(.172+.17*climb)**2)
                run += k**2*knee*exp(-(lift/(.22+.15*k))**1.36)
            twist = .055*sin(3*a+1.6*z) + .034*sin(7*a-1.77*z) + .017*cos(11*a-1.2*z)
            reach = .58 if species == "oak" else (.68 if species == "pine" else .55)
            width = size*(1 + twist) + radius*(flare*rib + reach*run)
            offset = Vector((cos(a)*width, sin(a)*width*.935, 0))
            if 0 < z < height*.88:
                offset.z = min(size*.105, z*.22)*sin(3*a+1.85*z)
            row.append(anchor + offset)
        rows.append(row)
        heights.append(z / (.88 if species != "birch" else .96) + variant*.27)
    wrapped("One-piece stem and root collar", rows, surface, heights)


def branch(label, path, radii, bark, sides):
    """A branch collar carries the bark through a fork instead of showing a cylinder cap."""
    path = [Vector(p) for p in path]
    axis = (path[1]-path[0]).normalized().orthogonal().normalized()
    rings, heights = [], []
    for j, p in enumerate(path):
        direction = (path[min(j+1, len(path)-1)]-path[max(j-1, 0)]).normalized()
        axis = (axis-direction*direction.dot(axis)).normalized()
        side = direction.cross(axis)
        a = [tau*i/sides for i in range(sides)]
        rings.append([p + radii[j]*(1.+.07*sin(t*3+.6*j))*(cos(t)*axis+sin(t)*side) for t in a])
        heights.append(path[0].z if j == 0 else heights[-1]+(p-path[j-1]).length)
    wrapped(label, rings, bark, heights)
