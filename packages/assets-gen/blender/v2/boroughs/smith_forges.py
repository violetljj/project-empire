"""Seven working smithies. Blender Z is up; the street is south (-Y).

Smoke rises from life/hearth.rs::workshop in actor-local space. Bring the
rim to that point, including the three low open hearths. These are ordinary
smithies, not the guild's switchable hot / cold bellows_foundry.
"""
from math import cos, pi, sin, tau

from smith_tools import turn


# (Blender x, y, rim height) = (Bevy x, -z, y).
OUTLETS = {
    'steppe_nomad': (.647, .53, 2.08),
    'east_asia': (.74, .23, 1.455),
    'desert_oasis': (.65, .48, 2.19),
    'nordic_viking': (.84, .42, .77),
    'meso_sun': (.84, .42, .77),
    'byzantine_med': (.699, .45, 1.),
    'ironforge_guild': (-.827, -.01, 2.79),
}


def bellows(k, x, y, height, side):
    """Folding hide between opposed leaves. The nozzle enters the side of
    the fire bowl; the handles reach out across the bearer behind it.
    """
    u, z = x+.453*side, height
    k.beam((x+.23*side, y-.189, z), (u, y-.089, z), .092, .074, 'iron', True)
    k.beam((u, y-.12, z), (u, y+.095, z), .067, .067, 'gold', True)
    leaf = [(-.046, .01), (.046, .01), (.121, .264), (.159, .407),
            (.132, .535), (.041, .59), (-.041, .59), (-.132, .535), (-.159, .407), (-.121, .264)]
    prev = None
    for t, w, mat in ((-.264, .96, 'oak'), (-.19, .96, 'cut'), (-.145, .87, 'tar'),
                      (-.078, 1., 'oxblood'), (.014, .838, 'wine'), (.136, 1., 'oxblood'),
                      (.212, .88, 'tar'), (.248, 1., 'oak'), (.305, 1., 'cut')):
        ring = [(u+a*w, y+b, z+t*(.14+b)) for a, b in leaf]
        if prev:
            k.join(prev, ring, mat)
        else:
            k.panel(ring[::-1], mat)
        prev = ring
    k.panel(prev, 'oak')
    for t in (-.228, .284):
        k.beam((u, y+.073, z+t*.21), (u, y+.787, z+t*.925), .064, .054, 'cut')
    k.box((u, y+.41, z-.136), (.283, .116, .067), 'tar')
    for q in (-.096, .096):
        k.beam((u+q, y+.41, .024), (u+q, y+.41, z-.138), .058, .061, 'oak')


def hot_bed(k, x, y, z, r):
    # Dark skin, cracked orange edges and a small, light heart. No flame
    # mesh or baked lights: stopping work must still suppress the plume.
    k.drum((x, y, z-.023), r, .75*r, .025, 9, 'spice')
    k.drum((x, y, z-.008), .67*r, .49*r, .034, 7, 'amber')
    for i in range(9):
        a = tau*i/9.
        k.drum((x+.81*r*cos(a), y+.81*r*sin(a), z-.027),
               .25*r, .164*r, .044+.021*sin(5*i), 4, ('iron', 'madder', 'shade')[i % 3])


