"""Runtime mechanism states, in the same local coordinates as the pilot buildings."""
from math import cos, sin, tau

from building_fittings import banner, foundation
from mesh import beam, box, material, mesh, plain
from task271_desert_kit import wall
from task274_pilot_buildings import pyramid


def pyramid_base(footprint, work):
    # The common lower court, masonry, stair and railings survive every upgrade.
    # The small altar in the standalone art pilot is not an upgrade tier.
    pyramid(1, footprint, work, bare_base=True)


def waterwheel(wood, copper):
    x, y, z, radius = .598, .35, .466, .408

    def rim(angle):
        return x, y + radius * cos(angle), z + radius * sin(angle)

    for index in range(10):
        angle = tau * index / 10
        paddle = rim(angle)
        beam("Lapped waterwheel rim", paddle, rim(angle + tau / 10), .082, .059, wood, bevel=.006)
        beam("Wood spoke between axle and rim", (x, y, z), paddle, .053, .051, wood, bevel=0)
        box("Water paddle", paddle, (.202, .107, .079), wood, bevel=.005)
    beam("Through axle", (x - .25, y, z), (x + .27, y, z), .084, .081, copper, bevel=.008)


def hearth_ash(tap_x):
    # A swept fan of pale, powdery ash over dark clinker, broadest away from the
    # taphole. Irregular concentric breaks catch grazing light without a decal.
    outline = ((-.103, -.071), (-.153, -.128), (-.119, -.191), (-.207, -.303),
               (-.218, -.397), (-.177, -.439), (-.115, -.428), (-.041, -.522),
               (.025, -.483), (.080, -.510), (.128, -.426), (.214, -.416),
               (.173, -.315), (.117, -.264), (.146, -.207), (.087, -.127), (.077, -.070))
    ash = plain("Swept ash with a cool limestone bloom", (.345, .321, .281), .99)
    char = plain("Friable charcoal and iron scale", (.047, .041, .036), .98)
    count = len(outline)
    for name, surface, size, floor, ridge in (
        ("Clinker shadow around the ash fan", char, 1.07, .064, .079),
        ("Dry ash beneath the taphole", ash, .94, .072, .097),
    ):
        points = []
        for ring, height in ((1, floor), (.63, ridge)):
            for i, (dx, dy) in enumerate(outline):
                points.append((tap_x + ring * size * dx,
                               -.27 + ring * size * (dy + .27),
                               height + (.003 * sin(3 * i) if ring < 1 else 0)))
        points.append((tap_x + .013, -.247, ridge + .011))
        faces = [(i, (i + 1) % count, count + (i + 1) % count, count + i) for i in range(count)]
        faces += [(count + i, count + (i + 1) % count, count * 2) for i in range(count)]
        mesh(name, points, faces, surface)
    # Flat charcoal spalls collect at the edges of the ash, not in the water race.
    for dx, dy, size in ((-.165,-.36,.026), (.125,-.32,.033), (-.081,-.207,.021),
                         (.046,-.403,.025), (-.094,-.453,.017), (.102,-.174,.019)):
        points = [(tap_x + dx + size * a, dy + size * b, .088 + size * h)
                  for a, b, h in ((-1,-.4,0), (.5,-.8,0), (1,.25,0), (-.5,.55,0), (.12,-.13,.5))]
        mesh("Fractured clinker flake", points, [(i, (i+1) % 4, 4) for i in range(4)], char)


def foundry(footprint, work, *, cold):
    # Both forms share even the wheel and bellows pose. Only the mouth and
    # material lying on the apron change; no rescaling, shutters or brake bar.
    stone = material("stone_rough")
    wood = material("wood_old_planks")
    brick = plain("Old heat-cycled red brick", (.264, .091, .047), .81)
    copper = plain("Brazed winding copper at joints", (.405, .206, .090), .53, .38)
    hearth = (plain("Soot on the unlit hearth", (.033, .028, .024), .99) if cold else
              plain("Hot orange casting hearth", (.79, .149, .035), .72))
    foundation("Slag floor and recessed water race", footprint, .065, material("terrain_north_rock"))
    x, y = -.399, .29
    for course in range(5):
        bottom = .065 + course * .263
        width = .788 - course * .093
        wall("Battered furnace brickwork with banked joints", x, y, width, width * .84, bottom,
             bottom + .247, brick if course % 3 else stone, taper=.025)
        box("Drip course and smoke throat tie", (x, y, bottom + .244),
            (width * .98, width * .86, .051), stone, bevel=.009)
    box("Hearth opening across taphole", (x, -.064, .226), (.269, .052, .226), hearth, bevel=.015)
    for i in range(3):
        for side in (-1, 1):
            box("Staggered key brick of furnace mouth", (x + side * (.145 - .022*i), -.085, .176 + .078*i),
                (.063, .073, .083), stone, bevel=.006)
    water = plain("Race channel", (.030, .116, .128), .34)
    box("Open wheel race", (.68, .12, .073), (.409, 1.62, .023), water, bevel=0)
    waterwheel(wood, copper)
    leather = plain("Bellows leather folds", (.123, .063, .038), .89)
    for i in range(4):
        wall("Separate-fold bellows body", .044 + i*.102, -.37, .091, .372, .202, .407 + .015*i,
             leather, taper=.018)
    for y0 in (-.548, -.201):
        beam("Upper bellows plank", (-.010, y0, .453), (.491, y0, .551), .064, .056, wood, bevel=.008)
    beam("Keeping rod between fork and bellows", (.35, .315, .489), (.33, -.254, .490),
         .037, .044, copper, bevel=.008)
    banner("ironforge_guild", work, (-.57,-.620,.79), .265,.327, support="wood_old_planks", floor=.067)
    if cold:
        hearth_ash(x)


def foundry_hot(footprint, work):
    foundry(footprint, work, cold=False)


def foundry_cold(footprint, work):
    foundry(footprint, work, cold=True)
