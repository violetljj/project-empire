"""Xuanyao joinery. Roofs follow curved courses rather than four flat triangles."""
from math import cos, sin, tau, hypot


def _cap(k, path, width, mat):
    """A continuous rolled clay hip, with a crowned centre and closed ends."""
    x, y, _ = path[0]
    dx, dy = path[-1][0] - x, path[-1][1] - y
    length = hypot(dx, dy)
    nx, ny = -dy * width / length, dx * width / length
    last = None
    for x, y, z in path:
        row = [(x - nx, y - ny, z - .004), (x, y, z + width * 1.25),
               (x + nx, y + ny, z - .004)]
        if last:
            for i in (0, 1):
                k.panel([last[i], row[i], row[i+1], last[i+1]], mat)
        else:
            k.panel(row, mat)
        last = row
    k.panel(last[::-1], mat)


def tiles(k, at, w, d, rise, sweep=.11, mat='coal', *, detail=1,
          axis='x', hip=.32, gilt=False):
    """Hipped roofs with a lipped eave, pinched corners and separate barrel ridges.

    Each batten is an actual folded section in the tile surface, not a second
    coplanar mesh. A narrow crown and two broad quiet slopes read at game zoom.
    """
    x, y, z = at
    if axis == 'y':
        w, d = d, w
    half, deep = w / 2, d / 2
    ridge = max(.06, half - min(w, d) * hip)
    lip = min(.056, min(w, d) * .067)
    cap = min(.031, min(w, d) * .035)
    trim = {'jade': 'moss_tile', 'reed': 'oak', 'slate': 'coal'}.get(mat, 'slate')
    steps = ((0., .45, 1.), (0., .30, .67, 1.), (0., .22, .48, .76, 1.))[detail]

    def place(u, v, h):
        return (x+u, y+v, h) if axis == 'x' else (x-v, y+u, h)

    def point(face, s, t, roll=0.):
        # Four eaves traverse the perimeter counterclockwise from the front.
        a = (ridge + (half-ridge)*t)
        u, v = ((s, -1), (1, s), (-s, 1), (-1, -s))[face]
        curl = sweep * abs(s)**3 * t*t
        h = z + rise * ((1-t)**1.68 + .066 * (1-t) * u**4) + curl
        return place(a*u, deep*t*v, h + roll * min(1., 4*t))

    for face in range(4):
        across = face % 2 == 0
        n = ((4, 6, 8) if across else (2, 2, 4))[detail]
        battens = [(-1., 0.)]
        for i in range(1, n):
            s = i*2/n - 1
            if detail:
                r = min(.058, .021 / (half if across else deep))
                battens.extend([(s-r, 0.), (s, lip*.33), (s+r, 0.)])
            else:
                battens.append((s, 0.))
        battens.append((1., 0.))
        for (s, a), (q, b) in zip(battens, battens[1:]):
            for t, end in zip(steps, steps[1:]):
                patch = [point(face, s, t, a), point(face, s, end, a),
                         point(face, q, end, b)]
                if across or t:
                    patch.append(point(face, q, t, b))
                k.panel(patch, trim if b and detail == 2 else mat)
            left, right = point(face, s, 1, a), point(face, q, 1, b)
            low = [(p[0], p[1], p[2]-lip) for p in (left, right)]
            k.panel([left, *low, right], 'tar')
            k.panel([low[0], (x, y, z - lip), low[1]], 'oak')
        path = [point(face, -1, t) for t in steps]
        _cap(k, path, cap, trim)
        if gilt:
            # Hooked corner tiles catch the light just above the fascia.
            u, v, h = path[-1]
            toe = (u + (u-x)*.022, v + (v-y)*.022, h + lip*1.52)
            k.beam(path[-1], toe, cap*1.30, cap*1.14, 'gold')

    crest = [point(0, s, 0.) for s in (-1., -.65, 0., .65, 1.)]
    _cap(k, crest, cap*1.3, 'gold' if gilt and mat == 'jade' else trim)
    if detail:
        for sign, root in [(-1, crest[0]), (1, crest[-1])]:
            tip = place(sign*(ridge + cap*1.5), 0, root[2] + cap*2.6)
            k.beam(root, tip, cap*1.95, cap*1.6, 'gold' if gilt else trim)
            if gilt:
                beak = place(sign*(ridge + cap*.4), 0, root[2] + cap*3.9)
                k.beam(tip, beak, cap*1.16, cap*1.24, 'gold')


