"""Five households sharing the same slope. Their work changes the entire roofline."""
from math import cos, sin, tau

from meso_sun_stone import agave, banner, basket, coping, palapa, pier, stairs, taper


def _landing(k, top=.192, width=1.8):
    taper(k, 0, .095, .032, width, 1.568, top-.081, 'lime', .021, .079)
    taper(k, 0, .095, top-.049, width-.019, 1.546, .049, 'chalk', .002, .046)
    stairs(k, 0, -.953, .044, .427, .282, top-.044, 3, .069)


def _room(k, x, y, z, w, d, h, paint='jade', face='plaster'):
    taper(k, x, y, z, w, d, .13, 'lime', .022)
    taper(k, x, y, z+.127, w-.047, d-.047, h-.284, face, .009)
    k.box((x, y, z+h-.124), (w-.027, d-.03, .071), paint)
    taper(k, x, y, z+h-.092, w+.049, d+.049, .092, 'chalk', -.012, .04)
    # Mortised lintel band. The stair-step corners hide the ends of the vent slits.
    for s in [-1, 1]:
        for j in range(2):
            k.box((x+s*(w*.5-.097-j*.058), y-d*.5+.006, z+h-.122),
                  (.047, .041, .086-.027*j), 'sand' if j == 0 else 'fossil')
        k.box((x+s*(w*.5-.069), y-d*.5+.047, z+.128), (.112, .092, .235), 'chalk')
    # Low vent slots in the left return let the ceiling breathe.
    for j in [-1, 0, 1]:
        k.box((x-w/2+.028, y+j*.18*d, z+h-.253), (.022, .098*d, .094), 'shade')
    k.box((x-w/2+.029, y, z+h-.316), (.068, d*.535, .044), 'stone')
    k.box((x-w/2+.028, y, z+h-.194), (.063, d*.522, .029), 'cut')


def _porch(k, x, y, z, w, h, mat='oak'):
    for s in [-1, 1]:
        u = x+s*w*.5
        k.box((u, y, z+h/2), (.062, .069, h), mat)
        k.box((u, y, z+.067), (.114, .113, .135), 'stone')
        for a in [.078, .113]:
            k.box((u, y, z+h-a), (.074, .083, .018), 'reed')
        k.beam((u, y, z+h-.221), (u-s*.17, y, z+h-.023), .045, .044, 'cut')
    k.box((x, y, z+h), (w+.164, .079, .069), mat)


