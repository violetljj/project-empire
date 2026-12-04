"""Aegis curtain castle: a battered square donjon above a working lower bailey."""

from math import cos, hypot, pi, sin

from building_fittings import banner, foundation
from mesh import beam, box, mesh, plain
from west_europe import STONE, WALL, WOOD, gable, roof, voussoir_arch

LIMESTONE = "stone_limestone"
RUBBLE = "stone_rough"


def stone_courses(name, x, y, rings, surface):
    """Cut the corner arrises of the changing rectangular section at each lift."""
    vertices = []
    for width, depth, z, chamfer in rings:
        a, b, c = width / 2, depth / 2, chamfer
        outline = ((-a+c, -b), (a-c, -b), (a, -b+c), (a, b-c),
                   (a-c, b), (-a+c, b), (-a, b-c), (-a, -b+c))
        vertices.extend((x+dx, y+dy, z) for dx, dy in outline)
    last = len(vertices)-8
    faces = [tuple(reversed(range(8))), tuple(range(last, last+8))]
    for row in range(0, last, 8):
        for i in range(8):
            a, b = row+i, row+(i+1) % 8
            faces.append((a, b, b+8, a+8))
    return mesh(name, vertices, faces, surface)


def crenels(name, start, end, floor, thickness, rise, count):
    """A continuous coped parapet with crenels open all the way through it."""
    dx, dy = end[0]-start[0], end[1]-start[1]
    run = hypot(dx, dy)
    ux, uy = dx/run, dy/run
    pitch = run/count
    high, low = floor+rise, floor+rise*.43
    profile = [(0, floor), (run, floor), (run, high)]
    for i in range(count-1, -1, -1):
        left, right = (i+.26)*pitch, (i+.74)*pitch
        profile.extend(((right+.014, high), (right, high-.022), (right, low),
                        (left, low), (left, high-.022), (left-.014, high)))
    profile.append((0, high))
    n = len(profile)
    verts = [(start[0]+ux*s-uy*t, start[1]+uy*s+ux*t, z)
             for t in (-thickness/2, thickness/2) for s, z in profile]
    faces = [tuple(reversed(range(n))), tuple(range(n, 2*n))]
    faces.extend((i, (i+1) % n, (i+1) % n+n, i+n) for i in range(n))
    mesh(name, verts, faces, STONE)


def square_walk(x, y, width, depth, floor, rise, count):
    half_x, half_y = width/2, depth/2
    thick = min(.16, width*.13)
    for side in (-1, 1):
        crenels("Merlons facing the bailey", (x-half_x, y+side*half_y),
                (x+half_x, y+side*half_y), floor, thick, rise, count)
        crenels("Return of the fighting walk", (x+side*half_x, y-half_y),
                (x+side*half_x, y+half_y), floor, thick, rise, count)


def arch_barrel(center, axis, radius, spring, crown, depth):
    """Closed voussoir backing and intrados, including the shaded through-opening."""
    x, y = center
    ux, uy = axis
    points = [(radius*cos(pi*i/12), spring+radius*sin(pi*i/12)) for i in range(13)]
    vertices = []
    for t in (-depth/2, depth/2):
        for s, z in points:
            vertices.extend(((x+ux*s-uy*t, y+uy*s+ux*t, z),
                             (x+ux*s-uy*t, y+uy*s+ux*t, crown)))
    stride = len(points)*2
    faces = [(0, 1, 1+stride, stride),
             (stride-2, 2*stride-2, 2*stride-1, stride-1)]
    for i in range(0, stride-2, 2):
        faces.extend(((i, i+2, i+3, i+1), (stride+i+1, stride+i+3, stride+i+2, stride+i),
                      (i, i+stride, i+2+stride, i+2), (i+1, i+3, i+3+stride, i+1+stride)))
    mesh("Masonry spandrel and intrados", vertices, faces, STONE)


