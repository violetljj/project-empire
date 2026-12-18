"""Two inhabited bridges. Leave the two-tile road open all the way through."""
from math import cos, pi, sin, tau

from meso_sun_stone import taper


from botany import festoon


def build(k, style):
    silk = style == 'desert_oasis'
    for sign in (-1, 1):
        shops(k, sign, silk)
    passage(k, silk)
    if silk:
        wind_market(k)
    else:
        sun_market(k)


def passage(k, silk):
    # The voussoirs carry the deck. The lighter dress stones lap the pierced
    # wall at both mouths; don't just draw an arch on the front of a slab.
    n, rise = (13, .413) if silk else (11, .378)

    def cut(i, y, rim=0, top=False):
        t = pi*i/n
        return ((1.034+rim)*cos(t), y, 2.76 if top else 2.244+(rise+rim)*sin(t))

    for i in range(n):
        a, b = cut(i, .82), cut(i+1, .82)
        k.extrude([a, cut(i, .82, top=True), cut(i+1, .82, top=True), b], (0, -1.64, 0),
                  ('lime', 'sand' if silk else 'quarry', 'lime', 'chalk')[i % 4])
        for side in (-1, 1):
            key = i == n//2
            r = .16 if key else .114
            y = .798*side
            face = [cut(i+.017, y), cut(i+.017, y, r), cut(i+.983, y, r), cut(i+.983, y)]
            mat = 'fossil' if key or i % 3 else 'lime'
            k.extrude(face if side < 0 else face[::-1], (0, side*(.157 if key else .114), 0), mat)
    width = 3.958 if silk else 2.831
    k.box((0, 0, 2.779), (width, 1.826, .099), 'fossil')
    for d in (-1, 1):
        k.box((0, d*.924, 2.824), (width+.029, .052, .046), 'sand' if silk else 'gold')


def shops(k, s, silk):
    x = 1.5*s
    base = 'sand' if silk else 'lime'
    taper(k, x, .058, .03, .961, 1.728, .258, 'quarry')
    taper(k, x, .047, .258, .865, 1.561, 1.627, base, .024)
    if silk:
        k.box((x, 0, 2.22), (.952, 1.696, 1.075), 'lime')
    else:
        slope = [(s*u, .848, z) for u, z in [(1.024, 1.701), (1.976, 1.701),
                 (1.976, 1.99), (1.415, 2.759), (1.024, 2.759)]]
        k.extrude(slope[::s], (0, -1.696, 0), 'lime')
    # Paired inner piers and a stepped impost leave the central road free.
    for d in (-1, 1):
        u, y = s*1.133, d*.778
        k.box((u, y, 1.19), (.177, .266, 2.24), 'fossil')
        k.box((u, y, .204), (.247, .351, .343), 'lime')
        k.box((u, y, 2.181), (.247, .336, .144), 'chalk')
        k.box((u, y, 2.093), (.214, .306, .05), base)
    # A loading door under a projecting rack, separate from the vendors.
    k.box((x, .872, .78), (.635, .145, 1.423), 'shade')
    for d in (-1, 1):
        k.box((x+d*.132, .95, .728), (.247, .046, 1.28), 'oak')
        k.box((x, .978, .68+d*.415), (.549, .04, .068), 'tar')
    k.box((x, 1.119, 1.552), (.891, .608, .096), 'cut')
    for d in (-1, 1):
        k.beam((x+d*.316, .82, 1.18), (x+d*.316, 1.304, 1.512), .074, .076, 'tar')
    # A sample from the weaver's stock hung outside the upper store.
    mat = 'indigo' if silk else 'wine'
    u, h, span = (x, 2.567, .584) if silk else (s*1.396, 2.451, .338)
    for i in range(4):
        def hem(j, t):
            return u+span*(j/4-.5), .866+.022*(j % 2)+.048*t, h-t*(.708+.053*cos(3*j))
        for a, b, m in [(0, .67, mat), (.67, .78, 'team'), (.78, 1, mat)]:
            k.panel([hem(i, a), hem(i+1, a), hem(i+1, b), hem(i, b)], m)
    k.box((u, .891, h), (span+.085, .068, .056), 'cut')
    # Outside wall: cut the unbroken flank with a deeply shadowed grille.
    k.box((s*1.927, .09, 1.046), (.054, .9, .817), 'shade')
    for i in range(5):
        k.box((s*1.959, -.297+i*.192, 1.047), (.034, .041, .823), 'cut')
    for z in (.636, 1.458):
        k.box((s*1.957, .09, z), (.073, 1.034, .079), 'oak')
    k.box((x, -.799, .903), (.788, .12, 1.451), 'shade')
    for d in (-1, 1):
        u = x+d*.406
        k.box((u, -.977, .746), (.093, .391, 1.412), 'oak' if silk else 'lime')
        k.box((u, -1.027, .189), (.158, .529, .313), 'chalk')
        k.beam((u, -1.153, 1.074), (u, -1.434, 1.402), .036, .044, 'cut')
    k.box((x, -1.036, .263), (.764, .546, .461), 'oak')
    k.box((x, -1.05, .485), (.799, .618, .061), 'cut')
    for d in (-1, 1):
        k.box((x+d*.294, -1.32, .266), (.045, .04, .392), 'tar')
    if silk or x > 0:
        k.box((x, -.993, .924), (.737, .369, .046), 'cut')
    awning(k, x, silk)
    wares(k, x, silk)
    # Street-facing inlays wrap onto the shoulders but are not repeated
    # inside the arch: there the eye needs a quiet wall behind the traffic.
    for j in range(7):
        y = .226*(j-3)
        h = 2.117 if silk else 1.831
        panel = [(s*1.979, y+u, h+v) for u, v in ((-.108, 0), (0, -.092), (.108, 0), (0, .092))]
        k.panel(panel[::s], ('turquoise' if silk else 'jade') if j % 2 else 'gold')
    for d in (-1, 1):
        k.box((s*1.978, 0, h+d*.127), (.038, 1.717, .036), 'fossil')


