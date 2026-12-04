"""The Aegis grand abbey: a slate nave, open bell lantern and almonry cloister."""

from math import cos, pi, sin, tau

from building_fittings import banner, foundation
from mesh import beam, box, mesh, plain, profile_z
from west_europe import SLATE, STONE, WALL, WOOD, gable, roof


LIMESTONE = "stone_limestone"
COPPER = "metal_copper"


def prism(name, shape, origin, along, depth, surface):
    """Extrude a vertical 2D outline along the face normal."""
    x, y = origin
    dx, dy = along
    vertices = [(x + u*dx - offset*dy, y + u*dy + offset*dx, z)
                for offset in (-depth/2, depth/2) for u, z in shape]
    n = len(shape)
    faces = [tuple(reversed(range(n))), tuple(range(n, n*2))]
    faces.extend((i, (i+1) % n, (i+1) % n+n, i+n) for i in range(n))
    return mesh(name, vertices, faces, surface)


def archivolt(origin, along, spring, radius, band, depth, surface, stones=9):
    for i in range(stones):
        a, b = pi*i/stones+.008, pi*(i+1)/stones-.008
        segment = [(r*cos(angle), spring+r*sin(angle)) for r, angle in
                   ((radius, a), (radius+band, a), (radius+band, b), (radius, b))]
        prism("Dressed radial arch stone", segment, origin, along, depth, surface)


def arched_panel(name, origin, along, bottom, spring, radius, surface):
    curve = [(radius*cos(pi*i/12), spring+radius*sin(pi*i/12)) for i in range(13)]
    return prism(name, [(-radius, bottom), (radius, bottom), *curve], origin, along, .035, surface)


def bell_lantern(x, y):
    # The shaft emerges through the nave's ridge rather than balancing on its tiles.
    profile_z("Octagonal crossing shaft", [(.415, 1.45), (.415, 2.10), (.45, 2.145),
              (.45, 2.20), (.395, 2.225)], STONE, center=(x, y), sides=8, cap=True)
    for i in range(8):
        a, b = tau*i/8, tau*(i+1)/8
        start = (x+.384*cos(a), y+.384*sin(a))
        end = (x+.384*cos(b), y+.384*sin(b))
        cx, cy = start
        profile_z("Bell chamber limestone shaft", [(.062, 2.20), (.063, 2.24), (.044, 2.265),
                  (.040, 2.50), (.068, 2.53), (.068, 2.56)], LIMESTONE,
                  center=start, sides=8, cap=True)
        mid = (a+b)/2
        face = ((cx+end[0])/2, (cy+end[1])/2)
        archivolt(face, (-sin(mid), cos(mid)), 2.55, .103, .047, .087, LIMESTONE, stones=7)
    profile_z("Overhanging lantern cornice", [(.396, 2.67), (.433, 2.68), (.458, 2.72),
              (.458, 2.755)], STONE, center=(x, y), sides=8, cap=True)
    beam("Oak headstock", (x-.35, y, 2.615), (x+.35, y, 2.615), .075, .08, WOOD)
    profile_z("Hollow flared bell", [(.019, 2.60), (.078, 2.58), (.096, 2.51),
              (.114, 2.435), (.160, 2.405), (.159, 2.383), (.139, 2.384), (.083, 2.442)],
              COPPER, center=(x, y), sides=20)
    profile_z("Clapper", [(.018, 2.44), (.018, 2.385), (.033, 2.374), (.023, 2.352)],
              "metal_iron", center=(x, y), sides=8, cap=True)
    profile_z("Swept slate lantern cap", [(.494, 2.748), (.495, 2.787), (.386, 2.851),
              (.142, 3.084), (.046, 3.22)], SLATE, center=(x, y), sides=8, cap=True)
    for i in range(8):
        angle = tau*i/8
        beam("Standing seam of the octagonal cap", (x+.386*cos(angle), y+.386*sin(angle), 2.851),
             (x+.047*cos(angle), y+.047*sin(angle), 3.226), .018, .019, "metal_iron", bevel=0)
    profile_z("Turned copper finial", [(.045, 3.215), (.026, 3.25), (.055, 3.28),
              (.038, 3.32), (.012, 3.36), (.005, 3.425)], COPPER,
              center=(x, y), sides=12, cap=True)


