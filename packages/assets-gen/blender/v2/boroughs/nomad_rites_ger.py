"""Golden Ger Encampment. Cavalry mustering in front of a gilded tent,
with a dark horsehair standard and gear under the low side flies.
"""
from math import sin, cos, tau, pi
from nomad_rites import pole, pennon, grass, sward

N = 48
Y = .184


def spoke(i, r, z):
    a = i*tau/N
    return r*sin(a), Y-r*cos(a), z


def shell(k, point, materials, gap=0):
    for i in range(gap, N-gap):
        for j, mat in enumerate(materials):
            k.panel([point(i,j), point(i+1,j), point(i+1,j+1), point(i,j+1)], mat)


def yurt(k):
    # A low folding hurdle. Open the wall between the two front jambs.
    k.drum((0, Y, .017), 1.024, .984, .11, 24, 'tar')
    k.drum((0, Y, .119), 1.006, .994, .046, 24, 'cut')
    profile = [(.963,.124), (.991,.202), (.983,.278), (.932,.379),
               (.917,.8), (.915,.844), (.927,.879), (.922,.98), (.92,1.178)]

    def at(i, j):
        r, z = profile[j]
        bulge = .013*sin(pi*i/2+z*.34) + .007*cos(.65*i)
        return spoke(i, r+bulge, z+.011*sin(i*1.54))

    shell(k, at, ['tar', 'wine', 'madder', 'felt', 'honey', 'wine', 'indigo', 'linen'], gap=4)
    for i in range(4, 44, 4):
        for s in (-1, 1):
            k.beam(spoke(i+2+s*1.63, .958, .836), spoke(i+2-s*1.84, .994, .208),
                   .033, .028, 'oak')
        k.beam(spoke(i, .962, .147), spoke(i, .939, 1.121), .048, .048, 'tar')
        k.drum(spoke(i, .96, .792), .042, .038, .085, 6, 'gold')


# Narrow pleats join into larger lobes, gathered over six pairs of main poles.
PROFILE = [(.889,1.102), (1.012,1.038), (1.13,1.063), (1.156,1.161),
           (1.134,1.204), (1.084,1.25), (.887,1.362), (.789,1.428),
           (.731,1.476), (.524,1.65), (.319,1.907), (.237,2.056), (.20,2.089)]


def seam(i, j, offset=0.):
    r, z = PROFILE[j]
    valance = .047*cos(i*pi*.25) if j <= 3 else .0
    pitch = .5-.5*cos(i*pi/2)
    rise = (.017*cos(i*pi/4)-.036*pitch+.01*sin(7*tau*i/N))*r
    return spoke(i, r+.018*rise+offset*.75, z+rise+valance+offset)


def crown(k):
    shell(k, seam, ['tar', 'honey', 'wine', 'honey', 'madder', 'linen',
                    'felt', 'wine', 'honey', 'honey', 'honey', 'gold'])
    for i in range(0, N, 4):
        for j in range(4, 11):
            u, v = .086/PROFILE[j][0]**.645, .086/PROFILE[j+1][0]**.645
            da, db = (.0 if j == 4 else .009), (-.015 if j == 10 else .009)
            k.panel([seam(i-u,j,da), seam(i+u,j,da), seam(i+v,j+1,db), seam(i-v,j+1,db)],
                    'gold' if j >= 7 else 'cut')
        k.beam(seam(i,0), seam(i,2), .044, .052, 'oak')
        x, y, z = seam(i,2)
        k.drum((x, y, z-.079), .017, .035, .089, 6, 'honey')
        if i not in (0, 4, 44, 12, 36):
            a, b = seam(i,3), spoke(i, 1.244 if i in (20, 24) else 1.296, .066)
            k.beam(a, b, .021, .025, 'tar')
            k.drum((b[0], b[1], .014), .044, .031, .139, 5, 'oak')
    # Bronze tündük, deep vent and a gilt arrowhead. This is a portable ger,
    # not the second storey or pagoda of an immovable town hall.
    k.drum((0,Y,2.05), .246, .219, .111, 16, 'tar')
    k.drum((0,Y,2.113), .241, .213, .064, 16, 'gold')
    k.drum((0,Y,2.169), .157, .149, .021, 16, 'shade')
    for i in range(0, N, 6):
        k.beam(spoke(i,.183,2.157), spoke(i,.048,2.27), .025, .025, 'honey')
    k.drum((0,Y,2.229), .081, .051, .123, 9, 'gold')
    k.drum((0,Y,2.316), .074, .0, .184, 7, 'gold')