def _cookhouse(k):
    _landing(k, .161, 1.666)
    _room(k, -.028, .259, .161, 1.406, 1.081, .705, 'oxblood', 'sand')
    k.door(.006, -.261, .161, .33, .481)
    k.window(-.43, -.264, .393, .225, .183)
    _porch(k, -.002, -.546, .161, 1.523, .663)
    palapa(k, -.019, .046, .868, 1.785, 1.629, .582, .769)
    banner(k, -.691, -.596, .828, .207, .316)
    for x in [-.762, -.387, .002, .391, .76]:
        k.box((x, -.526, .842), (.066, .568, .072), 'cut')
    # The smoke curls up through a louvred break in the thatch.
    for x in [.102, .296]:
        k.box((x, .043, 1.523), (.069, .154, .126), 'clay')
    taper(k, .199, .043, 1.584, .358, .255, .053, 'sand', .021)
    # Outdoor griddle, utensils and the fuel stacked beside the low hearth.
    k.drum((.497, -.527, .161), .2, .165, .224, 9, 'clay')
    k.drum((.497, -.527, .385), .2, .2, .033, 9, 'sill')
    k.box((.493, -.706, .249), (.134, .03, .136), 'shade')
    k.box((.493, -.718, .218), (.099, .046, .041), 'spice')
    for x, y in [(.56, -.451), (.404, -.527), (.526, -.603)]:
        k.drum((x, y, .418), .071, .062, .015, 7, 'straw')
    k.pot(.69, -.827, .046, .111, .196, 'sand')
    basket(k, -.444, -.508, .161, .155)
    for i in range(5):
        k.beam((-.88+.098*(i % 2), -.881, .089+.073*(i//2)),
               (-.468, -.858+.113*(i % 2), .09+.073*(i//2)), .075, .066, 'cut' if i % 2 else 'oak')
    agave(k, .776, .666, .163, .183)
    k.shrub(-.798, .488, .133, .18, 'straw')
    k.pot(-.826, .138, .161, .116, .213, 'clay')
    k.pot(-.834, -.13, .161, .101, .167, 'sand')


def _potter(k):
    _landing(k)
    _room(k, -.314, .328, .192, 1.031, 1.014, .915, 'oxblood')
    k.door(-.064, -.158, .192, .325, .566)
    k.window(-.549, -.16, .387, .267, .214)
    _porch(k, -.227, -.569, .192, 1.07, .562)
    k.cloth((-.217, -.432, 1.017), 1.316, .62, .182, .081, 'madder', 'linen')
    for u in [-.763, .309]:
        k.beam((u, -.154, .963), (u, -.425, .843), .042, .043, 'cut')
        k.beam((u, -.425, .843), (u, -.738, .785), .042, .043, 'cut')
        k.box((u, -.569, .791), (.06, .063, .064), 'oak')
    banner(k, -.759, -.613, .753, .208, .313)
    # Oven: corbelled terracotta bottle, open throat and a blackened stokehole.
    x, y = .547, .307
    for z, r, s, h, mat in [
        (.192, .357, .347, .238, 'lime'), (.43, .329, .356, .415, 'brick'),
        (.845, .364, .35, .058, 'clay'), (.903, .348, .26, .24, 'clay'),
        (1.143, .26, .147, .185, 'terra'), (1.328, .146, .117, .282, 'brick'),
        (1.61, .136, .138, .068, 'clay'), (1.678, .09, .092, .004, 'shade')
    ]:
        k.drum((x, y, z), r, s, h, 12, mat)
    k.box((x, -.034, .527), (.195, .051, .217), 'shade')
    for s in [-1, 1]:
        k.box((x+.132*s, -.027, .527), (.068, .088, .222), 'clay')
    for i in range(9):
        a = i*tau/9
        k.beam((x+.34*cos(a), y+.34*sin(a), .855),
               (x+.262*cos(a), y+.262*sin(a), 1.148), .046, .051, 'brick')
    k.box((x, -.06, .665), (.284, .081, .067), 'sill')
    k.box((x, -.14, .358), (.312, .322, .112), 'stone')
    # Air dry the pots on the roof; the best vessels are for sale under the shade.
    coping(k, -.289, .799, 1.107, 1.087, .104, .116, 5)
    k.box((-.796, .335, 1.155), (.114, .859, .098), 'lime')
    for i, mat in enumerate(['clay', 'sand', 'terra', 'clay']):
        k.pot(-.597+.219*i, .508+.035*sin(i*6), 1.107, .112-.011*(i % 2), .21+.038*cos(i), mat)
    k.pot(-.392, .151, 1.107, .142, .224, 'sand')
    for i in range(3):
        k.drum((-.058, .113, 1.107+i*.041), .081, .134, .045, 8, ('clay','sand','clay')[i])
    k.drum((-.058, .113, 1.235), .114, .114, .004, 8, 'loam')
    k.box((.575, -.518, .286), (.501, .224, .191), 'oak')
    for i in range(3):
        k.pot(.41+.164*i, -.509, .382, .08, .151+.03*(i % 2), ('jade', 'clay', 'jade')[i])
    k.pot(-.518, -.557, .192, .144, .286, 'jade')
    k.pot(-.441, -.77, .047, .111, .192)
    agave(k, -.862, .014, .132, .128)
    k.shrub(.799, .728, .192, .178, 'rose')


def _dyer(k):
    _landing(k)
    _room(k, .318, .176, .192, 1.049, 1.277, .776, 'jade')
    k.door(.108, -.444, .192, .284, .525)
    k.window(.573, -.447, .393, .205, .218)
    _room(k, .397, .366, .968, .797, .895, .625, 'oxblood', 'sand')
    k.window(.381, -.062, 1.12, .343, .234)
    palapa(k, .374, .309, 1.594, 1.038, 1.181, .421, .365)
    # Beam rack at right angles to the loom. Textiles hang free on both sides.
    for y in [-.438, .628]:
        _porch(k, -.544, y, .192, .602, 1.105)
    for x in [-.845, -.544, -.244]:
        k.box((x, .097, 1.362), (.057, 1.33, .079), 'cut')
    for x, y, w, h, mat in [
        (-.697, -.461, .283, .726, 'indigo'), (-.392, -.457, .24, .51, 'honey'),
        (-.538, .641, .543, .585, 'wine')
    ]:
        banner(k, x, y, 1.317, w, h, mat)
    banner(k, .747, -.512, .915, .213, .304)
    for i, mat in enumerate(['smoke', 'madder', 'linen']):
        k.cloth((-.558+.021*i, .482-.316*i, 1.425), .593, .291, .023, .061, mat, mat)
    for x, y, mat in [(-.58, .229, 'wine'), (-.564, -.19, 'indigo'), (.527, -.652, 'turquoise')]:
        k.drum((x, y, .192), .128, .165, .214, 9, 'clay')
        k.drum((x, y, .407), .126, .132, .009, 9, mat)
    k.shrub(-.714, -.766, .051, .178, 'herb')
    k.shrub(.75, -.724, .051, .154, 'blossom')
    # Warp stretched along the street-facing return of the drying frame.
    for i in range(11):
        y = -.265+i*.067
        k.beam((-.855, y, .51), (-.836, y, 1.356), .022, .019,
               'linen' if i % 4 else 'madder')
    for z in [.495, .735, 1.166]:
        k.box((-.852, .064, z), (.058, 1.088, .05), 'cut')
    k.shrub(.067, -.249, .971, .153, 'herb')


def _grainhouse(k):
    _landing(k, .215)
    _room(k, -.404, .143, .215, .822, 1.201, .728, 'jade', 'sand')
    k.door(-.264, -.434, .215, .294, .483)
    # Slatted round granary; stones keep the raised floor dry in the rainy season.
    x, y = .361, .301
    for i in range(6):
        a = i*tau/6
        k.drum((x+.311*cos(a), y+.311*sin(a), .215), .074, .058, .322, 6, 'oak')
    for z, r, s, h, mat in [
        (.537, .434, .455, .077, 'cut'), (.614, .395, .367, .594, 'reed'),
        (.689, .409, .404, .043, 'oak'), (1.097, .387, .384, .042, 'oak'),
        (1.208, .512, .518, .055, 'cut'), (1.263, .536, .299, .243, 'reed'),
        (1.456, .369, .113, .263, 'reed'), (1.69, .169, .039, .16, 'cut')
    ]:
        k.drum((x, y, z), r, s, h, 12, mat)
    for i in range(12):
        a = i*tau/12
        k.beam((x+.409*cos(a), y+.409*sin(a), .61),
               (x+.382*cos(a), y+.382*sin(a), 1.22), .04, .044, 'cut')
        if i % 2 == 0:
            k.beam((x+.537*cos(a), y+.537*sin(a), 1.249),
                   (x+.089*cos(a), y+.089*sin(a), 1.79), .023, .034, 'oak')
    # Bound thatch follows the round eave; individual ends dip below the binding.
    for i in range(24):
        a, b, c = [tau*(i+j)/24 for j in (.008, .481, .986)]

        def point(u, r, height):
            return (x+r*cos(u), y+r*sin(u), height)

        l, m, r = point(a, .533, 1.233), point(b, .549, 1.197+.02*sin(i)), point(c, .533, 1.229)
        top = point(b, .349, 1.485)
        k.sheet([l, m, top], 'reed')
        k.sheet([m, r, top], 'straw' if not i % 4 else 'cut')
    k.box((x, y-.394, .872), (.213, .052, .331), 'shade')
    for u in [-1, 1]:
        k.beam((x+u*.122, -.557, .215), (x+u*.122, -.087, .794), .026, .033, 'oak')
    for i in range(5):
        k.box((x, -.511+.094*i, .274+i*.116), (.302, .044, .044), 'cut')
        for s in [-1, 1]:
            k.box((x+s*.122, -.511+.094*i, .274+i*.116), (.029, .051, .055), 'reed')
    banner(k, -.659, -.504, .911, .224, .342)
    coping(k, -.435, .682, .943, .761, .115, .126, 3)
    k.box((-.78, .133, 1.004), (.111, 1.135, .121), 'lime')
    basket(k, -.515, .299, .943, .169)
    basket(k, -.47, -.122, .943, .148, 'spice')
    k.pot(.71, -.436, .215, .146, .239, 'sand')
    k.pot(.771, -.194, .215, .083, .203, 'clay')
    k.shrub(.702, -.772, .051, .174, 'straw')
    agave(k, -.693, -.631, .215, .182)
    # A small shaded gap below the granary becomes a rack of harvested ears.
    k.box((.395, .21, .275), (.571, .327, .113), 'oak')
    for j in range(7):
        k.beam((.17+j*.071, .306, .353), (.184+j*.071, -.013, .378+.024*cos(j)),
               .047, .057, 'straw' if j % 3 else 'reed')


def _jade_carver(k):
    _landing(k, .237)
    _room(k, -.047, .497, .237, 1.574, .702, .806, 'sill', 'chalk')
    k.door(-.046, .171, .237, .356, .556)
    for x in [-.733, -.244, .685]:
        pier(k, x, -.464, .237, .72, .124)
    taper(k, -.018, -.146, .953, 1.672, .907, .09, 'fossil', .006)
    k.box((-.023, -.566, .955), (1.649, .114, .089), 'jade')
    coping(k, -.024, -.57, .997, 1.709, .128, .076, 7)
    _room(k, -.301, .303, 1.043, .985, .992, .752, 'turquoise', 'lime')
    k.window(-.283, -.174, 1.239, .428, .29, 'oxblood')
    # Freestanding stepped roof comb, pierced below the jade lintel.
    for x in [-.613, .016]:
        taper(k, x, .449, 1.795, .296, .29, .192, 'lime', .051)
        k.box((x, .449, 2.029), (.157, .169, .097), 'jade')
    taper(k, -.299, .448, 2.076, .915, .236, .108, 'fossil', .024)
    coping(k, -.299, .445, 2.183, .583, .171, .073, 3)
    k.box((-.299, .324, 2.127), (.467, .053, .06), 'jade')
    for j in range(3):
        x, z = -.422+.123*j, 1.927+.039*(j % 2)
        k.beam((x, .371, z), (x, .371, 2.102), .012, .014, 'gold')
        k.extrude([(x, .389, z-.057), (x+.041, .389, z),
                   (x, .389, z+.057), (x-.041, .389, z)], (0, -.041, 0), 'turquoise')
    # The ledge wraps the corner. Tall cut-outs keep the far gallery in shade.
    for j in range(4):
        y = .03+j*.215
        k.box((-.799, y, 1.114), (.087, .202, .142), 'chalk')
        k.box((-.827, y, 1.275), (.065, .124, .184), 'sill')
        k.box((-.857, y, 1.362), (.049, .142, .057), 'jade')
    coping(k, -.29, -.179, 1.795, .92, .11, .108, 4)
    k.shrub(-.577, .024, 1.799, .147, 'blossom')
    stairs(k, .458, -.39, 1.043, .348, .881, .322, 5, .061)
    taper(k, .47, .625, 1.043, .58, .301, .321, 'lime', .023)
    agave(k, .458, .592, 1.365, .198)
    k.shrub(-.619, -.358, 1.042, .182, 'straw')
    k.shrub(-.765, -.471, 1.029, .168, '')
    banner(k, .683, -.634, 1.057, .215, .391)
    # Unfinished greenstone tablets lie beside the trimming bench.
    k.box((-.514, -.187, .383), (.41, .299, .291), 'sill')
    for i in range(3):
        taper(k, -.526, -.172+.021*i, .526+i*.069, .345-.034*i, .279, .07, 'jade', .012)
    k.pot(.472, -.324, .237, .13, .243, 'turquoise')
    k.pot(.348, -.519, .237, .075, .114, 'sand')
    for j in range(3):
        k.box((.272, -.785-.052*j, .076), (.193, .051, .057), 'stone')
    k.shrub(-.655, -.769, .051, .191, 'blossom')


def house(k, variant):
    builders = {'tier1': _cookhouse, '': _potter, 'v2': _dyer, 'v3': _grainhouse, 'tier3': _jade_carver}
    builders[variant](k)
