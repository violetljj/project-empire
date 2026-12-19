"""Small astronomical instruments, laid out in the actual plane of observation."""
from math import cos, sin, pi, tau

from book import plus, factor, cross
from bastion_battery import Front


def bay(x, y, yaw=0.):
    a, b = cos(yaw), sin(yaw)
    return Front((x-a, y-b), (x+a, y+b))


class Dial:
    def __init__(self, at, angle=-pi/4, tilt=pi/2):
        self.at = at
        a, b, c, d = cos(angle), sin(angle), cos(tilt), sin(tilt)
        self.u = (a, b, 0.)
        self.v = (-b*c, a*c, d)
        self.n = cross(self.u, self.v)

    def __call__(self, x, y, h=0.):
        return plus(plus(self.at, factor(self.u, x)), plus(factor(self.v, y), factor(self.n, h)))

    def p(self, angle, r, h=0.):
        return self(r*cos(angle), r*sin(angle), h)

    def disc(self, k, radius, height, mat, z=0., n=16):
        k.extrude([self.p(i*tau/n, radius, z) for i in range(n)], factor(self.n, height), mat)

    def hoop(self, k, radius, width, depth, mat='gold', *, z=0., start=0., end=tau, n=24):
        """Closed rectangular cross-section; only an open arc needs end caps."""
        for i in range(n+1):
            a = start+(end-start)*i/n
            ring = [self.p(a, radius+width*t*.5, z+depth*s*.5)
                    for t, s in [(-1, -1), (-1, 1), (1, 1), (1, -1)]]
            if i:
                k.join(old, ring, mat)
            elif end-start < tau-.0001:
                k.panel(ring[::-1], mat)
            old = ring
        if end-start < tau-.0001:
            k.panel(old, mat)

    def marks(self, k, radius, length, z, mat, count, *, start=0., end=tau, major=4):
        """Paired chisel widths keep a scale legible on a raked view."""
        for i in range(count):
            a = start+(end-start)*(i+.5)/count
            size = length if not i % major else .581*length
            half = (end-start)/count*(.205 if not i % major else .125)
            k.panel([self.p(a-half, radius-size, z), self.p(a-half, radius, z),
                     self.p(a+half, radius, z), self.p(a+half, radius-size, z)], mat)


def orb(k, c, r, mat='gold', n=10, rows=6):
    x, y, z = c
    for j in range(1, rows):
        a = pi*j/rows
        ring = [(x+r*sin(a)*cos(i*tau/n), y+r*sin(a)*sin(i*tau/n), z-r*cos(a))
                for i in range(n)]
        if j > 1:
            k.join(old, ring, mat)
        else:
            for i in range(n):
                k.panel([ring[i], ring[i-1], (x, y, z-r)], mat)
        old = ring
    for i in range(n):
        k.panel([old[i-1], old[i], (x, y, z+r)], mat)


def lectern(k, at, width=.752, *, yaw=-pi/4, cover='wine', chart=False):
    """A real open folio with lifted leaves and rubric; or a weighted star chart."""
    x, y, z = at
    f = bay(x, y, yaw)
    w = width
    rise = w*.716
    for side in (-1, 1):
        for t in (-1, 1):
            k.beam(f(side*w*.317, t*w*.238, z), f(side*w*.317, -t*w*.152, z+rise),
                   .059, .057, 'tar')
        f.bar(k, side*w*.317, 0., z+.027, .083, w*.574, .054, 'oak')
    f.bar(k, 0., 0., z+rise*.419, w*.818, .073, .076, 'cut')
    d = Dial((x, y, z+rise), yaw, .287)

    def leaf(a, b, low, high, height, colour, thick=0.):
        pts = [d(u*w, v*w, h*w) for u, v, h in [(a, low, height), (b, low, height),
                                                (b, high, height), (a, high, height)]]
        if thick:
            k.extrude(pts, factor(d.n, thick*w), colour)
        else:
            k.panel(pts, colour)

    leaf(-.52, .52, -.328, .328, -.052, 'oak', .082)
    leaf(-.462, .462, -.307, .293, .029, cover, .039)
    if chart:
        leaf(-.435, .435, -.284, .272, .073, 'snow', .023)
        for s in (-1, 1):
            k.beam(d(s*w*.401, -w*.286, w*.093), d(s*w*.401, w*.282, w*.093),
                   .047, .051, 'cut', True)
        coords = [(-.315, .052), (-.221, .147), (-.062, .038), (.052, .085),
                  (.197, -.017), (.277, -.171)]
        for i, (u, v) in enumerate(coords):
            p = d(u*w, v*w, .111*w)
            if i:
                k.beam(prev, p, .018, .021, 'indigo')
            k.drum((p[0], p[1], p[2]-.021), .024, .027, .035, 6, 'madder' if i % 2 else 'gold')
            prev = p
        for j in range(4):
            a = -.103-.039*j
            leaf(-.314, -.112+.047*sin(j), a, a+.017, .101, 'oak')
        for j in range(8):
            a = j*pi/4
            span = .104 if j % 2 == 0 else .065
            k.panel([d((.222+t*cos(b))*w, (.153+t*sin(b))*w, .101*w)
                     for t, b in [(.019, a-1.1), (span, a), (.019, a+1.1)]], 'madder')
        return
    for s in (-1, 1):
        for a, b, p, q in [(0., .118, .081, .124), (.118, .426, .124, .091)]:
            def page(u, v, offset=0.):
                h = p+(q-p)*(u-a)/(b-a)+offset
                return d(s*u*w, v*w, h*w)
            k.extrude([page(a, -.267, -.036), page(b, -.267, -.036),
                       page(b, .264, -.036), page(a, .264, -.036)][::s],
                      factor(d.n, .036*w), 'linen' if s < 0 else 'plaster')
            if a:
                for j in range(6):
                    v = .187-.072*j
                    u = .354+.036*sin(7*j+s)
                    k.panel([page(.144, v, .006), page(u, v, .006),
                             page(u, v+.021, .006), page(.144, v+.021, .006)][::s],
                            'madder' if not j else 'oak')
    k.beam(d(0., -w*.33, w*.08), d(0., w*.264, w*.08), .023, .019, 'madder')
    k.beam(d(0., -w*.33, w*.08), d(.043, -w*.319, -w*.159), .023, .019, 'madder')
