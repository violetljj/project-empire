"""Xuanyao · streets inside the walls. +Y is the far end of each plot."""
from east_asia_roofs import badge, lamp, plinth, post, screen, stairs, tiles


def _gallery(k, x, y, base, top, w, d, *, tall=False):
    """Bookkeepers' screened upper room. A solid sill rises through the lower roof."""
    front = y-d/2
    k.box((x, y, (base+top)/2), (w, d, top-base), 'oxblood')
    panel = .25 if tall else .20
    z = top-panel-.16
    k.box((x, y, z-.052), (w+.06, d+.058, .08), 'tar')
    screen(k, x, front, z, w*.78, panel, wood='oxblood', paper='felt')
    for side in (-1, 1):
        screen(k, x+side*w/2, y, z, d*.74, panel, side=side, wood='oxblood')
        k.box((x+side*(w*.5-.036), front, (top+base)/2),
              (.077, .076, top-base), 'oxblood')
    k.box((x, front-.02, top-.12), (w+.07, .09, .078), 'oak')
    for t in (-.39, 0., .39):
        k.box((x+t*w, front-.034, top-.086), (.076, .235, .075), 'cut')
    if tall:
        k.box((x, y, z-.14), (w+.084, d+.076, .058), 'gold')


def _silk(k, x, y, top, n, spacing=.126):
    k.box((x, y, top), (n*spacing+.085, .061, .056), 'cut')
    for i in range(n):
        u = x + (i-(n-1)/2)*spacing
        colour = ('indigo', 'linen', 'madder', 'honey', 'smoke')[i % 5]
        end = top-.341+.046*(i*3 % 4)
        a, b = u-.45*spacing, u+.45*spacing
        k.sheet([(a, y-.035, top+.026), (b, y-.035, top+.026),
                 (b, y+.049, top+.026), (a, y+.049, top+.026)], colour)
        k.sheet([(a, y-.061, end), (b, y-.061, end),
                 (b, y-.035, top+.026), (a, y-.035, top+.026)], colour)
        k.sheet([(a, y-.065, end-.025), (b, y-.065, end-.025),
                 (b, y-.061, end), (a, y-.061, end)], 'linen')


def _vessel(k, x, y, base, r, h, mat):
    # Lathed as one shell, rather than several closed drums. Leave the mouth
    # dark so that even a six-sided bottle reads from above.
    from math import sin, cos, tau
    last = None
    for f, width in ((0, .69), (.59, 1.), (.83, .47), (1., .52)):
        hoop = [(x + cos(i*tau/6)*r*width, y + sin(i*tau/6)*r*width, base+h*f)
                for i in range(6)]
        if last:
            k.join(last, hoop, mat if f < 1 else 'cut')
        last = hoop
    k.panel(last, 'shade')


