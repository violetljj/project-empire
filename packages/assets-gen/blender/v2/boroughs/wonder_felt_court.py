"""Smaller, lighter guest gers, curving verandas and a wind-combed white tug."""
from math import cos, sin, pi, tau


def guest(k, x, y, r, angle, edge):
    """A shallow ger turning towards the path. Its weather skirt stops at the door."""
    n = 16

    def local(u, v, z):
        return x+u*cos(angle)-v*sin(angle), y+u*sin(angle)+v*cos(angle), .627+z*r

    def pt(i, d, h):
        a = i*tau/n
        return local(r*d*sin(a), -r*d*cos(a), h)

    rings = [(.945, -.026), (.99, .122), (.968, .777), (.971, .901), (.952, .976),
             (1.034, .981), (1.006, 1.09), (.727, 1.237), (.351, 1.511), (.21, 1.55)]
    for j, mat in enumerate(['tar', 'felt', edge, 'linen', 'tar', 'honey', 'felt', 'linen', edge]):
        for i in range(n):
            if j < 4 and i in (0, n-1):
                continue
            k.panel([pt(i,*rings[j]), pt(i+1,*rings[j]), pt(i+1,*rings[j+1]), pt(i,*rings[j+1])], mat)
    k.drum(local(0., 0., 1.51), .232*r, .195*r, .142*r, 10, 'tar')
    k.drum(local(0., 0., 1.646), .172*r, .092*r, .051*r, 10, 'shade')
    for i in range(2, n, 4):
        a = pt(i, 1.007, 1.051)
        k.beam(a, pt(i, 1.173, .003), .021, .026, 'tar')
        k.beam(a, pt(i, .283, 1.571), .021, .022, 'cut')
    for s in (-1, 1):
        k.beam(local(.363*r*s, -.926*r, -.011), local(.357*r*s, -.926*r, 1.046), .065, .065, 'oak')
    for j in range(5):
        u, v = r*(j-2.5)*.142, r*(j-1.5)*.142
        mat = 'shade' if j == 2 else edge
        k.panel([local(u,-.847*r,.0), local(v,-.847*r,.0),
                 local(v,-.854*r,.967), local(u,-.854*r,.967)], mat)
    k.beam(local(-.426*r,-.945*r,.884), local(.426*r,-.945*r,.884), .085, .088, 'cut', True)
    k.beam(local(-.336*r,-.948*r,.087), local(.336*r,-.948*r,.087), .071, .085, 'oak')


def arcade(k, s):
    """Side benches in the cool gallery between the two guest gers."""
    def pt(t, v, drop=0.):
        y = .679*t-.166
        outer = 2.825-.058*t*t
        inner = (1.809**2-(y-.36)**2)**.5
        x = inner+(outer-inner)*v
        h = 2.217-.337*v-.488*v*(1-v)-(.056+.051*v)*(1.-cos(t*tau))
        return x*s, y, h-drop

    for j in range(-6, 6):
        a, b = j/4, (j+1)/4
        for row in range(3):
            u, v = row/3, (row+1)/3
            k.sheet([pt(a,u),pt(a,v),pt(b,v),pt(b,u)], 'felt' if row < 2 else 'wine')
        k.sheet([pt(a,1.),pt(a,1.,.137),pt(b,1.,.137),pt(b,1.)], 'madder')
        k.beam(pt(a,1.,.14), pt(b,1.,.14), .028, .033, 'honey')
    for t in (-1.38, -1, 0., 1., 1.48):
        top = pt(t, .931)
        x, y, z = top
        k.beam((x*1.02, y, .612), (x, y, z+.044), .094, .087, 'tar', True)
        k.beam((x*1.005, y, 1.41), (x*.931, y+.117, z-.128), .067, .077, 'oak')
        k.drum((x*1.017, y, .62), .112, .089, .143, 7, 'quarry')
        k.drum((x*1.007, y, 1.465), .066, .072, .063, 6, 'cut')
    k.box((s*2.154, -.093, .805), (.408, 1.693, .378), 'tar')
    k.box((s*2.172, -.103, 1.003), (.421, 1.665, .078), 'cut')
    k.box((s*2.179, -.377, 1.078), (.398, .456, .102), 'wine')


