"""Roof details on the existing clay, lead, felt and earthen building sets."""
from math import cos, pi, sin, tau


SIDES = (-1, 1)


def east_asia(k, town, tier, variant):
    # Match the control stations of the original swept tile field. The
    # weather caps and chiwen are already there. Add the lapped transverse
    # courses and the stepped bearing of the column -> projecting eaves.
    def course(x, y, w, d, z, rise, hip, up, rich=False):
        rows = (0, .27, .56, .79) if rich else (0, .27, .56)
        if town and tier == 3:
            rows = (0, .27, .56) if rich else (0, .27)
        ornate = hip == 1
        for s in SIDES:
            for t in rows:
                span = w*(1+(hip-1)*t)
                base = z+rise*(.20*t+.80*t**1.55)
                for flank in (True, False):
                    if flank and ornate:
                        continue
                    div = 8 if ornate else 4
                    run = []
                    for j in range(div+1):
                        u = j/div-.5
                        a, b = (s*span*.5, u*d*(1-t)) if flank else (span*u, s*d*.5*(1-t))
                        if ornate and not t and s > 0:
                            b -= .013  # keep the thicker rear eave on its plot
                        h = base+up*abs(2*u)**3*(1-t)**1.45
                        run.append((x+a, y+b, h+.008))
                    if town and tier > 1 and (s > 0) != flank:
                        run.reverse()
                    for left, right in zip(run, run[1:]):
                        size = (.041 if not t else .019)*(1.3 if w > 2 else 1)
                        if not town or tier == 1:
                            k.beam(left, right, size, size, "slate" if t else "blue")
                            continue
                        # Folded cap on a solid tiled roof. Only the top lip
                        # and the eaves' projecting return are exposed.
                        dx, dy = (s*size*.5, 0) if flank else (0, s*size*.5)
                        def lip(p, side, height):
                            return p[0]+side*dx, p[1]+side*dy, p[2]+height*size
                        a, b = lip(left, 1, .40), lip(right, 1, .40)
                        k.panel([lip(left, -1, .40), a, b, lip(right, -1, .40)], "slate" if t else "blue")
                        if not t:
                            k.panel([a, lip(left, 1, -.56), lip(right, 1, -.56), b], "slate")
            for r in SIDES:
                u, v = x+s*w*.39, y+r*d*.34
                scale = min(1.7, w*.732)
                if town and tier == 3:
                    # The stacked pavilion hides the inner bearing blocks.
                    k.beam((u, v, z-.133*scale), (u+s*w*.048, v+r*d*.105, z-.018),
                           .084*scale, .103*scale, "clay")
                    continue
                # Bearing blocks, split arms and a pair of short golden end caps.
                k.box((u, v, z-.156*scale), (.145*scale, .136*scale, .082*scale), "oak")
                for j in SIDES:
                    a = (u+j*.039*scale, v, z-.143*scale)
                    b = (u+j*.105*scale, v+r*.062*scale, z-.072*scale)
                    k.beam(a, b, .052*scale, .072*scale, "clay", True)
                    k.box(b, (.056*scale, .069*scale, .049*scale), "gold")
                k.beam((u, v-r*.033, z-.084*scale), (u+s*w*.048, v+r*d*.105, z-.018),
                       .078*scale, .094*scale, "clay", True)
    if not town:
        body = {"": (-.055, .245, 1.61, 1.49, .882, .448, 1., .12),
                "v2": (-.20, .24, 1.36, 1.23, .89, .40, .79, .10209),
                "v3": (.16, .36, 1.53, 1.10, .80, .38, .62, .0913),
                "tier1": (-.06, .30, 1.30, 1.14, .65, .31, .77, .065),
                "tier3": (-.12, .24, 1.34, 1.11, 1.707, .39, .56, .115)}
        course(*body[variant], rich=tier > 1)
        if tier == 3:
            course(-.10, .14, 1.65, 1.36, .93, .29, .61, .11288)
    else:
        z = 1.17+.165*(tier-1)
        course(0, .43, 3.07, 2.31, z, .60, .68, .219, True)
        if tier > 1:
            course(0, .44, 1.87+.14*(tier-1), 1.62, z+.84+.08*(tier-1), .42, .49, .13446)
        if tier == 3:
            course(0, .49, 1.2, 1.03, z+1.56, .39, .46, .12)


