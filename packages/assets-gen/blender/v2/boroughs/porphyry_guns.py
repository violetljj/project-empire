"""Command of the straits. Stone powder magazine, treadwheel crane, bronze gun."""
from math import sin, cos, pi, tau

from abbey_cloisters import bell, light
from byzantine_med import _cupola, _hip, _walk
from harbor_ordnance import gun, light as lantern
from meso_sun_stone import stairs, taper
from porphyry_courses import crest, half_vault, pennon, vault_face
from siege_fittings import axle, turn, wheel


def basilisk(k, x, y, z, yaw):
    """A hooped bombard. Through the muzzle, see a cool dark lining and bore."""
    start = len(k.verts)
    k.drum((0., .004, z-.016), .612, .562, .131, 16, 'quarry')
    for s in (-1, 1):
        u = s*.309
        k.beam((u, .648, z+.14), (u, -.658, z+.216), .191, .209, 'tar', bevel=True)
        k.beam((u, .473, z+.228), (u, -.627, z+.293), .166, .179, 'oak')
        # Cheek pieces pegged and plated to carry the trunnions.
        k.extrude([(u-.082, v, z+h) for v,h in [(-.524,.281),(.423,.202),(.372,.406),
                   (.147,.684),(-.261,.692),(-.436,.501)]], (.164,0.,0.), 'oak')
        for v in (-.323, .156):
            k.beam((u, v, z+.121), (u, v+.08, z+.593), .197, .061, 'iron')
        for v in (-.053, .413):
            axle(k, u+s*.107, v, z+.299, .071, .062, 'gold')
        axle(k, u+s*.117, -.021, z+.607, .146, .127, 'iron')
        axle(k, u+s*.182, -.021, z+.607, .061, .078, 'bronze')
    axle(k, 0., -.021, z+.608, .982, .096, 'iron')
    n = 18
    def p(i, v, r):
        t = tau*i/n
        return r*cos(t), -.987*v+.16*r*sin(t), z+.631+.16*v+.987*r*sin(t)
    prev = [p(i, -.739, .081) for i in range(n)]
    k.panel(prev[::-1], 'iron')
    for at, r, mat in [(-.652, .131, 'bronze'), (-.602, .225, 'bronze'), (-.513, .278, 'gold'),
                       (-.484, .278, 'gold'), (-.468, .253, 'bronze'), (-.371, .251, 'bronze'),
                       (-.321, .266, 'iron'), (-.212, .268, 'gold'), (-.193, .253, 'bronze'),
                       (.024, .238, 'bronze'), (.056, .263, 'gold'), (.128, .263, 'iron'),
                       (.141, .238, 'bronze'), (.612, .203, 'bronze'), (.622, .222, 'gold'),
                       (.691, .225, 'gold'), (.702, .208, 'bronze'), (.834, .229, 'bronze'),
                       (.872, .258, 'gold'), (.934, .271, 'iron'), (.993, .248, 'bronze'),
                       (1.004, .191, 'gold'), (.956, .172, 'soot'), (.486, .169, 'shade')]:
        row = [p(i, at, r) for i in range(n)]
        k.join(prev, row, mat)
        prev = row
    k.panel(prev, 'shade')
    for i in range(0, n, 2):
        k.beam(p(i, .136, .238), p(i, .611, .205), .024, .022, 'gold')
    turn(k, start, x, y, yaw)