def awning(k, x, silk):
    colours = ('madder', 'wine') if x < 0 else ('linen', 'felt')
    if not silk:
        colours = ('bluecloth', 'indigo') if x < 0 else ('wine', 'madder')

    def at(u, t):
        return (x+.954*u, -.793-.675*t, 1.787-.384*t-.39*t*(1-t)-.222*(.25-u*u)*t)

    for i in range(6):
        u, v = i/6-.5, (i+1)/6-.5
        selvedge = 'team' if not silk and i in (0, 4) else 'honey'
        for a, b, m in [(u, v-.021, colours[i % 2]), (v-.021, v, selvedge)]:
            for j in range(3):
                k.sheet([at(a, j/3), at(a, (j+1)/3), at(b, (j+1)/3), at(b, j/3)], m)
        a, b = at(u, 1), at(v, 1)
        k.sheet([a, (a[0]+.019, a[1], a[2]-.078), (x+.477*(u+v), -1.481, a[2]-.104),
                 (b[0]-.019, b[1], b[2]-.078), b], colours[i % 2])
    k.box((x, -.845, 1.806), (.962, .115, .083), 'tar')


def wares(k, x, silk):
    for i in range(4):
        u = x+.163*(i-1.5)
        if silk:
            k.pot(u, -1.029, .947, .073, .207+.071*sin(i*4+x), ('jade', 'clay', 'cut', 'gold')[i])
        elif x > 0:
            k.drum((u, -1.031, .941), .081, .065, .19+.058*sin(i*4), 6, 'reed')
    for i in range(3):
        u = x+.228*(i-1)
        if silk and x > 0:
            for j in range(2+(i % 2)):
                k.box((u+.009*j, -1.158-.01*i, .556+.081*j), (.213, .323, .08),
                      ('madder', 'linen', 'honey', 'indigo')[(i+j) % 4])
        else:
            k.drum((u, -1.205, .506), .074, .11, .095, 7, 'reed')
            k.dome((u, -1.205, .60), .103, .123+.052*sin(i*3+1), 6,
                   ('spice', 'lime' if silk else 'sage', 'straw')[i], 2)


