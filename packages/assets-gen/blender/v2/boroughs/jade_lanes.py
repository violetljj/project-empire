"""Xuanyao's two-tile ward lots. The armoury stores and issues scale coats."""
from math import cos, sin

from camp_kit import lance, shield
from east_asia_roofs import post
from fortress_relief import standard
from jade_lanes_joinery import street_roof, turned, upright
from siege_fittings import turn


def _store(k):
    # Stone sill, deep central entry, wind-tight wings and barred vents.
    k.box((.057, .341, .112), (1.431, 1.086, .166), 'stone')
    k.box((.057, .332, .21), (1.487, 1.108, .081), 'chalk')
    k.box((.052, -.273, .106), (.723, .142, .141), 'quarry')
    k.box((.057, .627, .697), (1.202, .214, .957), 'stone')
    k.box((.057, .526, .673), (.684, .063, .821), 'shade')
    for s in (-1, 1):
        x = .057+.478*s
        k.box((x, .305, .678), (.346, .824, .911), 'plaster')
        for y in (-.089, .69):
            post(k, .057+s*.635, y, .232, 1.128, .098)
        post(k, .057+s*.294, -.132, .232, 1.139, .087)
        for z in (.369, .996):
            k.box((.057+s*.648, .312, z), (.092, .88, .094), 'oxblood')
        k.box((.057+s*.647, .353, .728), (.067, .406, .268), 'shade')
        for j in range(-2, 3):
            k.box((.057+s*.688, .35+j*.077, .728), (.039, .031, .301), 'oak')
        # Two gable faces meet the curved tile profile on a transverse tie.
        side = .057+s*.607
        k.extrude([(side-.046, -.127, 1.087), (side-.046, .763, 1.087),
                   (side-.046, .513, 1.369), (side-.046, .311, 1.649),
                   (side-.046, .112, 1.367)], (.092, .0, .0), 'lime')
        k.box((side, .319, 1.108), (.141, .992, .104), 'oak')
        k.box((side+.032*s, .316, 1.357), (.093, .082, .514), 'oxblood')
        for a in (-1, 1):
            k.beam((side+.063*s, .312+a*.311, 1.144),
                   (side+.063*s, .312, 1.571), .063, .069, 'tar')
        # Store doors swing inward. Leave an actual slot to the back of the vault.
        start = len(k.verts)
        k.box((-s*.126, .0, .646), (.251, .052, .746), 'oxblood')
        for z in (.381, .808, .936):
            k.box((-s*.127, -.028, z), (.257, .032, .039), 'iron')
            k.box((-s*.208, -.049, z), (.028, .026, .033), 'gold')
        turn(k, start, .057+.272*s, -.124, -s*.982)
    k.beam((-.716, .307, 1.593), (.832, .307, 1.593), .103, .111, 'oak', True)
    for y in (-.154, .736):
        k.box((.057, y, 1.105), (1.437, .134, .127), 'oxblood')
        k.box((.057, y, 1.168), (1.471, .148, .062), 'cut')
    k.box((.062, -.217, 1.034), (.507, .123, .169), 'tar')
    k.box((.065, -.287, 1.036), (.387, .026, .089), 'copper')
    standard(k, 'east_asia', (.566, -.295, 1.099), .308, .492)
    standard(k, 'east_asia', (-.264, .848, 1.08), .346, .512, (-1., .0))
    street_roof(k, (.057, .309, 1.207), 1.594, 1.196, .469)


def _coat(k):
    """An empty display trestle; a flared skirt and overlapping scale courses.

    The silhouette ends at the broad wooden crossbar. No legs or human face:
    the armour needs to read as stock on a stand, not a stationary soldier.
    """
    start = len(k.verts)
    k.box((.0, .0, .089), (.487, .281, .111), 'oak')
    k.box((.0, .0, .494), (.079, .083, .838), 'cut')
    k.beam((-.367, .0, .803), (.367, .0, .803), .079, .075, 'cut', True)
    turned(k, lambda a, b, z: (a, .683*b, z), [
        (.293, .219, 'oxblood'), (.359, .221, 'madder'), (.538, .179, 'iron'),
        (.592, .186, 'gold'), (.75, .225, 'iron'), (.841, .173, 'iron'),
        (.854, .11, 'gold')], 12)
    for s in (-1, 1):
        k.beam((.178*s, .0, .831), (.278*s, -.008, .692), .212, .072, 'oxblood', True)
        k.beam((.223*s, .0, .796), (.321*s, -.008, .654), .203, .068, 'iron', True)
    for j, (z, radius) in enumerate(((.354, .217), (.451, .196), (.611, .193), (.711, .201))):
        for i in range(6):
            angle = (i-2.5)*.445+.051*(j%2)
            def pick(t, offset, h):
                r = radius+offset
                return r*sin(angle+t), -.683*r*cos(angle+t), z+h
            face = [pick(-.192, .041, .011), pick(-.077, .044, -.008),
                    pick(.167, .043, .014), pick(.19, .004, .116),
                    pick(-.192, .004, .116)]
            k.extrude(face[::-1], (-.033*sin(angle), .024*cos(angle), .0), 'iron' if i%3 else 'tar')
    k.box((.0, -.132, .57), (.098, .035, .071), 'gold')
    # A small helmet, rim and swept red horsehair on the top peg.
    upright(k, .0, .0, [(.878, .143, 'iron'), (.902, .153, 'gold'),
                        (.931, .112, 'iron'), (.994, .082, 'iron'),
                        (1.033, .047, 'gold'), (1.077, .028, 'gold')])
    turned(k, lambda a, b, t: (-a, t, 1.11+b-.5*t), [
        (-.022, .032, 'oxblood'), (.02, .078, 'madder'),
        (.123, .056, 'madder'), (.218, .014, 'wine')], 7)
    turn(k, start, -.328, -.598, -.38)


def _racks(k):
    # A single upright rank of blades makes the western gable easy to spot.
    for y in (-.178, .642):
        k.box((-.809, y, .081), (.242, .109, .1), 'oak')
        k.beam((-.798, y, .093), (-.778, y, .838), .064, .076, 'oxblood')
    for z in (.122, .735):
        k.beam((-.796, -.243, z), (-.796, .691, z), .097, .073, 'oak')
    for i in range(4):
        y = -.094+i*.216
        lance(k, (-.811, y, .119), (-.886, y+.024, 1.117+.057*sin(i*1.33)), blade=.218)
    # Small arms are brought forward on their own rack below the doors.
    for x in (.162, .611):
        k.box((x, -.583, .204), (.069, .165, .345), 'oak')
    k.box((.398, -.6, .315), (.58, .092, .067), 'cut')
    k.box((.402, -.642, .107), (.583, .22, .094), 'tar')
    for j, dye in enumerate(('oxblood', 'copper')):
        shield(k, 'east_asia', .265+j*.246, -.663, .303, .163, -.198+j*.192, dye)


def build(k, style, role):
    if style != 'east_asia':
        raise KeyError(style)
    if role == 'ward_arsenal':
        _store(k)
        _coat(k)
        _racks(k)
    elif role == 'ward_drill':
        from jade_lanes_drill import yard
        yard(k)
    elif role == 'ward_workshop':
        from jade_lanes_loom import atelier
        atelier(k)
    else:
        raise KeyError(role)
