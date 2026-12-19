"""Three routes to a blade. Coal and fire stay downwind of roofs and cloth."""
from math import cos, pi, sin

from bastion_standards import standard
from smith_tools import anvil, bath, billets, chest, fuel, rack, turn, wheel


def farrier(k):
    """A travelling smith. The cart tire is being shrunk and shoes cool on a hitching rail."""
    from steppe_nomad import _fly, _saddle

    x, y = -.666, .526
    # Seven-sided membrane with an open work porch. The rear four panels
    # land on a folding lattice while the front two carry the tie rail.
    p = [(-1.319, -.093, 1.226), (-.155, -.094, 1.227),
         (.063, .531, 1.244), (-.146, 1.078, 1.316), (-.652, 1.309, 1.323),
         (-1.209, 1.104, 1.272), (-1.386, .598, 1.221)]
    _fly(k, (x, y, 1.949), p, braid='madder', simple=True)
    for i, (a, b, h) in enumerate(p):
        k.beam((a, b, .021), (a, b, h+.044), .069, .069, 'oak')
        k.drum((a, b, h-.098), .054, .057, .076, 6, 'reed')
        if not 2 <= i <= 5:
            continue
        c, d, z = p[i+1]
        # The separate outer valance hangs beyond the wall fabric.
        def wall(t, lift):
            u, v = a+(c-a)*t, b+(d-b)*t
            return u+.027*(x-u), v+.027*(y-v), lift*(h+(z-h)*t)
        for r, s, tone in ((.041, .174, 'tar'), (.174, .22, 'madder'),
                           (.22, .821, 'felt'), (.821, .88, 'bluecloth'), (.88, .946, 'linen')):
            k.sheet([wall(0, r), wall(1, r), wall(1, s), wall(0, s)], tone)
        for r in (.182, .451):
            k.beam(wall(0, r), wall(1, r+.281), .024, .042, 'oak')
            k.beam(wall(1, r), wall(0, r+.281), .025, .039, 'oak')
        # Stays lean out on the road side of the fabric.
        k.beam((a, b, h*.89), (a*1.06, b*1.057, .03), .026, .026, 'cut')
        k.beam((a*1.06, b*1.057, .03), (a*1.06, b*1.057, .161), .044, .044, 'oak')
    k.box((-.729, -.084, 1.059), (1.314, .076, .093), 'tar')
    standard(k, 'steppe_nomad', (-.947, -.185, 1.067), .598, .663)
    k.box((-.615, .637, .075), (1.06, .851, .083), 'oak')
    _saddle(k, -.526, .475, .111, .884)
    k.box((-.529, .475, .659), (.45, .102, .118), 'cut')
    chest(k, -.976, .47, .281, .367, .292, base=.111)
    for s in (-1, 1):
        k.beam((x+.337*s, .963, .111), (x, y, 1.961), .071, .073, 'tar')
    # Tire rolls up to the axle stand. The rail to the east of the wheel
    # holds three hot-bent shoes, open at the top, away from the fabric.
    k.beam((-1.068, -.496, .032), (-1.068, -.496, .61), .096, .117, 'tar')
    wheel(k, -1.067, -.625, .406, .361)
    k.beam((-1.246, -.537, .083), (-.87, -.537, .083), .145, .129, 'oak')
    for u in (-.734, -.108):
        k.box((u, -.779, .361), (.067, .082, .664), 'oak')
        k.box((u, -.786, .101), (.089, .311, .15), 'tar')
    k.box((-.4, -.793, .574), (.734, .087, .089), 'cut')
    for j in range(3):
        u = -.624+.206*j
        for i in range(7):
            def tip(arc, radius):
                a = pi*(.754+.213*arc)
                return u+radius*cos(a), -.845, .512+radius*sin(a)
            k.sheet([tip(i, .082), tip(i+1, .082), tip(i+1, .051), tip(i, .051)], 'iron')
        k.box((u-.048, -.842, .558), (.033, .053, .032), 'gold')
    anvil(k, .515, -.684)
    bath(k, 1.064, -.973, .221)
    fuel(k, 1.188, -.38)
    billets(k, .548, 1.155, .643)


