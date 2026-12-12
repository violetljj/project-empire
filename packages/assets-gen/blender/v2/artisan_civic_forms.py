"""Details in the local coordinates of the fitted residential/council models.
Keep the courtyard free for render-side arcades, awnings, and activity props.
"""
from math import cos, pi, sin

SIDES = (-1, 1)


def byzantine_med(k, town, tier, variant):
    # Salt-washed stone, alternating brick voussoirs, tile courses. The
    # side chapel and street portico belong to the runtime, not this mesh.
    x, y, w, d, top = (0, .76, 2.68, 1.72, .77+.12*tier) if town else (
        {"v2": -.32, "v3": .28}.get(variant, 0), .32, 1.28 if tier == 1 else 1.44, .92, .41+.11*tier)

    def hip(cx, cy, width, depth, z):
        hx, hy = (width+.088)/2, (depth+.092)/2
        rise = min(.5, depth*.32)
        inset = min(hx*.72, hy*.57)
        rows = max(2, round(rise/.09))
        for i in range(rows):
            t = i / rows
            a, b, level = hx-t*inset, hy*(1-t), z+.015+t*rise
            size = .038 if not i else .016
            for s in SIDES:
                k.beam((cx-a, cy+s*b, level), (cx+a, cy+s*b, level), size, size, "clay")
                k.beam((cx+s*a, cy-b, level), (cx+s*a, cy+b, level), size, size, "clay")
                if not i:
                    for r in SIDES:
                        k.beam((cx+s*a, cy+r*b, level+.01),
                               (cx+s*(hx-inset), cy, level+rise+.015), .046, .043, "baked", True)

    hip(x, y, w, d, top)
    if not town and tier > 1:
        hip(-.38-x, -.31, .74, .64, .48)
    if not town and tier == 3:
        hip(.40, .40, .62, .60, 1.19)

    bays = 4 if town else 3 if tier == 3 else 2
    radius = min(d/(bays*3.4), (top-.28)*.31)
    spring = top-.155-1.23*radius
    sill = spring-min(.28, radius*1.63)
    for side in SIDES:
        if (town and tier == 3) or (variant == "v2" and side < 0) or (variant == "v3" and side > 0):
            continue
        edge = x + side*(w/2-.003)
        k.box((edge, y, sill-.019), (.091, d*.87, .04), "stone")
        for j in range(bays):
            mid = y+(j-(bays-1)*.5)*d*.81/bays
            def point(r, a, deep):
                return edge+side*deep, mid+side*r*cos(a), spring+r*sin(a)
            back = [(edge+side*.013, mid+side*i*radius, sill) for i in SIDES]
            k.panel(back + [point(radius, i*pi/7, .013) for i in range(8)], "shade")
            for i in range(7):
                a, b = pi*i/7, pi*(i+1)/7
                outer = radius*1.45 if i == 3 else radius*1.33
                k.extrude([point(radius, a, -.016), point(outer, a, -.016),
                           point(outer, b, -.016), point(radius, b, -.016)],
                          (side*(.086 if i == 3 else .066), 0, 0), "clay" if i % 2 else "chalk")
            k.box((edge+side*.022, mid, (sill+spring+radius)/2),
                  (.02, .024, spring+radius-sill), "cut")
            for s in SIDES:
                line = mid+s*radius*1.17
                k.box((edge, line, (sill+spring)/2), (.083, radius*.34, spring-sill), "chalk")
                k.box((edge, line, spring), (.104, radius*.57, .035), "baked")
    # Fit to the same plinth transform as the original offset dwellings.
    if variant in ("v2", "v3"):
        shift, scale = (.0457, .9544) if variant == "v2" else (.014, .9339)
        # Tuck the end tiles inside the edge of the offset court.
        k.verts = [(u*scale+shift-.014*(1 if u > 0 else -1) if abs(u) > 1 else u*scale+shift, v, z)
                   for u, v, z in k.verts]


def center(variant):
    return {"v2": .135, "v3": -.135}.get(variant, 0)


