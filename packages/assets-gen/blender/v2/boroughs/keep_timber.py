"""Shipwrights and armourers each take a different approach to the upper walk."""
from math import cos, sin, tau

from bastion_armory import rack, scorpion
from bastion_standards import standard
from keep_stone import courses, loopholes, oblong, rake, roundel
from nordic_viking_keel import keel, shield


def _screen(k, radius, z, n, h, rim):
    """Planks overlap like the boards of a ship. Leave a long dark slot at eye level."""
    k.box((0., 0., z+h*.5), (radius*1.7, radius*1.7, h), 'shade')
    for i in range(n):
        u = (i-(n-1)*.5)*radius*1.93/n
        tall = h if i % 3 == 0 else h*.561
        w = radius*1.931/n-.009
        for s in (-1, 1):
            mat = 'tar' if i % 3 == 0 else ('oak', 'cut')[i % 2]
            k.box((s*radius, u, z+tall*.5), (.077, w, tall), mat)
            k.box((u, s*radius, z+tall*.5), (w, .077, tall), mat)
    for t in (z+.042, z+h*.571, z+h-.053):
        for s in (-1, 1):
            k.box((s*radius, 0., t), (.116, 2*radius+.063, .075), rim)
            k.box((0., s*radius, t+.006), (2*radius+.145, .107, .081), rim)
    for s in (-1, 1):
        for t in (-1, 1):
            k.box((s*radius, t*radius, z+h/2), (.134, .136, h+.046), 'tar')


def _gate(k):
    """Three heavy lintels and a high-set door between the splayed timbers."""
    k.box((0., -.638, .867), (.769, .291, .825), 'tar')
    for i in range(-2, 3):
        k.box((i*.096, -.792, .862), (.092, .037, .697), 'oak' if i % 2 else 'cut')
    for z in (.648, 1.063):
        k.box((0., -.817, z), (.477, .03, .059), 'iron')
    for s in (-1, 1):
        k.beam((s*.375, -.792, .251), (s*.294, -.754, 1.296), .129, .133, 'tar', True)
        k.beam((s*.733, -.586, .278), (s*.321, -.767, 1.171), .112, .104, 'oak')
    k.box((0., -.766, 1.238), (.958, .147, .106), 'cut')
    k.box((0., -.731, 1.328), (1.061, .273, .098), 'tar')
    k.box((0., -.764, 1.409), (1.147, .284, .066), 'oak')
    rake(k, 0., -.97, .561, .268, .454, 5, 'stone', 'sill')


def _storm_shutters(k):
    """The open shooting shutters are hinged above the shield row."""
    for side in (-1, 1):
        for j in range(-1, 2):
            y = j*.455
            a, b = side*.763, side*.972
            for m in range(-1, 2):
                v = y+m*.138
                p = [(a, v-.067, 2.715), (b, v-.067, 2.673),
                     (b, v+.067, 2.673), (a, v+.067, 2.715)]
                k.extrude(p[::side], (0., 0., .024), 'oak')
            for s in (-1, 1):
                v = y+s*.139
                k.beam((a, v, 2.514), (b, v, 2.674), .036, .037, 'cut')
                k.beam((a, v, 2.731), (b, v, 2.688), .031, .038, 'iron')
            k.box((b, y, 2.684), (.037, .424, .044), 'cut')


def timber(k):
    """Frostwolf: heavy splayed ship's knees carry an open shield gallery."""
    stone = oblong(0., 0., .571, .539, .124)
    courses(k, stone, [
        (.026, .282, None), (.179, .282, 'stone'), (.271, .219, 'sill'),
        (.789, .089, 'stone'), (.845, .106, 'quarry'), (.911, .106, 'sill'),
        (.951, .032, 'tar')], top=True)
    _screen(k, .525, .938, 10, .973, 'oak')
    _gate(k)
    for a in (-1, 1):
        for b in (-1, 1):
            knee = (a*.776, b*.716, .142)
            k.beam(knee, (a*.519, b*.494, 1.91), .173, .172, 'tar', True)
            k.beam((a*.6, b*.582, 1.058), (a*.771, b*.711, 1.912),
                   .129, .118, 'oak')
            k.box((a*.773, b*.716, .254), (.234, .232, .362), 'sill')
            k.box((a*.753, b*.697, .435), (.24, .222, .066), 'quarry')
            k.beam((a*.596, b*.381, 1.07), (a*.804, b*.080, 1.907),
                   .081, .092, 'cut')
            k.beam((a*.426, b*.598, 1.14), (a*.083, b*.766, 1.915),
                   .099, .088, 'tar')
    k.box((0., .0, 1.942), (1.691, 1.642, .125), 'tar')
    k.box((0., .0, 2.029), (1.715, 1.663, .054), 'cut')
    _screen(k, .721, 2.048, 13, .736, 'tar')
    for x in (-.472, .472):
        shield(k, x, -.768, 2.274, .202, 'madder')
    for i in range(-2, 3):
        shield(k, -.779, i*.291, 2.268, .149, 'madder' if i % 2 else 'linen', True)
    _storm_shutters(k)
    # The prow is deliberately on the street end of the ridge.
    keel(k, (0., 0., 2.78), 1.551, 1.763, .966, .153,
         north=True, beast=.677, tail=True, courses=3, boards=5, grass=1)
    standard(k, 'nordic_viking', (0., -.852, 2.467), .44, .959)
    standard(k, 'nordic_viking', (-.901, .048, 1.964), .451, .766, (0., -1.))