def keep_gallery(x, y, span, axis):
    """Paired deeply set lights in the thickness of the upper keep wall."""
    ux, uy = axis
    radius = .155
    half = span/2
    offset = span*.235
    base, spring, crown = 3.39, 3.96, 4.25
    size = lambda w: (w, .22, crown-base) if ux else (.22, w, crown-base)
    for a, b in ((-half, -offset-radius), (-offset+radius, offset-radius),
                 (offset+radius, half)):
        c = (a+b)/2
        box("Dressed pier between deep window reveals", (x+ux*c, y+uy*c, (base+crown)/2),
            size(b-a), STONE, bevel=.009)
    for c in (-offset, offset):
        arch_barrel((x+ux*c, y+uy*c), axis, radius, spring, crown, .22)
        beam("Leaded upright behind the window reveal",
             (x+ux*c, y+uy*c, base), (x+ux*c, y+uy*c, spring+.14),
             .028, .029, "metal_iron", bevel=0)


def keep(review):
    x, y = -.70, .75
    width, depth = 1.85, 1.75
    front, flank = y-depth/2, x+width/2
    stone_courses("Battered foot of the donjon", x, y,
                  [(2.17, 2.06, .12, .14), (2.17, 2.06, .38, .14),
                   (1.88, 1.78, .81, .07)], RUBBLE)
    stone_courses("Thick ashlar lower chamber", x, y,
                  [(width, depth, .73, .065), (width, depth, 3.39, .055)], STONE)
    recess = plain("Unlit lambent window in the donjon", (.043, .035, .029), .90)
    for offset in (-.46, .46):
        box("Narrow window in the extra chamber", (x+offset, front-.012, 2.58),
            (.104, .04, .41), recess, bevel=.01)
        box("Splayed limestone sill", (x+offset, front-.031, 2.35),
            (.25, .11, .074), LIMESTONE)
        box("Window in the side chamber", (flank+.012, y+offset, 2.58),
            (.04, .104, .41), recess, bevel=.01)
    keep_gallery(x, front+.10, width, (1, 0))
    keep_gallery(flank-.10, y, depth-.21, (0, 1))
    box("Rear masonry wall of donjon", (x, y+depth/2-.11, 3.82), (width, .22, .86), STONE)
    box("West masonry wall of donjon", (x-width/2+.11, y, 3.82), (.22, depth, .86), STONE)
    for z in (1.27, 1.95, 3.30):
        stone_courses("Weathered string course", x, y,
                      [(width, depth, z, .06), (width+.07, depth+.07, z+.04, .065),
                       (width+.07, depth+.07, z+.092, .065)], LIMESTONE)
    stone_courses("Overhanging corbelled wall walk", x, y,
                  [(width, depth, 4.22, .055), (2.08, 1.99, 4.34, .065),
                   (2.08, 1.99, 4.45, .065)], LIMESTONE)
    box("Weathertight roof of the fighting deck", (x, y, 4.451),
        (1.86, 1.76, .039), WOOD, bevel=.008)
    square_walk(x, y, 1.90, 1.81, 4.43, .37, 4)
    for t in (-.70, -.23, .23, .70):
        box("Machicolation support at the front", (x+t, front-.068, 4.17),
            (.13, .20, .20), STONE, bevel=.020)
        box("Machicolation support at the flank", (flank+.065, y+t, 4.17),
            (.20, .13, .20), STONE, bevel=.020)
    # The cap-house shelters the stair without obscuring the square merlons in front.
    cx, cy = x-.55, y+.47
    box("Stair cap-house", (cx, cy, 4.71), (.73, .77, .54), WALL, bevel=.026)
    gable(cx, cy-.385, 4.95, .71, .45)
    gable(cx, cy+.385, 4.95, .71, .45)
    roof(cx, cy, 4.95, .90, .99, .47, rafters=3)
    banner("west_europe", review, (x, front-.09, 4.04), .45, .85)