def ironforge_guild(k, town, tier, variant):
    # Standing seams on the saddle and open truss on each end. Work in a
    # ridge-aligned frame so both crosswise variants keep the same joints.
    cross = variant in ("v2", "v3")
    if town:
        x, y, length, span, z = -.36, .48, 2.6, 1.6, .604+.18*tier
    else:
        x, y = (-.25 if cross else -.1), (.18 if tier == 1 else .13)
        length, span = (1.12, .89) if tier == 1 else (1.06, 1.27) if cross else (1.27, 1.06)
        z = (.522, .762, 1.052)[tier-1]

    def point(u, v, h):
        return (x+v, y+u, z+h) if cross else (x+u, y+v, z+h)

    def cut(u):
        # Small dip in the middle of the original gabled cap.
        if u < -.36 or u > .38:
            return 0
        return -.025*((u+.36)/.44 if u < .08 else (.38-u)/.30)

    def lantern(s):
        # Lantern openings and bands on the return of the bell tower.
        k.box((1.459, .48+s*.146, .88+.24*tier), (.042, .18, .438), "shade")
        k.box((1.486, .48+s*.146, .88+.24*tier), (.038, .031, .441), "cut")
        if s == 1:
            k.box((1.464, .48, .65+.24*tier), (.084, .661, .082), "stone")
        k.box((1.467, .48+s*.315, .74+.24*tier), (.079, .071, 1.32), "oak")

    rib = "jade" if town and tier == 3 else "oak" if variant in ("v3", "tier1", "dark") else "blue"
    count = 10 if town else 6
    copper = town and tier == 3
    run, width, h = length*1.09, span*1.13, span*.48
    for s in SIDES:
        for j in range(count+1):
            t = (j/count-.5)*.972
            a, v = t*run, cut(t)
            p = point(a, 0, h+v+.012)
            q = point(a, s*.24*width, h*.58+v*.52+.01)
            r = point(a, s*.50*width, .012)
            size = .045 if j in (0, count) else .021
            if copper:
                # Copper is folded over the parent roof; solid rectangular
                # bars would spend four hidden faces on each half seam.
                for a, b in ((p, q), (q, r)):
                    for side in SIDES:
                        edge = [(a[0]+side*size*.5, a[1], a[2]), (a[0], a[1], a[2]+size*.84),
                                (b[0], b[1], b[2]+size*.84), (b[0]+side*size*.5, b[1], b[2])]
                        k.panel(edge if side != s else edge[::-1], rib)
            else:
                k.beam(p, q, size, size, rib)
                k.beam(q, r, size, size, rib)
            if j % 2 == int(copper):
                k.box(r, (.046, .058, .059), "gold")
        for t, height in ((.24, .58), (.37, .29)):
            k.beam(point(-run*.49, s*t*width, height*h), point(run*.49, s*t*width, height*h),
                   .022, .017, "tar" if rib == "oak" else "slate")

        if copper:
            # The tower and counting-room wing occupy the gable ends.
            lantern(s)
            continue
        edge = run*.497*s
        k.beam(point(edge, -.485*width, .028), point(edge, .485*width, .028), .058, .076, "oak")
        k.beam(point(edge, 0, .032), point(edge, 0, h-.017), .066, .065, "oak")
        for i in SIDES:
            k.beam(point(edge, i*.37*width, .06), point(edge, 0, .81*h), .052, .056, "cut")
            # Two iron-framed vents with reflected light on the stone sill.
            v = i*.13*width
            a, b = (.18*width, .31*h)
            size = (.039, a, b) if not cross else (a, .039, b)
            k.box(point(edge, v, .27*h), size, "shade")
            k.beam(point(edge+s*.022, v-a*.6, .116*h), point(edge+s*.022, v+a*.6, .116*h),
                   .056, .044, "stone")
            for j in SIDES:
                k.beam(point(edge+s*.022, v+j*.032, .115*h), point(edge+s*.022, v+j*.032, .409*h),
                       .021, .021, "gold")
        if town and tier > 1:
            lantern(s)