def bowl(k, x, y, h, style):
    """No flue on an outdoor brazier. Smoke clears the bowl rather than
    starting in the middle of the neighbouring timber or tile roof.
    """
    if style == 'nordic_viking':
        turn(k, x, y, [(.026, .409, 'stone'), (.162, .398, 'stone'), (.224, .358, 'quarry'),
                       (.475, .298, 'stone'), (.517, .322, 'iron'), (.579, .32, 'sill')])
        for i in range(9):
            a = tau*i/9.
            k.drum((x+.354*cos(a), y+.354*sin(a), .039), .101, .069,
                   .132+.047*sin(i*5.), 5, 'sill' if i % 3 else 'quarry')
        turn(k, x, y, [(.531, .284, 'tar'), (.575, .356, 'iron'), (.688, .412, 'iron'),
                       (.735, .386, 'cut'), (h, .404, 'iron'),
                       (h, .31, 'iron'), (h-.074, .275, 'shade')], 10)
        hot_bed(k, x, y, h-.057, .261)
    elif style == 'meso_sun':
        turn(k, x, y, [(.026, .371, 'stone'), (.183, .39, 'lime'), (.231, .362, 'turquoise'),
                       (.275, .397, 'chalk'), (.327, .316, 'fossil'), (.534, .277, 'stone'),
                       (.588, .337, 'turquoise'), (.651, .358, 'clay'),
                       (.691, .354, 'quarry'), (h, .364, 'iron'),
                       (h, .279, 'gold'), (h-.077, .247, 'shade')], 4)
        for s in (-1, 1):
            k.box((x+s*.253, y-.353, .589), (.095, .058, .139), 'fossil')
        hot_bed(k, x, y, h-.06, .247)
    else:
        turn(k, x, y, [(.026, .401, 'stone'), (.139, .41, 'quarry'), (.414, .301, 'brick'),
                       (.459, .324, 'chalk'), (.624, .341, 'brick'), (.66, .355, 'iron'),
                       (.8, .372, 'brick'), (.863, .309, 'brick'), (.911, .289, 'brick'),
                       (.939, .286, 'iron'), (h, .306, 'gold'),
                       (h, .207, 'chalk'), (.92, .199, 'shade')], 12)
        hot_bed(k, x, y, .941, .192)
        k.box((x, y-.334, .462), (.287, .042, .247), 'shade')
        k.box((x, y-.363, .4), (.247, .039, .058), 'spice')
        k.arch((x, y-.365, .522), .144, .055, .081, 'chalk', 7, rise=.11)
    bellows(k, x, y, h-.218, 1)


def firebox(k, x, y, style):
    """Slag hearth and masonry cheeks under the flue; mouth faces the yard."""
    masonry = {'east_asia': 'stone', 'steppe_nomad': 'clay',
               'desert_oasis': 'sand', 'ironforge_guild': 'brick'}[style]
    k.box((x, y-.036, .118), (.833, .84, .185), 'sill')
    k.box((x, y-.066, .245), (.763, .808, .136), masonry)
    k.box((x, y-.101, .302), (.876, .894, .087), 'iron')
    k.box((x, y+.074, .578), (.726, .529, .501), masonry)
    k.box((x, y-.189, .515), (.477, .044, .379), 'shade')
    k.box((x, y-.218, .416), (.399, .041, .108), 'spice')
    hot_bed(k, x, y-.392, .361, .155)
    for s in (-1, 1):
        k.box((x+s*.298, y-.292, .489), (.149, .279, .31), masonry)
        k.box((x+s*.305, y-.296, .568), (.166, .288, .054), 'sill')
        k.beam((x+s*.383, y-.307, .323), (x+s*.319, y-.28, .783), .081, .188, 'iron')
        k.box((x+s*.297, y-.451, .567), (.054, .038, .047), 'iron')
    # A bar lies across the sill with one end in the coal; two rake teeth
    # keep the hot stock from rolling off the edge of the hearth.
    k.beam((x+.095, y-.347, .397), (x-.104, y-.547, .366), .048, .044, 'amber', True)
    k.beam((x-.096, y-.537, .366), (x-.291, y-.733, .341), .051, .045, 'iron', True)
    for t in (-.173, -.047):
        k.box((x+t, y-.524, .356), (.024, .045, .113), 'smoke')
    # Each voussoir reaches back to the fireback. Fill the shoulders to the
    # lintel, leaving the actual underside of the vault open to the yard.
    def soffit(i, depth):
        a = pi*i/8
        return x+.23*cos(a), y+depth, .582+.148*sin(a)
    for i in range(8):
        a, b = soffit(i, -.438), soffit(i+1, -.438)
        p, q = (a[0], a[1], .835), (b[0], b[1], .835)
        k.extrude([a, b, q, p], (0., .268, 0.), masonry)
    k.arch((x, y-.45, .582), .221, .078, .053, 'quarry', 8, rise=.139)
    k.box((x, y-.044, .846), (.802, .861, .089), 'sill')
    if style == 'east_asia':
        # Rectangular piston bellows with a pull bar instead of a leather bag.
        k.box((x+.534, y+.162, .301), (.266, .77, .539), 'oak')
        for t in (-.207, .155, .519):
            k.box((x+.534, y+t, .317), (.285, .058, .566), 'tar')
        k.beam((x+.534, y-.383, .417), (x+.534, y-.174, .417), .045, .043, 'cut')
        k.box((x+.534, y-.383, .417), (.246, .036, .046), 'gold')
        k.beam((x+.326, y-.086, .399), (x+.431, y-.086, .399), .099, .093, 'iron')
    else:
        bellows(k, x, y, .423, -1 if style == 'ironforge_guild' else 1)


