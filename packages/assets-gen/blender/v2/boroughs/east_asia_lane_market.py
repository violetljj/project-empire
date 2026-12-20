"""Xuanyao · the scale court. A compact shop, never the through-market."""
from math import sin

from east_asia_lane import balcony, fire_wall
from east_asia_roofs import badge, lamp, post, screen, tiles
from jade_lanes_joinery import upright


def _weigh_house(k):
    # The rear counter terminates the approach. A scale hangs over two ledgers
    # so that neither the raised pans nor the balance arm can block the way.
    k.box((0, 1.14, .625), (2.472, .177, 1.175), 'plaster')
    k.box((0, 1.035, .642), (1.16, .076, 1.133), 'tar')
    screen(k, 0, .99, .523, .856, .425, wood='oxblood')
    k.box((0, .635, .197), (.897, .489, .322), 'oxblood')
    k.box((0, .612, .368), (.947, .558, .064), 'cut')
    for i, mat in enumerate(('linen', 'indigo', 'felt')):
        k.box((.251-.017*i, .512, .416+.031*i), (.273, .194, .032), mat)
    k.box((0, .514, 1.149), (1.357, .168, .103), 'oxblood')
    k.beam((-.192, .477, 1.15), (-.192, .477, .864), .02, .019, 'oak')
    k.beam((-.404, .477, .848), (.02, .477, .889), .027, .033, 'bronze')
    for x, z in ((-.375, .85), (-.008, .885)):
        for sign in (-1, 1):
            k.beam((x, .477, z), (x+sign*.088, .477, z-.288), .011, .011, 'gold')
        upright(k, x, .477, [(z-.331, .039, 'bronze'), (z-.288, .103, 'gold'),
                                (z-.281, .097, 'gold'), (z-.313, .04, 'bronze')], 8)
    tiles(k, (0, .816, 1.22), 1.55, 1.143, .438, .088, 'jade', detail=0)
    for i in range(6):
        k.box((0, -1.243+i*.28, .044), (.772, .261, .021), ('quarry', 'stone', 'lime')[i % 3])


def _porcelain(k):
    # A recessed two-level counter rather than an opaque stall front.
    for y, h in ((-1.188, .284), (-.819, .483)):
        k.box((-.918, y, h-.028), (.779, .359, .056), 'cut')
        for x in (-1.21, -.621):
            k.box((x, y, (h-.008)*.5), (.053, .273, h-.048), 'oak')
    for x, y, z, r, h, mat in [(-1.158, -1.174, .284, .094, .207, 'jade'),
                          (-.946, -1.226, .284, .117, .269, 'porcelain'),
                          (-.728, -1.156, .284, .085, .156, 'jade'),
                          (-1.074, -.814, .483, .127, .306, 'porcelain'),
                          (-.739, -.816, .483, .109, .238, 'indigo')]:
        k.pot(x, y, z, r, h, mat)
    k.box((-1.369, -.248, .093), (.191, .783, .126), 'sill')
    for y, r, h, mat in ((-.518, .093, .276, 'clay'), (-.295, .101, .205, 'jade'), (-.057, .098, .362, 'clay')):
        k.pot(-1.373, y, .156, r, h, mat)


def _silk(k):
    # A pair of lengths unroll across the sill; the next dye lot hangs in the shade.
    k.box((.926, -.973, .206), (.744, .488, .327), 'oak')
    k.box((.926, -.985, .387), (.799, .537, .046), 'cut')
    k.box((.927, -.616, .914), (.829, .072, .059), 'cut')
    for i, mat in enumerate(('indigo', 'linen', 'madder', 'honey')):
        x = .651+i*.185
        for j in range(4):
            def fold(s, v):
                t = j/4+s
                a = .023*sin(6.4*t+v*.41)
                return x+.182*(t-.5), -.65-a-.052*v, .941-(.465-.057*(i%2))*v
            k.sheet([fold(0., 0.), fold(0., 1.), fold(.25, 1.), fold(.25, 0.)], mat)
    for x, z, mat in ((.745, .107, 'indigo'), (1.09, .191, 'wine')):
        for j in range(4):
            def point(v, h):
                return (x+.076*(j+v-2), h[0]-.021*sin(1.64*(j+v)), h[1])
            path = [(-.847, .416), (-1.253, .422), (-1.302, .365), (-1.361, z+.046), (-1.362, z)]
            for n, (a, b) in enumerate(zip(path, path[1:])):
                k.sheet([point(0, a), point(0, b), point(1, b), point(1, a)], 'honey' if n == 3 else mat)


def market(k):
    _weigh_house(k)
    # The high portico and the low awning face one another across a court
    # open to the sky. No crossing bridge, gatehouse or third tower.
    for side in (-1, 1):
        x = side*.886
        if side < 0:
            k.box((-1.253, .342, .604), (.108, 1.789, 1.139), 'snow')
            k.box((-1.253, .342, .148), (.155, 1.85, .238), 'sill')
            screen(k, -1.31, .611, .471, .738, .497, side=-1)
        else:
            fire_wall(k, 1.234, .455, 1.861, 1.167, .655, 1)
        k.box((x, .127, .608), (.773, .107, 1.121), 'shade')
        screen(k, x, .069, .53, .58, .383)
        for u in (.463, 1.253):
            for y in (-.422, 1.179):
                if side > 0 and u > 1.:
                    continue
                post(k, side*u, y, .032, 1.216, .105)
            k.box((side*u, .382, 1.16), (.095, 1.822, .092), 'oak')
            k.beam((side*u, -.423, .844), (side*u, -.817, 1.014), .047, .039, 'oxblood')
            k.box((side*u, -1.221, .469), (.062, .067, .871), 'oak')
        k.box((x, -.476, 1.141), (.963, .139, .146), 'oxblood')
        k.box((x, -1.21, .915), (.951, .054, .061), 'cut')
        for i in range(3):
            cloth = ('reed', 'honey', 'reed') if side < 0 else ('bluecloth', 'linen', 'bluecloth')
            k.cloth((x+.29*(i-1), -.868, 1.165), .29, .817, .197, .034, cloth[i], 'linen')
        lamp(k, side*.544, -1.25, .915, .327)
    balcony(k, -.846, .015, 1.469, 2.257, .835, 1.064, (-.868, .329, 1.183, 2.063, 1.221))
    tiles(k, (-.846, .043, 2.257), 1.164, 1.622, .429, .122,
          'coal', detail=1, axis='y', gilt=True)
    badge(k, -.798, -.579, 2.167, .353, .492)
    tiles(k, (.855, .403, 1.229), .918, 1.924, .492, .082, 'coal', hip=.085)
    _porcelain(k)
    _silk(k)
