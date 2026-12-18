"""Joinery of the weighing guild. Local south is -Y, floors are at .046."""
from math import cos, pi, sin, tau


def bank(k, x, y, w, d, z, facing="plaster", foot=.29, base=.032):
    """Broad battered foot, recessed infill and dark through-ties."""
    k.box((x, y, (base + foot)/2), (w+.034, d+.034, foot-base), "stone")
    k.box((x, y, foot), (w+.061, d+.06, .057), "sill")
    k.box((x, y, (foot+z)/2), (w, d, z-foot), facing)
    k.box((x, y, z-.039), (w+.06, d+.067, .09), "tar")
    for a in (-1, 1):
        for b in (-1, 1):
            k.box((x+a*(w/2-.014), y+b*(d/2-.014), (foot+z)/2),
                  (.087, .087, z-foot), "oak")
        k.beam((x-w/2-.012, y+a*(d/2-.03), foot+.04),
               (x-w/2-.012, y+a*d*.115, z-.075), .04, .061, "oak")


def hood(k, x, y, z, w, d, rise, cross=False, tile="coal", lean=.075, face="oak", patched=False):
    """Clipped ridge, steep upper pitch and a flared weather skirt.

    Each course has an exposed edge; the laths and slate nails live in the atlas.
    The ridge shifts off-axis so the two slopes catch light differently.
    """
    if cross:
        w, d = d, w
    shave = min(w*.085, d*.096)
    lip = min(.05, w*.044, d*.047)
    count = 6 if d > 1.5 else 4
    spans = (-1, -.47, 0, .46, 1) if patched else (-1, 0, 1)

    def pos(u, v, h):
        return (x-v, y+u, z+h) if cross else (x+u, y+v, z+h)

    def p(e, side, t, offset=0):
        v = d*(side*.5*t + (1-t)*lean)
        # Dead load bows the purlins; the projecting eave tips spring back up.
        dip = lip*(1-abs(e))*(.76+.26*t)
        if patched:
            dip += lip*.246*sin(e*tau)*(1-.43*t)
        h = rise*(1-t)*(1-.46*t) + offset - dip
        return pos(e*(w*.5 - shave*max(0, 1-2*t)), v, h)

    for s in (-1, 1):
        for j in range(count):
            a, b = j/count, (j+1)/count
            extra = lip * (.27 if j % 2 else .36)
            for i, (u, v) in enumerate(zip(spans, spans[1:])):
                row = [p(u, s, a), p(u, s, b, extra), p(v, s, b, extra), p(v, s, a)]
                shade = [p(u, s, b), p(v, s, b), row[2], row[1]]
                k.panel(row[::-s], tile)
                if j == count-1:
                    k.panel(row[::s], "tar")
                k.panel(shade[::-s], "iron")
                if patched and (i+3*j+s) % 4 == 0:
                    # A short new slate spliced into the old course, one corner lifting.
                    u1, u2 = u+(v-u)*.16, u+(v-u)*.58
                    k.panel([p(u1, s, a, .006), p(u1, s, b, extra+.011),
                             p(u2, s, b, extra+.03), p(u2, s, a, .007)][::-s], "slate")
            for e in (-1, 1):
                # A small hanging hip closes the cut-back tip of the gable.
                centre = pos(e*w/2, d*lean, -.045)
                tri = [centre, p(e, s, a), p(e, s, b)]
                k.panel(tri[::-s*e], face)
                k.panel([tri[1], tri[2], p(e, s, b, extra)][::s*e], "tar")
        for u, v in zip(spans, spans[1:]):
            k.beam(p(u, s, 1), p(v, s, 1), lip*1.16, lip*1.6, "tar")
        for u in (-.78, -.248, .248, .78):
            k.beam(p(u, s, 1, -lip), p(u, s, .729, -lip), lip*1.21, lip*1.264, "cut")
    for e in (-1, 1):
        for s in (-1, 1):
            for a, b in ((0, .5), (.5, 1)):
                k.beam(p(e, s, a, -.012), p(e, s, b, -.012), lip, lip*1.48, "oak")
        k.beam(p(e, -1, 1, -.034), p(e, 1, 1, -.034), lip, lip*1.5, "tar")
        k.beam(pos(e*w*.5, d*lean, -.052), p(e, 1, 0), lip*1.38, lip, "cut")
        k.beam(p(e, -1, .5, -.027), p(e, 1, .5, -.027), lip, lip, "tar")
    for u, v in zip(spans, spans[1:]):
        k.beam(p(u, 1, 0, .015), p(v, 1, 0, .015), lip*1.87, lip*1.23, "iron", patched)
    for u in (-.913, .913):
        strap = (lip*1.46, lip*2.18, lip*1.53)
        k.box(p(u, 1, 0, .014), (strap[1], strap[0], strap[2]) if cross else strap, "sill")


