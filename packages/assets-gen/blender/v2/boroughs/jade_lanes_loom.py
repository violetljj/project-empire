"""The ward's early street workshop: loom, wheel, kiln and a small tally counter."""
from math import cos, sin, tau

from east_asia_roofs import lamp, screen
from fortress_relief import standard
from jade_lanes_joinery import street_roof, upright
from siege_fittings import axle, wheel


def _shop(k):
    # A lean-to between the fire wall and the street. Leave both flanks open.
    k.box((-.038, .523, .094), (1.684, .736, .133), 'stone')
    k.box((-.03, .536, .168), (1.714, .763, .053), 'chalk')
    k.box((-.022, .805, .723), (1.577, .094, 1.118), 'plaster')
    for x in (-.781, .013, .728):
        for y, h in ((.259, 1.079), (.804, 1.346)):
            k.drum((x, y, .174), .083, .064, .154, 8, 'quarry')
            k.drum((x, y, .302), .051, .043, h-.291, 8, 'oxblood')
            k.box((x, y, h-.056), (.203, .094, .064), 'cut')
            k.box((x, y, h-.031), (.077, .173, .054), 'oak')
        k.beam((x, .212, 1.035), (x, .838, 1.312), .087, .094, 'oak')
        k.beam((x, .259, .899), (x, .466, 1.114), .062, .07, 'cut')
    for y, z in ((.227, 1.064), (.816, 1.323)):
        k.box((-.026, y, z), (1.692, .111, .083), 'tar')
    k.box((-.026, .838, .334), (1.632, .083, .111), 'oak')
    for x in (-.382, .362):
        screen(k, x, .752, .527, .53, .521, wood='tar')
        k.box((x, .852, .783), (.474, .052, .46), 'shade')
        for j in range(-2, 3):
            k.box((x+j*.087, .883, .783), (.036, .032, .479), 'oak')
    street_roof(k, (-.025, .526, 1.132), 1.787, .803, .332, shed=True)
    # Narrow lane and yard signs, never a whole roof or bolt in team dye.
    standard(k, 'east_asia', (.491, .12, 1.036), .304, .418)
    standard(k, 'east_asia', (.016, .914, 1.174), .317, .483, (-1., .0))
    k.beam((-.771, .251, 1.065), (-.759, .046, 1.072), .051, .052, 'oak')
    lamp(k, -.758, .086, 1.057, .287)


def _clerk(k):
    # A black inkstone, brush and rolled register are visible under the valance.
    for x in (-.583, -.155):
        k.box((x, .395, .321), (.074, .269, .282), 'tar')
    k.box((-.364, .373, .454), (.648, .324, .062), 'cut')
    k.box((-.392, .353, .488), (.334, .164, .016), 'linen')
    for i in range(4):
        k.box((-.452+i*.047, .363, .498), (.012, .091, .007), 'oak')
    for s in (-1, 1):
        k.beam((-.55, .346+s*.09, .502), (-.227, .346+s*.09, .502), .037, .034, 'honey', True)
    k.drum((-.123, .383, .48), .051, .044, .073, 8, 'iron')
    k.beam((-.114, .388, .537), (-.053, .428, .701), .018, .018, 'tar')
    k.box((.401, .463, .277), (.633, .267, .171), 'oak')
    k.box((.407, .43, .364), (.686, .298, .045), 'cut')
    for x, r, h, mat in ((.184, .097, .166, 'unglazed'), (.388, .093, .208, 'slip'),
                         (.609, .117, .249, 'celadon')):
        k.pot(x, .39, .381, r, h, mat)
    k.pot(.794, .012, .03, .134, .278, 'unglazed')