def meso_sun(k, town, tier, variant):
    x, y = center(variant), .60 if town else .30
    w, d = (2.72, 1.96) if town else (1.36, .98)
    height = .31+.168*tier
    top = .297+.13*tier+height
    # Inlaid jade fret and recessed earthen vents in the battered return.
    for s in SIDES:
        edge = x+s*(w*.5-.027)
        bays = (4 if tier == 3 else 5) if town else 3
        for j in range(bays):
            mid = y+.79*d*(j/(bays-1)-.5)
            h = min(.26, height*.37)
            z = top-.186-h*.52
            k.box((edge, mid, z), (.074, .132, h), "shade")
            for r in SIDES:
                k.box((edge+s*.017, mid+r*.085, z), (.096, .041, h+.025), "stone")
            k.box((edge+s*.029, mid, z+h/2), (.102, .236, .04), "chalk")
            k.box((edge+s*.059, mid, top-.091), (.085, .125, .11), "jade")
            k.box((edge+s*.092, mid, top-.092), (.03, .068, .061), "gold")

    if not town:
        # Stepped reed skirts with a bound ridge and paired rake boards.
        k.beam((x-.738, y, top+.382), (x+.738, y, top+.382), .082, .075, "oak", True)
        for s in SIDES:
            for offset, z, size in ((.564, .051, .058), (.273, .23, .027)):
                k.beam((x-.706, y+s*offset, top+z), (x+.706, y+s*offset, top+z),
                       size, size, "cut", True)
            for i in range(7):
                u = x+(i-3)*.233
                size = .046 if i in (0, 6) else .019
                a, b, c = (u, y, top+.392), (u, y+s*.273, top+.25), (u, y+s*.579, top+.041)
                k.beam(a, b, size, size, "oak")
                k.beam(b, c, size, size, "oak")
                if s == 1:
                    k.box((u, y, top+.389), (.032, .101, .094), "reed")
        return

    # A stepped crown on the *outer edges*, leaving the central span for
    # the much taller runtime comb. The castle has two raised flank rooms.
    for s in SIDES:
        mid, span, depth, z = ((s*.88, .865, 1.08, top+.485) if tier == 3 else
                               (s*1.116, .57, 1.98, top+.055))
        k.box((mid, y, z+.055), (span, depth, .133), "clay")
        k.box((mid, y, z+.147), (span+.039, depth+.057, .061), "chalk")
        for i in range(5):
            v = y+(i-2)*depth*.194
            tooth = (.068, .142, .23, .142, .068)[i]
            k.box((mid, v, z+.174+tooth/2), (span*.807, depth*.19, tooth), "stone")
            k.box((mid+s*span*.405, v, z+.072), (span*.26, depth*.13, .115), "jade")
            k.box((mid+s*span*.539, v, z+.071), (.022, .093, .067), "gold")
        # Framed earthen projection, shaped like a cut corner in plan.
        k.box((mid, y-depth*.515, z+.093), (span*.51, .088, .212), "shade")
        k.box((mid, y-depth*.551, z+.099), (span*.366, .059, .128), "jade")
        k.box((mid, y-depth*.588, z+.101), (.086, .03, .089), "gold")
    for j in range(13):
        xx = (j-6)*.213
        k.box((xx, y-d*.535, top+.032), (.201, .144, .118), "stone" if j % 2 else "chalk")
        k.box((xx, y-d*.57, top+.023), (.121, .052, .092), "clay" if j % 2 else "jade")


