"""Tools at the hot end of a smith's work line. Kilns and flues live in smith_forges."""
from math import cos, pi, sin, tau


def turn(k, x, y, levels, n=8):
    """A turned profile, given as height, apothem and colour below the joint.
    Return inside the lip to make a hollow vessel with an actual inner wall.
    """
    prev = None
    for z, r, mat in levels:
        ring = [(x+r*cos((i+.5)*tau/n)/cos(pi/n), y+r*sin((i+.5)*tau/n)/cos(pi/n), z)
                for i in range(n)]
        if prev:
            k.join(prev, ring, mat)
        else:
            k.panel(ring[::-1], mat)
        prev = ring
    k.panel(prev, levels[-1][2])


def anvil(k, x, y, *, block=False, work=True):
    """Oak chopping block, stake anvil and horn. The top remains open for a trip hammer."""
    start = len(k.verts)
    turn(k, x, y, [(.023, .19, 'tar'), (.083, .188, 'oak'), (.122, .193, 'iron'),
                   (.283, .164, 'oak'), (.312, .169, 'iron'), (.328, .166, 'cut')], 9)
    if block:
        k.drum((x, y, .315), .213, .191, .192, 7, 'iron')
        k.drum((x, y, .501), .184, .167, .026, 7, 'sill')
    else:
        # At playing size the concave waist, projecting heel and rounded horn
        # are what distinguish the anvil from another little pile of bars.
        outline = [(-.194, .32), (.181, .32), (.147, .359), (.081, .388),
                   (.105, .437), (.208, .46), (.208, .526), (-.163, .526),
                   (-.163, .458), (-.092, .414), (-.109, .369), (-.193, .351)]
        k.extrude([(x+u, y+.078, z) for u, z in outline], (0., -.156, 0.), 'iron')
        k.box((x+.024, y, .518), (.387, .172, .026), 'smoke')
        root = [(x-.14, y+.073*cos(i*tau/7), .477+.05*sin(i*tau/7)) for i in range(7)]
        for i, pt in enumerate(root):
            k.panel([pt, root[i-1], (x-.365, y, .509)], 'iron')
    for s in (-1, 1):
        k.beam((x+.082*s, y-.126, .316), (x+.089*s, y-.071, .368),
               .039, .033, 'iron')
        k.drum((x+.082*s, y-.123, .304), .022, .022, .032, 6, 'gold')
    if work:
        k.beam((x-.091, y+.108, .534), (x+.093, y-.186, .544), .058, .021, 'spice')
        k.beam((x+.083, y-.173, .544), (x+.152, y-.273, .514), .054, .025, 'iron')
        k.beam((x+.107, y-.014, .571), (x-.177, y-.247, .36), .032, .039, 'cut')
        k.beam((x+.022, y+.062, .599), (x+.18, y-.098, .599), .091, .117, 'iron', True)
        k.beam((x+.169, y-.089, .599), (x+.199, y-.119, .599), .082, .103, 'smoke', True)
        # Wider than scale through the waist. Keep the outline, the orange bar
        # and the two highlights on the clamps distinct at normal game zoom.
        k.verts[start:] = [(x+(u-x)*1.158, y+(v-y)*1.115, z*1.148)
                           for u, v, z in k.verts[start:]]


def bath(k, x, y, r=.211, stone=False):
    """Water just below the top hoop; an angled pair of tongs rests across the rim."""
    wood, band = ('sill', 'chalk') if stone else ('oak', 'iron')
    turn(k, x, y, [(.024, r*.9, wood), (.09, r*.94, wood), (.124, r*.955, band),
                   (.276, r, wood), (.311, r, band), (.316, r*.84, 'quarry' if stone else 'cut'),
                   (.275, r*.84, 'shade'), (.27, r*.82, 'turquoise')], 10)
    for i in range(2):
        k.beam((x-.106, y+.039+.05*i, .271), (x-.034+.031*i, y+.061+.05*i, .271),
               .013, .003, 'porcelain')
    for s in (-1, 1):
        k.beam((x-.065*s, y-.135, .249), (x+.042*s+.092, y+r+.145, .354),
               .021, .022, 'iron')
    if not stone:
        for i in range(10):
            a = i*tau/10+pi/10
            k.beam((x+(r*.94+.007)*cos(a), y+(r*.94+.007)*sin(a), .114),
                   (x+(r+.007)*cos(a), y+(r+.007)*sin(a), .287), .011, .015, 'tar')