def _loom(k):
    x = -.258
    for s in (-1, 1):
        u = x+.342*s
        k.box((u, -.412, .089), (.082, .754, .113), 'tar')
        k.beam((u, -.246, .11), (u, -.167, .934), .066, .073, 'oak', True)
        k.beam((u, -.691, .09), (u, -.672, .42), .064, .066, 'oak')
        k.beam((u, -.683, .367), (u, -.177, .813), .049, .061, 'cut')
        k.beam((u, -.459, .127), (u, -.663, .359), .044, .057, 'tar')
    axle(k, x, -.181, .841, .833, .056, 'oak', 10)
    axle(k, x, -.691, .35, .811, .069, 'tar', 10)
    # Unwoven linen runs down from the top beam to the heddle. The weft
    # bends over the lower roller before the free selvedge turns downwards.
    for j in range(13):
        u = x+.043*(j-6)
        k.beam((u, -.191, .865), (u, -.408, .639), .011, .011, 'linen')
    k.beam((x-.378, -.386, .655), (x+.381, -.386, .655), .046, .057, 'oak', True)
    rows = ((-.395, .655), (-.594, .51), (-.642, .471), (-.683, .444),
            (-.736, .432), (-.779, .381), (-.781, .307), (-.782, .281), (-.788, .186))

    def point(s, i):
        y, z = rows[i]
        return x+s*.279, y+.008*sin(9*s), z-.012*(1.-s*s)+.007*sin(13*s)
    columns = (-1., -.88, -.809, -.45, -.049, .32, .764, .849, 1.)
    for j, (a, b) in enumerate(zip(columns, columns[1:])):
        for i in range(len(rows)-1):
            dye = 'indigo' if j in (1, 6) else 'madder' if i in (1, 6) else 'linen'
            k.sheet([point(a, i), point(a, i+1), point(b, i+1), point(b, i)], dye)


def _spinner(k):
    # A drive belt connects the treadle wheel to a smaller horizontal spindle.
    x, y, z = -.818, -.237, .423
    k.box((-.791, y, .085), (.23, .619, .104), 'oak')
    k.beam((-.727, y, .098), (-.727, y, .541), .067, .097, 'tar', True)
    wheel(k, x, y, z, .263, tyre='cut', spokes='oak')
    axle(k, -.784, y, z, .218, .029, 'oak')
    k.beam((-.727, -.056, .104), (-.727, .038, .766), .073, .073, 'oak')
    axle(k, -.786, .031, .718, .245, .036, 'cut')
    axle(k, -.786, .031, .718, .147, .058, 'linen')
    for s in (-1, 1):
        k.beam((x, y+.181*s, z-.181*s), (x, .031+.033*s, .718-.033*s), .014, .014, 'linen')


def _kiln(k):
    x, y = .534, -.426
    upright(k, x, y, [
        (.025, .257, 'sill'), (.111, .296, 'brick'), (.321, .287, 'unglazed'),
        (.396, .26, 'clay'), (.577, .192, 'unglazed'), (.638, .124, 'potsherd'),
        (.708, .107, 'clay'), (.753, .123, 'potsherd'), (.797, .111, 'clay'),
        (.782, .074, 'slip'), (.599, .069, 'shade')], 14)
    # The firing mouth is set back between the stone cheeks of an arched hood.
    face = [(x-.101, y-.203, .083), (x+.101, y-.203, .083)]
    face.extend((x+.103*cos(tau*j/16), y-.203, .203+.107*sin(tau*j/16)) for j in range(9))
    k.extrude(face, (.0, -.101, .0), 'shade')
    k.arch((x, y-.284, .204), .105, .053, .163, 'brick', n=9)
    for s in (-1, 1):
        k.box((x+.137*s, y-.287, .134), (.065, .169, .18), 'potsherd')
    for j in range(3):
        k.beam((x-.066+.061*j, y-.382, .079), (x-.047+.071*j, y-.206, .181),
               .057, .059, 'tar' if j % 2 else 'oak', True)
    for j in range(4):
        u, z = .85+.075*(j%2), .077+.08*(j//2)+.003*(j%2)
        k.beam((u, -.718+.014*j, z), (u-.023, -.204+.051*sin(j), z), .074, .083, 'cut', True)


def atelier(k):
    _shop(k)
    _clerk(k)
    _loom(k)
    _spinner(k)
    _kiln(k)