def wind_market(k):
    # One windcatcher, not twin minarets. The vault springs from the side
    # of its shaft and opens to a loggia behind the pierced parapet.
    for s in (-1, 1):
        k.box((.137+s*1.579, .216, 3.046), (.277, 1.494, .534), 'sand')
        k.box((.137+s*1.579, .216, 3.319), (.343, 1.55, .123), 'fossil')
        tilework(k, 1.509*s)
        lattice(k, s)
        k.pot(s*1.201, 1.158, .038, .156, .418, 'turquoise' if s < 0 else 'clay')
        k.pot(s*1.409, 1.281, .038, .114, .248, 'clay' if s < 0 else 'jade')
    n = 15

    def v(i, r, y):
        t = i*pi/n
        return (.137+(1.48+r)*cos(t), y, 3.347+(1.066+r)*sin(t))

    for i in range(n):
        # Deliberately uneven stone courses along the exposed barrel.
        m = ('plaster', 'fossil', 'chalk', 'fossil')[i % 4]
        k.extrude([v(i, 0, .957), v(i, .206, .957), v(i+1, .206, .957), v(i+1, 0, .957)],
                  (0, -1.474, 0), m)
        h = .222+.011*sin(i*4)
        k.extrude([v(i+.012, -.01, -.492), v(i+.012, h, -.492),
                   v(i+.988, h, -.492), v(i+.988, -.01, -.492)], (0, -.126, 0),
                  'lime' if i % 3 == 1 else 'snow')
    # Anchor each shade into the inner face of the barrel, not through it.
    for j in range(3):
        def silk(i, edge):
            u = i*.25-1
            z = 3.637+.203*j+.109*edge+.045*sin(5*u+j)
            reach = 1.48*(1-((z-3.347)/1.066)**2)**.5+.058
            return (.137+reach*u, -.349+.456*j+edge*.219+.062*cos(u*3+j),
                    z-(.296+.073*j)*(1-u*u))
        for i in range(8):
            k.sheet([silk(i, 0), silk(i+1, 0), silk(i+1, 1), silk(i, 1)],
                    ('indigo', 'team', 'bluecloth')[j])
    catcher(k)
    # Greenery creeps down the right-hand corner to balance the tower.
    for x, y, z, r in [(1.723, -.715, 3.336, .309), (1.849, -.852, 3.107, .263),
                       (1.964, -.787, 2.879, .19), (.672, -.86, 3.061, .192),
                       (-1.741, .874, 3.015, .205)]:
        flowers(k, x, y, z, r)
    k.pot(-1.091, -.639, 2.83, .214, .378, 'clay')
    palm(k, -1.091, -.639, 3.161)


def catcher(k):
    x, y = -1.627, -.427
    taper(k, x, y, 2.755, .677, .727, 1.054, 'lime', .064)
    k.box((x, y, 3.819), (.627, .655, .084), 'fossil')
    k.box((x, y, 4.14), (.192, .201, .641), 'shade')
    for a, b in ((1, 0), (0, 1)):
        for s in (-1, 1):
            for t in (-1, 1, 3):
                u, v = x+s*(a*.253+b*t*.084), y+s*(b*.253-a*t*.084)
                k.box((u, v, 4.159), (.068, .068, .657), 'sand' if t != 3 else 'lime')
                k.box((u, v, 4.421), (.102, .102, .103), 'fossil')
            k.box((x+b*s*.157, y+a*s*.162, 3.98+.306*b),
                  (.868 if a else .035, .868 if b else .035, .038), 'tar')
    for z, w, h, m in [(4.497, .63, .104, 'lime'), (4.564, .72, .054, 'sand'),
                        (4.652, .645, .13, 'snow'), (4.728, .759, .062, 'fossil')]:
        k.box((x, y, z), (w, w+.02, h), m)
    for i in range(5):
        k.box((x+.126*(i-2), y-.331, 4.654), (.078, .015, .047), 'cut')


def tilework(k, x):
    # Inlaid eight-pointed flowers. No decals or per-market texture.
    k.box((x, -.886, 2.257), (.913, .093, .79), 'fossil')
    k.box((x, -.94, 2.257), (.828, .018, .698), 'indigo')

    def at(a, r):
        return (x+1.17*r*cos(a), -.956, 2.257+r*sin(a))

    for i in range(8):
        t, w = tau*i/8, pi/8
        for d in (-1, 1):
            a = t+w*d
            for r, u, v, b, m in ((.341, .205, .291, .173, 'porcelain'),
                                  (.291, .173, .204, .122, 'turquoise'),
                                  (.204, .122, .094, .079, 'spice' if d > 0 else 'gold')):
                k.panel([at(t, r), at(a, u), at(a, b), at(t, v)][::d], m)
        k.panel([at(t, 0), at(t-w, .079), at(t, .094), at(t+w, .079)], 'porcelain')
        k.panel([at(t+w, .231), at(t+w-.123, .27), at(t+w, .321), at(t+w+.123, .27)], 'gold')
    for a in (-1, 1):
        for b in (-1, 1):
            u, z = x+a*.347, 2.257+b*.278
            k.panel([(u-.057, -.953, z), (u, -.953, z-.052),
                     (u+.057, -.953, z), (u, -.953, z+.052)], 'team')