def gate_tower(x, y):
    stone_courses("Splayed gatehouse heel", x, y,
                  [(.99, 1.04, .10, .16), (.98, 1.03, .34, .16), (.82, .88, .64, .095)], RUBBLE)
    stone_courses("Gatehouse tower with cut arrises", x, y,
                  [(.82, .88, .60, .095), (.82, .88, 1.64, .095)], STONE)
    stone_courses("Overhang of the gatehouse platform", x, y,
                  [(.82, .88, 1.58, .095), (.98, 1.02, 1.70, .095),
                   (.98, 1.02, 1.80, .095)], LIMESTONE)
    square_walk(x, y, .80, .86, 1.79, .31, 2)
    shade = plain("Dark unlit embrasure", (.032, .026, .020), .94)
    for face in ("front", "side"):
        front = face == "front"
        cx, cy = (x, y-.444) if front else (x+.413, y)
        box("Shadow within the cross-loop", (cx, cy, 1.20),
            (.061, .018, .33) if front else (.018, .061, .33), shade, bevel=.005)
        box("Widened sight line", (cx, cy, 1.24),
            (.15, .021, .045) if front else (.021, .15, .045), shade, bevel=.004)


def gatehouse(review):
    x, y = .49, -1.60
    for offset in (-.85, .85):
        gate_tower(x+offset, y)
    spring, radius, depth = .81, .42, .57
    arch_barrel((x, y), (1, 0), radius, spring, 1.43, depth)
    for side in (-1, 1):
        box("Stone impost of the gate arch", (x+side*.46, y, .49), (.12, depth, .70), STONE)
    voussoir_arch(x, y-depth/2, spring, radius, .112, .13, count=9, surface=LIMESTONE)
    crenels("Connecting gatehouse parapet", (x-.49, y-.23), (x+.49, y-.23), 1.42, .16, .25, 2)
    # The raised portcullis leaves the passage floor visible from outside.
    for i in range(-3, 4):
        px = x+i*.094
        bottom = .72+.13*(i/3)**2
        beam("Iron-shod portcullis stave", (px, y, bottom), (px, y, 1.39),
             .043, .049, WOOD, bevel=.004)
    for z in (.96, 1.12):
        box("Portcullis crossrail", (x, y+.012, z), (.80, .065, .046), "metal_iron", bevel=.005)
    for i in range(7):
        box("Worn plank of the entrance bridge", (x, -2.30+.118*i, .155),
            (.81, .115, .079), WOOD, bevel=.008)
    banner("west_europe", review, (x+.85, y-.53, 1.74), .40, .56)


def curtain(start, end, height, count):
    x, y = (start[0]+end[0])/2, (start[1]+end[1])/2
    width, depth = abs(end[0]-start[0]), abs(end[1]-start[1])
    box("Low bailey curtain", (x, y, (.12+height)/2),
        (width+.26, depth+.26, height-.12), STONE, bevel=.021)
    box("Walkway along the curtain", (x, y, height-.02),
        (width+.30, depth+.30, .10), LIMESTONE, bevel=.018)
    crenels("Bailey battlement", start, end, height+.025, .21, .28, count)


def build(footprint, review):
    foundation("Rock shelf under the castle ward", footprint, .14, RUBBLE)
    keep(review)
    gatehouse(review)
    curtain((-1.98, -1.60), (-.61, -1.60), .90, 3)
    curtain((1.65, -1.60), (2.01, -1.60), .94, 1)
    curtain((-1.98, -1.60), (-1.98, 1.89), 1.08, 6)
    curtain((2.01, -1.60), (2.01, 1.89), .92, 6)
    curtain((-1.98, 1.89), (2.01, 1.89), 1.08, 7)
    # Ward lodging against the rear curtain, lower than the upper keep gallery.
    x, y = 1.02, .80
    box("Limewashed hall inside the curtain", (x, y, .75), (1.16, 1.68, 1.24), WALL, bevel=.017)
    gable(x, y-.84, 1.37, 1.16, .59)
    gable(x, y+.84, 1.37, 1.16, .59)
    roof(x, y, 1.37, 1.35, 1.89, .64, rafters=4)
    box("Oak entry to the ward hall", (x, y-.854, .56), (.38, .06, .80), WOOD)
    for offset in (-.52, .52):
        box("Exposed hall corner timber", (x+offset, y-.862, .77), (.085, .089, 1.13), WOOD)