def shed(k, x, y, z, w, d, rise, tile="slate"):
    """Single sloping add-on, low edge towards the lane."""
    for a in (-1, 1):
        k.beam((x+a*w/2, y-d/2, z), (x+a*w/2, y+d/2, z+rise), .05, .08, "oak")
    for i in range(3):
        y0, z0 = y-d/2+d*i/3, z+rise*i/3
        k.extrude([(x-w/2, y0, z0+.04), (x+w/2, y0, z0+.04),
                   (x+w/2, y0+d/3, z0+rise/3+.021), (x-w/2, y0+d/3, z0+rise/3+.021)],
                  (0, 0, .032), tile)
    k.box((x, y-d/2, z), (w+.054, .063, .089), "tar")


def flue(k, x, y, z, top, w, hooded=True):
    """Flared firebrick throat, soot collar, open slots below a folded rain hat."""
    crest = top - (w*.57 if hooded else 0)
    def lip(d, h):
        return [(x+a*w*d, y+b*w*d, h) for a, b in ((-1,-1), (1,-1), (1,1), (-1,1))]

    k.join(lip(.78, z), lip(.5, z+(crest-z)*.44), "brick")
    k.join(lip(.5, z+(crest-z)*.44), lip(.48, crest), "brick")
    k.box((x, y, crest-w*.34), (1.036*w, 1.036*w, .09*w), "iron")
    k.box((x, y, crest-w*.128), (1.13*w, 1.13*w, w*.196), "brick")
    k.box((x, y, crest-w*.024), (1.05*w, 1.05*w, w*.048), "sill")
    k.panel(lip(.389, crest+.001), "shade")
    # Mineral staining down two leeward faces of the brick throat.
    for s in (-1, 1):
        for i, depth in enumerate((.72, 1.01, .57)):
            u = (i-1)*.254
            stain = ((u-.142, -.362), (u+.01, -depth), (u+.114, -.36))
            k.panel([(x+w*(t if s>0 else -.505), y+w*(-.505 if s>0 else -t), crest+w*h)
                     for t, h in stain], "oxblood" if i != 1 else "tar")
    if hooded:
        for px, py, _ in lip(.405, crest):
            k.box((px, py, crest+.175*w), (.122*w, .122*w, .35*w), "iron")
        k.box((x, y, top-.215*w), (1.28*w, 1.28*w, .085*w), "tar")
        k.join(lip(.66, top-w*.18), lip(.25, top), "iron")
        k.panel(lip(.25, top), "sill")


def pennant(k, x, y, z, w, h):
    k.box((x, y+.066, z), (.051, .16, .049), "tar")
    k.box((x, y, z), (w+.105, .05, .046), "oak")
    for s in (-1, 1):
        outer, fold = (x+s*w*.49, y-.018, z-h*.76), (x, y-.069, z-h)
        k.sheet([(x, y-.03, z), (x+s*w/2, y-.02, z), outer, fold], "team")
        k.beam(fold, outer, .013, .018, "gold")


def hearth(k, x, y, w):
    """A hot recess behind a deep arch; use the full span, including the jambs."""
    r, t = .36*w, .14*w
    z = .046 + .455*w
    k.box((x, y-.01, z-.058*w), (2*r, .032, .73*w), "shade")
    k.arch((x, y-.075*w, z), r, t, .22*w, "stone", 9, .30*w)
    k.arch((x, y-.05*w, z), r*.82, r*.18, .052*w, "tar", 7, .24*w)
    k.box((x, y-.151*w, z+.37*w), (.133*w, .118*w, .175*w), "quarry")
    for s in (-1, 1):
        u = x+s*(r+t*.5)
        k.box((u, y-.075*w, z-.22*w), (t, .22*w, .46*w), "stone")
        for h in (0, -.38):
            k.box((u, y-.081*w, z+h*w), (t*1.21, .27*w, .087*w), "sill")
    k.box((x, y-.129*w, z-.181*w), (w*.78, .331*w, .09*w), "iron")
    k.box((x, y-.051*w, z-.076*w), (.57*w, .061*w, .124*w), "clay")
    for i, h in enumerate((.077, .211, .13, .28, .17, .097)):
        u = x+(i-2.5)*w*.081
        v = y-w*(.105+.052*(i%2))
        k.drum((u, v, z-w*.125), .071*w, 0, w*h, 5, "spice")
        k.drum((u, v-.026*w, z-w*.131), .062*w, 0, .73*w*h, 4, "amber")
    k.box((x, y-.207*w, z-.103*w), (w*.53, .045*w, .043*w), "amber")
    for dx in (-.19, 0, .19):
        k.box((x+dx*w, y-.23*w, z-.117*w), (.027*w, .057*w, .092*w), "iron")


