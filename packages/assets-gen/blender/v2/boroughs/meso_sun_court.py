"""The shadow court: a walkable horizontal calendar, not a scaled-up market ring."""
from math import cos, sin, tau

from meso_sun_stone import agave, banner, basket, coping, palapa, pier, stairs, taper


def _calendar(k, y, z, r):
    # The radial seams expose a narrow brass bed. Broad contrasting noon markers
    # keep the layout visible at strategy zoom without a forest of tiny ticks.
    for dz, a, b, h, m in [
        (0., 1., .98, .076, 'sill'), (.076, .961, 1., .056, 'gold'),
        (.132, .728, .728, .052, 'jade'), (.184, .61, .61, .012, 'turquoise'),
        (.196, .301, .302, .043, 'gold'), (.239, .243, .212, .083, 'sand'),
    ]:
        k.drum((0, y, z+dz), r*a, r*b, h, 24 if a > .4 else 12, m)

    def at(a, distance, h):
        return (r*distance*cos(a), y+r*distance*sin(a), z+h)

    for i in range(24):
        a = i*tau/24
        b, c = a-.122, a+.122
        m = 'sand' if i % 3 == 0 else ('fossil' if i % 2 else 'chalk')
        k.extrude([at(b, .739, .131), at(b, .974, .131), at(c, .974, .131),
                   at(c, .739, .131)], (0, 0, .083 if i % 3 == 0 else .062), m)
        if not i % 2:
            h = .215 if i % 3 == 0 else .194
            k.panel([at(a, .962, h), at(a+.071, .821, h),
                     at(a, .778, h), at(a-.071, .821, h)], 'sill')
        if i % 3 == 0:
            k.extrude([at(a, .69 if i % 2 == 0 else .558, .196),
                       at(a+.267, .284, .196), at(a-.267, .284, .196)],
                      (0, 0, .012), 'gold' if i % 2 == 0 else 'lime')


def _gnomon(k, y, z, h):
    """A sharp, inclined meridian knife. Its foot is wide enough to bear the load."""
    # Y/Z polygon extruded east. Left (west) face reads in profile from the street.
    a, b = .085, .28
    for base, depth, outline, mat in [
        (-a, 2*a, [(-.234, 0), (.253, 0), (b, .89), (.217, .89)], 'sill'),
        (-.108, .216, [(-.234, .002), (.222, .89), (.171, .879), (-.288, .03)], 'gold'),
        (-.095, .19, [(.176, .872), (.285, .872), (.295, 1.)], 'gold')
    ]:
        k.extrude([(base, y+u, z+v*h) for u, v in outline], (depth, 0, 0), mat)
    for side in [-1, 1]:
        k.sheet([(side*.087, y+.012, z+.155*h), (side*.087, y+.211, z+.155*h),
                 (side*.087, y+.218, z+.578*h)], 'jade')


def _hall(k, level, floor, roof):
    # Cross the foot of the great stair, through a deep arcade, to the audience door.
    taper(k, 0, .943, floor, 2.01, 1.242, roof-floor-.061, 'lime', .026, .066)
    k.door(0, .341, floor, .522, .659)
    for s in [-1, 1]:
        k.window(s*.698, .34, floor+.229, .249, .288)
        for y in [-.828, .094]:
            pier(k, s*.706, y, floor, roof-floor-.156, .209)
        k.box((s*.713, -.293, roof-.195), (.266, 1.348, .164), 'sill')
        # Deep diagonal corbels leave a view to the door under the lintel.
        k.beam((s*.705, -.82, roof-.48), (s*.398, -.82, roof-.178), .163, .146, 'chalk')
    taper(k, 0, .236, roof-.165, 2.162, 2.549, .065, 'sill', -.047, .038)
    taper(k, 0, .236, roof-.1, 2.313, 2.691, .1, 'chalk', .012, .081)
    coping(k, 0, -1.055, roof-.142, 2.14, .171, .146, 9)
    for s in [-1, 1]:
        banner(k, .721*s, -1.145, roof-.079, .332, .515+.055*level)
        k.box((s*.723, -1.09, roof-.089), (.116, .15, .104), 'gold')
    k.box((0, -1.158, roof-.072), (.463, .039, .11), 'jade')
    for i in [-1, 0, 1]:
        k.box((i*.116, -1.179, roof-.066), (.056, .023, .074 if not i else .043), 'sand')
    # A cloister's deep sockets frame the petitioners in the arcade.
    for s in [-1, 1]:
        k.box((s*.457, .31, floor+.374), (.108, .11, .745), 'stone')
        k.box((s*.457, .288, floor+.341), (.076, .081, .574), 'copper')


