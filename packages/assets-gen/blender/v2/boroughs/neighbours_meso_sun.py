"""From the lakeshore to the terraces: seven neighbours in the solar ward."""
from math import cos, sin, tau

from meso_sun_gardens import cascade, tuft
from meso_sun_homes import _landing, _porch
from meso_sun_lane import casa, palm
from meso_sun_masons import cornice
from meso_sun_reeds import blind, canopy, palapa
from meso_sun_stone import agave, banner, basket, coping, taper
from neighbours_meso_sun_terraces import cacao, cistern, scribe
from nordic_viking_keel import fish, net


def _gardener(k):
    _landing(k, .159, entry=.267)
    casa(k, .345, .2, .159, 1.015, 1.241, .754, .267, .328, 'jade')
    _porch(k, .349, -.544, .159, .813, .718)
    palm(k, .354, .073, .913, 1.712, 1.147, .565, .948, along=True)
    banner(k, .743, -.604, .861, .211, .339)
    # Gourd vines on a bowed trellis. A narrow bed by the house leaves room
    # under the arch to gather fruit from both sides.
    for x in (-.819, -.273):
        for y in (-.441, .643):
            k.beam((x, y, .154), (x, y, .893), .047, .052, 'oak')
            k.box((x, y, .817), (.063, .066, .072), 'reed')
            k.beam((x, y, .592), (x, y-.424*(y-.1), .841), .041, .036, 'cut')
        k.beam((x, -.537, .846), (x, .756, .846), .063, .059, 'oak')
        k.box((x, .121, .231), (.126, 1.181, .153), 'loam')
    for j in range(8):
        y = -.444+j*.156
        for s in (-1, 1):
            k.beam((-.546+s*.347, y, .855), (-.546, y, .999), .048, .034, 'cut')
    k.beam((-.546, -.516, 1.), (-.546, .728, 1.), .034, .032, 'reed')
    for j, (x, y, z, r) in enumerate([
        (-.791, -.334, .907, .208), (-.667, -.176, .966, .196),
        (-.323, -.401, .9, .164), (-.311, .239, .913, .19),
        (-.478, .508, .972, .231), (-.771, .517, .893, .181),
    ]):
        k.shrub(x, y, z, r, 'straw' if j%2 else 'blossom')
        length = .315+.063*cos(j*8)
        k.beam((x, y, z), (x+.027, y, z-length), .018, .019, 'leaf')
        mat = ('spice', 'turf', 'straw')[j%3]
        k.drum((x+.027, y, z-length-.071), .042, .09, .069, 7, mat)
        k.drum((x+.027, y, z-length-.002), .09, .031, .129, 7, mat)
    cascade(k, -.737, -.482, .965, .173)
    cascade(k, -.872, .497, .96, .207, (-1, 0))
    tuft(k, -.298, -.431, .294, .169)
    basket(k, -.283, -.586, .159, .151, 'spice')
    k.pot(.776, -.833, .043, .116, .187, 'jade')
    agave(k, -.739, -.78, .041, .162)


def _dugout(k):
    """A hollowed log tilted on two trestles, with the paddle laid across."""
    def point(t, r, h):
        return (.606+.121*t+r*(1.-.77*t*t), .063+.751*t-.161*r,
                .285+.11*t*t+h)

    def rib(t):
        return [point(t, a, h) for a, h in (
            (-.179, .161), (-.117, .024), (-.066, 0.), (.066, 0.),
            (.117, .024), (.179, .161), (.137, .161), (.081, .053),
            (-.081, .053), (-.137, .161))]
    def cap(row, front):
        for indices in ((0, 1, 8, 9), (8, 1, 2, 3, 4, 7), (7, 4, 5, 6)):
            k.panel([row[i] for i in (indices if front else indices[::-1])], 'oak')

    prev = rib(-1.)
    cap(prev, True)
    for i in range(8):
        row = rib(-.75+i*.25)
        for j, tone in enumerate(('cut', 'oak', 'tar', 'tar', 'tar',
                                  'oak', 'cut', 'oak', 'tar', 'oak')):
            k.panel([prev[j-1], row[j-1], row[j], prev[j]], tone)
        prev = row
    cap(prev, False)
    for t in (-.52, .52):
        x, y, z = point(t, 0., 0.)
        k.box((x, y, (z+.159)/2), (.344, .083, z-.159), 'oak')
        k.beam(point(t, -.169, .139), point(t, .169, .139), .077, .036, 'cut')
    k.beam((.366, -.393, .473), (.912, .326, .502), .037, .038, 'reed')
    k.extrude([(.234, -.523, .457), (.296, -.598, .457), (.442, -.312, .476),
               (.395, -.29, .476)], (0, 0, .037), 'cut')


