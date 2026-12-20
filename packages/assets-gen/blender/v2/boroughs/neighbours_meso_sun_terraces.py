"""The rising street: cacao laid out to dry, a water seller and a painter of books."""
from math import cos, sin, tau

from meso_sun_gardens import cascade, tuft
from meso_sun_homes import _landing, _porch
from meso_sun_lane import casa, palm
from meso_sun_masons import cornice
from meso_sun_reeds import blind, canopy, palapa
from meso_sun_stone import agave, banner, basket, coping, pier, taper


def _drying_frame(k, y, z, tone):
    """Chocolate beans spread on mats; a pale lip catches them at the low end."""
    for x in (-.823, -.233):
        k.beam((x, y-.147, z-.173), (x, y+.146, z+.036), .046, .038, 'oak')
        k.beam((x, y+.146, z-.174), (x, y+.146, z+.061), .044, .048, 'cut')
    k.beam((-.527, y-.176, z-.093), (-.527, y+.175, z+.076), .647, .055, 'reed')
    k.box((-.526, y-.19, z-.069), (.681, .047, .104), 'cut')
    for i in range(3):
        for j in range(7):
            x = -.784+.085*j+.019*cos(i*5+j)
            v = -.105+.099*i+.012*sin(j)
            k.dome((x, y+v, z+.023+.49*v), .039, .041, 5,
                   tone if (i+j)%4 else 'oak', rings=1)


def cacao(k):
    _landing(k, .223, entry=.252)
    casa(k, .339, .142, .223, 1.039, 1.351, .824, .252, .339, 'jade')
    cornice(k, .341, .151, 1.035, 1.137, 1.399, .091, 'chalk', 'oak')
    casa(k, .342, .295, 1.126, .947, .967, .612, .329, .411, 'clay', window=True)
    palm(k, .334, .273, 1.736, 1.192, 1.279, .433, .53)
    coping(k, .323, -.473, 1.126, 1.038, .122, .136, 5)
    tuft(k, .666, -.343, 1.126, .191, 'blossom')
    banner(k, .697, -.583, 1.156, .226, .415)
    # A second, stair-stepped profile descends all the way to the street.
    # Lift each rack just clear of the rake, with space to shovel at the foot.
    for i, tone in enumerate(('clay', 'brick', 'tar')):
        y, z = -.173+.385*i, .659+i*.239
        taper(k, -.517, y, .223, .694, .393, z-.223, 'lime', .024)
        taper(k, -.517, y, z-.074, .735, .405, .076, 'quarry', .01)
        _drying_frame(k, y, z+.175, tone)
    # Shallow rack for long pods, set against the shaded return.
    for x in (-.789, -.19):
        k.beam((x, .714, 1.08), (x, .726, 1.679), .055, .056, 'oak')
    k.box((-.483, .726, 1.651), (.772, .062, .072), 'cut')
    for i in range(5):
        x = -.716+.116*i
        z = 1.575-.028*cos(i*9)
        k.beam((x, .722, 1.651), (x+.024, .654, z), .019, .02, 'leaf')
        mat = ('straw', 'spice', 'sage')[i%3]
        k.drum((x+.024, .654, z-.207), .012, .055, .123, 6, mat)
        k.drum((x+.024, .654, z-.084), .055, .023, .088, 6, mat)
    basket(k, -.625, -.527, .223, .163, 'spice')
    k.pot(-.313, -.573, .223, .113, .243, 'terra')
    agave(k, .756, -.771, .041, .176)
    tuft(k, -.686, -.816, .041, .156, 'straw')