def nordic_viking(k, town, tier, variant):
    x, y = center(variant), .48 if town else .24
    w, d = (3.48, 2.20) if town else (1.50, 1.10)
    top, rise = .469+.161*tier, min(.82, d*.52)
    # The turf blanket follows five unequal longitudinal sections. Fit
    # the split rafters to each station rather than flattening the deck.
    stations = [(-.5, .18*rise), (-.36, 0), (.08, -.025), (.38, 0), (.5, .1296*rise)]
    def lift(u):
        for (a, h), (b, z) in zip(stations, stations[1:]):
            if a <= u <= b:
                return h+(u-a)/(b-a)*(z-h)
    boards = 8 if town else 5
    for s in SIDES:
        for j in range(boards+1):
            t = (.5-j/boards)*.954
            u = x+t*w*1.025
            h = lift(t)
            a = (u, y, top+.063+rise*.97+h)
            b = (u, y+s*d*.264, top+.064+rise*.5626+h*.52)
            c = (u, y+s*d*.568, top+.061)
            size = .052 if j in (0, boards) else .034
            # Use square-cut rafters inside the castle's two carved verges.
            carved = j in (0, boards) or not town or tier < 3
            k.beam(a, b, size, size, "oak", carved)
            k.beam(b, c, size, size, "oak", carved)
            k.box(c, (size+.012, .069, .068), "cut")
        k.beam((x-w*.528, y+s*d*.55, top+.055), (x+w*.528, y+s*d*.55, top+.055),
               .066, .077, "tar", True)
        edge = x+s*w*.56
        if not town and abs(edge) > .96:
            edge -= s*.009
        cap_offset = .017 if town or abs(edge) > .96 else .031
        peak = top+rise*(1.2 if s < 0 else 1.144)
        # Bargeboards and pinned tie. Horns are confined to the dwellings;
        # the hall's carved high prow is a render-side fitting.
        k.box((edge, y, top+.035), (.049, d*1.16, .081), "tar")
        for r in SIDES:
            a = (edge, y+r*d*.58, top-.021)
            b = (edge, y+r*d*.281, top+rise*.658)
            c = (edge, y-r*(0 if town else .142), peak+(.0 if town else .118))
            k.beam(a, b, .052, .087, "oak", True)
            k.beam(b, c, .053, .087, "oak", True)
            k.beam((edge, y+r*d*.305, top+.015), (edge, y, peak-.102), .044, .044, "cut")
            if not town:
                k.beam(c, (edge, y-r*.197, peak+.225), .056, .067, "cut", True)
        k.box((edge, y, (peak+top)/2), (.063, .079, peak-top), "oak")
        k.box((edge+s*cap_offset, y, peak-.058), (.014 if abs(edge) > .96 else .043, .117, .122), "gold")
        wall = x+s*(w*.462+.039)
        for j in range(-2, 3):
            v = y+j*d*.221
            k.box((wall, v, (top+.145)/2), (.071, .059, top-.142), "oak")
            k.box((wall, v, .204), (.087, .084, .123), "tar")
        for j in (-1.5, -.5, .5, 1.5):
            v = y+j*d*.221
            k.box((wall, v, top-.195), (.044, d*.132, .176), "shade")
            k.box((wall+s*.019, v, top-.282), (.062, d*.152, .036), "cut")
            k.box((wall+s*.021, v, top-.192), (.023, .027, .183), "oak")


