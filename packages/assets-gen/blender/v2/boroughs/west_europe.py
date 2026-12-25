"""St. Erle's corn exchange. A whole mill town reduced to the depth of one arch.

The bell is the one part of the building that can be heard from the far side
of the river. The blackened step, not a through arch, faces the cart.
"""
from math import cos, pi, sin


def dressed_stone(k):
    # Walk-in bays: close behind the traders, no fake tunnel through a collision box.
    k.box((0, .86, .704), (2.62, .64, 1.344), 'stone')
    k.box((0, .52, .64), (2.19, .13, 1.21), 'shade')
    k.box((0, -.016, 1.36), (2.70, 2.38, .129), 'stone')
    k.box((0, -.053, 1.43), (2.78, 2.45, .073), 'sill')
    for side in (-1, 1):
        x = side*1.171
        k.box((x, 0, .698), (.319, 2.34, 1.325), 'stone')
        k.box((x*1.017, .01, .116), (.37, 2.42, .164), 'sill')
        for y in (-1.038, 1.065, .362):
            for h, w, d, z, m in ((.26, .381, .427, .032, 'quarry'), (.09, .398, .452, .292, 'sill'),
                                  (.38, .327, .366, .379, 'stone'), (.088, .36, .402, .758, 'quarry')):
                k.box((x*1.026, y, z+h/2), (w, d, h), m)
            # Stone corbels stand proud of the side walls.
            k.box((x*1.075, y, 1.072), (.212, .302, .443), 'quarry')
            k.box((x*1.092, y, 1.276), (.224, .364, .101), 'chalk')
        # Deep side lights, set into the stone reveals.
        for y in ((-.353, .795) if side < 0 else (.01,)):
            start = len(k.verts)
            k.box((0, 0, .626), (.219, .040, .558), 'sill')
            k.window(0, -.018, .406, .165, .39, 'tar')
            k.arch((0, -.013, .792), .103, .048, .073, 'quarry', n=5)
            for i in range(start, len(k.verts)):
                u, v, z = k.verts[i]
                k.verts[i] = side*(1.336-v), y+u*side, z

    k.arch((0, -.513, .553), 1.016, .118, 1.265, 'sill', n=15, rise=.613)
    # Alternating voussoirs: keep the lower arris readable even when the sun is behind us.
    def point(i, gap, offset, y):
        a = pi*(i+gap)/15.
        return (1.002+offset)*cos(a), y, .553+(.59+offset)*sin(a)
    for i in range(15):
        extra = .044 if i == 7 else 0.
        d = -.968 + .008*(i % 3)
        k.extrude([point(i, .018, -extra, d), point(i, .018, .148, d),
                   point(i+1, -.018, .148, d), point(i+1, -.018, -extra, d)],
                  (0., -.252-extra, 0), ('quarry', 'chalk', 'quarry', 'fossil', 'quarry')[i % 5])
        a, b = point(i, 0, .117, -.13), point(i+1, 0, .117, -.13)
        k.extrude([a, (a[0], a[1], 1.32), (b[0], b[1], 1.32), b],
                  (0, -1.011, 0), 'stone')
    for i in range(10):
        rough = .012*cos(i*2.38)
        k.box((-1.206+.268*i, -1.186, 1.507+rough), (.259, .16, .130+rough), 'quarry' if i%3 else 'chalk')
    # Ballast stones, flowers self-seeded along the drain.
    for x in (-.911, -.733, .051, .227, .915):
        k.shrub(x, -1.166, 1.51, .13+.021*sin(x*67), 'straw')
    for x, z in ((-.816, 1.403), (-.933, 1.30), (.38, 1.427)):
        k.shrub(x, -1.273, z, .105, None)


    # Interrupted parapet turning back along the footway, ivy on the wet side.
    for i in range(5):
        k.box((-1.297, -.922+i*.227, 1.506+.013*sin(i*3.28)), (.166, .213, .158), 'quarry')
    for i in range(22):
        y = -.832+i*.016+.069*sin(i*3.72)
        z = 1.595-i*.041+.037*sin(i*2.14)
        r = .118-.0021*i
        x = -1.393-.024*sin(i*1.12)
        k.sheet([(x, y-r, z), (x-.057, y, z-r*1.35), (x, y+r, z), (x, y, z+.052)],
                ['leaf', 'sage', 'turf', 'leaf'][i%4])
    k.box((-.882, -.734, 1.553), (.466, .363, .182), 'oak')
    for x in (-1.02, -.739):
        k.box((x, -.736, 1.56), (.039, .386, .196), 'cut')
    # Two low bunches under the terrace awning. The old tall spray
    # reached through the sagging centre of the cloth.
    for x in (-.989, -.808):
        k.shrub(x, -.706, 1.622, .102, 'herb')


