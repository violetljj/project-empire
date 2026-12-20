"""Xuanyao · lime party walls, open timber shops and inhabited galleries.

All frontages face -Y. Door centres are shared with the street wear pass;
do not centre a doorway on the roof instead of the occupied bay.
"""
from math import cos, sin, tau

from east_asia_roofs import plinth, post, screen, stairs
from jade_lanes_joinery import upright


def _moon(k, edge, y, z, r, side):
    """Round lattice in the flank of the fire wall."""
    def ring(radius, offset):
        return [(edge+side*offset, y+side*radius*cos(tau*i/16), z+radius*sin(tau*i/16))
                for i in range(16)]

    outer = ring(r, .036)
    inner = ring(r*.83, .036)
    k.join(ring(r, -.013), outer, 'coal')
    k.join(outer, inner, 'oak')
    k.join(inner, ring(r*.83, .003), 'shade')
    k.panel(ring(r*.85, .005), 'felt')
    for n in (-.51, -.247, 0., .247, .51):
        h = r*(.706-n*n)**.5
        k.box((edge+side*.016, y+r*n, z), (.018, .014, 2*h), 'tar')
    for n in (-.335, .335):
        k.box((edge+side*.024, y, z+n*r), (.017, r*1.59, .018), 'oak')


def fire_wall(k, edge, y, depth, eave, rise, side):
    """Three capped levels following the gable, left white against the dark tiles."""
    x = edge+side*.041
    # The coping projects on both sides and returns a little past the street.
    half = depth/2
    for a, b, f in ((-1., -.62, .40), (-.62, -.30, .72), (-.30, .30, 1.),
                    (.30, .62, .72), (.62, 1., .40)):
        high = eave+rise*f
        length = (b-a)*half
        mid = y+(a+b)*half*.5
        k.box((x, mid, (.13+high)*.5), (.106, length, high-.13), 'snow')
        k.box((x, mid, high-.031), (.136, length+.017, .041), 'chalk')
        k.box((x, mid, high+.015), (.174, length+.072, .055), 'coal')
        k.beam((x, mid-length/2-.036, high+.052), (x, mid+length/2+.036, high+.052),
               .059, .04, 'slate', bevel=True)
    k.box((x, y, .121), (.153, depth+.019, .182), 'sill')
    _moon(k, x+side*.053, y-.037, .64, .192, side)


def bay(k, left, right, front, back, top, door, wood='oxblood', *, wall=0, deep=.253):
    """The outer arcade, infill panels and recessed threshold are three planes.

    The side walls stop behind the columns. One bay is shuttered, the other
    opens back to an interior sill. A fire wall replaces one flank if present.
    """
    width = right-left
    x = (left+right)*.5
    frame = front+deep
    floor = .146
    plinth(k, x, (back+front)*.5, width+.072, back-front+.095, floor)
    k.box((x, back, (top+floor)/2), (width, .088, top-floor), 'snow')
    k.box((x, back+.038, top-.112), (width+.077, .062, .091), wood)
    k.box((x, back+.038, floor+.052), (width+.077, .059, .074), wood)
    # High transom beneath the rear eaves: screens face away from the street.
    offset = x+(door-x)*.6
    start = len(k.verts)
    screen(k, 0, 0, .496, width*.537, .228, paper='felt', wood=wood)
    for i in range(start, len(k.verts)):
        u, v, h = k.verts[i]
        k.verts[i] = offset-u, back+.046-v, h
    entrance = frame+.083
    k.door(door, entrance, floor+.009, .393, min(.72, top-.302))
    stairs(k, door, front-.305, .444, .262, floor, 3)
    k.box((x, front, top-.057), (width+.135, .114, .098), wood)
    k.box((x, front-.032, top-.008), (width+.135, .125, .039), 'tar')
    for side, edge in ((-1, left), (1, right)):
        jamb = door+side*.22
        space = abs(edge-jamb)
        mid = (jamb+edge)/2
        if side != wall:
            # Exposed timber ends and an actual return at the corner.
            k.box((edge, (back+frame)/2, (top+floor)/2), (.086, back-frame, top-floor), 'plaster')
            k.box((edge, (back+front)/2, floor+.063), (.093, back-front, .089), wood)
            k.box((edge, back, (top+floor)/2), (.104, .106, top-floor), wood)
            if back-frame > .355:
                screen(k, edge+side*.046, (frame+back)/2, .454,
                       min(.421, (back-frame)*.55), .272, side=side)
        k.box((edge, (front+back)/2, top-.069), (.113, back-front+.089, .117), wood)
        if side != wall:
            post(k, edge, front, floor, top-.058, .077, wood)
        k.beam((edge, front, top-.26), (edge-side*.183, front, top-.085), .05, .045, wood)
        k.beam((edge, front, top-.255), (edge, frame, top-.071), .05, .045, 'oak')
        k.box((jamb, entrance-.055, (top+floor)/2), (.062, .181, top-floor), 'tar')
        if space < .1:
            continue
        # Narrow later wings can be only one bay wide at the shared jamb.
        face = frame if side == 1 else frame+.056
        k.box((mid, face, (top+floor)/2), (space, .075, top-floor), 'snow')
        k.box((mid, face-.033, .265), (space, .069, .145), wood)
        if space > .268:
            screen(k, mid, face-.043, .395, space-.095, min(.342, top-.551), wood=wood)
            # Half-open shutters, skewed away from the wall.
            a, b = mid-side*(space-.089)*.5, mid-side*(space-.18)*.5
            k.beam((a, face-.08, .552), (b, face-.204, .552), .027, .338, 'oak')
        if space > .33:
            post(k, jamb, front, floor, top-.061, .068, wood)
    k.box((door, frame+.016, top-.117), (.493, .159, .102), 'oak')