def wheel(k, x, y, z, r, front=False):
    """Twin wooden cheeks, radial buckets, iron axle. Axle sticks out of the wall."""
    def p(u, v, h):
        return (x+u*r, y-v*r, z+h*r) if front else (x-v*r, y-u*r, z+h*r)

    def rim(v, radius):
        return [p(cos(i*pi/6)*radius, v, sin(i*pi/6)*radius) for i in range(12)]

    for a, b in ((-.24, -.12), (.12, .24)):
        rings = [rim(a, .82), rim(a, .974), rim(b, .974), rim(b, .82)]
        for j in range(4):
            k.join(rings[j-1], rings[j], "oak" if j != 3 else "cut")
    for i in range(12):
        a = i*pi/6+.075
        u, h = cos(a), sin(a)
        # The buckets lean over the rim in the direction of the falling water.
        blade = [p(d*u-t*h, -.26, d*h+t*u)
                 for d, t in ((.785, -.106), (1.029, -.056), (1.029, .025), (.785, -.019))]
        k.extrude(blade, (0, -.52*r, 0) if front else (-.52*r, 0, 0), "cut")
        if i < 6:
            k.beam(p(-.87*u, .141, -.87*h), p(.87*u, .141, .87*h), .092*r, .117*r, "oak")
    k.beam(p(0, -.60, 0), p(0, .50, 0), .273*r, .273*r, "tar", True)
    k.beam(p(0, .19, 0), p(0, .32, 0), .354*r, .354*r, "iron", True)
    for s in (-1, 1):
        u, v, _ = p(s*.54, .381, -1)
        k.beam((u, v, .046+.022*r), p(0, .381, .054), .126*r, .146*r, "oak")


def pan(k, x, y, z, h, r):
    """Three suspension cords to a shallow cast bowl, z is the top pivot."""
    k.beam((x, y, z), (x, y, z-h*.39), .02, .02, "iron")
    for i in range(3):
        a = i*tau/3+.28
        k.beam((x, y, z-h*.39), (x+r*cos(a), y+r*sin(a), z-h), .016, .016, "tar")
    k.drum((x, y, z-h-r*.47), r*.47, r, r*.47, 9, "clay")
    k.drum((x, y, z-h), r*1.05, r*1.05, .031, 9, "gold")
    k.drum((x, y, z-h+.032), r*.87, r*.87, .003, 9, "loam")


def tub(k, x, y, r=.14, z=.047, ore="iron"):
    k.drum((x, y, z), r*.82, r, r*1.65, 8, "oak")
    for h, d in ((.18, .9), (1.4, 1.025)):
        k.drum((x, y, z+r*h), r*d, r*d, r*.16, 8, "iron")
    for i in range(6):
        a = (i*2.56 + x)
        k.drum((x+r*cos(a)*i*.146, y+r*sin(a)*i*.146, z+r*1.637),
               .39*r, .20*r, (.41-.052*i)*r, 5, ore if i%3 else "sill")


def entry(k, x, y, w, h):
    """Strap hinges, a small transom, stone jambs and individual worn treads."""
    k.door(x, y, .047, w, h)
    k.beam((x-w*.316, y-.041, .047+h*.2), (x+w*.307, y-.041, .047+h*.69),
           .022, .037, "cut")
    k.box((x+.27*w, y-.061, .047+h*.393), (.052, .046, .058), "gold")
    for s in (-1, 1):
        px = x+s*w*.509
        k.box((px, y-.029, h*.59), (.052, .073, h*.89), "tar")
        k.box((px, y-.046, .135), (.089, .131, .18), "quarry")
        x0 = x+s*(w*.256+.013)
        k.beam((x0-.016, y-.095, .069), (x0, y-.237+s*.016, .069),
               w*.523, .058, "quarry" if s > 0 else "sill", True)
    k.box((x, y-.044, h+.024), (w*.73, .031, .053), "amber")
    for a in (-.19, 0, .19):
        k.box((x+a*w, y-.063, h+.024), (.022, .022, .063), "iron")