def tithe_loft(k):
    # Weathered gabled counting house. The timber bents visibly take the load.
    k.box((0., .37, 1.715), (2.512, 1.17, .52), 'plaster')
    for x in (-1.226, -.526, .247, 1.225):
        for y in (-.225, .975):
            k.box((x, y, 1.717), (.063, .086, .491), 'tar')
    for z in (1.51, 1.943):
        k.box((0, .366, z), (2.634, 1.261, .074), 'oak')
    for i, x in enumerate((-.854, -.132, .67)):
        k.window(x+.056, -.238, 1.605, .242, .274, 'oak')
        k.beam((x-.271, -.246, 1.511), (x-.124, -.246, 1.93), .045, .055, 'tar')
        if i != 2:
            k.box((x, -.312, 1.623), (.385, .148, .111), 'cut')
            k.shrub(x+.103, -.317, 1.647, .14, 'herb')
    for side in (-1, 1):
        x = side*1.257
        k.sheet([(x, -.21, 1.98), (x, .96, 1.98), (x, .38, 2.459)], 'plaster')
        # Stop the tie inside the bowed pitch at both ends of the wall.
        k.box((x, .38, 2.012), (.08, 1.048, .058), 'tar')
        k.box((x, .36, 2.186), (.08, .059, .522), 'oak')
        for u in (-1, 1):
            k.beam((x, .37+.49*u, 1.982), (x, .37, 2.46), .07, .051, 'oak')
            k.box((x+side*.022, .36+.212*u, 1.72), (.021, .183, .24), 'shade')
            k.box((x+side*.04, .36+.212*u, 1.723), (.025, .021, .25), 'cut')
            k.box((x+side*.04, .36+.212*u, 1.723), (.027, .25, .02), 'cut')
    # Not an extruded prism. The old ridge has sagged between the masonry gables.
    def p(i, v):
        u = i*.25-1
        y = abs(v)
        sway = .087*u*u+.046*cos(4.71*u+.4)+.055*u
        return (1.387*u, .38+.833*v, 2.475+sway-.498*y-.325*y*(1-y))

    for i in range(8):
        k.beam(p(i, 0), p(i+1, 0), .084, .068, 'cut', bevel=True)
        for side in (-1, 1):
            k.beam(p(i, side), p(i+1, side), .06, .075, 'oak')
            for j in range(3):
                u, v = j/3*side, (j+1)/3*side
                face = [p(i, u), p(i+1, u), p(i+1, v), p(i, v)]
                face = face if side > 0 else face[::-1]
                k.panel(face, 'umber_tile')
                k.panel(face[::-1], 'tar')
                if i == 0 or i == 7:
                    end = 0 if i == 0 else 8
                    k.beam(p(end, u), p(end, v), .058, .06, 'cut')
    # A lead skirt turns up around the chimney over the weather side.
    for dx in (-.121,.121):
        u=4.+4.*(-.737+dx)/1.387
        k.beam(p(u,.027),p(u,.369),.064,.048,'tar')
    # A single soot-lined flue, not a featureless post through the ridge.
    k.box((-.737, .548, 2.527), (.197, .204, .408), 'stone')
    k.box((-.737, .548, 2.73), (.242, .24, .059), 'quarry')
    k.box((-.737, .548, 2.763), (.146, .141, .013), 'shade')