def _market(k):
    # A narrow inspection court framed by two shops. The ledger desk closes
    # the back of the court: the light slit is not a traversable map shortcut.
    k.box((0, .99, .636), (2.55, .43, 1.208), 'plaster')
    k.box((0, .746, .69), (1.1, .07, .96), 'shade')
    k.box((0, .554, .217), (.94, .34, .34), 'oxblood')
    k.box((0, .537, .398), (1., .4, .066), 'cut')
    k.box((-.19, .52, .466), (.35, .22, .07), 'linen')
    screen(k, 0, .695, .666, .72, .36)
    tiles(k, (0, .94, 1.27), 1.43, .87, .29, .073, 'slate', detail=0)
    for i in range(6):
        k.box((0, -1.289+i*.30, .052), (.813, .284, .013), ('quarry', 'stone', 'lime')[i % 3])

    # A cooper's shelf in the shadow of the smaller shutter.
    k.box((-1.372, -.531, .107), (.213, .697, .125), 'oak')
    for y, r, h, mat in ((-.31, .084, .191, 'jade'), (-.521, .096, .326, 'clay'),
                          (-.749, .091, .261, 'oak')):
        _vessel(k, -1.391, y, .17, r, h, mat)
    for side in (-1, 1):
        high = side == 1
        x = side*.914
        k.box((side*1.218, .048, .655), (.113, 2.21, 1.246), 'plaster')
        k.box((side*1.218, .048, .156), (.158, 2.258, .248), 'stone')
        screen(k, side*1.271, -.487, .661, .421, .293, side=side, wood='oxblood')
        screen(k, side*1.271, .536, .493, .706, .461, side=side, wood='oxblood')
        for y in (.026, 1.106):
            k.box((side*1.253, y, .732), (.175, .109, 1.15), 'oxblood')
        # The stalls are recessed beneath the first floor; the customer sees
        # porcelain on the left, a hanging fan of folded silks on the right.
        k.box((x, -.223, .611), (.745, .098, 1.126), 'shade')
        k.box((x, -.812, .185), (.657, .987, .274), 'oak')
        k.box((x, -.819, .331), (.719, 1.028, .043), 'cut')
        for v in (-.292, 0., .292):
            k.box((x+v, -1.312, .191), (.035, .03, .257), 'cut')
        if high:
            _silk(k, x, -1.292, .747, 5)
            for u in (-.32, .32):
                k.box((x+u, -1.207, .754), (.055, .294, .045), 'oak')
                k.box((x+u, -1.268, .548), (.036, .046, .426), 'cut')
        else:
            for dx, y, r, h, mat in [(-.211, -1.209, .094, .226, 'jade'),
                                      (.007, -1.176, .119, .318, 'porcelain'),
                                      (.207, -1.223, .083, .191, 'porcelain'),
                                      (.196, -.994, .102, .159, 'jade')]:
                _vessel(k, x+dx, y, .353, r, h, mat)
        k.cloth((x, -.693, 1.039), .715, .85, .174, .052, 'linen', 'honey')
        k.box((x, -1.1, .859), (.777, .047, .045), 'cut')
        k.box((x, -.285, 1.029), (.766, .081, .059), 'oak')
        for u in (.49, 1.281):
            post(k, side*u, -1.111, .032, 1.301, .106, ornate=True)
            lamp(k, side*(u-.018), -1.309, 1.268, .387)
        k.box((x, -1.114, 1.225), (1.053, .142, .115), 'oxblood')
        k.box((x, -1.234, 1.302), (1.084, .203, .091), 'tar')
        tiles(k, (x, -.012, 1.357), 1.05, 2.747, .349, .106, 'coal', axis='y')
        top = 2.257 if high else 2.012
        _gallery(k, x, -.663, 1.371, top, .732, .822, tall=high)
        tiles(k, (x, -.663, top), 1.079, 1.21, .429 if high else .349, .122,
              'coal', detail=2 if high else 1, axis='y', gilt=True)

    # The jade saddle is deliberately lower than either tower.
    k.box((0, -1.093, 1.211), (1.15, .18, .192), 'oxblood')
    k.box((0, -1.189, 1.238), (.87, .053, .053), 'gold')
    k.box((0, -.664, 1.331), (1.08, 1.146, .19), 'oak')
    tiles(k, (0, -.657, 1.47), 1.179, 1.305, .278, .068, 'jade', hip=.16)
    badge(k, 0, -1.251, 1.305, .462, .293)


def _hall(k, x, y, w, d, eave, door_x, timber='oxblood', face='plaster'):
    """Solid side elevations matter on the turn into a lane."""
    front, floor = y-d/2, .171
    plinth(k, x, y, w+.049, d+.046, floor)
    k.box((x, y, (floor+eave)/2), (w, d, eave-floor), face)
    k.box((x, y, floor+.047), (w+.051, d+.044, .087), timber)
    k.box((x, y, eave-.097), (w+.089, d+.083, .119), timber)
    for side in (-1, 1):
        edge = x+side*w/2
        for v in (-1, 1):
            k.box((edge, y+v*d/2, (floor+eave)/2), (.083, .086, eave-floor), timber)
        if d > 1.19:
            k.box((edge, y, (floor+eave)/2), (.081, .067, eave-floor), timber)
            for t in (-.25, .25):
                screen(k, edge, y+t*d, .523, d*.311, .28, side=side)
        else:
            screen(k, edge, y, .424, d*.519, .284, side=side)
        if door_x is not None:
            space = side*(edge-door_x)-.255
            if space > .277:
                screen(k, edge-side*(space*.53), front, .445,
                       space-.139, min(.329, eave-.671), wood=timber)
    if door_x is not None:
        k.door(door_x, front-.019, floor, .381, min(eave-.376, .706))
        stairs(k, door_x, front-.266, .446, .254, floor, 3)
    else:
        screen(k, x, front, .442, w*.666, .351, paper='felt', wood=timber)


def _flue(k, x, y, foot, top):
    k.box((x, y, (foot+top)/2), (.158, .147, top-foot), 'brick')
    k.box((x, y, top-.055), (.204, .182, .077), 'sill')
    k.box((x, y, top-.009), (.129, .118, .018), 'shade')


def _bench(k, x, y, w, d, h):
    for side in (-1, 1):
        k.box((x+side*w*.352, y, .048+(h-.048)/2), (.051, d*.819, h-.048), 'oak')
    k.box((x, y, h-.023), (w, d, .046), 'cut')


