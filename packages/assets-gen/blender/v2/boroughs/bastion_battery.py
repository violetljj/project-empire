"""Earthworks with masonry revetments and splayed internal embrasures.

The outer plan runs anti-clockwise. Each battery can be a different polygon;
a port is cut into the actual wall, not a dark plate pasted onto the glacis.
"""
from math import cos, sin, hypot, pi
from bastion_standards import standard


class Front:
    """One straight bay of a wall. Along the bay, out towards the field, up."""
    def __init__(self, a, b):
        self.x, self.y = (a[0]+b[0])*.5, (a[1]+b[1])*.5
        dx, dy = b[0]-a[0], b[1]-a[1]
        self.length = hypot(dx, dy)
        self.axis = dx/self.length, dy/self.length

    def __call__(self, u, out, h):
        dx, dy = self.axis
        return self.x+dx*u+dy*out, self.y+dy*u-dx*out, h

    def bar(self, k, u, out, h, w, d, rise, mat):
        k.beam(self(u-w/2, out, h), self(u+w/2, out, h), d, rise, mat)

    def hang(self, k, style, h, w=.46, fall=.64, *, u=0., out=.096):
        standard(k, style, self(u, out, h), w, fall, axis=self.axis)


def _row(plan, radius, z):
    return [(radius*x, radius*y, z) for x, y in plan]


def bays(plan, radius=1.):
    pts = _row(plan, radius, 0.)
    return [Front(a, b) for a, b in zip(pts, pts[1:]+pts[:1])]


def _embrasure(k, f, start, end, z, h, mat, reveal, arch):
    # Internal shaft has a narrower throat and a raised sill for traversing
    # the crossbow or artillery behind it. The masonry continues between cuts.
    w = min((end-start)*.33, .246)
    x = (start+end)*.5
    low, spring = z+h*.142, z+h*(.575 if arch else .759)

    def face(a, b, c, d):
        k.panel([f(a, 0, c), f(b, 0, c), f(b, 0, d), f(a, 0, d)], mat)

    face(start, x-w, z, z+h)
    face(x+w, end, z, z+h)
    face(x-w, x+w, z, low)
    if arch:
        archway = [(x+w*cos(i*pi/6), spring+h*.292*sin(i*pi/6)) for i in range(7)]
    else:
        archway = [(x+w, spring), (x+w*.74, spring+h*.095),
                   (x-w*.74, spring+h*.095), (x-w, spring)]
    for (a,b),(c,d) in zip(archway, archway[1:]):
        k.panel([f(c,0,d), f(a,0,b), f(a,0,z+h), f(c,0,z+h)], mat)
    border = [(x-w, low), (x+w, low)]+archway

    def arch_cut(depth, width, height):
        return [f(x+(u-x)*width, -depth, (v-z-h*.50)*height+z+h*.50) for u,v in border]
    rim = arch_cut(0., 1., 1.)
    bevel = arch_cut(.043, .88, .87)
    throat = arch_cut(.207, .49, .54)
    k.join(rim, bevel, reveal)
    k.join(bevel, throat, 'sill' if arch else 'tar')
    k.panel(throat, 'shade')


def battery(k, plan, profile, slots, *, reveal='quarry', arch=False):
    """A radial contour, then courses (elevation, scale, material).

    A colon marks the gun deck. A single vertical face can have several ports.
    """
    z, r, _ = profile[0]
    row = _row(plan, r, z)
    k.panel(row[::-1], profile[1][-1])
    for h, radius, mat in profile[1:]:
        top = _row(plan, radius, h)
        if mat.startswith(':'):
            assert radius == r and len(slots) == len(plan)
            for f, n in zip(bays(plan, r), slots):
                if not n:
                    a = f.length*.5
                    k.panel([f(-a,0,z), f(a,0,z), f(a,0,h), f(-a,0,h)], mat[1:])
                for i in range(n):
                    pitch = f.length/n
                    u = i*pitch-f.length*.5
                    _embrasure(k, f, u, u+pitch, z, h-z, mat[1:], reveal, arch)
        else:
            k.join(row, top, mat)
        z, r, row = h, radius, top
    k.panel(row, profile[-1][-1])
    return bays(plan, r)


def belt(k, plan, z, r, deep, rise, mat, *, cap=None, sole=True):
    """A mitred ring, including under the eaves. No coplanar laps at the corners."""
    outer = _row(plan, r, z)
    lip = _row(plan, r, z+rise)
    back = _row(plan, r-deep, z+rise)
    inner = _row(plan, r-deep, z)
    k.join(outer, lip, mat)
    k.join(lip, back, cap or mat)
    k.join(back, inner, mat)
    if sole:
        k.join(inner, outer, mat)


def parapet(k, plan, z, r, mat, *, rise=.19, deep=.145, cap=None):
    belt(k, plan, z-.012, r, deep, rise+.012, mat, cap=cap, sole=False)
    return bays(plan, r)


def teeth(k, f, z, n, stone, cap='quarry', *, rise=.258, depth=.181,
          fill=.61, tilt=.027, shift=0.):
    """Broad merlons, their tops shed water outwards."""
    pitch = f.length/n
    for i in range(n):
        u = (i+.5)*pitch-f.length*.5+shift
        dx = pitch*fill*.5
        foot = [f(u+a*dx, b, z-.012) for a,b in ((-1,.004),(1,.004),(1,-depth),(-1,-depth))]
        top = [f(u+a*(dx-.015), b, z+rise+c)
               for a,b,c in ((-1,-.003,0),(1,-.003,0),(1,-depth,tilt),(-1,-depth,tilt))]
        k.join(foot, top, stone)
        if cap:
            k.extrude(top, (0., 0., .038), cap)
        else:
            k.panel(top, stone)


def stair(k, f, sill, u, start, end, w, height, n=6, stone='quarry', rail='cut'):
    """Climb away from the field; land between two continuous raking copings."""
    d = (start-end)/n
    for j in range(n):
        lift = (j+1)*height/n
        f.bar(k, u, start-d*(j+.5), sill+lift*.5-.004,
              w, d-.003, lift+.008, stone if j % 3 else 'sill')
    for s in (-1,1):
        a = u+s*(w*.5+.018)
        k.beam(f(a,start,sill+.072), f(a,end,sill+height+.072), .081, .094, rail)


def hinged(k, f, u, z, w=.39, h=.63, *, out=.026, frame='cut'):
    """A shaded planked sally port with two strap hinges and a projecting lintel."""
    f.bar(k, u, out, z+h*.47, w+.081, .092, .94*h, 'tar')
    for i in range(5):
        f.bar(k, u+w*(i-2)*.175, out+.049, z+h*.466, w*.171, .022, h*.85,
              'oak' if i % 2 else 'cut')
    for a in [-1,1]:
        f.bar(k, u+a*(w+.055)*.5, out+.037, z+h*.471, .076, .128, h, frame)
    for v in (.192, .666):
        f.bar(k, u, out+.065, z+h*v, w*.86, .026, .044, 'iron')
    f.bar(k, u, out+.026, z+h*.95, w+.207, .166, .092, frame)
    f.bar(k, u, out+.056, z+.035, w+.133, .167, .064, 'sill')