def rail(k, a, b, z, count):
    """A continuous rail follows the outside of a gallery round the corner."""
    def p(t, h):
        return (a[0]+t*(b[0]-a[0]), a[1]+t*(b[1]-a[1]), z+h)
    for h in (.048, .163):
        k.beam(p(0, h), p(1, h), .037, .033, 'oxblood')
    k.beam(p(0, .188), p(1, .188), .054, .029, 'cut', bevel=True)
    for i in range(count+1):
        k.beam(p(i/count, .035), p(i/count, .165), .021, .021, 'oak')


def _skirt(k, eaves, x, y, bottom, w, d):
    """Tile only up to the sill of the gallery. A complete hip would put its
    apex through the floor, especially on the tea shop's offset tower."""
    ox, oy, width, depth, base = eaves
    outer = [(ox+i*width/2, oy+j*depth/2) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    inner = [(x+i*(w-.096)/2, y+.118+j*(d-.265)/2) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    for side in range(4):
        def pt(s, t, dz=0.):
            def coord(ring, axis):
                return ring[side-1][axis]*(1-s)+ring[side][axis]*s
            a, b = [coord(outer, i)*(1-t)+coord(inner, i)*t for i in range(2)]
            z = base+(bottom-.044-base)*t**1.6+.075*abs(2*s-1)**3*(1-t)
            return a, b, z+dz
        count = 5 if side%2 else 4
        for i in range(count):
            a, b = i/count, (i+1)/count
            k.panel([pt(a, 0), pt(a, 0, -.056), pt(b, 0, -.056), pt(b, 0)], 'tar')
            k.panel([pt(a, 0, -.056), pt(a, 1, -.056), pt(b, 1, -.056), pt(b, 0, -.056)], 'oak')
            for lo, hi in ((0., .56), (.56, 1.)):
                k.panel([pt(a, lo), pt(b, lo), pt(b, hi), pt(a, hi)], 'slate')
        for lo, hi in ((0., .56), (.56, 1.)):
            k.beam(pt(0, lo), pt(0, hi), .053, .051, 'coal')


def balcony(k, x, y, bottom, top, w, d, eaves):
    """Open upper verandah with a cantilevered floor and a screened rear room."""
    _skirt(k, eaves, x, y, bottom, w, d)
    front, back = y-d/2, y+d/2
    k.box((x, y+.118, bottom-.187), (w-.077, d-.235, .365), 'oak')
    k.box((x, y, bottom-.032), (w+.106, d+.078, .073), 'tar')
    k.box((x, y, bottom+.01), (w+.072, d+.053, .032), 'cut')
    k.box((x, back-.089, (top+bottom)/2), (w-.081, .173, top-bottom), 'snow')
    screen(k, x, back-.182, bottom+.071, w-.162, top-bottom-.142, wood='oxblood')
    rail(k, (x-w/2, front), (x+w/2, front), bottom, 8)
    k.box((x, front, top-.066), (w+.096, .115, .094), 'oxblood')
    for s in (-1, 1):
        edge = x+s*w*.5
        rail(k, (edge, front), (edge, back-.071), bottom, 5)
        for v in (front, back-.045):
            post(k, edge, v, bottom, top-.016, .063)
        k.box((edge, y, top-.049), (.078, d+.085, .093), 'tar')
        k.beam((edge, front+.308, bottom-.291), (edge, front-.021, bottom-.054),
               .057, .063, 'oxblood', bevel=True)


def tea_set(k, x, y, base):
    """A handle and spout identify the teapot even without a shop sign."""
    upright(k, x, y, [(base, .044, 'jade'), (base+.039, .077, 'celadon'),
                       (base+.085, .05, 'celadon'), (base+.096, .053, 'porcelain'),
                       (base+.112, .014, 'jade')], 9)
    k.beam((x+.052, y, base+.03), (x+.108, y, base+.09), .037, .032, 'celadon')
    k.arch((x-.067, y, base+.034), .035, .012, .019, 'celadon', n=5, rise=.046)
    for dx, dy in ((-.121, -.061), (.127, -.044)):
        upright(k, x+dx, y+dy, [(base, .021, 'porcelain'), (base+.043, .038, 'porcelain'),
                                  (base+.041, .03, 'slip'), (base+.03, .027, 'loam')], 7)

def flowering_branch(k, x, y, z):
    """An off-centre branch, two clusters of leaves and a few pale blossoms."""
    def p(a, b, c):
        return x+a, y+b, z+c
    root = p(-.031, .025, .118)
    k.beam(p(.042, 0., -.035), root, .047, .043, 'olive_bark')
    for bx, by, bz in ((-.124, .021, .211), (.073, .016, .285), (.121, -.083, .141)):
        tip = p(bx, by, bz)
        k.beam(root, tip, .026, .025, 'olive_bark')
        for i in range(6):
            angle = i*2.4+bz*11.
            u, v = cos(angle), sin(angle)
            r = .091+.013*(i%3)
            h = .06-.022*(i%4)
            def leaf(along, wide, rise):
                return p(bx+u*r*along-v*wide, by+v*r*along+u*wide, bz+rise)
            k.sheet([tip, leaf(.53, -.038, h+.024), leaf(1., 0., h), leaf(.48, .04, h+.022)],
                    ('sage', 'leaf', 'turf')[i%3])
            if i%2:
                a, b, c = leaf(.71, .004, h+.022)
                k.drum((a, b, c), .012, .028, .024, 5, 'blossom')
