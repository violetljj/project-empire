"""Charter lands: rope and treadwheels. Guild: pinions, rails and a tooth parapet.

Each saw uses its own cut platform rather than a wall hanging representing
the tool. The shadow below the blade is as important as the silver edge.
"""
from math import sin, cos, pi

from works import wheel, winch, boulder, logs, planks, spindle
from ironforge_guild_works import lamp, pennant, tub


def saw(k, x, y, z, width):
    k.box((x, y, z), (width, .018, .092), 'iron')
    for j in range(16):
        u = x-width*.5 + width*j/16
        v = u + width*.061
        k.sheet([(u, y, z-.044), (u+.006, y, z-.077), (v, y, z-.044)], 'quarry')
    for s in (-1, 1):
        k.box((x+s*width*.49, y, z+.028), (.052, .065, .278), 'cut')
        k.box((x+s*width*.49, y, z+.076), (.058, .073, .034), 'iron')
    k.box((x, y, z+.145), (width+.094, .065, .067), 'oak')


def post(k, x, y, z):
    k.box((x, y, z*.5), (.093, .105, z), 'oak')
    k.box((x, y, .135), (.184, .191, .205), 'stone')
    k.box((x, y, .242), (.217, .217, .049), 'quarry')
    for u in (.292, z-.14):
        k.box((x, y, u), (.106, .119, .051), 'iron')


def stand(k, x, y, z, w, d):
    for s in [-1, 1]:
        v = y+s*d*.42
        for side in [-1, 1]:
            k.beam((x+side*w*.46, v, .042), (x+side*w*.29, v, z), .063, .068, 'tar')
        k.box((x, v, z-.04), (w, .075, .08), 'oak')
    for j in [-1, 0, 1]:
        k.box((x+w*j/3, y, z), (w*.321, d, .056), 'cut' if j else 'oak')


def dais(k, x, y, w, d):
    k.box((x, y, .135), (w, d, .194), 'stone')
    for i in range(4):
        k.box((x+(i-1.5)*w*.25, y, .27-.003*(i%2)), (w*.242, d+.021, .11),
              ['quarry', 'lime', 'sill', 'quarry'][i])


def sawpit(k):
    # Open, triangulated timber frame. The treadwheel faces the street.
    for y in [-.217, .69]:
        for s in [-1, 1]:
            x = -.14+s*.632
            post(k, x, y, 1.283)
            k.beam((x, y, .92), (x-.25*s, y, 1.215), .051, .066, 'cut')
            k.beam((x+.081*s, y, 1.23), (-.14, y, 1.779), .085, .09, 'oak')
        k.box((-.14, y, 1.26), (1.483, .107, .094), 'cut')
        k.box((-.14, y, 1.51), (.094, .107, .51), 'oak')
    k.roof((-.14, .241, 1.21), 1.612, 1.37, .62, 'moss_tile', 'oak', axis='y')
    for s in [-1, 1]:
        for i in range(7):
            x = -.14+s*(.063+i*.092)
            h = 1.71-.79*abs(x+.14)
            k.box((x, .686, h*.5+.066), (.089, .046, h-.095), 'tar' if i%3 else 'oak')
        k.beam((-.14+s*.783, -.394, 1.234), (-.14, -.394, 1.852), .063, .067, 'cut')
    k.box((-.075, .262, .73), (1.33, .086, .102), 'tar')
    wheel(k, (-.085, .114, .764), .461, .148, 16)
    spindle(k, (-.085, .095, .764), .067, .51, 'tar', 'y', 'cut')
    k.box((-.401, -.55, .069), (.75, .785, .083), 'sill')
    k.box((-.401, -.55, .115), (.5, .72, .014), 'shade')
    for s in [-1, 1]:
        k.box((-.401+.276*s, -.55, .166), (.107, .809, .095), 'oak')
    logs(k, (-.39, -.423, .195), .758, .115, 1, 'y')
    saw(k, -.394, -.465, .413, .72)
    k.beam((-.06, -.465, .536), (-.225, -.092, .72), .028, .033, 'iron')
    planks(k, (.495, -.737, .05), .781, .323, 4)
    logs(k, (.791, .27, .038), 1.24, .079, 2, 'y')
    pennant(k, -.768, -.398, 1.14, .249, .34)
    lamp(k, .50, -.463, 1.19)
    k.shrub(-.824, -.726, .044, .126, 'herb')
    k.shrub(.859, -.498, .051, .101, 'blossom')