def lattice(k, side):
    y = side*.844
    k.box((0, y, 3.127), (3.768, .149, .081), 'fossil')
    for i in range(5):
        k.box(((i-2)*.901, y, 2.97), (.106, .177, .327), 'lime')
    for i in range(12):
        # Interlocking lozenges throw diamond shadows into the gallery.
        x = .3*(i-5.5)

        def point(j, r):
            return x+.18*r*cos(j*pi/2), y+.023*(j % 2), 2.956+.158*r*sin(j*pi/2)
        for j in range(4):
            k.sheet([point(j, 1), point(j+1, 1), point(j+1, .56), point(j, .56)], 'plaster')


def flowers(k, x, y, z, r):
    festoon(k, x, y, z, r, 'wine')


def palm(k, x, y, z):
    k.beam((x, y, z), (x+.042, y, z+.268), .068, .057, 'cut')
    for i in range(10):
        a = i*2.4
        h, r = .29+.116*(i % 3), .396-.061*(i % 3)
        def leaf(t, u):
            return (x+.04+r*t*cos(a)+sin(a)*u, y+r*t*sin(a)-cos(a)*u,
                    z+.221+.382*t*(1-t)+t*(h-.288)-abs(u)*.47)
        for d in (-1, 1):
            p, b = leaf(.3, .045*d), leaf(.68, .059*d)
            m = ('leaf', 'sage', 'turf')[(i+d) % 3]
            k.sheet([leaf(0, 0), leaf(.3, 0), p], m)
            k.sheet([leaf(.3, 0), leaf(.68, 0), b, p], m)
            k.sheet([leaf(.68, 0), leaf(1, 0), b], m)


def sun_market(k):
    # Processional dais. The two descending shoulders disappear behind
    # the main sails, then reappear above each shop's fabric canopy.
    sun(k)
    for s in (-1, 1):
        for y in (-.936, .936):
            k.beam((s*.992, y, 3.36), (s*1.961, y, 1.943), .181, .156, 'fossil')
            k.beam((s*1.046, y, 3.43), (s*2.023, y, 2.025), .208, .057, 'lime')
            for x, h in ((1.081, 3.33), (1.897, 2.112)):
                k.box((s*x, y, h), (.223, .254, .221), 'chalk')
                k.box((s*x, y, h+.132), (.264, .277, .057), 'fossil')
        k.box((s*1.048, 0, 3.081), (.224, 1.914, .543), 'lime')
        k.box((s*1.048, 0, 3.394), (.292, 1.949, .097), 'fossil')
        for j in range(3):
            wing(k, s, j)
        festoon(k, s*.937, -.988, 2.896, .173 if s < 0 else .209, 'zinnia')
        k.shrub(s*1.785, -.914, 1.86, .17, 'amber')
        # Unsorted produce waits beside the loading door.
        p = 1.794 if s > 0 else -1.222
        k.drum((p, 1.18, .035), .117, .172, .23, 7, 'reed')
        k.dome((p, 1.18, .26), .161, .126, 7, 'sage' if s > 0 else 'straw', 2)
    for d in (-1, 1):
        y = d*.852
        for i in range(3):
            x = (i-1)*.682
            small_arch(k, x, y)
        for i in range(4):
            x = (i-1.5)*.682
            k.box((x, y, 2.938), (.128, .155, .231), 'fossil')
            k.box((x, y, 3.016), (.177, .206, .057), 'gold')
        k.box((0, y, 3.355), (2.197, .19, .071), 'fossil')
    k.box((-1.502, -1.12, .988), (.851, .049, .879), 'bluecloth')
    k.arch((-1.502, -1.192, .691), .335, .025, .039, 'gold', 8, .406)
    for i in range(9):
        t = pi*i/8
        k.beam((-1.502+.359*cos(t), -1.179, .688+.427*sin(t)),
               (-1.502+.425*cos(t), -1.179, .884+.461*sin(t)), .019, .018, 'honey')
    for i in range(6):
        k.dome((-1.502+.095*(i-2.5), -1.291, .513), .091, .133+.113*sin(pi*i/5), 6,
               'straw' if i % 2 else 'spice', 2)