def desert_oasis(k, town, tier, variant):
    # Punched parapets let light through rather than painting crenels.
    # No new domes, awnings, drying rails or intrusions into the well.
    def parapet(x, y, w, d, top, rear=True):
        for s in SIDES:
            for end in (False, True):
                if end and s == 1 and not rear:
                    continue
                span = (w if end else d)-.04
                n = max(3, round(span/.188))
                def point(u, h):
                    a, b = (u, s*(d*.5-.038)) if end else (s*(w*.5-.038), u)
                    return x+a, y+b, top+h
                for i in range(n+1):
                    u = (i/n-.5)*span
                    if end and i in (0, n):
                        continue
                    corner = i in (0, n)
                    size = .111 if corner else .071
                    k.box(point(u, .062), (size, size, .162 if corner else .133), "stone")
                    if corner:
                        k.box(point(u, .157), (.128, .128, .047), "chalk")
                k.beam(point(-span/2, .118), point(span/2, .118), .09, .043, "chalk", True)
                k.beam(point(-span/2, -.025), point(span/2, -.025), .132, .038, "clay")

    def screen(edge, y, z, w, h):
        # Deep cedar mashrabiya with a worn projecting sill and three
        # pairs of slender diagonal splints in the lower register.
        k.box((edge, y, z), (.053, w, h), "shade")
        for side in SIDES:
            k.box((edge+.034, y+side*w*.52, z), (.083, .046, h+.049), "oak")
            k.box((edge+.042, y, z+side*h*.52), (.128, w+.128, .055), "cut")
            k.box((edge+.053, y, z+side*h*.56), (.143, w+.074, .028), "stone")
        for i in range(3):
            v = y+(i-1)*w/3
            for s in SIDES:
                k.beam((edge+.036, v-s*w/6, z-h*.475), (edge+.036, v+s*w/6, z+h*.154),
                       .018, .016, "cut")
            k.box((edge+.047, v, z+h*.315), (.038, .022, h*.357), "oak")
        k.box((edge+.051, y, z+h*.15), (.059, w, .039), "oak")
        k.box((edge+.038, y, z+h*.708), (.111, w+.038, .061), "chalk")

    if town:
        top = .949+.07*(tier-1)
        parapet(-.60, .695, 2.12, 1.82, top, tier == 1)
        for j in (-1, 0, 1):
            screen(.403, .695+j*.502, top-.448, .346, .321)
        # Low ring of alternately faced brick at the base of the lime dome.
        def foot(a):
            return -.6+.68*cos(a), .695+.68*sin(a), top+.038
        for i in range(24):
            k.beam(foot(i*tau/24), foot((i+1)*tau/24), .073, .089,
                   "stone" if i % 2 else "chalk", True)
    else:
        dims = {"": (-.25, .24, 1.12, 1.08, 1.067), "tier1": (.08, .27, 1.36, 1.04, .873),
                "v2": (-.44, .24, .72, 1.17, 1.193), "v3": (-.21, .29, 1.28, .99, 1.013),
                "tier3": (-.04, .30, 1.62, 1.09, 1.103)}
        x, y, w, d, top = dims[variant]
        parapet(x, y, w, d, top, variant != "v3")
        if variant == "v2":
            parapet(.34, .50, .87, .59, 1.013)
            screen(.762, .5, .604, .31, .291)
        elif variant in ("", "v3"):
            if not variant:
                screen(.761, .477, .418, .329, .211)
            else:
                screen(.78, -.086, .42, .29, .209)
        else:
            for j in SIDES:
                screen(x+w*.5-.013, y+j*d*.221, top-.4, .292, .311)


def steppe_nomad(k, town, tier, variant):
    # Rolled felt edge and dyed lozenge binding. Fit both rims to the
    # original conical sections, without adding more ground-side guy lines.
    if town:
        y = .1
        outer, inner = (((1.216, 1.067), (.958, 1.251)),
                        ((1.325, 1.47), (1.043, 1.704)),
                        ((1.421, 1.821), (1.117, 2.081)))[tier-1]
    else:
        y, outer, inner = ((.09, (.619, .502), (.541, .625)),
                           (.105, (.833, .97), (.674, 1.161)),
                           (.016, (.923, 1.403), (.782, 1.613)))[tier-1]
    n = 32
    def pt(i, t, lift=0):
        r = outer[0]+t*(inner[0]-outer[0])+.008
        a = i*tau/n
        return r*cos(a), y+r*sin(a), outer[1]+t*(inner[1]-outer[1])+lift
    for i in range(n):
        a, b = pt(i, .021), pt(i+1, .021)
        k.beam(a, b, .053, .065, "oak", True)
        # Continuous trim and a contrasting chevron on each scallop, with
        # no projection onto the felt panels or paint in the team mask.
        def sash(low, high, mat):
            k.panel([pt(i, low, .019), pt(i+1, low, .019),
                     pt(i+1, high, .019), pt(i, high, .019)], mat)
        sash(.07, .24, "jade")
        sash(.24, .58, "reed")
        sash(.58, .71, "oak")
        s, t = (.22, .58) if i % 2 else (.58, .22)
        k.panel([pt(i, s-.084, .026), pt(i+1, t-.084, .026),
                 pt(i+1, t+.084, .026), pt(i, s+.084, .026)], "clay")
