"""The khan's audience hall: sewn felts taper into a real smoke opening."""
from math import cos, sin, pi, tau

CY = .36
N = 72


def polar(i, r, z):
    a = tau*i/N
    return r*sin(a), CY-r*cos(a), z


def membrane(k, point, materials, a=0, b=N):
    for i in range(a, b):
        for j, mat in enumerate(materials):
            k.panel([point(i, j), point(i+1, j), point(i+1, j+1), point(i, j+1)], mat)


def great_roof(k):
    # Radial seams bear on eighteen bent rafters. A stitch gathers the eave
    # above each tie; a shallow catenary lets the felt lie between the bows.
    profile = [(1.717, 2.858), (2.037, 2.81), (2.094, 2.86), (2.1, 2.98),
               (2.071, 3.042), (1.946, 3.172), (1.667, 3.393), (1.172, 3.72),
               (.853, 3.982), (.658, 4.181), (.571, 4.269), (.455, 4.327)]

    def pt(i, j, extra=0.):
        r, z = profile[j]
        gather = (.5-.5*cos(pi*i/2.))*r*(.021+.007*cos(pi*i/4.))
        swell = (.018*sin(8*tau*i/N+.37)+.023*cos(4*tau*i/N))*r*.5
        return polar(i, r-.50*gather+extra*.46, z-gather+swell+extra)

    membrane(k, pt, ['tar', 'honey', 'wine', 'madder', 'linen', 'felt',
                     'felt', 'felt', 'linen', 'honey', 'wine'])
    for i in range(0, N, 4):
        thread = 'honey' if i%8 == 0 else 'linen'
        for j in range(4, 10):
            # A shallow V, continuous over the fold, not a detached hard rib.
            a, b = .111*(2./profile[j][0])**.56, .111*(2./profile[j+1][0])**.56
            # The ends disappear under the folded binding and the smoke ring.
            k.panel([pt(i-a, j, .009), pt(i+a, j, .009),
                     pt(i+b, j+1, .009), pt(i-b, j+1, .009)], thread)
            if j == 4 or j == 9:
                at, width = (4, a) if j == 4 else (10, b)
                tuck = [pt(i-width, at, .009), pt(i+width, at, .009),
                        pt(i+width, at, -.036), pt(i-width, at, -.036)]
                k.panel(tuck if j == 9 else tuck[::-1], thread)
        # Cord-edged eave drop. Individual flaps taper to knotted points.
        hang = pt(i+2, 1, -.114)
        k.panel([pt(i+1, 1), hang, pt(i+3, 1)], 'madder')
        k.beam(pt(i, 0), pt(i, 2), .075, .069, 'oak')
        k.drum(hang, .021, .042, .08, 5, 'honey')

    # Crown ring lies above a deep, shadowed vent. The actual opening is
    # spanned by raised ash rafters, terminating at a polished bronze knop.
    rings = [(.453, 4.313), (.465, 4.415), (.506, 4.457),
             (.495, 4.503), (.355, 4.497), (.348, 4.129)]
    membrane(k, lambda i, j: polar(3*i, *rings[j]),
             ['tar', 'gold', 'honey', 'cut', 'shade'], b=24)
    k.drum((0, CY, 4.095), .382, .379, .045, 24, 'shade')
    for i in range(0, N, 6):
        base = polar(i, .436, 4.473)
        k.beam(base, polar(i, .097, 4.676), .039, .042, 'cut')
    k.drum((0., CY, 4.623), .151, .124, .087, 12, 'gold')
    k.drum((0., CY, 4.706), .12, .038, .17, 10, 'honey')
    k.drum((0., CY, 4.851), .06, 0., .116, 7, 'gold')


def walls(k):
    # The missing 60° bay is the door, not a decal on a solid cylinder.
    courses = [(1.823, .863), (1.874, 1.067), (1.884, 1.152),
               (1.847, 1.872), (1.854, 2.279), (1.855, 2.338),
               (1.866, 2.4445), (1.866, 2.5135),
               (1.852, 2.615), (1.829, 2.681), (1.817, 2.913)]

    def at(i, j):
        r, z = courses[j]
        if j in (6, 7):
            z += .0735*cos(pi*i/2)
        return polar(i, r+.014*cos(i*pi*.5)+.008*sin(i*1.92+z), z+.009*sin(i*1.2))

    # Sew the chevron into the wall. No floating decals across curved faces.
    membrane(k, at, ['tar', 'oxblood', 'felt', 'felt', 'honey', 'wine',
                     'linen', 'wine', 'honey', 'felt'], 6, 66)
    # Tie-down lacing is laid to the circle, not straight across solid walls.
    for i in range(8, 66, 8):
        for s in (-1, 1):
            start = at(i, 10)
            for j in range(1, 4):
                end = polar(i+s*.773*j, 1.903+.037*(j == 3), 2.907-.667*j)
                k.beam(start, end, .035, .037, 'tar')
                start = end
        k.drum(polar(i, 1.872, 2.381), .049, .036, .168, 5, 'gold')