def post(k, x, y, bottom, top, size=.10, wood='oxblood', foot='sill', ornate=False):
    """Stone shoe, shaft, bracket block and the two orthogonal arms of a dougong."""
    r = size
    shoe = min((top-bottom)*.22, r*1.45)
    k.box((x, y, bottom + shoe*.5), (r*1.46, r*1.46, shoe), foot)
    k.box((x, y, bottom + shoe + r*.11), (r*1.6, r*1.6, r*.22), 'chalk')
    k.box((x, y, (top+bottom+shoe)/2), (r, r, top-bottom-shoe), wood)
    k.box((x, y, top-r*1.04), (r*1.52, r*1.52, r*.62), 'cut' if ornate else 'oak')
    k.box((x, y, top-r*.56), (r*2.55, r*1.15, r*.48), wood)
    k.box((x, y, top-r*.24), (r*1.09, r*2.60, r*.45), wood)
    if ornate:
        for sign in (-1, 1):
            k.beam((x, y, top-r*1.38), (x+sign*r*1.67, y, top-r*.13),
                   r*.67, r*.45, wood)
            k.box((x+sign*r*1.55, y, top-r*.15), (r*.64, r*.92, r*.32), 'gold')


def screen(k, x, y, z, w, h, *, side=0, paper='linen', wood='oak'):
    """Deep-set silk shutters. side -1 and +1 are the western and eastern bays."""
    span = (w, .034, h) if not side else (.034, w, h)
    k.box((x, y, z+h/2), span, 'shade')

    def inset(u, v, depth):
        if side:
            return x+side*depth, y+side*u, z+v
        return x+u, y-depth, z+v

    def rect(left, right, bottom, top, depth, mat):
        k.panel([inset(left, bottom, depth), inset(right, bottom, depth),
                 inset(right, top, depth), inset(left, top, depth)], mat)

    rect(-w*.46, w*.46, h*.068, h*.93, .019, paper)
    for i in range(-3, 4):
        u, thick = i*w*.152, (.021 if i % 3 == 0 else .009)*w
        rect(u-thick, u+thick, 0., h, .023, wood)
    for v in (.15, .63, .80):
        rect(-w*.48, w*.48, h*(v-.028), h*(v+.028), .024, wood)
    for v in (0., h):
        k.box(inset(0., v, .016), (w+.05, .072, .029) if not side else (.072, w+.05, .029), wood)


def lamp(k, x, y, top, h=.34):
    """Amber pleated paper over a pair of dark hoops; a short cord at each end."""
    r = h*.265
    levels = ((.12, .60), (.19, .92), (.36, 1.), (.69, .98), (.79, .68))
    prev = None
    for j, (height, radius) in enumerate(levels):
        ring = [(x + cos(i*tau/8)*r*radius, y + sin(i*tau/8)*r*radius,
                 top + (height-.94)*h) for i in range(8)]
        if prev:
            k.join(prev, ring, 'honey' if j in (1, 4) else 'amber')
        prev = ring
    for dz in (.82, .15):
        k.box((x, y, top-h*dz), (r*1.39, r*1.39, h*.088), 'tar')
    k.box((x, y, top-h*.47), (r*.21, r*.21, h*1.06), 'gold')


def badge(k, x, y, top, w=.27, h=.34):
    """Team dye belongs to a hanging ward pennon, never to the wall or roof."""
    k.box((x, y, top), (w+.074, .042, .042), 'cut')
    for side in (-1, 1):
        edge = x + side*w*.5
        k.sheet([(x, y, top), (edge, y, top),
                 (edge, y-.025, top-h), (x, y-.047, top-h*.81)], 'team')
        k.sheet([(x, y-.052, top-h*.69), (edge, y-.027, top-h*.88),
                 (edge, y-.027, top-h*.94), (x, y-.052, top-h*.75)], 'gold')


def plinth(k, x, y, w, d, height=.19):
    """Broad foot and overhanging string course with a dark reveal between."""
    k.box((x, y, .032 + (height-.032)*.5), (w, d, height-.032), 'stone')
    k.box((x, y, height-.018), (w+.045, d+.045, .053), 'chalk')


def stairs(k, x, front, w, run, height, count):
    for i in range(count):
        rise = (height-.046)*(i+1)/count
        k.box((x, front + run*((i+.5)/count), .046+rise/2),
              (w, run/count+.004, rise), 'chalk' if i % 2 else 'quarry')