def split(k):
    # A plank-drying loft on just two masonry knees. Lower skew cover to
    # the left; open hoist on the right fed directly by an outside ladder.
    for x in [-.729, .164]:
        for y in [-.25, .552]:
            post(k, x, y, 1.39)
            k.beam((x, y, .63), (x, .122, .911), .066, .052, 'oak')
    for i in range(6):
        k.box((-.279, .188+(i-2.5)*.19, .925), (1.232, .184, .066), 'cut' if i%2 else 'oak')
    for y in [-.26, .55]:
        k.box((-.28, y, .843), (1.286, .084, .12), 'tar')
    planks(k, (-.445, .21, .961), .827, .32, 6)
    k.roof((-.282, .169, 1.364), 1.32, 1.376, .46, 'umber_tile', 'cut', hip=.18)
    k.cloth((-.275, -.559, .85), 1.238, .548, .153, .052, 'linen', 'madder')
    stand(k, -.29, -.469, .289, 1.04, .485)
    saw(k, -.301, -.632, .391, .749)
    for s in [-1, 1]:
        x = .631+s*.091
        k.beam((x, .07, .041), (x, .754, 1.453), .046, .053, 'oak')
        k.beam((x, .267, 1.45), (x, .754, 1.453), .075, .078, 'cut')
    k.beam((.631, .704, .042), (.631, .704, 1.491), .105, .108, 'tar')
    spindle(k, (.631, .267, 1.421), .122, .162, 'oak', 'x')
    for sign in [-1, 1]:
        k.beam((.627, .233, 1.397), (.67+sign*.172, .24, .514), .019, .021, 'straw')
    k.crate(.673, .24, .253, .341, .29, .265)
    for x in [.331, .534]:
        k.beam((x, -.781, .044), (x, -.315, 1.059), .037, .042, 'oak')
    for i in range(6):
        k.box((.434, -.754+i*.084, .136+i*.159), (.238, .046, .041), 'cut')
    pennant(k, -.664, -.517, 1.387, .251, .35)
    logs(k, (-.145, .825, .05), 1.24, .075, 2)
    k.shrub(.794, -.47, .039, .14, 'rose')


def quarry(k):
    dais(k, .229, .295, 1.337, 1.16)
    for s in [-1, 1]:
        x = .203+s*.518
        for z in range(5):
            k.box((x, .308, .404+z*.148), (.213, .86, .144), ['stone','lime','quarry'][z%3])
        k.beam((x, -.3, .055), (x, -.092, .916), .211, .231, 'stone')
        k.box((x, .307, 1.064), (.31, .902, .145), 'chalk')
    k.arch((.203, .308, 1.107), .426, .144, .848, 'lime', n=13)
    k.arch((.203, .308, 1.107), .561, .048, .89, 'sill', n=13)
    wheel(k, (.203, .105, .881), .532, .35, 16, 'tar', 'cut')
    for i in range(16):
        a, b = cos(i*pi/8), sin(i*pi/8)
        k.box((.203+.52*a, .105, .881+.52*b), (.064, .37, .058), 'oak')
    k.box((.197, -.117, .885), (1.186, .102, .074), 'tar')
    k.beam((-.585, -.653, .05), (-.587, -.334, 1.724), .136, .131, 'oak')
    k.beam((-.63, .151, 1.247), (-.63, -.689, 1.718), .063, .075, 'cut')
    k.beam((-.629, .412, 1.74), (-.629, -.826, 1.74), .147, .127, 'oak')
    k.beam((-.318, .32, 1.282), (-.623, .39, 1.746), .086, .103, 'tar')
    winch(k, (-.628, -.738, 1.704), .074, .227)
    for sign in [-1, 1]:
        k.beam((-.628, -.738, 1.672), (-.628+sign*.146, -.748, .538), .022, .02, 'iron')
    tub(k, -.628, -.749, .155, .309, 'quarry')
    for i in range(3):
        k.box((.285, -.833+i*.194, .092+i*.068), (.526, .213, .116), 'quarry')
    for x, y, r in [(.786,-.686,.174), (.586,-.63,.097), (-.817,.548,.151), (-.667,.638,.112)]:
        boulder(k, (x, y, .041), r, 'sill')
    pennant(k, .726, -.248, 1.186, .273, .38)
    k.shrub(.797, -.419, .048, .101, 'blossom')
    k.shrub(-.722, .176, .047, .156, 'herb')