def hoop(k, x, z, r, dr, depth, n, mat='gold'):
    # A cast openwork ring. Front, back and both returns, no internal caps.
    def at(i, radius, side):
        return x+radius*cos(i*tau/n), .071+side*depth/2, z+radius*sin(i*tau/n)

    for i in range(n):
        for side in (-1, 1):
            rim = [at(i, r-dr, side), at(i, r, side), at(i+1, r, side), at(i+1, r-dr, side)]
            k.panel(rim if side < 0 else rim[::-1], mat)
        for radius in (r, r-dr):
            edge = [at(i, radius, -1), at(i, radius, 1), at(i+1, radius, 1), at(i+1, radius, -1)]
            k.panel(edge if radius == r else edge[::-1], 'cut' if i % 3 else mat)


def sun(k):
    z = 3.591
    hoop(k, 0, z, .801, .115, .152, 32)
    hoop(k, 0, z, .31, .049, .134, 16)
    for i in range(8):
        a = tau*i/8
        hoop(k, .49*cos(a), z+.49*sin(a), .207, .035, .117, 8)
    # Chased long and short rays. Their folds are solid from the back too.
    for i in range(32):
        a = i*tau/32
        if sin(a) < -.63:
            continue
        h = (1.15, .954, 1.062, .957)[i % 4]
        tip = (h*cos(a), .071, z+h*sin(a))
        base = [(.785*cos(a+d), y, z+.785*sin(a+d)) for d, y in
                [(0, -.004), (.085, .071), (0, .146), (-.085, .071)]]
        for j in range(4):
            k.panel([base[j-1], tip, base[j]], 'gold' if j % 2 else 'honey')
        for y in (-.009, .151):
            stud = [(r*cos(a+d), y, z+r*sin(a+d)) for r, d in
                    [(.707, 0), (.743, -.047), (.783, 0), (.743, .047)]]
            k.panel(stud if y < 0 else stud[::-1], 'team' if i % 3 == 0 else 'fossil')


def small_arch(k, x, y):
    def ring(i):
        t = i*pi/5
        return [(x+(.273+r)*cos(t), y+d, 3.035+(.237+r)*sin(t))
                for r, d in ((0, -.078), (.078, -.078), (.078, .078), (0, .078))]
    for i in range(5):
        k.join(ring(i), ring(i+1), 'lime' if i != 2 else 'fossil')


def wing(k, s, j):
    # Splay the vanes in depth too. Each pair shares a pleated lower web,
    # while their tips are left free above the cross spars.
    def point(i, u, front=0., vane=j):
        j = vane
        t = i/7
        p = sin(pi*t)
        x = (1-t)*(1.609+.098*j)+t*(1.779+.208*j)
        x -= p*((.859-.239*j)*(1-u)+(.282-.144*j)*u)
        y = -.79+.611*j+.272*t+(.184-.48*j)*p*(u-.53)-front
        z = 2.037+t*(2.149-.391*j)+.302*p*(1-u)
        return s*x, y, z

    for i in range(7):
        for a, b, m, d in [(0, .39, 'spice', 0.), (.39, 1, ('madder', 'clay', 'spice')[j], 0.),
                            (0, .074, 'gold', .012), (.94, 1, 'gold', .012)]:
            face = [point(i, a, d), point(i, b, d), point(i+1, b, d), point(i+1, a, d)]
            if i == 0:
                face.pop(0)
            elif i == 6:
                face.pop(-1)
            k.sheet(face, m)
        if i in (2, 4):
            k.beam(point(i, 0), point(i, 1), .024, .022, 'gold')
        if j < 2 and 1 <= i <= 4:
            nxt = i+1 if i < 4 else 4.35
            k.sheet([point(i, 1), point(i, 0, vane=j+1), point(nxt, 0, vane=j+1),
                     point(i+1, 1)], 'madder' if j else 'honey')
            if i == 4:
                k.beam(point(i+1, 1), point(nxt, 0, vane=j+1), .037, .039, 'gold')