def _fisher(k):
    _landing(k, .159, entry=-.241)
    casa(k, -.297, .363, .159, 1.119, .933, .754, -.241, .332)
    palapa(k, -.292, .324, .913, 1.338, 1.167, .483, .286)
    blind(k, -.624, -.079, .374, .179, .168)
    _dugout(k)
    # The net sags on the open side. Today's catch hangs on a separate
    # rail, above the stone threshold and out of reach of passing feet.
    for u in (.29, .841):
        k.beam((u, -.124, .157), (u, -.122, 1.203), .054, .052, 'oak')
        k.beam((u, .176, .159), (u, -.122, .866), .037, .034, 'cut')
    net(k, .5655, -.129, 1.081, .551, .394)
    for u in (-.811, -.503):
        k.beam((u, -.551, .159), (u, -.536, .811), .05, .048, 'oak')
        k.beam((u, -.566, .796), (u, -.074, .854), .047, .041, 'cut')
    k.box((-.657, -.542, .783), (.543, .072, .065), 'oak')
    k.cloth((-.664, -.312, .898), .519, .543, .091, .067, 'jade', 'straw')
    for j in range(4):
        x = -.841+j*.121
        k.beam((x, -.549, .792), (x, -.589, .666), .016, .018, 'linen')
        fish(k, x, -.59, .672, .535+.091*cos(j))
    banner(k, .081, -.181, .854, .191, .356)
    k.beam((.078, -.201, .852), (.078, -.012, .852), .051, .043, 'cut')
    k.pot(.155, -.323, .159, .102, .166)
    agave(k, -.736, -.826, .043, .159)
    tuft(k, .816, -.757, .041, .152, 'blossom')


def _hive(k, x, z, phase):
    """End plugs in hollow logs. A small clay tube pierces the bark."""
    def ring(y, r):
        return [(x+r*cos(i*tau/9), y, z+r*sin(i*tau/9)) for i in range(9)]

    row = ring(.048, .103)
    k.panel(row[::-1], 'cut')
    for y, r, mat in [(-.571, .105, 'oak'), (-.589, .105, 'tar'),
                      (-.593, .084, 'cut'), (-.577, .079, 'sand')]:
        nxt = ring(y+phase, r)
        k.join(row, nxt, mat)
        row = nxt
    k.panel(row, 'sand')
    k.extrude(ring(-.575+phase, .032), (0., -.057, 0.), 'clay')
    k.panel(ring(-.634+phase, .019), 'shade')


def _beekeeper(k):
    _landing(k, .164, entry=-.148)
    casa(k, -.014, .452, .164, 1.636, .778, .831, -.148, .333, 'jade')
    blind(k, -.558, .09, .427, .276, .197)
    cornice(k, -.004, .439, .982, 1.802, .948, .127)
    coping(k, -.005, .821, 1.109, 1.651, .143, .108, 6)
    # Blossoms spill across the roof and down towards a thatched bee shelter.
    taper(k, -.418, .302, 1.109, .742, .429, .07, 'loam', -.026)
    for j in range(4):
        tuft(k, -.699+j*.188, .239+.053*sin(j*5), 1.169, .175, ('rose','straw')[j%2])
    cascade(k, -.621, -.051, 1.193, .176)
    _porch(k, .537, -.552, .164, .634, .863)
    palm(k, .535, -.196, 1.062, 1.031, .814, .319, .414, along=True, rows=2)
    for z in (.284, .541, .786):
        k.box((.537, -.247, z), (.649, .619, .036), 'cut')
    for i in range(2):
        for j in range(2):
            _hive(k, .418+.236*j, .407+.253*i, .037*sin(3*i+7*j))
    for u in (.225, .844):
        k.box((u, -.132, .553), (.054, .048, .938), 'oak')
    banner(k, -.712, -.108, .959, .211, .297)
    k.beam((-.712, -.129, .959), (-.712, .155, .959), .051, .049, 'cut')
    for i in range(3):
        x = .093+.214*i
        k.drum((x,.368,1.109), .083,.079,.073,7,'terra')
        k.drum((x,.368,1.182), .073,.083,.026,7,'reed')
    agave(k,.661,.525,1.109,.197)
    k.pot(-.709, -.36, .164, .132, .292, 'clay')
    k.pot(-.568, -.546, .164, .094, .183, 'sand')
    for j in range(3):
        x = .426+j*.151
        k.drum((x, -.803, .042), .052, .078, .102, 8, 'terra')
        k.drum((x, -.803, .144), .063, .06, .007, 8, 'amber')
    tuft(k, -.717, -.811, .041, .179, 'straw')