def tooth_gable(k, y):
    # Asymmetric stone backing for the falling roof. One oversize
    # clock tooth remains visible above the open saw frame.
    for i in range(6):
        x, h = -.583+.255*i, 1.251+.143*i
        k.box((x, y, h*.5+.015), (.257, .235, h-.035), 'brick')
        k.box((x, y, h), (.285, .286, .077), 'sill')
        if i in (0, 3, 5):
            k.box((x, y-.129, .345), (.158, .093, .581), 'sill')


def gear_house(k):
    tooth_gable(k, .661)
    for x in [-.607, .733]:
        h = 1.275+.5*(x+.62)
        post(k, x, -.318, h-.248)
        k.beam((x, -.416, h-.265), (x, .717, h-.265), .131, .109, 'tar')
        k.beam((x, -.32, h-.438), (x, .218, h-.244), .063, .064, 'cut')
    for y in (-.414, .544):
        k.beam((-.847, y, .987), (.883, y, 1.864), .099, .091, 'cut')
    # Deep shadow between the boards and the header.
    p = [(-.864, -.487, 1.043), (.896, -.487, 1.932), (.896, .54, 1.932), (-.864, .54, 1.043)]
    k.panel(p, 'coal')
    k.panel(p[::-1], 'tar')
    for i in range(5):
        y = -.496+.264*i
        k.beam((-.855, y, 1.058), (.91, y, 1.952), .036, .051, 'iron')
    for i in (-1, 1):
        k.beam((.087+i*.687, -.354, .394), (.019, -.354, .943), .089, .061, 'oak')
    k.box((.054, .04, .285), (1.573, .162, .432), 'brick')
    k.box((.044, -.301, .894), (1.458, .091, .094), 'tar')
    wheel(k, (.215, -.483, .924), .458, .105, 18, 'oak', 'cut', teeth=True)
    wheel(k, (-.419, -.496, .571), .216, .085, 10, 'iron', 'honey', teeth=True)
    wheel(k, (-.683, .046, .602), .399, .124, 14, 'oak', 'cut', axis='x')
    spindle(k, (.215, -.492, .924), .079, .21, 'iron', 'y', 'honey')
    k.cloth((-.472, -.691, 1.039), .742, .465, .115, .031, 'honey', 'felt')
    stand(k, .224, -.787, .28, .973, .343)
    saw(k, .223, -.818, .427, .716)
    logs(k, (-.623, -.771, .045), .465, .07, 2)
    planks(k, (.837, .138, .047), .714, .175, 6, 'y')
    lamp(k, -.64, -.689, .891)
    pennant(k, .749, -.457, 1.768, .264, .388)
    k.shrub(-.848, .641, .039, .128, 'rose')


def split_gear(k):
    # Stockyard for the toothed hall: two opposed lean-tos, one block
    # hoisted between the houses. A track feeding the wider shed.
    for x, w, h in [(-.497, .799, 1.095), (.564, .702, .839)]:
        for y in (-.145, .702):
            for sign in (-1, 1):
                post(k, x+sign*(w*.5-.082), y, h)
            k.box((x, y, h), (w, .105, .086), 'cut')
        k.roof((x, .254, h), w+.089, 1.165, w*.509, 'coal', 'oak', axis='y')
        logs(k, (x, .264, .055), .952, .092, 3, 'y')
    for i in range(6):
        k.box((-.117, -.835+.189*i, .089), (.678, .146, .09), 'oak' if i%2 else 'tar')
    for x in [-.327, .096]:
        k.box((x, -.386, .147), (.042, 1.149, .046), 'iron')
    k.box((-.095, -.62, .194), (.58, .552, .09), 'cut')
    planks(k, (-.104, -.62, .242), .556, .391, 3)
    post(k, .068, .201, 1.594)
    k.beam((.07, .624, 1.309), (.07, -.719, 1.747), .104, .132, 'tar')
    k.beam((.07, .231, 1.029), (.07, -.523, 1.678), .07, .096, 'cut')
    wheel(k, (.066, -.672, 1.694), .116, .058, axis='x')
    winch(k, (.095, -.077, 1.082), .119, .283)
    k.beam((.061, -.668, 1.774), (.061, -.089, 1.177), .018, .023, 'cut')
    for s in (-1, 1):
        k.beam((.042, -.72, 1.654), (-.094+.218*s, -.729, .323), .018, .018, 'cut')
    saw(k, .55, -.347, .752, .594)
    wheel(k, (.736, -.333, .433), .211, .08, 11, 'iron', 'cut', teeth=True)
    pennant(k, -.767, -.33, 1.093, .213, .291)
    tub(k, -.756, -.693, .161, .04, 'cut')
    k.shrub(.66, -.732, .039, .139, 'herb')