def crane(k, x, y, z):
    """Lifting stone shot from the magazine. Hollow drum, two spars, one tackle."""
    def p(u, v, w):
        return x+u, y+v, z+w

    for s in (-1, 1):
        u = s*.26
        for v in (-.336, .314):
            k.beam(p(u, v, -.014), p(u, .013, .832), .094, .097, 'oak')
            k.box(p(u, v, .061), (.142, .151, .143), 'iron')
        k.beam(p(u, .013, .552), p(u, .076, 1.524), .089, .084, 'tar')
        k.beam(p(u, .032, .624), p(.0, -.832, 1.183), .097, .096, 'cut')
        k.beam(p(u, .021, 1.459), p(.0, -.923, 1.26), .028, .036, 'honey')
        wheel(k, *p(u, .0, .536), .342, tyre='tar', spokes='oak')
    axle(k, *p(.0, .0, .536), .731, .073, 'iron')
    axle(k, *p(.0, .0, .536), .322, .131, 'cut')
    k.beam(p(-.326, .076, 1.418), p(.326, .076, 1.418), .142, .116, 'oak')
    k.beam(p(.0, .182, .576), p(.0, -1.018, 1.294), .129, .133, 'oak')
    axle(k, *p(.0, -.963, 1.268), .232, .081, 'iron')
    for s in (-1, 1):
        k.beam(p(.065*s, -.968, 1.302), p(.085*s, -.968, .724), .027, .034, 'cut')
        k.beam(p(.085*s, -.968, .724), p(.191*s, -.973, .372), .025, .023, 'honey')
    axle(k, *p(0., -.968, .714), .191, .071, 'bronze')
    k.box(p(0., -.974, .36), (.519, .296, .064), 'cut')
    for i in range(2):
        k.drum(p(-.113+.226*i, -.969, .393), .073, .12, .114, 9, 'iron')
        k.dome(p(-.113+.226*i, -.969, .507), .119, .106, 9, 'iron', 3)


def beacon(k, x, y):
    """Dark waist, observation slots and an open bell platform."""
    n = 12
    k.drum((x, y, .019), .594, .513, .716, n, 'quarry')
    k.drum((x, y, .676), .511, .476, 1.614, n, 'brick')
    for z, r, layer in [(1.241,.53,'snow'), (1.638,.512,'porphyry'), (2.232,.497,'snow'),
                        (2.292,.546,'sill'), (2.372,.586,'fossil')]:
        k.drum((x, y, z), r, r+.026, .09, n, layer)
    for i in range(8):
        a = tau*i/8
        start = len(k.verts)
        k.box((0., -.475, 1.881), (.074, .064, .227), 'shade')
        k.beam((0., -.452, 2.013), (0., -.557, 2.345), .079, .087, 'chalk')
        k.beam((0., -.437, 2.446), (0., -.437, 2.947), .086, .09, 'tar')
        k.beam((0., -.437, 2.721), (0., -.608, 2.931), .058, .056, 'oak')
        turn(k, start, x, y, a)
    k.drum((x, y, 2.904), .611, .631, .106, 16, 'oxblood')
    _cupola(k, x, y, 3.0, .644, .586, 'terra', 11, 'bronze')
    bell(k, x, y, 2.937, .186)
    # The stair roof masks the south face of the drum. Hang the standard
    # off the side so its crest does not flicker against the tiles.
    pennon(k, x-.561, y, 2.237, .42, .79, -pi*.5)
    for i in range(8):
        a = tau*i/8
        u = i*tau/8+pi/4
        for t in (2.571, 2.686):
            k.beam((x+.486*cos(a), y+.486*sin(a), t), (x+.486*cos(u), y+.486*sin(u), t),
                   .044, .048, 'cut' if t < 2.6 else 'bronze')
        k.beam((x+.514*cos(a), y+.514*sin(a), 2.412),
               (x+.468*cos(a), y+.468*sin(a), 2.716), .051, .041, 'tar')
    k.box((x, y+.418, 1.064), (.419, .182, .654), 'sill')
    light(k, x, y+.506, .889, .232, .416, 'brick', 'smalt', (0.,1.))