def rose_window(x, y, z):
    radius = .205
    smoked = plain("Abbey smoked amber lights", (.19, .107, .044), .44, .12)
    glass = [(radius*cos(tau*i/32), z+radius*sin(tau*i/32)) for i in range(32)]
    prism("Projecting oculus surround", [(u*1.18, z+(v-z)*1.18) for u, v in glass],
          (x, y+.085), (1, 0), .170, STONE)
    prism("Glazed oculus in the gable", glass, (x, y), (1, 0), .039, smoked)
    for i in range(16):
        a, b = tau*i/16+.007, tau*(i+1)/16-.007
        stone = [(r*cos(t), z+r*sin(t)) for r, t in
                 ((radius-.008, a), (radius+.047, a), (radius+.047, b), (radius-.008, b))]
        prism("Limestone oculus frame", stone, (x, y-.028), (1, 0), .076, LIMESTONE)
    for i in range(8):
        angle = tau*i/8
        beam("Radial lead and bronze tracery", (x+.034*cos(angle), y-.055, z+.034*sin(angle)),
             (x+radius*cos(angle), y-.055, z+radius*sin(angle)), .018, .018, COPPER, bevel=0)


def nave():
    x, y = -.50, .02
    width, depth = 1.36, 2.23
    front = y-depth/2
    eaves = 1.47
    box("Rough nave plinth", (x, y, .18), (width+.10, depth+.08, .22), "stone_rough", bevel=.018)
    box("Limewashed nave between ashlar quoins", (x, y, .862), (width, depth, 1.205), WALL)
    for sy in (-1, 1):
        end = y+sy*depth/2
        gable(x, end, eaves, width, .635)
        for side in (-1, 1):
            box("Squared masonry corner pier", (x+side*(width/2-.040), end, .85),
                (.158, .174, 1.16), STONE, bevel=.013)
        box("Dressed tie course beneath gable", (x, end, 1.43), (1.40, .174, .107), LIMESTONE)
    roof(x, y, eaves, width+.22, depth+.225, .72, rafters=5)
    # The low arcade leaves the clerestory visible above its lean-to.
    for side in (-1, 1):
        outer = x+side*(width/2+.018)
        for wy in (-.70, -.17, .37, .88):
            arched_panel("Inset clerestory light", (outer, wy), (0, 1), .90, 1.16, .080, WOOD)
            archivolt((outer+side*.011, wy), (0, 1), 1.16, .082, .041, .062, LIMESTONE, stones=5)
            box("Projecting window sill", (outer, wy, .89), (.107, .216, .048), STONE, bevel=.006)
        for wy in (-.94, -.43, .10, .65, 1.0):
            box("Battered buttress foot", (outer, wy, .38), (.224, .158, .39), STONE, bevel=.010)
            box("Set-back pier above buttress", (outer, wy, .88), (.134, .13, .66), STONE, bevel=.009)
    arched_panel("Almonry's paired oak doors", (x, front-.029), (1, 0), .238, .685, .22, WOOD)
    for i, level in enumerate((.725, .685)):
        r = (.273, .221)[i]
        face_y = front-.071+i*.033
        archivolt((x, face_y), (1, 0), level, r, .059, .112, LIMESTONE)
        for side in (-1, 1):
            box("Stepped entrance jamb", (x+side*(r+.03), face_y, (.24+level)/2),
                (.065, .114, level-.24), STONE, bevel=.008)
    for z in (.39, .62):
        for side in (-1, 1):
            box("Forged strap hinge", (x+side*.112, front-.055, z), (.137, .027, .026),
                "metal_iron", bevel=.002)
    for i in range(3):
        box("Worn threshold steps", (x, -1.40+i*.084, .105+i*.031),
            (.81-i*.046, .137, .08+i*.041), LIMESTONE, bevel=.009)
    rose_window(x, front-.147, 1.312)