def headframe(k):
    # Rail tracks fan to the street. Deep threshold under an inclined tower.
    for i in range(7):
        k.box((-.056, -.873+i*.197, .08), (.82, .147, .071), 'oak' if i%2 else 'tar')
    for s in (-1, 1):
        x = -.056+s*.258
        k.box((x, -.341, .123), (.046, 1.281, .044), 'iron')
        x = -.056+s*.553
        for j in range(4):
            k.box((x, .478, .116+j*.159), (.498-j*.048, .93-j*.049, .155),
                  ['sill', 'stone', 'stone', 'quarry'][j])
        for y in [.128, .757]:
            k.beam((x, y, .575), (-.056+s*.204, y, 1.905), .155, .15, 'tar', True)
            k.beam((x+s*.21, y, .666), (-.056+s*.206, y, 1.881), .078, .095, 'cut')
        a, b = x+s*.283, -.056+s*.218
        slope = [(a, -.028, .552), (b, -.028, 1.917), (b, .91, 1.917), (a, .91, .552)]
        k.panel(slope if s < 0 else slope[::-1], 'coal')
        k.panel(slope[::-1] if s < 0 else slope, 'oak')
        k.beam(slope[0], slope[1], .055, .087, 'cut')
        k.beam(slope[0], slope[-1], .062, .061, 'oak')
    k.box((-.056, .746, .445), (.892, .201, .793), 'shade')
    k.box((-.056, .415, .91), (.996, .773, .128), 'tar')
    k.box((-.056, .415, 1.347), (.88, .837, .124), 'oak')
    k.roof((-.056, .412, 1.92), .571, 1.023, .157, 'coal', 'tar', axis='y')
    k.box((-.056, .693, 1.636), (.427, .123, .545), 'shade')
    wheel(k, (-.056, -.006, 1.636), .235, .148, mat='tar', rim='cut')
    k.box((-.056, .106, 1.615), (.727, .076, .067), 'oak')
    for i in [-1, 1]:
        k.beam((-.056, -.059, 1.663), (-.056+.23*i, -.533, .529), .022, .022, 'straw')
    for y in (-.762, -.431):
        for s in [-1, 1]:
            spindle(k, (-.056+s*.254, y, .216), .093, .075, 'iron', 'x', 'cut', 7)
    k.box((-.056, -.59, .284), (.586, .526, .099), 'tar')
    for s in (-1, 1):
        k.box((-.056+s*.28, -.59, .417), (.051, .522, .231), 'oak')
        k.box((-.056, -.59+s*.245, .417), (.567, .04, .231), 'oak')
        k.box((-.056, -.59+s*.245, .533), (.639, .054, .051), 'iron')
    for i in range(3):
        for j in range(2):
            boulder(k, (-.215+.153*i, -.687+.164*j, .389+.067*(i%2)), .114,
                    ['clay','spice','iron'][(i+j)%3])
    pennant(k, .462, -.149, 1.341, .283, .371)
    lamp(k, -.633, -.168, .864)
    tub(k, .65, -.552, .15)
    boulder(k, (-.665, -.369, .047), .199)
    k.shrub(-.845, -.531, .039, .105, 'rose')


def build(k, style, role, variant):
    shaft = role == 'mining_camp'
    if style == 'west_europe':
        (quarry if shaft else split if variant else sawpit)(k)
    else:
        (headframe if shaft else split_gear if variant else gear_house)(k)