def audience(k):
    k.drum((0., CY, .61), 2.03, 1.97, .193, 36, 'oak')
    k.drum((0., CY, .783), 2.03, 2.023, .105, 36, 'tar')
    k.drum((0., CY, .875), 2.044, 2.015, .052, 36, 'cut')
    walls(k)
    great_roof(k)


def seat(k):
    """A low folding seat. Keep the light in the door around the uprights."""
    k.box((0., -.957, 1.174), (.62, .367, .078), 'honey')
    k.box((0., -.955, 1.236), (.521, .303, .085), 'madder')
    for s in (-1, 1):
        k.beam((s*.278, -1.136, .942), (-s*.206, -1.12, 1.181), .047, .064, 'cut')
        k.beam((s*.268, -.812, .94), (s*.275, -.799, 1.756), .057, .063, 'cut')
        k.beam((s*.269, -1.081, 1.172), (s*.296, -1.103, 1.392), .058, .06, 'gold')
        k.beam((s*.28, -.799, 1.371), (s*.299, -1.131, 1.403), .063, .052, 'honey')
        k.drum((s*.274, -.798, 1.721), .056, 0., .144, 6, 'gold')
    for j in range(-3, 3):
        def pt(i, h):
            return i*.094, -.824-.043*sin(i*pi/3)**2, 1.231+h+.127*cos(i*pi/6)

        k.panel([pt(j, -.071), pt(j+1, -.071), pt(j+1, .367), pt(j, .367)], 'wine')
        k.beam(pt(j, .37), pt(j+1, .37), .039, .048, 'gold')


def doorway(k):
    # Deeply recessed timber reveals catch the two side gradients of the felt.
    k.box((0., -.696, 1.839), (1.773, .133, 1.824), 'shade')
    k.box((0., -.981, .941), (1.715, .58, .041), 'oak')
    k.box((0., -1.023, 2.721), (1.816, .531, .122), 'tar')
    for s in (-1, 1):
        k.box((s*.829, -1.02, 1.851), (.121, .648, 1.836), 'oak')
        k.drum((s*.819, -1.356, .913), .162, .143, 1.814, 9, 'tar')
        for z in (1.021, 1.266, 2.418, 2.609):
            k.drum((s*.819, -1.356, z), .168, .16, .066, 9, 'gold' if z > 2 else 'cut')
        k.beam((s*.841, -1.334, 2.201), (s*.367, -1.397, 2.664), .101, .117, 'cut', True)
        k.beam((s*.999, -1.29, .888), (s*.933, -1.229, 2.738), .105, .112, 'oak', True)
        k.beam((s*.957, -1.288, 2.055), (s*1.263, -1.27, 2.759), .101, .092, 'tar')

        # Five folds run from a close-set heading to the gathered tieback,
        # then open into a weighted skirt. Bind the outside in saffron silk.
        def drape(u, v):
            parted = sin(pi*(.74*v))**1.37
            fold = .048*cos(22.3*u+1.4*v)*(.81+.19*cos(tau*v))
            x = .043+u*.777+parted*(.48-u*.42)
            return s*x, -1.146-fold-.098*parted-.093*v*v, 2.683-1.74*v-.033*fold

        for u in range(9):
            for v in range(5):
                p, q, a, b = u/9, (u+1)/9, v/5, (v+1)/5
                mat = 'honey' if u == 0 else 'purple' if v != 3 else 'madder'
                corners = [drape(p,a), drape(p,b), drape(q,b), drape(q,a)]
                k.panel(corners[::s], mat)
        for j in range(4):
            k.beam(drape(j*.25,.652), drape((j+1)*.25,.652), .063, .07, 'honey')
    seat(k)

    for x, y, z, d, w, h, mat in [
            (0, -1.374, 2.661, .22, 2.104, .187, 'tar'),
            (0, -1.471, 2.674, .12, 1.864, .093, 'cut'),
            (0, -1.424, 2.772, .296, 2.342, .096, 'oak'),
            (0, -1.447, 2.838, .309, 1.985, .076, 'honey')]:
        k.box((x, y, z), (w, d, h), mat)
    for i in range(-4, 5):
        u = i*.174
        corners = [(u-.069,-1.526,2.667),(u,-1.526,2.63),
                   (u+.069,-1.526,2.667),(u,-1.526,2.713)]
        for j, p in enumerate(corners):
            k.panel([corners[j-1], p, (u, -1.573, 2.671)], 'gold')