def _pool(k):
    x, y = .463, -.233
    def ring(r, z):
        return [(x+r*cos(i*tau/12), y+r*sin(i*tau/12), z) for i in range(12)]
    rim = ring(.386, .224)
    for r, z, mat in [(.364, .361, 'sill'), (.341, .389, 'jade'),
                      (.39, .512, 'stone'), (.421, .533, 'quarry'),
                      (.421, .591, 'chalk'), (.345, .604, 'fossil'),
                      (.326, .431, 'sill')]:
        nxt = ring(r, z)
        k.join(rim, nxt, mat)
        rim = nxt
    k.panel(ring(.341, .521), 'pool')
    # Thin flash of spray and two broken ripple rings beneath the spout.
    k.drum((x, -.133, .518), .101, .039, .049, 9, 'mist')
    for r in (.168, .218):
        def p(i, radius):
            return (x+radius*cos(i*tau/15), -.133+radius*sin(i*tau/15), .527)
        for j in range(15):
            if j%4:
                k.panel([p(j,r-.013), p(j,r), p(j+1,r), p(j+1,r-.013)], 'mist')
    path = [(.026, 1.269, .066), (-.043, 1.224, .068), (-.106, 1.021, .047),
            (-.128, .789, .036), (-.135, .541, .047)]
    def water(i, side):
        v, z, w = path[i]
        return (x+w*side, v+.012*sin(6*side+i*.63), z)
    for i in range(4):
        for a, b, colour in [(-1., -.32, 'pool'), (-.32, .1, 'mist'), (.1, 1., 'turquoise')]:
            k.sheet([water(i+1,a), water(i+1,b), water(i,b), water(i,a)], colour)


def cistern(k):
    _landing(k, .224, entry=-.276)
    casa(k, -.391, .216, .224, .928, 1.215, .943, -.276, .342, 'turquoise')
    palm(k, -.405, .164, 1.165, 1.557, 1.058, .391, .768, along=True, rows=2)
    blind(k, -.654, -.363, .509, .124, .187)
    banner(k, -.653, -.526, 1.084, .223, .314)
    k.beam((-.653, -.539, 1.084), (-.653, -.302, 1.084), .069, .069, 'cut')
    # A lime catchment tank with a short runnel over the round basin.
    taper(k, .466, .519, .224, .777, .669, .931, 'stone', .055, .104)
    cornice(k, .469, .521, 1.141, .821, .731, .131, waist='jade')
    taper(k, .468, .517, 1.272, .728, .663, .617, 'plaster', .068, .115)
    cornice(k, .469, .512, 1.857, .835, .751, .122, 'chalk', 'jade')
    for s in (-1, 1):
        taper(k, .462+.309*s, .517, 1.979, .163, .702, .254, 'lime', .023)
        k.box((.462+.309*s, .518, 2.229), (.17, .729, .061), 'chalk')
        k.box((.462+.172*s, .212, 1.597), (.078, .084, .351), 'jade')
        k.beam((.464+.101*s, .024, 1.261), (.464+.101*s, .315, 1.261),
               .061, .102, 'chalk', bevel=True)
    k.box((.464, .523, 2.005), (.564, .651, .059), 'pool')
    k.box((.464, .818, 2.092), (.538, .092, .241), 'stone')
    k.box((.464, .212, 2.047), (.531, .074, .138), 'chalk')
    k.box((.464, .19, 1.617), (.182, .113, .472), 'quarry')
    k.box((.464, .119, 1.411), (.242, .176, .131), 'chalk')
    k.box((.464, .106, 1.302), (.132, .041, .094), 'pool')
    k.box((.464, .173, 1.207), (.249, .327, .085), 'quarry')
    k.box((.464, .146, 1.256), (.139, .278, .022), 'pool')
    _pool(k)
    # A ladder is hooked over the tank, not set up in the path to the door.
    for y in (.318, .632):
        k.beam((.918, y, .031), (.827, y, 2.257), .042, .043, 'oak')
    for j in range(10):
        k.box((.908-.008*j, .475, .376+.193*j), (.041, .407, .036), 'cut')
    cascade(k, .286, .126, 1.972, .164)
    tuft(k, .232, .253, 1.976, .156, 'blossom')
    k.pot(.789, -.582, .224, .119, .268, 'terra')
    k.pot(.681, -.796, .043, .114, .229, 'sand')
    k.pot(.461, -.827, .042, .084, .151, 'jade')
    agave(k, -.774, -.749, .041, .191)