def _reed_wings(k, floor):
    # First council: two independent thatched pavilions flank an open dial.
    for s in [-1, 1]:
        x = s*1.419
        for side in [-1, 1]:
            for j in [-.679, .474]:
                k.box((x+side*.264, j, floor+.408), (.076, .081, .816), 'oak')
                k.box((x+side*.264, j, floor+.081), (.128, .126, .178), 'stone')
            k.box((x, -.091+side*.577, floor+.815), (.688, .079, .099), 'cut')
        palapa(k, x, -.101, floor+.851, .94, 1.576, .438, .257)
        taper(k, x, 1.033, floor, .631, .903, .635, 'lime', .016)
        coping(k, x, .785, floor+.627, .68, .144, .082, 3)
        k.shrub(x, 1.141, floor+.639, .287, 'straw')
        k.crate(x, -.098, floor, .369, .361, .288)
    basket(k, -1.431, -.538, floor, .198)
    k.pot(1.423, -.464, floor, .189, .351, 'jade')
    # The two stones mark the solstice alignments before the sky gate is built.
    for s in [-1, 1]:
        taper(k, s*.731, 1.221, 1.34, .327, .32, .511, 'lime', .051)
        k.box((s*.731, 1.221, 1.878), (.243, .241, .056), 'jade')


def _sky_gate(k, level, z):
    """Paired talud side towers; the sightline between them is genuinely open."""
    high = level == 2
    h, span = (1.807, .791) if high else (1.285, .714)
    y = 1.213
    for s in [-1, 1]:
        x = span*s
        for a, b, w, d, m, inset in [
            (0., .25, .714, .741, 'lime', .066), (.25, .299, .624, .62, 'sill', .012),
            (.299, .571, .617, .62, 'chalk', .066), (.571, .619, .511, .563, 'jade', .005),
            (.619, .84, .536, .554, 'lime', .041), (.84, .91, .477, .539, 'sand', -.052)
        ]:
            taper(k, x, y, z+a*h, w, d, h*(b-a), m, inset)
        k.box((x, y-.276, z+.709*h), (.16, .081, .187*h), 'sill')
        k.box((x, y-.324, z+.692*h), (.085, .019, .138*h), 'turquoise')
        for i in [-1, 1]:
            k.box((x+i*.128, y-.292, z+.437*h), (.075, .054, .209*h), 'quarry')
        taper(k, x, y, z+.261*h, .644, .659, .039, 'copper', .009)
        k.box((x, y-.272, z+.548*h), (.161, .114, .044), 'gold')
        banner(k, x, y-.325, z+.548*h, .188, .251*h, 'madder')
        k.box((s*(span-.245), y, z+.833*h), (.361, .419, .123*h), 'chalk')
        if high:
            # Alternating stair combs stand above the lintel without filling the slit.
            for j in range(3):
                taper(k, x+.054*s*j, y, z+h+j*.111, .476-.111*j,
                      .415-.058*j, .111, 'lime' if j != 1 else 'jade', .012)
            k.box((x+.11*s, y, z+h+.361), (.117, .171, .061), 'gold')
    taper(k, 0, y, z+.909*h, span*2+.627, .578, .092*h, 'fossil', .018, .034)
    k.box((0, y-.304, z+.947*h), (span*2+.414, .043, .086*h), 'jade')
    coping(k, 0, y, z+h, span*2-.516, .343, .101, 5, 'sand')
    k.box((0, y-.338, z+.99*h), (.23, .057, .178), 'gold')