def oriel(k, x, y, z, w, h, warm=False):
    """A small projecting work-light on the street return. Face to the west."""
    k.box((x-.021, y, z), (.095, w, h), "tar")
    k.box((x-.073, y, z), (.023, w*.903, h*.87), "amber" if warm else "shade")
    for a in (-1, 1):
        k.box((x-.052, y, z+a*h/2), (.158, w+.089, .048), "oak")
        k.box((x-.091, y+a*w*.445, z), (.039, .038, h), "cut")
        k.beam((x, y+a*w*.316, z-.825*h),
               (x-.114, y+a*w*.316, z-.524*h), .041, .041, "oak")
    for a in (-.17, .17):
        k.box((x-.097, y+a*w, z), (.033, .028, h*.918), "oak")
    k.box((x-.093, y, z+h*.095), (.031, w, .024), "iron")
    k.beam((x, y, z+h/2+.067), (x-.133, y, z+h/2+.016), w+.091, .043, "slate")


def lamp(k, x, y, z):
    k.beam((x, y+.181, z), (x, y-.04, z), .044, .052, "oak")
    k.beam((x, y+.126, z-.137), (x, y, z), .024, .024, "tar")
    k.drum((x, y, z-.221), .044, .071, .133, 5, "amber")
    k.drum((x, y, z-.104), .092, .024, .107, 5, "iron")
    k.drum((x, y, z-.246), .047, .065, .035, 5, "tar")


def implement_rack(k, x, y, z, w):
    """Different handles and heads instead of an applied trade sign."""
    k.box((x, y, z), (w, .053, .063), "tar")
    for i in range(3):
        u = x+w*(i-1)*.319
        k.beam((u-.03+i*.024, y-.05, z-.194-i*.051), (u, y-.05, z+.088),
               .03, .029, "cut")
        k.beam((u-.054, y-.05, z+.031), (u+.046, y-.05, z+.028),
               .051, .066-i*.012, "iron", True)


def millrace(k):
    """A high wooden launder, its spill and the tail water in the stone trench."""
    x = -1.149
    # Headwater. The mouth is just clear of the upper buckets.
    k.box((x, 1.107, .361), (.328, .296, .652), "stone")
    for a in (-1, 1):
        u = x+a*.133
        k.beam((u, 1.122, .596), (u, 1.122, 1.038), .07, .07, "tar")
        k.beam((u, 1.105, .627), (u, .734, .93), .06, .093, "cut")
        k.beam((u, .606, .987), (u, 1.348, 1.115), .065, .161, "oak")
    k.beam((x, .606, .931), (x, 1.343, 1.059), .284, .062, "tar")
    k.beam((x, .618, 1.005), (x, 1.343, 1.133), .211, .038, "copper")
    for i in range(3):
        u = x+(i-1)*.067
        k.beam((u, .635, 1.001), (u, .526, .849-.034*i), .071, .044,
               "porcelain" if i == 0 else "copper")
    # Bearing and square iron axle dog. The octagon is in the YZ plane.
    k.extrude([(-1.389, .089+.116*cos(i*pi/4), .653-.116*sin(i*pi/4))
               for i in range(8)], (-.052, 0, 0), "iron")
    k.box((-1.45, .089, .653), (.035, .097, .097), "gold")
    for v in (-.222, .382):
        k.box((-1.351, v, .153), (.159, .163, .163), "sill")
    k.box((-1.344, .089, .306), (.081, .512, .056), "tar")
    # A broken, pale lip of foam, strongest at the lower paddles.
    for i in range(5):
        u = x+.111*sin(2.04*i)
        v = -.231-.083*i
        k.drum((u, v, .078), .072-i*.006, .044-i*.007, .059-i*.011, 5,
               "porcelain" if i % 3 else "sage")
    # Kindling dries above the outfall on a short plank bridge.
    k.box((-1.173, -.792, .193), (.501, .253, .046), "tar")
    for i in range(5):
        u = x+(i%3-1)*.116+.061*(i//3)
        h = .267+i//3*.102
        k.beam((u, -.923-.036*sin(i), h), (u+.017, -.679, h-.006),
               .107, .101, "cut" if i % 3 else "oak", True)
    k.box((-1.139, -.786, .428), (.235, .036, .039), "iron")