def _feathers(k, x, y, z, r, count):
    """Fold the two vanes away from the golden rib; tip each quill in jade."""
    for j in range(count):
        a = 1.92*(j/(count-1)-.5)
        length = r*(1.-.237*a*a+.054*sin(j*8))
        def p(t, f, ridge=0.):
            return (x+length*t*sin(a)+r*f*cos(a),
                    y+r*(.13*t*t-.086*t+ridge-.097*cos(a)),
                    z+length*t*cos(a)-r*f*sin(a))
        k.beam(p(.046, 0), p(.887, 0), r*.026, r*.024, 'gold')
        for s in (-1, 1):
            a0 = p(.197, 0)
            b = p(.411, .083*s, .043)
            c = p(.789, .065*s, .074)
            d = p(.743, 0.)
            k.sheet([a0, b, c, d], 'peacock' if s < 0 else 'turquoise')
            k.sheet([d, c, p(1., .022*s)], ('spice','jade','straw')[j%3])
    for t in (.069, .146):
        k.box((x, y-r*.105, z+r*t), (r*.418, r*.143, r*.061), 'gold')


def _plumier(k):
    _landing(k, .197, entry=-.303)
    casa(k, -.306, .201, .197, 1.094, 1.239, .954, -.303, .365, 'turquoise')
    cornice(k, -.306, .186, 1.14, 1.212, 1.386, .125, waist='jade')
    # The workshop roof is a display stand; two low swept wings support
    # a single unfurled feather fan against the sky.
    taper(k, -.316, .263, 1.265, .874, .478, .18, 'chalk', .074, .083)
    taper(k, -.316, .263, 1.445, .531, .264, .112, 'jade', .028)
    _feathers(k, -.314, .164, 1.465, .568, 9)
    coping(k, -.315, -.419, 1.265, 1.025, .114, .095, 6)
    coping(k, -.315, .794, 1.265, 1.019, .11, .076, 5)
    tuft(k, -.683, .578, 1.265, .181, 'straw')
    cascade(k, -.648, -.521, 1.327, .154)
    banner(k, .034, -.538, 1.231, .218, .426)
    _porch(k, .581, -.278, .197, .55, .829)
    _porch(k, .581, .647, .197, .55, 1.092)
    for x in (.31, .856):
        k.beam((x, -.362, 1.018), (x, .768, 1.332), .049, .064, 'cut')
    canopy(k, .569, .197, 1.359, .784, 1.122, .311, 'madder', 'straw', widths=4)
    for y in (-.539, -.136):
        for x in (.348, .823):
            k.beam((x, y, .197), (x, y, .491), .058, .053, 'oak')
        k.box((.585, y, .415), (.582, .046, .046), 'cut')
    k.box((.579, -.341, .516), (.638, .521, .066), 'cut')
    _feathers(k, .592, -.441, .547, .357, 7)
    # A curl of untrimmed quills protrudes from the small jar at the door.
    for i in range(8):
        a = i*tau/8
        tip = (.137+.13*cos(a), -.522+.094*sin(a), .639+.069*cos(9*i))
        k.beam((.137, -.522, .401), tip, .033, .029, 'jade' if i%3 else 'spice')
    for i in range(5):
        y = -.221+i*.168
        k.beam((.228, y, .949), (.318, y, 1.054+.282*y), .029, .043, 'cut')
    basket(k, .586, .436, .197, .161, 'straw')
    k.pot(.137, -.522, .197, .119, .269, 'jade')
    agave(k, .703, -.769, .041, .207)
    tuft(k, -.771, -.768, .041, .178, 'rose')


def build(k, variant):
    builders = {'tier1b': _gardener, 'tier1c': _fisher, 'tier1d': _beekeeper,
                'v4': _plumier, 'tier3b': cacao, 'tier3c': cistern, 'tier3d': scribe}
    builders[variant](k)