def _book(k, x, y, z, leaves=6):
    """Accordion-fold bark paper. Pigment bars follow the tilt of each leaf."""
    for i in range(leaves):
        def p(t, h, depth=0.):
            return (x+.137*(i+t), y+.108*(1.-t if i%2 else t)-depth, z+h)
        k.sheet([p(0.,0.), p(1.,0.), p(1.,.307), p(0.,.307)], 'linen')
        for a,b in ((.026,.045), (.259,.277)):
            k.panel([p(0.,a,.004), p(1.,a,.004), p(1.,b,.004), p(0.,b,.004)], 'madder')
        k.panel([p(.22,.154,.004), p(.47,.081,.004), p(.79,.164,.004),
                 p(.55,.213,.004)], ('jade','oxblood','tar')[i%3])


def scribe(k):
    _landing(k, .235, entry=.051)
    casa(k, .013, .402, .235, 1.683, .861, .844, .051, .369, 'madder')
    for x in (-.736, -.327):
        pier(k, x, -.497, .235, .816, .136)
    taper(k, -.524, -.236, 1.039, .649, .797, .103, 'fossil', -.021)
    cornice(k, .006, .353, 1.061, 1.786, 1.039, .113)
    # An open loggia to paint by daylight. The easel sits behind the parapet
    # and the long eaves shield the manuscript from the rain.
    for y in (-.045, .743):
        _porch(k, -.022, y, 1.174, 1.394, .596)
        k.beam((-.063, y, 1.174), (-.063, y, 1.766), .069, .072, 'oak')
    for x in (-.719, -.062, .677):
        k.beam((x, -.172, 1.766), (x, .859, 1.766), .076, .092, 'cut')
    palapa(k, -.004, .319, 1.791, 1.863, 1.24, .363, 1.17, rows=2)
    for x in (-.477, .265):
        for y in (.261, .546):
            k.box((x, y, 1.268), (.061, .054, .192), 'oak')
    k.box((-.116, .392, 1.374), (1.048, .404, .058), 'cut')
    _book(k, -.538, .207, 1.403)
    coping(k, .341, -.094, 1.174, .768, .143, .142, 5)
    for j in range(4):
        x = .071+j*.16
        k.drum((x, -.074, 1.316), .048, .076, .052, 7, 'clay')
        k.drum((x, -.074, 1.368), .065, .063, .008, 7, ('jade','spice','tar','rose')[j])
    # Visitors see a finished book below a separate shade. Pegs bear on
    # the wall and two struts, rather than piercing the entrance.
    for x in (.347, .821):
        k.beam((x, -.021, .689), (x, -.537, .962), .043, .043, 'cut')
    k.beam((.292, -.546, .957), (.907, -.546, .957), .045, .042, 'oak')
    canopy(k, .588, -.304, 1.129, .674, .516, .138, 'indigo', 'honey', widths=3)
    k.box((.594, -.329, .364), (.535, .358, .252), 'oak')
    k.box((.594, -.329, .508), (.623, .451, .061), 'cut')
    _book(k, -.792, -.56, 1.142, 4)
    _book(k, .38, -.484, .539, 3)
    for i in range(4):
        k.box((.636, -.273, .561+i*.04), (.215, .185, .039),
              'linen' if i%2 else 'madder')
    for x in (-.733,-.316):
        k.beam((x, -.559, 1.005), (x, -.059, 1.005), .076, .079, 'oak')
    banner(k, -.696, -.673, 1.092, .217, .407)
    tuft(k, -.659, -.251, 1.139, .18, 'straw')
    cascade(k, -.867, -.262, 1.179, .154, (-1, 0))
    k.pot(-.485, -.249, .235, .139, .286, 'terra')
    agave(k, .718, -.781, .04, .188)