def _flanks(k, level, floor, roof):
    high = level == 2
    for s in [-1, 1]:
        x = 1.426*s
        top = roof+.108 if high else roof+.116
        taper(k, x, .509, floor, .823, 2.237, roof-floor-.051, 'lime', .064, .051)
        taper(k, x, .514, roof-.056, .804, 2.18, .091, 'jade', -.017)
        taper(k, x, .514, roof+.034, .879, 2.193, top-roof-.034, 'chalk', .017, .036)
        # Side stairs bypass the shaded public hall and reach the astronomical gallery.
        stairs(k, x, -1.711, floor, .493, 1.184, top-floor, 9, .124)
        k.box((x, -1.46, (floor+.038)/2), (.763, .523, floor-.038), 'lime')
        for i in range(4):
            k.box((x+.385*s, .051+.391*i, (floor+roof)*.5),
                  (.093, .185, (roof-floor)*.86), 'chalk')
            k.box((x+.415*s, .051+.391*i, roof-.225), (.078, .223, .105), 'copper')
        taper(k, x, 1.057, top, .681, .986, .299, 'lime', .048)
        coping(k, x, .649, top+.294, .701, .148, .104, 3)
        k.shrub(x, 1.27, top+.315, .267, 'straw')
        agave(k, x-.085*s, .876, top+.306, .199)
        if high:
            for j in range(3):
                taper(k, x, .277+j*.219, top, .624, .228, .122+j*.105,
                      ('chalk', 'lime', 'chalk')[j], .023)
            pier(k, x+s*.187, -.285, top, .616, .224, 'turquoise')
            k.drum((x+s*.187, -.285, top+.616), .11, .151, .111, 8, 'gold')
        else:
            k.pot(x, .123, top, .161, .292, 'sand')


def _upper_court(k, level, roof, deck):
    # Open colonnade under the raised drum preserves the silhouette of the first hall.
    for s in [-1, 1]:
        for t in [-.582, .424, 1.182]:
            pier(k, s*.883, t, roof, deck-roof-.145, .258 if level == 2 else .22)
    taper(k, 0, .53, roof, 1.457, 1.613, deck-roof-.138, 'sill', .054)
    taper(k, 0, -.307, roof, 1.241, .345, .133, 'lime', .018)
    for j in [-2, -1, 0, 1, 2]:
        k.box((.229*j, -.269, roof+.196), (.16, .129, .172), 'copper' if j % 2 else 'sand')
    taper(k, 0, .334, deck-.156, 2.282, 2.493, .081, 'jade', -.024, .069)
    taper(k, 0, .334, deck-.076, 2.401, 2.577, .076, 'fossil', .016, .096)
    coping(k, 0, -.918, deck-.097, 2.214, .135, .102, 9)
    _sky_gate(k, level, deck)


def court(k, variant):
    level = ('dark', 'feudal', 'castle').index(variant)
    floor, roof, deck = [(.367, 1.34, 1.34), (.483, 1.458, 2.002), (.607, 1.601, 2.256)][level]
    taper(k, 0, .184, .032, 3.755, 2.914, floor-.114, 'lime', .037, .141)
    taper(k, 0, .184, floor-.082, 3.716, 2.932, .082, 'chalk', -.017, .112)
    stairs(k, 0, -1.934, .044, 1.032, .679, floor-.044, 4+level, .136)
    _hall(k, level, floor, roof)
    if not level:
        _reed_wings(k, floor)
    else:
        _flanks(k, level, floor, roof)
        _upper_court(k, level, roof, deck)
    _calendar(k, .009, deck, .874 if level == 0 else .911)
    _gnomon(k, .009, deck+.317, (1.179, 1.158, 1.447)[level])
    k.shrub(-.832, -1.444, .047, .177, 'straw')
    k.shrub(.831, -1.365, .047, .156, 'blossom')
    k.pot(.928, -1.045, floor, .114, .234, 'clay')
