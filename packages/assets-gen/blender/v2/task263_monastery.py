"""A portable steppe chapter hall with an open roof lantern and a calling drum."""

from math import cos, sin, tau

from building_fittings import banner, foundation
from mesh import beam, box, mesh, plain, profile_z, trim_uv, tube
from steppe_nomad import FELT, PALE_WOOD, TIMBER


STYLE = "steppe_nomad"
CENTER = (-.12, .15)


def polar(radius, angle, height):
    return (CENTER[0] + radius * cos(angle), CENTER[1] + radius * sin(angle), height)


def hall_body():
    # The two missing wall bays are a real opening behind the rolled door curtain.
    front_bays = lambda i: i in (17, 18)
    profile_z("Raised larch floor and sill", [(.92, .075), (.97, .16), (.97, .25)],
              TIMBER, center=CENTER, sides=24, cap=True)
    profile_z("Laced wool felt on folding wall screens",
              [(.91, .23), (.925, .41), (.915, .79), (.89, 1.24)],
              FELT, center=CENTER, sides=24, omit=front_bays)
    belt = profile_z("Dyed girdle sewn round the hall",
                     [(.924, .79), (.917, .94)], STYLE,
                     center=CENTER, sides=24, omit=front_bays)
    trim_uv(belt, STYLE, "woven_step_chevron", closed=True)
    for i in range(8):
        angle = tau * i / 8
        if i != 6:
            tube("Paired running stitches at the felt overlap",
                 [polar(.924, angle - .06, .27), polar(.932, angle - .01, .53),
                  polar(.923, angle + .04, .78)], .013, TIMBER, sides=5)
    entry_y = CENTER[1] - .91
    box("Inside face of the door hanging", (CENTER[0], entry_y + .15, .75),
        (.59, .04, .99), plain("Deep brown wool in entry shade", (.075, .051, .033)), bevel=0)
    for sign in (-1, 1):
        x = CENTER[0] + sign * .264
        box("Larch jamb with a pegged sill", (x, entry_y, .748),
            (.086, .13, 1.0), TIMBER)
    box("Carved entry lintel", (CENTER[0], entry_y - .01, 1.21), (.71, .17, .15), TIMBER)
    box("Threshold worn pale by footfall", (CENTER[0], entry_y - .06, .231),
        (.65, .21, .072), PALE_WOOD)
    for i in range(3):
        box("Trestle step into the hall", (CENTER[0], entry_y - .55 + .15*i, .105 + .021*i),
            (.68, .17, .06 + .04*i), TIMBER, bevel=.008)


def felt_roof():
    # The eave rises at eight tied corners; the lower seam falls in shallow
    # scallops between them. The broad upper rim stays open to the lantern.
    sides = 32
    sections = [(1.14, 1.19, .115), (1.15, 1.25, .115), (.91, 1.36, .060),
                (.64, 1.56, .028), (.355, 1.76, 0)]

    def seam(radius, z, lift, angle):
        corner = .5 + .5*cos(8*angle)
        return polar(radius - lift*.33*(1-corner), angle, z + lift*corner)

    verts = [seam(*section, tau*i/sides) for section in sections for i in range(sides)]
    faces = []
    for row in range(len(sections)-1):
        for i in range(sides):
            j = (i+1) % sides
            faces.append((row*sides+i, row*sides+j, (row+1)*sides+j, (row+1)*sides+i))
    mesh("Eight tensioned gores of pale felt", verts, faces, FELT, smooth=True)
    for i in range(8):
        angle = tau*i/8
        points = [seam(r+.008, z+.015, lift, angle) for r,z,lift in sections[1:]]
        tube("Felled and bound radial roof seam", points, .015, PALE_WOOD, sides=6)
        eave = seam(*sections[1], angle)
        if i != 6:
            ground = polar(1.29, angle, .19)
            tube("Guy line knotted to a ground peg", [eave, polar(1.205, angle, .70), ground],
                 .012, TIMBER, sides=5)
            beam("Driven hardwood peg", polar(1.27, angle, .084),
                 polar(1.306, angle, .247), .052, .059, PALE_WOOD, bevel=0)

    profile_z("Oiled timber ring under the open lantern",
              [(.33, 1.705), (.39, 1.755), (.39, 1.81), (.315, 1.81)],
              TIMBER, center=CENTER, sides=24)
    for i in range(8):
        angle = tau*i/8
        beam("Removable lantern strut", polar(.35, angle, 1.78),
             polar(.28, angle, 2.115), .051, .053, TIMBER, bevel=.005)
    profile_z("Felt rain hood with wide overhanging lip",
              [(.46, 2.065), (.467, 2.12), (.322, 2.19), (.135, 2.29), (.069, 2.30)],
              FELT, center=CENTER, sides=24, cap=True)
    profile_z("Turned wood toggle above the hood", [(.085, 2.28), (.09, 2.325), (.048, 2.355)],
              PALE_WOOD, center=CENTER, sides=12, cap=True)