def _jars(k, x, y, top, pale=False):
    for i, (u, v, r, h) in enumerate([(-.159, .012, .072, .159), (-.012, .043, .082, .234),
                                      (.142, -.025, .068, .119)]):
        mat = ('jade', 'porcelain', 'slate')[i] if pale else ('clay', 'reed', 'loam')[i]
        k.pot(x+u, y+v, top, r, h, mat)


def _cookhouse(k):
    # A low annex, a smoking brick stove, a broken reed screen and winter jars.
    _hall(k, 0, .322, 1.441, .861, .932, .015, 'oak', 'lime')
    tiles(k, (0, .312, .938), 1.788, 1.207, .433, .077, 'slate', hip=.181)
    for x in (-.199, .288):
        post(k, x, -.203, .034, .886, .067, wood='oak')
    k.box((.224, -.186, .881), (1.026, .189, .068), 'oak')
    badge(k, .508, -.264, .865, .242, .324)
    k.box((-.573, -.537, .213), (.483, .448, .336), 'brick')
    k.box((-.573, -.537, .377), (.53, .487, .056), 'sill')
    k.box((-.523, -.771, .184), (.238, .041, .178), 'shade')
    k.box((-.53, -.793, .132), (.177, .016, .029), 'spice')
    k.drum((-.511, -.582, .399), .14, .111, .134, 8, 'iron')
    k.drum((-.511, -.582, .531), .119, .029, .041, 8, 'tar')
    _flue(k, -.704, -.393, .302, 1.191)
    for x in (-.808, -.328):
        k.box((x, -.807, .421), (.047, .048, .762), 'oak')
        k.beam((x, -.809, .584), (x, -.592, .8), .038, .037, 'cut')
    tiles(k, (-.568, -.555, .811), .709, .722, .221, .031, 'reed', detail=0)
    _jars(k, .548, -.369, .048)
    for i in range(8):
        k.box((.858, -.756+i*.112, .24), (.045, .083, .309+.038*(i%3)), 'cut')
    k.box((.837, -.351, .263), (.054, .944, .049), 'oak')
    k.crate(.543, -.688, .048, .374, .223, .161)
    for i in range(5):
        for j in range(2):
            x, y = .416+i*.061, -.651-j*.081
            k.drum((x, y, .201), .041, .022, .06+.012*((j+i)%3), 5, 'straw' if i % 3 else 'spice')
    # The stove is sheltered on three sides; the open front shows the fire.
    k.box((-.814, -.49, .436), (.089, .606, .783), 'lime')
    k.box((-.823, -.491, .105), (.114, .612, .139), 'brick')
    for i in range(3):
        k.box((-.865, -.299-i*.179, .499), (.042, .06, .633), 'oak')
    for i in range(3):
        h = .086 + .092*i
        k.beam((-.343, -.167, h), (-.318, -.676, h+.033), .061, .069, 'cut', bevel=True)


def _potter(k):
    # A covered potter's stall turns the street corner; the kiln is behind it.
    _hall(k, -.086, .286, 1.462, .912, 1.062, .046)
    tiles(k, (-.086, .294, 1.059), 1.713, 1.215, .491, .097, 'coal', hip=.174, detail=2)
    _flue(k, .396, .463, 1.022, 1.672)
    for x in (-.818, -.344):
        post(k, x, -.752, .032, .814, .07)
    k.box((-.588, -.744, .795), (.56, .1, .089), 'tar')
    tiles(k, (-.581, -.488, .842), .687, .862, .238, .051, 'slate', axis='y', hip=.208)
    _bench(k, -.589, -.639, .516, .349, .287)
    _jars(k, -.589, -.633, .289, pale=True)
    k.box((.763, -.495, .239), (.126, .788, .411), 'plaster')
    tiles(k, (.763, -.491, .47), .232, .841, .11, .017, detail=0, axis='y')
    k.pot(.422, -.736, .048, .128, .265, 'clay')
    k.pot(.555, -.47, .048, .093, .218, 'porcelain')
    k.box((.173, -.236, .962), (.882, .147, .086), 'oak')
    badge(k, .421, -.303, .913, .271, .391)
    lamp(k, -.167, -.252, .97, .256)