def cutler(k):
    """Xuanyao. A lacquered tool hall and a long narrow channel for hardening sabres."""
    from east_asia_roofs import lamp, post, screen, tiles

    x = -.601
    k.box((x, .519, .105), (1.402, 1.444, .163), 'stone')
    k.box((x, .52, .189), (1.439, 1.462, .06), 'quarry')
    k.box((x, .928, .732), (1.208, .532, 1.08), 'plaster')
    for u in (-1.197, -.003):
        for v in (-.132, .661, 1.186):
            post(k, u, v, .203, 1.312, size=.102)
        k.box((u, .526, 1.251), (.134, 1.53, .089), 'oxblood')
    for v in (-.135, .653, 1.191):
        k.box((x, v, 1.265), (1.382, .096, .112), 'oxblood')
    tiles(k, (x, .471, 1.336), 1.616, 1.876, .632, .102, 'jade', detail=2, axis='y', gilt=True)
    # Stepped bracket stacks hold a wide timber fascia above paper shutters.
    for u in (-.86, -.339):
        screen(k, u, .653, .448, .465, .645, wood='oxblood')
    k.box((-1.194, .188, .663), (.085, .641, .914), 'plaster')
    k.box((-1.207, .221, 1.108), (.086, .816, .088), 'oxblood')
    for z in (.429, .972):
        k.box((x, 1.202, z), (1.198, .069, .049), 'oxblood')
        k.box((-1.205, .893, z), (.089, .477, .051), 'oxblood')
    for j in range(-3, 4):
        k.box((x+.14*j, 1.191, .697), (.028, .052, .526), 'oak')
    for j in range(4):
        k.box((-1.203, .731+.111*j, .694), (.065, .039, .559), 'oak')
    standard(k, 'east_asia', (-1.312, .233, 1.101), .568, .696, (0., -1.))
    lamp(k, -.187, -.131, 1.262, .427)
    k.box((-.641, -.356, .086), (.741, .366, .143), 'sill')
    # Sword blanks under the deep porch, clear of the water and furnace.
    rack(k, -.717, .058, 'east_asia', .736, lift=.179)
    anvil(k, .652, -.917)
    fuel(k, 1.191, -.53)
    billets(k, .616, 1.001, .743)
    chest(k, 1.209, 1.051, .304, .327, .343)
    # Wood-lined channel, iron clamps at the ends, rippled water, a ladle.
    u, v = -.631, -.943
    k.box((u, v, .139), (1.21, .384, .178), 'stone')
    k.box((u, v, .249), (1.118, .338, .087), 'turquoise')
    for s in (-1, 1):
        k.box((u, v+s*.19, .27), (1.296, .059, .148), 'oak')
        k.box((u+s*.594, v, .264), (.074, .437, .181), 'cut')
        k.box((u+s*.528, v, .129), (.088, .488, .213), 'sill')
        k.box((u+.241*s, v+.076*s, .295), (.194, .02, .007), 'porcelain')
    k.beam((u-.327, v-.29, .375), (u-.218, v+.219, .357), .028, .041, 'cut')
    k.drum((u-.219, v+.203, .352), .063, .087, .066, 7, 'iron')


def bladesmith(k):
    """A souk in the lee of a clay vault. A striped shade marks the blade counter."""
    from desert_oasis import _vault

    x = -.628
    _vault(k, x, -.069, 1.28, 1.037, 1.449, mat='snow', stall=True)
    # Slender turquoise ribs follow the barrel roof behind the key arch.
    for v in (.101, .613, 1.119):
        k.arch((x, v, 1.038), .704, .039, .071, 'turquoise', 10, rise=.661)
    for s in (-1, 1):
        u = x+s*.606
        k.box((u, .509, .143), (.248, 1.273, .224), 'lime')
        k.box((u, .543, .914), (.243, 1.358, .089), 'turquoise')
        # An asymmetric shade returns short of the forge. Keep the tall
        # arch and hearth readable together from the south-west street.
        u = x-.077+s*.527
        k.beam((u, -.074, 1.091), (u, -.963, .904), .063, .059, 'oak')
        k.beam((u, -.892, .03), (u, -.892, .945), .059, .062, 'oak')
        k.box((u, -.892, .13), (.112, .118, .194), 'sill')
    k.box((x-.077, -.909, .906), (1.191, .076, .056), 'cut')
    k.box((x-.304, -.922, .866), (.634, .099, .08), 'tar')
    standard(k, 'desert_oasis', (x-.289, -1.039, .869), .476, .577)

    def cloth(u, t):
        return x-.077+.546*u, -.087-.863*t, 1.139-.205*t-.27*t*(1-t)-.046*(1-u*u)
    for i, m in enumerate(('indigo', 'bluecloth', 'linen', 'indigo', 'bluecloth', 'linen', 'indigo')):
        a, b = i*2/7-1, (i+1)*2/7-1
        for j in range(4):
            p, q = j/4, (j+1)/4
            k.sheet([cloth(a,p), cloth(a,q), cloth(b,q), cloth(b,p)], m)
        l, r = cloth(a,1), cloth(b,1)
        k.sheet([l, (l[0], l[1], l[2]-.064), (r[0], r[1], r[2]-.064), r], 'honey')
    k.box((x-.608, .279, .94), (.164, .739, .154), 'sand')
    # Glazed wind slots in pointed stucco reveals on the outside wall.
    k.box((-1.326, .563, .547), (.079, 1.207, .824), 'sand')
    k.box((-1.363, .568, .319), (.058, 1.242, .072), 'lime')
    k.box((-1.362, .564, .869), (.055, 1.244, .045), 'turquoise')
    for j in range(4):
        v = .114+j*.301
        k.box((-1.365, v, .513), (.036, .148, .297), 'shade')
        k.extrude([(-1.355, v+.074, .648), (-1.355, v-.074, .648), (-1.355, v, .779)],
                  (-.023, 0., 0.), 'shade')
        for s in (-1, 1):
            k.box((-1.38, v+.087*s, .516), (.045, .039, .329), 'chalk')
            k.beam((-1.38, v+.086*s, .657), (-1.38, v, .791), .036+.005*s, .043, 'chalk')
        k.box((-1.383, v, .563), (.024, .017, .394), 'gold')
    k.box((x, 1.281, .915), (1.387, .048, .093), 'turquoise')
    k.box((x, 1.279, .242), (1.309, .057, .109), 'lime')
    rack(k, -.48, -.397, 'desert_oasis', .749)
    turn(k, -1.107, -.583, [(.035, .084, 'clay'), (.29, .145, 'clay'),
                            (.418, .066, 'turquoise'), (.46, .081, 'turquoise'), (.46, .043, 'shade')])
    anvil(k, .486, -.674)
    bath(k, 1.037, -.956, .257, stone=True)
    fuel(k, 1.164, -.324)
    billets(k, .467, 1.147, .613)