def command(k):
    taper(k, -.012, .248, .021, 3.659, 3.317, .535, 'quarry', .11, .374)
    taper(k, -.012, .269, .523, 3.569, 3.23, .099, 'fossil', .044, .267)
    # Casemates in the battered side of the platform. The openings are
    # sight lines into the dark, not an unbroken belt of masonry.
    for side in (-1, 1):
        for j in range(5):
            start = len(k.verts)
            # Slender counterforts flare out to bear against the plinth.
            taper(k, .0, .042, .03, .29, .278, .528, 'sill', .057, .043)
            taper(k, .0, .027, .534, .245, .232, .081, 'chalk', .012)
            turn(k, start, side*1.76-.011, -.909+j*.587, side*pi*.5)
        for j in range(4):
            start = len(k.verts)
            k.box((0., .029, .328), (.212, .188, .124), 'shade')
            k.box((0., -.041, .399), (.276, .097, .042), 'brick')
            for dx in (-.067, .0, .067):
                k.beam((dx, -.074, .235), (dx, -.074, .395), .025, .022, 'iron')
            turn(k, start, side*1.785-.011, -.61+j*.586, side*pi*.5)
    # A double stair leads to the command court on the left; an exposed gun to the right.
    stairs(k, -.741, -1.93, .036, .892, .721, .581, 7, .099)
    taper(k, -.837, .813, .612, 1.547, 1.647, 1.021, 'brick', .028, .12)
    k.box((-.806, .874, 1.607), (1.596, 1.655, .176), 'chalk')
    for i in range(2):
        light(k, -1.617, .421+.597*i, .903, .261, .56, 'fossil', 'smalt', (-1.,0.))
    _walk(k, [-1.518, -.911, -.304], -.347, .62, 1.236, 1.651, .082, .174)
    k.door(-.829, .009, .617, .682, .824)
    for u in (-1.514, -.305):
        k.beam((u, -.364, 1.672), (u, .946, 1.672), .149, .147, 'tar')
    _hip(k, -.891, .527, 1.692, 1.846, 2.209, .637, axis='y')
    # The end of the gable catches two lines of rust-coloured bargeboards.
    for s in (-1, 1):
        k.beam((-.891+s*.914, -.581, 1.659), (-.891, -.049, 2.335), .062, .061, 'oxblood')
        k.beam((-.891+s*.819, -.607, 1.706), (-.891+s*.27, -.506, 1.805), .04, .044, 'bronze')
    k.beam((-1.731, -.557, 1.677), (-.068, -.557, 1.677), .127, .097, 'tar')
    crest(k, -.903, -.632, 1.667, .145)
    # Powder store with a curved, masonry firebreak tucked behind the gun.
    taper(k, .491, 1.023, .607, 1.186, 1.423, .922, 'lime', .052, .083)
    half_vault(k, .48, .977, 1.528, .637, 1.66, .43, tile='umber_tile', ribs=5)
    vault_face(k, .48, .201, 1.494, .594, .417, crest_size=.152)
    for i in range(3):
        x = .192+i*.292
        light(k, x, .312, .919, .164, .368, 'brick')
        light(k, x, 1.737, .919, .164, .368, 'brick', face=(0.,1.))
    # Observation tower, offset rather than centred on the axis of the court.
    beacon(k, -1.142, 1.216)
    for s in (-1, 1):
        k.box((1.442, 1.168+s*.393, .863), (.626, .237, .503), 'brick')
        k.box((1.442, 1.168+s*.393, 1.109), (.681, .291, .086), 'fossil')
    k.box((1.442, 1.168, .999), (.623, .954, .096), 'quarry')
    gun(k, 1.442, 1.168, 1.056, 1.189, .841, sleeve='bronze')
    # The forward carriage turns apart from the loading tackle.
    basilisk(k, .548, -.808, .622, .139)
    crane(k, 1.384, .227, .618)
    for u in (-1.497, -.111):
        k.box((u, -1.203, .758), (.269, .312, .423), 'quarry')
        k.box((u, -1.203, .973), (.307, .364, .066), 'chalk')
        pennon(k, u, -1.477, .886, .322, .577)
        lantern(k, u, -1.215, .995, .102, copper='bronze')
    # Recoil space under the muzzle, braced parapet on either side.
    for u in (.192, 1.247):
        taper(k, u, -1.201, .599, .556, .274, .325, 'brick', .056, .071)
        taper(k, u, -1.192, .917, .528, .258, .057, 'fossil', .016, .031)
        k.box((u, -1.307, .843), (.21, .065, .081), 'shade')
    for i in range(6):
        u, v = -1.461+(i%2)*.239, -.515-(i//2)*.212
        k.drum((u,v,.622), .082, .143, .106, 8, 'iron')
        k.dome((u,v,.728), .143, .134, 8, 'iron', 3)