def retinue(k):
    for s in (-1, 1):
        guest(k, s*1.829, -1.745, .641, -s*.644, 'indigo')
        guest(k, s*2.374, 1.14, .60, s*.912, 'wine')
        arcade(k, s)
        pitch = (pi-2.264)/5
        for j in range(6):
            a, b = 2.264+j*pitch, 2.264+(j+1)*pitch

            def on(t, z):
                return s*2.882*sin(t), -2.882*cos(t), z

            if j < 5 or s == 1:
                k.beam(on(a, .614), on(a, 1.069), .096, .088, 'tar')
            if j < 5:
                k.beam(on(a, 1.013), on(b, 1.013), .063, .071, 'oak')


def tug(k, x, y, z):
    """A forked standard with pale, tapering locks blown to the lee."""
    k.drum((x, y, .581), .102, .057, z-.552, 9, 'tar')
    k.drum((x, y, .608), .191, .109, .881, 8, 'oak')
    for h in (1.45, z-1.337, z-.173, z-.044):
        k.drum((x, y, h), .091, .087, .099, 8, 'gold')
    for s in (-1, 1):
        k.beam((x, y, z), (x+s*.219, y, z+.163), .061, .057, 'gold')
        k.beam((x+s*.219, y, z+.163), (x+s*.235, y, z+.357), .046, .053, 'honey')
        k.drum((x+s*.235, y, z+.34), .052, .0, .127, 6, 'gold')
    k.drum((x,y,z), .071, .039, .406, 7, 'gold')
    k.drum((x,y,z+.314), .115, .0, .329, 6, 'gold')
    k.drum((x,y,z-.278), .211, .119, .187, 9, 'honey')
    for i in range(9):
        a = i*tau/9
        length = .947+.212*sin(i*1.943)

        def ring(d, radius):
            w = .127+.14*sin(2.058*d)
            u = x+w*cos(a)+.343*d*d
            v = y+w*sin(a)+.088*d
            return [(u+radius*cos(j*tau/5), v+radius*sin(j*tau/5), z-.192-d*length)
                    for j in range(5)]

        sections = [ring(*p) for p in [(0., .059), (.238,.113), (.599,.074), (.828,.042), (1.,.009)]]
        for low, high in zip(sections[1:], sections):
            k.join(low, high, 'grey_mare')


def command_cloth(k, x, y, z):
    """Two stripes sewn into a single wind-blown sheet, not raised badges."""
    k.beam((x-.347, y-.047, z), (x+.347, y-.047, z), .061, .056, 'cut')

    def pt(i, j):
        u = (i-4)*.25
        hip = abs(u)*.176
        v = (0., .13+hip, .222+hip, .324+hip, .408+hip,
             .747, .795, .84+.143*abs(u))[j]
        return (x+.292*u+.052*v*v, y-.058-v*(.093+.056*sin(7.*u+v)),
                z-.846*v-.054*v*cos(3.*u+v))

    for i in range(8):
        for j, mat in enumerate(['team', 'linen', 'team', 'linen', 'team', 'honey', 'team']):
            if i in (0, 7) and mat == 'linen':
                mat = 'team'
            k.sheet([pt(i,j), pt(i,j+1), pt(i+1,j+1), pt(i+1,j)], mat)


def standards(k):
    tug(k, 1.511, 1.992, 5.091)
    for s in (-1, 1):
        x, y = s*1.119, -1.932
        k.drum((x,y,.612), .086, .047, 2.36, 7, 'tar')
        k.drum((x,y,.612), .124, .117, .331, 8, 'oak')
        for h in (.932, 1.719, 2.813):
            k.drum((x,y,h), .092, .072, .071, 8, 'honey')
        k.drum((x,y,2.928), .083, .0, .232, 6, 'gold')
        command_cloth(k, x, y, 2.694)