def cloister():
    # An L-shaped, genuinely open arcade bounds the little infirmary garden.
    flagstones = "stone_river"
    box("Enclosed paved walk", (.81, .04, .112), (1.18, 2.16, .058), flagstones, bevel=.009)
    x_outer, x_inner = 1.386, .985
    front, back = -.995, 1.082
    box("Dwarf wall around the covered walk", (x_outer, .04, .244), (.088, 2.066, .260), WALL)
    box("Stone coping on the dwarf wall", (x_outer, .04, .379), (.122, 2.095, .052), STONE)
    box("Oak eaves plate supporting the outer slope", (x_outer, .04, .903),
        (.103, 2.157, .082), WOOD)
    box("Oak tie plate above the arcade", (x_inner, .04, .775), (.108, 2.150, .072), WOOD)
    bays = 4
    pitch = (back-front)/bays
    for i in range(bays+1):
        y = front+i*pitch
        box("Mortised shaft on the outer cloister wall", (x_outer, y, .638), (.082, .084, .514), WOOD)
        box("Cloister pier shoe", (x_inner, y, .178), (.171, .151, .112), STONE, bevel=.008)
        box("Cloister octagonal-foot pier", (x_inner, y, .360), (.089, .086, .274), LIMESTONE, bevel=.008)
        box("Splayed impost", (x_inner, y, .499), (.147, .133, .054), LIMESTONE, bevel=.007)
        if i < bays:
            archivolt((x_inner, y+pitch/2), (0, 1), .52, .193, .064, .126, LIMESTONE, stones=7)
    lower = [(x_inner-.106, front-.065, .78), (x_outer+.052, front-.065, .94),
             (x_outer+.052, back+.059, .94), (x_inner-.106, back+.059, .78)]
    verts = lower+[(x, y, z+.060) for x, y, z in lower]
    faces = [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    mesh("Lead-lined stone arcade roof", verts, faces, SLATE)
    for cy in (front, back):
        beam("Exposed oak eave bracket", (x_inner-.068, cy, .77), (x_outer, cy, .916), .055, .065, WOOD)
    box("Scriptorium end wall", (.677, .932, .562), (.964, .468, .852), WALL, bevel=.015)
    roof(.677, .92, .984, 1.066, .676, .343, rafters=2)
    gable(.677, .695, .984, .964, .31)
    for wx in (.48, .842):
        arched_panel("Scriptorium reading light", (wx, .681), (1, 0), .505, .711, .090, WOOD)
        archivolt((wx, .669), (1, 0), .711, .088, .049, .070, LIMESTONE, stones=5)
    cx, cy = .618, -.167
    # Visible unfilled well mouth, with a pale stone coping over the dark shaft.
    profile_z("Lavabo well and rolled coping", [(.182, .14), (.182, .272), (.213, .28), (.21, .329),
              (.133, .331), (.124, .305), (.128, .165)], LIMESTONE, center=(cx, cy), sides=12)
    profile_z("Dark water below the well mouth", [(.124, .162), (.124, .17)],
              plain("Courtyard well water", (.040, .060, .052), .27), center=(cx, cy), sides=12, cap=True)
    for side in (-1, 1):
        box("Herb bed terracotta curb", (.610, cy+side*.524, .156), (.458, .307, .094),
            "plaster_clay", bevel=.017)
        for off in (-.115, .017, .128):
            profile_z("Pruned medicinal herbs", [(.042, .20), (.086, .237), (.069, .284), (.021, .308)],
                      plain("Abbey garden sage", (.123, .164, .075)),
                      center=(.61+off, cy+side*.525+off*.32), sides=7, cap=True)


def build(footprint, review):
    foundation("Refaced paving around the abbey precinct", footprint, .091, "stone_rough")
    nave()
    bell_lantern(-.50, .45)
    cloister()
    # Keep the projecting front pennants of the merchant vault on the new entrance.
    for x in (-1.035, .030):
        banner("west_europe", review, (x, -1.246, 1.406), .227, .522, support=WOOD)
