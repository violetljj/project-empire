"""Building kit in Blender metres (+Z up, south/front at -Y).

Panels own their loops. Hard edges, local UVs and material wear survive
triangulation. No bpy dependency here: every design can be surveyed cheaply.
"""
from math import cos, sin, sqrt, pi, tau


def plus(a, b):
    return tuple(x+y for x, y in zip(a, b))


def factor(v, s):
    return tuple(i*s for i in v)


def unit(a):
    l = sqrt(sum(i*i for i in a))
    if l < 1.e-8:
        raise ValueError('Collapsed beam')
    return factor(a, 1/l)


def cross(a, b):
    x, y, z = a
    r, s, t = b
    return y*t-z*s, z*r-x*t, x*s-y*r


class Kit:
    def __init__(self):
        self.verts, self.faces, self.mats = [], [], []
        self.stones, self.pots = [], []
        self.doors = []
        self.court = None

    def panel(self, points, mat):
        idx = len(self.verts)
        self.verts.extend(tuple(p) for p in points)
        self.faces.append(tuple(range(idx, len(self.verts))))
        self.mats.append(mat)

    def sheet(self, points, mat):
        self.panel(points, mat)
        self.panel(points[::-1], mat)

    def join(self, low, high, mat):
        for i, p in enumerate(low):
            self.panel([low[i-1], p, high[i], high[i-1]], mat)

    def extrude(self, points, delta, mat):
        top = [plus(a, delta) for a in points]
        self.panel(points[::-1], mat)
        self.panel(top, mat)
        self.join(points, top, mat)

    def box(self, at, size, mat):
        self.stones.append(len(self.faces))
        x, y, z = at
        w, d, h = (a*.5 for a in size)
        self.extrude([(x-w, y-d, z-h), (x+w, y-d, z-h),
                      (x+w, y+d, z-h), (x-w, y+d, z-h)], (0, 0, 2*h), mat)

    def beam(self, a, b, width, depth, mat, bevel=False):
        delta = tuple(y-x for x, y in zip(a, b))
        axis = unit(delta)
        right = unit(cross(axis, (0, 0, 1) if abs(axis[2]) < .998 else (0, 1, 0)))
        up = factor(cross(axis, right), depth/2)
        right = factor(right, width/2)
        p = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
        if bevel:
            p = [(-1, -1), (1, -1), (1, .58), (.62, 1), (-.62, 1), (-1, .58)]
        self.extrude([plus(a, plus(factor(right, r), factor(up, t))) for r, t in p], delta, mat)

    def drum(self, base, r_bottom, r_top, height, n, mat):
        x, y, z = base

        def ring(r, h):
            return [(x+cos(i*tau/n)*r, y+sin(i*tau/n)*r, z+h) for i in range(n)]

        bottom, top = ring(r_bottom, 0), ring(r_top, height)
        if r_bottom:
            self.panel(bottom[::-1], mat)
        if r_top:
            self.panel(top, mat)
        if r_bottom and r_top:
            self.join(bottom, top, mat)
        elif r_bottom:
            for i in range(n):
                self.panel((bottom[i-1], bottom[i], top[i]), mat)
        else:
            for i in range(n):
                self.panel((bottom[i], top[i], top[i-1]), mat)

    def dome(self, base, r, height, n, mat, rings=4):
        x, y, z = base
        prev = (r, 0.)
        for i in range(1, rings+1):
            t = pi*.5*i/rings
            radius, h = (r*cos(t) if i < rings else 0.), height*sin(t)
            a, b = prev
            for j in range(n):
                u, v = tau*(j-1)/n, tau*j/n
                corners = [(x+a*cos(u), y+a*sin(u), z+b), (x+a*cos(v), y+a*sin(v), z+b),
                           (x+radius*cos(v), y+radius*sin(v), z+h)]
                if radius:
                    corners.append((x+radius*cos(u), y+radius*sin(u), z+h))
                self.panel(corners, mat)
            prev = (radius, h)

    def arch(self, at, r, thick, depth, mat, n=9, rise=None):
        x, y, z = at
        h = rise if rise is not None else r

        def p(i, t):
            a = pi*i/n
            return x+(r+t)*cos(a), y+depth*.5, z+(h+t)*sin(a)

        for i in range(n):
            self.extrude([p(i, 0), p(i, thick), p(i+1, thick), p(i+1, 0)], (0, -depth, 0), mat)

    def roof(self, at, w, d, rise, mat, trim='tar', hip=0., sweep=0., axis='x'):
        x, y, z = at
        if axis == 'y':
            w, d = d, w
        ridge = max(.028, w/2-hip)
        sides = 4 if sweep else 1
        slopes = 3 if sweep else 1

        def roof_point(u, t):
            v = abs(t)
            dx = u*(ridge*(1-v)+w*.5*v)
            dy = t*d*.5
            drape = v*(1.-v)*.37*rise if sweep else 0.
            dz = rise*(1.-v)-drape+sweep*u*u*(.35+.65*v)
            return (x+dx, y+dy, z+dz) if axis == 'x' else (x-dy, y+dx, z+dz)

        lip = min(w*.053, d*.055, .064)
        for i in range(sides):
            a, b = 2*i/sides-1, 2*(i+1)/sides-1
            self.beam(roof_point(a, 0), roof_point(b, 0), lip*1.35, lip*1.3, trim)
            for end in [-1, 1]:
                for j in range(slopes):
                    p, q = end*j/slopes, end*(j+1)/slopes
                    corners = [roof_point(a, p), roof_point(a, q),
                               roof_point(b, q), roof_point(b, p)]
                    self.panel(corners if end < 0 else corners[::-1], mat)
                    self.panel(corners[::-1] if end < 0 else corners, trim)
                self.beam(roof_point(a, end), roof_point(b, end), lip, lip, trim)
        for end in [-1, 1]:
            for side in [-1, 1]:
                for j in range(slopes):
                    u = roof_point(side, end*j/slopes)
                    v = roof_point(side, end*(j+1)/slopes)
                    self.beam(u, v, lip, lip, trim)
                    if hip > 0:
                        # Close the swept flank with its own centre spline.
                        centre = (u[0], y, u[2]) if axis == 'x' else (x, u[1], u[2])
                        far = (v[0], y, v[2]) if axis == 'x' else (x, v[1], v[2])
                        face = [u, v, far] + ([centre] if j else [])
                        self.sheet(face, mat)

    def cloth(self, at, w, d, fall, sag, mat, edge):
        x, y, z = at

        def pt(i, j):
            u, v = i*.5-1., j/3
            curve = (1.-u*u)*.59 + 1.64*v*(1-v)
            return x+u*w/2, y+d*(.5-v), z-fall*v-sag*curve

        for i in range(4):
            for j in range(3):
                self.sheet([pt(i,j), pt(i,j+1), pt(i+1,j+1), pt(i+1,j)], mat)
            a, b = pt(i, 3), pt(i+1, 3)
            self.sheet([a, plus(a, (0, 0, -.06)), plus(b, (0, 0, -.06)), b], edge)

    def door(self, x, y, z, w, h):
        self.box((x, y, z+h*.5), (w, .044, h), 'shade')
        self.doors.append(self.faces[-6])
        self.box((x, y-.022, z+h*.45), (w*.8, .026, h*.9), 'oak')
        for t in [.18, .7]:
            self.box((x, y-.041, z+h*t), (w*.77, .017, .032), 'tar')
        self.box((x, y-.007, z+h), (w+.06, .085, .046), 'cut')

    def window(self, x, y, z, w, h, trim='oak'):
        self.box((x, y, z+h*.5), (w, .036, h), 'shade')
        for v in [-.49, 0., .49]:
            self.box((x+v*w, y-.022, z+h*.5), (.024, .038, h), trim)
        for v in [0., 1.]:
            self.box((x, y-.025, z+v*h), (w+.076, .065, .037), trim)

    def crate(self, x, y, z, w=.31, d=.26, h=.26):
        self.box((x, y, z+h*.47), (w, d, h*.94), 'oak')
        for u in [-1, 1]:
            self.box((x+u*w*.409, y, z+h/2), (min(w*.15,.049), d+.012, h), 'cut')
            self.box((x, y-d*.518, z+h*(.5+u*.39)), (w, .016, h*.145), 'cut')

    def pot(self, x, y, z, r=.12, h=.22, mat='clay'):
        start = len(self.faces)
        self.drum((x, y, z), r*.58, r, h*.57, 7, mat)
        self.drum((x, y, z+.57*h), r, r*.53, h*.43, 7, mat)
        self.drum((x, y, z+h), r*.34, r*.34, .004, 5, 'shade')
        self.pots.append((start, len(self.faces)))

    def shrub(self, x, y, z, r=.20, flower='blossom'):
        # Flat colour would turn the spray into a hedge block. Offset rounded clusters,
        # warm on top with a cool recess under the outer growth.
        for i in range(5):
            a = i*2.4+1.
            u, v = x+cos(a)*r*.51, y+sin(a)*r*.51
            h = z + r*(.12+.12*(i%3))
            self.drum((u, v, h-r*.11), r*.45, 0, r*.73, 5, ['sage','leaf','turf','leaf','sage'][i])
            if flower and i%2 == 0:
                self.drum((u, v, h+r*.44), r*.21, 0, r*.32, 4, flower)

    def tris(self):
        return len(self.verts)-2*len(self.faces)