def market_bell(k):
    x, y = .739, -.918
    for s in (-1, 1):
        for t in (-1, 1):
            u, v = x+s*.303, y+t*.285
            k.box((u, v, 1.975), (.065, .068, 1.06), 'tar')
            k.box((u, v, 1.571), (.09, .10, .19), 'oak')
            k.box((u, v, 1.491), (.141, .151, .069), 'sill')
            k.beam((u, v, 2.211), (x+s*.128, v, 2.434), .044, .039, 'cut')
            k.beam((u, v, 2.237), (u, y+t*.104, 2.434), .048, .038, 'oak')
            k.beam((u, v, 2.418), (x, v, 2.774), .059, .057, 'oak')
        k.box((x, y+s*.291, 2.442), (.742, .069, .078), 'cut')
    k.box((x, y, 2.394), (.637, .058, .073), 'tar')
    k.drum((x, y, 2.049), .038, .023, .353, 6, 'iron')
    for z, lo, hi, h in ((1.883, .149, .152, .033), (1.916, .152, .094, .079),
                         (1.995, .094, .076, .097), (2.092, .076, .035, .042)):
        k.drum((x, y, z-.109), lo*1.33, hi*1.33, h, 9, 'gold')
    k.drum((x, y, 1.714), .038, .028, .115, 5, 'iron')
    k.roof((x, y, 2.425), .837, .764, .379, 'slate', trim='tar', sweep=.079, axis='y')
    k.drum((x, y-.356, 2.808), .048, 0., .137, 6, 'gold')
    k.box((x+.368, y, 1.796), (.023, .309, .425), 'team')
    k.box((x+.368, y, 1.62), (.032, .311, .036), 'gold')
    k.box((x+.36, y, 2.007), (.048, .465, .039), 'cut')
    k.box((-.762, -1.286, 1.544), (.295, .052, .051), 'oak')
    k.box((-.762, -1.297, 1.351), (.212, .022, .386), 'team')


def factors(k):
    # The three vendors rent a single running rail. All stripe seams
    # share endpoints, including the scallops along the stitched edge.
    from guild_canvas import canvas
    canvas(k,0,1.918,-.151,-1.294,1.161,.836,13)
    k.box((0,-.151,1.148),(1.951,.08,.073),'oak')
    k.box((0,-1.268,.823),(1.957,.049,.051),'cut')
    for x in (-.938,.938):
        k.beam((x,-1.081,.614),(x,-1.273,.831),.049,.047,'oak')
    # Shade the open terrace beside the small bell with a second
    # awning. It ends on two carved return posts, not in the flowers.
    canvas(k,-.491,1.49,-.228,-1.069,1.939,1.774,9)
    for x in (-1.188,.207):
        k.box((x,-1.036,1.622),(.067,.066,.23),'tar')
        k.beam((x,-1.032,1.579),(x,-.725,1.775),.046,.043,'oak')
        k.box((x,-1.039,1.711),(.086,.083,.081),'cut')
    k.box((-.491,-1.059,1.754),(1.518,.064,.059),'oak')
    # Canvas runs into a folded valance nailed under the timber plate.
    k.box((-.491,-.275,1.948),(1.517,.075,.071),'tar')
    for x in (-.955, -.318, .318, .955):
        k.box((x, -1.086, .428), (.038, .039, .778), 'oak')
        k.beam((x, -1.089, .677), (x, -.748, .884), .041, .038, 'cut')
    k.door(0, .419, .047, .485, .826)
    for x in (-.646, .669):
        k.crate(x, -.323, .048, .48, .453, .262)
        k.box((x, -.646, .311), (.551, .837, .058), 'cut')
        k.box((x, -.954, .177), (.534, .144, .273), 'oak')
        for t in (-.12, .14):
            k.pot(x+t, -.853+.7*t, .338, .109, .183, 'chalk' if t < 0 else 'clay')
    for i, x in enumerate((-.858, -.544, .781, .482)):
        y = -1.208+.036*sin(i*2.19)
        k.drum((x, y, .043), .117, .134, .204, 6, 'oak')
        k.drum((x, y, .22), .141, .142, .032, 6, 'cut')
        if x < 0:
            k.dome((x, y, .247), .128, .09, 7, 'straw', rings=2)
        else:
            for u in range(5):
                a = u*2.39
                k.beam((x, y, .264), (x+.094*cos(a), y+.103*sin(a), .449+.07*sin(a)), .052, .061, 'straw')
            k.drum((x, y, .25), .062, .054, .066, 7, 'honey')


def build(k, role, variant):
    assert role == 'market' and not variant
    dressed_stone(k)
    tithe_loft(k)
    market_bell(k)
    factors(k)