def west_europe(k, town, tier, variant):
    """Aegis: preserve the high-detail slate, thatch and original street face.
    The cellar, unglazed end and secondary door get the material contrast.
    """
    def casement(u, v, z, side, w=.304, h=.353):
        # A recessed casement at the side or a leaded blind at street level.
        k.box((u, v, z), (.06, w, h), "shade")
        out = u+side*.036
        for i in SIDES:
            k.box((out, v+i*w*.526, z), (.059, .038, h+.026), "oak")
            k.box((out, v, z+i*h*.543), (.114, w+.107, .052), "stone")
        for i in (-1, 0, 1):
            k.box((out, v+i*w*.251, z), (.028, .016, h), "cut")
        k.box((out, v, z+h*.07), (.033, w, .022), "oak")
        # The little pitched brow sheds water past the jambs.
        for i in SIDES:
            k.beam((out, v+i*w*.772, z+h*.61), (out, v, z+h*.813), .15, .041, "slate", True)

    def cladding(u, start, end, z, count, side):
        length = (end-start)/count
        for j in range(count):
            v = start+length*(j+.5)
            h = (.099, .121, .114, .097, .113)[j % 5]
            a = u+side*(.011, .002, .019, .008)[j % 4]
            k.beam((a, v-length*.47, z+h/2), (a, v+length*.47, z+h/2),
                   .072, h, ("stone", "stone", "chalk", "stone", "tar", "stone")[j % 6], True)

    if town:
        # Keep both stair returns clear for the castle finials. The counting
        # room has upstairs lights but its ashlar undercroft is solid.
        for v in (-.44, .276, .992):
            casement(1.717, v, .482, 1, .324, .249)
        cladding(1.698, -.852, 1.358, .055, 10, 1)
        for i in range(4):
            x = 1.706-.01*(i % 2)
            for v in (-.794, 1.323):
                k.box((x, v, .263+i*.145), (.111, .231-.073*(i % 2), .132), "stone" if i % 2 else "chalk")
        # Outer wall of the main hall: the final stair turret covers the
        # northern bay only. Light the two others below the long braces.
        for v in ((-.332, .362) if tier == 3 else (-.332, .362, 1.068)):
            casement(-1.57, v, .812, -1, .346, .413)
        cladding(-1.562, -.601, .621 if tier == 3 else 1.421, .275, 7, -1)
        for s in SIDES:
            k.box((1+s*.485, -.871, 1.13), (.057, .081, .55), "oak")
            k.beam((1+s*.482, -.91, 1.117), (1+s*.275, -.91, 1.409), .048, .059, "oak")
        # Recessed beam holes with broad iron caps on the oak corbels.
        h = (1.53, 1.718, 1.873)[tier-1]
        for j in range(7):
            v = .276+(j-3)*.347
            k.box((1.732, v, h-.108), (.148, .095, .145), "oak")
            k.box((1.814, v, h-.102), (.032, .084, .078), "tar")
        return

    x, y, w, d, eave = {"tier1": (-.086, .088, 1.13, 1.16, .828),
                         "": (-.091, .094, 1.31, 1.42, 1.13),
                         "v2": (-.109, .08, 1.20, 1.31, 1.21),
                         "v3": (-.107, .076, 1.36, 1.25, 1.19),
                         "tier3": (-.061, .071, 1.43, 1.42, 1.9)}[variant]
    floor = .953 if tier == 3 else .213
    street = y-d/2
    blind = 1 if variant == "v2" else -1
    casement(x+blind*w/2, y, floor+(.275 if tier == 1 else .413), blind)
    if tier == 3:
        casement(x-w/2+.042, y-.262, .512, -1)
    for s in SIDES:
        u = x+s*w/2
        cladding(u+s*(-.042 if tier == 3 else .013), street+.041, y+d/2-.046, .041, 7, s)
        for r in SIDES:
            # Separately pegged knees under the overhang.
            v = y+r*d*.298
            k.beam((u, v, eave-.227), (u+s*.11, v, eave-.038), .059, .059, "oak", True)
            k.box((u+s*.113, v, eave-.031), (.039, .084, .089), "cut")
            k.box((u+s*.134, v, eave-.036), (.022, .031, .03), "tar")
    # Rain hood on the original doorstep. The projection is shallow, so
    # the engine's outer pentice can stand well clear of the tie beam.
    entry = x-.207
    lintel = .65 if tier == 1 else .772
    k.beam((entry-.262, street-.074, lintel+.065), (entry+.262, street-.074, lintel+.065),
           .171, .039, "oak", True)
    for s in SIDES:
        k.box((entry+s*.19, street-.098, lintel-.089), (.066, .087, .073), "cut")
    k.box((entry+.103, street-(.025 if tier == 3 else .076), .398), (.049, .061, .049), "gold")

    # A cooper's tub sits on the shoulder of the yard, never on the step.
    # Half-open rim, dark water surface and twin hoops; no standing clutter.
    a, b = (x+w/2+.17, y+.316) if tier != 1 else (.666, .151)
    def ring(r, h):
        return [(a+r*cos(i*pi/5), b+r*sin(i*pi/5), h) for i in range(10)]
    curves = [ring(r, h) for r, h in ((.109, .026), (.125, .207), (.099, .207), (.099, .172))]
    for edge, near in zip(curves, curves[1:]):
        for j in range(10):
            k.panel([edge[j-1], edge[j], near[j], near[j-1]], "oak" if j % 2 else "cut")
    k.panel(curves[-1], "slate")
    for z, radius in ((.082, .116), (.168, .123)):
        low, high = ring(radius+.005, z-.011), ring(radius+.005, z+.011)
        for i in range(10):
            k.panel([low[i-1], low[i], high[i], high[i-1]], "tar")
    if variant == "v2":
        k.verts = [(-v, u, z) for u, v, z in k.verts]