def _ribs(k):
    """Each shoe, diagonal stay and iron cheek shares an octagonal corner."""
    for i in range(8):
        a = sin((i-.5)*tau/8)
        b = -cos((i-.5)*tau/8)

        def point(d, z, t=0.):
            return d*a-t*b, d*b+t*a, z

        k.beam(point(.897, .182), point(.687, 1.613), .151, .145, 'iron', True)
        k.beam(point(.735, 1.127), point(.934, 1.862), .126, .094, 'oak')
        k.beam(point(.907, 1.858), point(.887, 2.861), .122, .12, 'iron')
        for r, z in ((.934, .45), (.887, 1.479), (.959, 2.017), (.952, 2.717)):
            k.beam(point(r-.055, z), point(r+.009, z), .074, .077, 'gold', True)
        for s in (-1, 1):
            k.beam(point(.861, 2.441), point(.821, 2.815, s*.221), .062, .051, 'cut')


def _shutters(k):
    """Iron mantlets tip outward. The two front bays clear the traverse."""
    for i in range(8):
        a, b = cos(i*tau/8), sin(i*tau/8)

        def point(u, d, z):
            return (a*u+b*d, b*u-a*d, z)

        # Alternate the bearing, so adjacent rails seat without coplanar laps.
        seat = 3.036-.009*(i % 2)
        k.beam(point(-.35, .801, seat), point(.35, .801, seat), .115, .179, 'iron')
        reach = .111 if i in (0, 7) else .254
        for s in (-1, 1):
            # Individual lapped shields, returned lip and riveted copper tabs.
            u = s*.199
            low = [point(u-.111, .782, 3.105), point(u+.111, .782, 3.105)]
            top = [point(u+.134, .838, 3.105+reach), point(u-.134, .838, 3.105+reach)]
            k.extrude(low+top, (.047*b, -.047*a, 0.), 'iron')
            k.beam(top[0], top[1], .071, .035, 'cut')
            k.beam(point(u, .833, 3.156), point(u, .865, 3.156), .055, .057, 'gold')


def foundry(k):
    """Ironforge: an octagonal bolt battery with a narrow brick waist."""
    shell = roundel(.0, .0, 8)
    courses(k, shell, [
        (.012, .999, None), (.161, .999, 'stone'), (.181, .936, 'sill'),
        (.315, .922, 'quarry'), (.572, .758, 'brick'), (.611, .758, 'iron'),
        (.636, .72, 'sill')])
    loopholes(k, shell, .72, .636, 1.492, (0, 1, 1, 1, 1, 1, 1, 1),
              .152, .407, 'brick', 'chalk')
    courses(k, shell, [(1.492, .72, None), (1.624, .72, 'iron'), (1.863, .927, 'brick'),
                       (1.931, .942, 'iron'), (1.984, .928, 'cut'), (2.056, .836, 'oak')])
    loopholes(k, shell, .836, 2.056, 2.712, 2, .142, .356, 'brick', 'sill')
    courses(k, shell, [(2.712, .836, None), (2.84, .918, 'oak'), (2.886, .962, 'iron'),
                       (2.931, .956, 'gold'), (2.979, .941, 'iron')], top=True)
    _ribs(k)
    _shutters(k)
    # Bolt trays can reach the tilting rail without fouling its windlass.
    scorpion(k, .0, -.014, 2.979, -.478, 1.051)
    rack(k, -.389, .33, 2.979, 4)
    k.box((0., -.721, .655), (.553, .253, .753), 'tar')
    for i in range(-2, 3):
        k.box((i*.085, -.861, .65), (.081, .033, .671), 'oak')
    for s in (-1, 1):
        k.box((s*.247, -.849, .661), (.081, .097, .806), 'iron')
        k.box((0., -.886, .657+s*.187), (.48, .027, .038), 'iron')
        k.box((s*.158, -.897, .657), (.046, .056, .047), 'gold')
    k.box((0., -.779, 1.098), (.741, .269, .105), 'quarry')
    k.box((0., -.787, 1.186), (.816, .283, .092), 'iron')
    rake(k, 0., -.983, .447, .167, .286, 3, 'stone', 'sill')
    standard(k, 'ironforge_guild', (0., -.913, 1.917), .492, .656)
    standard(k, 'ironforge_guild', (-.926, .0, 1.917), .528, .848, (0., -1.))