def billets(k, x, y, width=.65, iron='iron'):
    """Two bearers, then a pyramid of strapped flat stock; the ends face the street."""
    for s in (-1, 1):
        k.box((x+s*width*.33, y, .081), (.077, .333, .118), 'oak')
    for i in range(3):
        for j in range(3-i):
            cy = y+.096*(j-1+i*.5)
            k.box((x+.022*sin(7*i-j), cy, .176+.081*i),
                  (width-.028*(i+j), .088, .082), iron if i+j != 1 else 'smoke')
    for s in (-1, 1):
        k.box((x+s*width*.239, y, .239), (.037, .281, .286), 'tar')


def chest(k, x, y, w, d, h, base=.026):
    """An iron-bound tool chest. Mortise the battens inside the ends."""
    k.box((x, y, base+h*.459), (w, d, h*.918), 'oak')
    k.box((x, y, base+h*.929), (w+.02, d+.019, h*.142), 'cut')
    for s in (-1, 1):
        k.box((x+s*.347*w, y, base+.502*h), (.037, d+.023, h+.013), 'iron')
    k.box((x, y-d*.51, base+h*.771), (.065, .032, .088), 'gold')


def fuel(k, x, y):
    """Charcoal, banked high on the outer side of a stave basket."""
    turn(k, x, y, [(.023, .126, 'oak'), (.218, .185, 'cut'), (.25, .191, 'tar'),
                   (.257, .168, 'oak'), (.228, .16, 'shade')])
    for i in range(7):
        a = i*tau/6.
        r, z = (.108, .226) if i < 6 else (0, .259)
        k.drum((x+r*cos(a), y+r*sin(a), z), .077, .032, .077+.027*sin(i*2.), 4,
               'iron' if i % 3 == 1 else 'shade')


def rack(k, x, y, style, w=.74, lift=0):
    """Bowed sabres, hafted axes or socketed spears cooling on the fence."""
    first = len(k.verts)
    for s in (-1, 1):
        u = x+s*w*.49
        k.box((u, y, .386), (.071, .098, .72), 'oak')
        k.box((u, y, .077), (.084, .27, .095), 'tar')
    k.box((x, y-.073, .061), (w*.949, .179, .07), 'tar')
    k.box((x, y-.059, .197), (w, .082, .076), 'oak')
    k.box((x, y-.035, .579), (w, .082, .069), 'cut')
    for i in (-1, 0, 1):
        u = x+i*w*.274
        t = .73+.055*(i+1)
        a = (u, y-.122, .045)
        b = (u+.047, y-.066, t)
        if style in ('nordic_viking', 'meso_sun'):
            k.beam(a, b, .036, .036, 'oak')
            if style == 'nordic_viking':
                k.extrude([(u+p, y-.049, t+q) for p, q in
                           [(-.111, -.167), (.091, -.081), (.063, -.015), (-.093, -.026)]],
                          (0., -.05, 0.), 'iron')
                k.beam((u-.111, y-.074, t-.164), (u-.093, y-.074, t-.026), .018, .056, 'smoke')
            else:
                k.beam((u+.047, y-.066, t-.082), b, .05, .052, 'gold')
                k.extrude([(u+.047+p, y-.051, t+q) for p, q in
                           [(0, -.04), (.077, .064), (0, .224), (-.077, .064)]],
                          (0., -.027, 0.), 'iron')
        else:
            k.beam(a, (u+.014, y-.103, .253), .053, .047, 'tar')
            k.box((u+.011, y-.107, .247), (.157, .072, .032), 'gold')
            k.extrude([(u+p, y-.082+q*.036, q) for p, q in
                       [(-.029, .252), (.041, .25), (.064, t-.115), (-.016, t), (-.009, t-.18)]],
                      (0., -.038, 0.), 'smoke')
            k.beam((u+.039, y-.109, .254), (u+.06, y-.09, t-.116), .018, .029, 'porcelain')
    if lift:
        k.verts[first:] = [(u, v, z+lift) for u, v, z in k.verts[first:]]


def wheel(k, x, y, z, r, rim='iron', bronze=False):
    """Vertical tire shrunk onto a spoked wheel; the axle points along Y."""
    def ring(factor, u):
        return [(x+factor*r*cos(i*tau/16), y-u, z+factor*r*sin(i*tau/16)) for i in range(16)]
    a, b, c, d = ring(1, -.051), ring(1, .051), ring(.834, .051), ring(.834, -.051)
    k.join(a, b, rim)
    k.join(b, c, 'gold' if bronze else 'cut')
    k.join(c, d, 'oak')
    k.join(d, a, 'tar')
    for i in range(4):
        dx, dz = .916*r*cos(i*pi/4+.12), .916*r*sin(i*pi/4+.12)
        k.beam((x-dx, y, z-dz), (x+dx, y, z+dz), .059, .063, 'oak' if not bronze else 'iron')
    k.beam((x, y+.117, z), (x, y-.108, z), .145, .145, 'iron', True)
    k.beam((x, y-.086, z), (x, y-.137, z), .094, .094, 'gold', True)