def calling_drum():
    # The lashings pull two rawhide heads against a stave shell. All parts
    # hang between one pair of forked trestles; the ground stays open below.
    x, y, z = .87, -.91, .85
    facing = (.30, -.953939)
    tangent = (-facing[1], facing[0])

    def point(across, along, high):
        return (x+tangent[0]*across+facing[0]*along,
                y+tangent[1]*across+facing[1]*along, high)

    for sign in (-1, 1):
        for depth in (-.19, .19):
            beam("Forked larch trestle under the calling drum", point(sign*.47, depth, .078),
                 point(sign*.421, 0, 1.42), .072, .067, TIMBER, bevel=.006)
    beam("Yoke from which the drum is slung", point(-.515, 0, 1.375),
         point(.515, 0, 1.375), .084, .092, PALE_WOOD)
    leather = plain("Oiled rawhide on the chapter drum", (.41, .269, .147), .84)

    def rim(radius, depth, a):
        return point(radius*cos(a), depth, z+radius*sin(a))

    count = 24
    rings = ((.34, -.135), (.37, -.115), (.385, 0), (.37, .115), (.34, .135))
    verts = [rim(r, d, tau*i/count) for r, d in rings for i in range(count)]
    shell = []
    for row in range(len(rings)-1):
        for i in range(count):
            j = (i+1) % count
            shell.append((row*count+i, row*count+j, (row+1)*count+j, (row+1)*count+i))
    mesh("Curved drum staves", verts, shell, TIMBER)
    for direction in (-1, 1):
        vertices = [rim(.343, .136*direction, tau*i/count) for i in range(count)]
        mesh("Rawhide drumhead", vertices, [tuple(range(count))[::direction]], leather)
        hoop = [rim(.349, .136*direction, tau*i/count) for i in range(count+1)]
        tube("Bentwood hoop on the laced head", hoop, .021, PALE_WOOD, sides=6)
    for i in range(12):
        a = tau*i/12
        tube("Zigzag rawhide tension cord",
             [rim(.35, .136, a), rim(.39, 0, a+tau/48), rim(.35, -.134, a+tau/24)],
             .013, PALE_WOOD, sides=5)
    for side in (-1, 1):
        tube("Leather suspension straps", [point(side*.20, .06, 1.125),
             point(side*.229, .042, 1.403), point(side*.20, -.08, 1.125)],
             .021, TIMBER, sides=6)


def prayer_gallery():
    # A square trestle rises from the rear of the ger. Splayed feet bear on
    # the ground and the timberwork above the felt roof is open to the wind.
    x, y = -.42, .72
    for dx in (-1, 1):
        for dy in (-1, 1):
            beam("Larch leg of the rear chapter gallery",
                 (x+dx*.39, y+dy*.34, .08), (x+dx*.31, y+dy*.28, 3.36),
                 .091, .091, TIMBER, bevel=0)
    for dy in (-.28, .28):
        beam("Laced diagonal of the open gallery", (x-.33, y+dy, 1.56),
             (x+.32, y+dy, 2.56), .061, .066, PALE_WOOD, bevel=0)
    for dx in (-.32, .32):
        beam("Knee of the gallery frame", (x+dx, y-.28, 2.13),
             (x+dx, y+.27, 2.60), .061, .065, PALE_WOOD, bevel=0)
    box("Lower gallery beam ends and floor", (x, y, 2.61),
        (.89, .80, .14), TIMBER, bevel=.009)
    box("Upper chamber wrapped in dark wool", (x, y, 2.96),
        (.627, .565, .55), "cloth_wool", bevel=0)
    for side in (-1, 1):
        box("Narrow raised windows of the felt gallery", (x, y+side*.286, 3.10),
            (.47, .019, .12), TIMBER, bevel=0)
        box("Window cut into the upper side", (x+side*.318, y, 3.10),
            (.018, .39, .12), TIMBER, bevel=0)

    outline = [(-1,-.78),(-.82,-1),(.82,-1),(1,-.78),
               (1,.78),(.82,1),(-.82,1),(-1,.78)]
    courses = [(.53, .476, 3.30), (.54, .484, 3.35), (.30, .248, 3.56),
               (.13, .11, 3.84), (.045, .041, 3.97)]
    vertices = [(x+dx*width, y+dy*depth, z) for width,depth,z in courses for dx,dy in outline]
    faces = []
    for row in range(len(courses)-1):
        for i in range(8):
            j = (i+1) % 8
            faces.append((row*8+i,row*8+j,(row+1)*8+j,(row+1)*8+i))
    faces.append(tuple(range(32,40)))
    mesh("Rectangular felt hood pinched over the narrow ridge", vertices, faces, FELT)
    beam("Pale larch ridge keeper", (x-.085, y, 3.97), (x+.085, y, 3.97),
         .055, .056, PALE_WOOD, bevel=.006)


def build(footprint, review):
    foundation("Trampled court of the chapter hall", footprint, .078, "earth_rammed")
    hall_body()
    felt_roof()
    calling_drum()
    prayer_gallery()
    # The split in the entry remains visible alongside the player's door-hanging.
    banner(STYLE, review, (CENTER[0]-.185, CENTER[1]-.956, 1.174), .27, .64)
    banner(STYLE, review, (-.97, -.82, 1.39), .46, .66, floor=.08)