def _dyers(k):
    # Narrow north–south wing, plying yard and weighted bolts of indigo cloth.
    _hall(k, -.391, .453, .914, .704, 1.037, -.192, 'oak')
    tiles(k, (-.36, .447, 1.051), 1.18, .947, .322, .073, 'slate')
    _hall(k, .482, .022, .688, 1.432, 1.153, None)
    tiles(k, (.459, .002, 1.181), .972, 1.838, .442, .143,
          'coal', detail=2, axis='y', hip=.209)
    for x in (-.841, -.378):
        k.box((x, -.488, .494), (.054, .061, .892), 'tar')
        k.beam((x, -.487, .549), (x, -.722, .048), .039, .05, 'oak')
    _silk(k, -.608, -.49, .876, 4, .119)
    for i, x in enumerate((-.756, -.478)):
        k.drum((x, -.436, .048), .112, .131, .224, 9, 'cut')
        k.drum((x, -.436, .262), .139, .129, .044, 9, 'tar')
        k.drum((x, -.436, .305), .104, .106, .005, 9, ['bluecloth', 'wine'][i])
    k.box((.524, -.788, 1.048), (.431, .192, .066), 'oak')
    badge(k, .511, -.866, 1.045, .283, .371)
    k.crate(.336, -.834, .048, .264, .211, .235)
    k.shrub(.759, -.803, .044, .123, 'herb')


def _teahouse(k):
    # Upper lookout on the west, a woven sunshade and two seats to the east.
    _hall(k, -.024, .232, 1.539, 1.016, 1.036, -.059)
    tiles(k, (-.024, .24, 1.053), 1.807, 1.326, .314, .086, 'slate')
    _gallery(k, -.314, .195, 1.088, 1.713, .864, .811, tall=True)
    tiles(k, (-.314, .195, 1.713), 1.205, 1.25, .389, .116, 'coal', detail=2, gilt=True)
    for x in (.245, .854):
        k.box((x, -.846, .43), (.056, .053, .792), 'oak')
        k.beam((x, -.869, .788), (x, -.281, .965), .042, .053, 'oak')
    k.cloth((.553, -.573, .994), .68, .61, .172, .042, 'honey', 'linen')
    _bench(k, .554, -.6, .433, .201, .331)
    for y in (-.819, -.393):
        _bench(k, .543, y, .348, .119, .184)
    k.pot(.549, -.601, .334, .062, .121, 'jade')
    k.box((-.472, -.331, .998), (.827, .165, .074), 'oak')
    lamp(k, -.759, -.393, .987, .302)
    badge(k, -.461, -.39, .974, .283, .385)
    k.box((-.598, -.655, .153), (.496, .308, .212), 'sill')
    k.shrub(-.577, -.668, .253, .212, 'blossom')


def _manor(k):
    # A second threshold and a cloister define a pocket forecourt.
    _hall(k, 0, .431, 1.537, .724, 1.037, 0.)
    tiles(k, (0, .364, 1.043), 1.793, 1.116, .368, .109, 'coal')
    _gallery(k, .024, .479, 1.12, 1.691, 1.123, .617)
    tiles(k, (.024, .451, 1.691), 1.537, .921, .419, .125, 'slate',
          detail=2, gilt=True, hip=.218)
    for y in (-.711, -.217):
        for x in (-.807, -.489):
            post(k, x, y, .032, .783, .061)
    tiles(k, (-.644, -.413, .796), .552, 1.024, .248, .046, 'moss_tile', axis='y', detail=0)
    for v in (-1, 1):
        x = v*.353
        post(k, x, -.726, .032, .916, .087, ornate=True)
        lamp(k, x, -.87, .877, .267)
        k.box((v*.655, -.699, .221), (.462, .091, .378), 'snow')
        k.box((v*.659, -.699, .428), (.479, .169, .059), 'coal')
    k.box((0, -.775, .875), (.894, .258, .117), 'oxblood')
    tiles(k, (0, -.733, .941), 1.086, .442, .216, .061, 'jade', hip=.184, detail=0)
    badge(k, .663, -.791, .424, .23, .262)
    k.box((.84, -.307, .246), (.119, .794, .422), 'snow')
    k.box((.845, -.304, .46), (.157, .819, .058), 'coal')
    k.shrub(.596, -.335, .048, .218, 'blossom')
    for i in range(3):
        k.box((0, -.881 + i*.253, .055), (.475, .224, .023), 'quarry')


def _house(k, variant):
    {'tier1': _cookhouse, '': _potter, 'v2': _dyers, 'v3': _teahouse, 'tier3': _manor}[variant](k)


def build(k, role, variant):
    if role == 'market':
        _market(k)
    elif role == 'house':
        _house(k, variant)
    elif role == 'town_center':
        from east_asia_civic import town
        town(k, variant)
    else:
        raise ValueError(role)