def gate(k):
    k.box((0,-.334,.621), (.918,.052,1.022), 'shade')
    k.box((0,-.51,1.035), (.991,.366,.126), 'tar')
    for s in (-1, 1):
        k.box((.447*s,-.516,.611), (.067,.341,.96), 'oak')
        pole(k,[(s*.512,-.745,.121,.076), (s*.498,-.726,1.114,.056)],'tar')
        for z in (.193,.38,.92):
            k.drum((s*.501,-.732,z), .086,.078,.048,7,'cut' if z<.8 else 'gold')
        k.beam((s*.492,-.743,.814), (s*.241,-.723,1.058), .058,.069,'oak',True)

        def curtain(i, j):
            u, v = i/7, j/6
            draw = sin(v*pi*.82)
            x = s*(.014+u*.462+draw*(.316-.263*u))
            y = -.621-.117*draw-.021*cos(u*17.3+v*1.94)-.063*v
            z = 1.046-.884*v+.018*sin(2.3*i)*v
            return x,y,z

        for j in range(6):
            for i in range(7):
                face = [curtain(i,j), curtain(i,j+1), curtain(i+1,j+1), curtain(i+1,j)]
                k.panel(face[::s], 'honey' if i==0 else 'team' if j!=4 else 'wine')
        k.beam(curtain(0,4), curtain(7,4), .042,.057,'gold')

    # A split hide awning held up at the corners and tied into the yurt's
    # own seams. The rise above the doorway stays readable at map zoom.
    def point(i, j):
        s, t = i/6, j/4
        h = 1.263+.196*abs(s)**2-.154*sin(pi*t)-.169*t+.021*cos(i*1.45)
        return s*(.525+.183*t), -.462-.534*t+.046*s*s, h

    for i in range(-6,6):
        for j in range(4):
            k.sheet([point(i,j),point(i,j+1),point(i+1,j+1),point(i+1,j)],
                    'wine' if j>1 else 'madder')
        p, q = point(i,4), point(i+1,4)
        k.beam(p, q, .027, .037, 'honey')
        k.sheet([p, (p[0],p[1],p[2]-.078), (q[0],q[1],q[2]-.078), q], 'indigo')
    for s in (-1,1):
        x,y,z = point(s*6,4)
        pole(k,[(x*1.011,y-.018,.015,.054), (x,y,z+.116,.036)],'tar')
        k.drum((x,y,z+.095),.058,0.,.166,6,'gold')
        k.beam((x,y,z-.054), (s*.48,-.691,.816), .045,.059,'cut')
        k.drum((x,y,z-.198), .054,.052,.073,6,'honey')
    # Removable porch. The woven approach folds over both nosings.
    k.box((0,-.829,.085), (1.233,.522,.147), 'tar')
    k.box((0,-1.157,.051), (1.169,.195,.074), 'oak')
    for a, b, mat in [(-.359,-.307,'honey'),(-.307,.307,'wine'),(.307,.359,'honey')]:
        sequence = [(-1.337,.045),(-1.258,.095),(-1.093,.096),(-1.079,.171),(-.471,.177)]
        for j, (y,z) in enumerate(sequence[1:]):
            u,v = sequence[j]
            k.panel([(a,u,v),(b,u,v),(b,y,z),(a,y,z)],mat)
        k.panel([(a,-1.337,.015),(b,-1.337,.015),(b,-1.337,.045),(a,-1.337,.045)],mat)


def fly(k,s):
    """Two tilted felt shelters share the main ger's ribs; no smaller domes."""
    def at(i, j):
        u, v = i/8, j/4
        x = s*(.826+(.398+.076*sin(u*pi))*v)
        y = -.427+.992*u+.098*v*(u-.526)
        z = 1.15-.473*v-.126*sin(v*pi)-.106*sin(u*pi*2)**2+.033*u
        return x,y,z

    for i in range(8):
        for j in range(4):
            k.sheet([at(i,j),at(i,j+1),at(i+1,j+1),at(i+1,j)],
                    'wine' if j==3 else 'felt')
        p,q = at(i,4),at(i+1,4)
        k.sheet([p,(p[0],p[1],p[2]-.079),(q[0],q[1],q[2]-.079),q], 'madder')
        k.beam(p,q,.028,.025,'cut')
    for i in (0,4,8):
        x,y,z = at(i,4)
        pole(k,[(x-.042*s,y,.019,.049),(x,y,z+.061,.029)],'tar',6)
        k.beam((x,y,z-.024),at(i,0),.033,.036,'oak')
        k.drum((x,y,z), .043,.035,.038,6,'honey')
    if s == -1:
        for j in range(4):
            p,q = at(j+4,4),at(j+5,4)
            k.sheet([p,q,(q[0]+.108,q[1],.103),(p[0]+.108,p[1],.103)], 'indigo')
            x,y,z = p
            k.beam((x,y,z),(x+.109,y+.227,.026),.025,.032,'oak')


def encampment(k):
    from nomad_rites_tack import bows, wheel, wolf
    start = len(k.verts)
    yurt(k)
    crown(k)
    gate(k)
    for s in (-1,1):
        fly(k,s)
    bows(k)
    wheel(k)
    wolf(k)
    for x,y,w,d in [(-.98,.513,.307,.315),(.989,.629,.383,.382),(-1.01,-.61,.245,.438)]:
        sward(k, x, y, w, d, .021, 'turf')
        grass(k, x, y, .191)
        grass(k, x+.132, y+.038, .127)
    a = .406
    k.verts[start:] = [(x*cos(a)-y*sin(a), y*cos(a)+x*sin(a), z)
                       for x, y, z in k.verts[start:]]