def chimney(k, x, y, h, style):
    if style == 'steppe_nomad':
        # Buffalo hide ropes stay down on the bellows. The furnace itself
        # has a clay belly braced by iron hoops and an uneven clay mouth.
        turn(k, x, y, [(.864, .346, 'iron'), (.953, .378, 'clay'), (1.051, .379, 'oxblood'),
                       (1.097, .383, 'iron'), (1.29, .31, 'clay'), (1.454, .211, 'lime'),
                       (1.515, .219, 'iron'), (1.815, .157, 'lime'), (1.941, .148, 'clay'),
                       (2.011, .164, 'iron'), (h, .183, 'sill'), (h, .109, 'quarry'),
                       (h-.144, .099, 'shade')], 9)
    elif style == 'desert_oasis':
        turn(k, x, y, [(.865, .342, 'sill'), (1.034, .32, 'sand'), (1.077, .327, 'turquoise'),
                       (1.149, .302, 'fossil'), (1.45, .215, 'sand'), (1.51, .225, 'gold'),
                       (1.967, .176, 'sand'), (2.05, .211, 'turquoise'),
                       (2.109, .223, 'fossil'), (h, .203, 'turquoise'),
                       (h, .127, 'chalk'), (h-.167, .117, 'shade')], 4)
        for a in (-1, 1):
            for b in (-1, 1):
                k.beam((x+.21*a, y+.21*b, 1.493), (x+.18*a, y+.18*b, 1.992),
                       .055, .055, 'chalk')
    elif style == 'east_asia':
        turn(k, x, y, [(.853, .361, 'sill'), (.995, .317, 'brick'), (1.154, .207, 'stone'),
                       (1.224, .225, 'iron'), (1.35, .183, 'brick'), (1.39, .233, 'jade'),
                       (h, .211, 'coal'), (h, .119, 'chalk'), (h-.129, .116, 'shade')], 4)
        for s in (-1, 1):
            k.beam((x+s*.361, y-.343, .891), (x+s*.2, y-.198, 1.21), .045, .051, 'iron')
    elif style == 'ironforge_guild':
        turn(k, x, y, [(.867, .367, 'iron'), (1.112, .309, 'brick'), (1.209, .298, 'brick'),
                       (1.264, .318, 'iron'), (1.338, .284, 'brick'), (1.55, .232, 'brick'),
                       (1.62, .253, 'iron'), (2.216, .217, 'brick'), (2.298, .256, 'iron')], 4)
        turn(k, x, y, [(2.26, .205, 'iron'), (2.378, .166, 'iron'), (2.574, .161, 'iron'),
                       (2.61, .182, 'gold'), (2.717, .203, 'iron'), (h, .227, 'iron'),
                       (h, .15, 'sill'), (h-.178, .14, 'shade')])
        # Corner irons take the thrust of the taller square stack.
        for a in (-1, 1):
            for b in (-1, 1):
                k.beam((x+a*.234, y+b*.234, 1.584), (x+a*.219, y+b*.219, 2.262),
                       .042, .043, 'iron')


def build(k, style):
    x, y, height = OUTLETS[style]
    if height <= 1.:
        bowl(k, x, y, height, style)
    else:
        firebox(k, x, y, style)
        chimney(k, x, y, height, style)

    from smith_eastern import cutler, farrier, bladesmith
    from smith_coasts import shipwright, shieldsmith, coppersmith
    from smith_guild import hammers
    {'steppe_nomad': farrier, 'east_asia': cutler, 'desert_oasis': bladesmith,
     'nordic_viking': shipwright, 'meso_sun': coppersmith, 'byzantine_med': shieldsmith,
     'ironforge_guild': hammers}[style](k)
