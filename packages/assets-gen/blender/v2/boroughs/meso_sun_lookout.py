"""A stone watch on the boundary of the calendar city.

The fire bowl can be seen between the pierced horns of the parapet.
Unlike the light reed scout stand this is load-bearing masonry.
"""
from math import cos, sin, tau

from meso_sun_gardens import tuft
from meso_sun_masons import braziers, cornice, medallion, talud
from meso_sun_stone import taper
from watch_frontier import beam, block, cloth, side


def _neck(k):
    """A staggered batter with a low door cut into the downhill face."""
    talud(k, 0, .015, .029, .901, .824, .451, .068, bands=2, pitch=.271)
    for s in (-1, 1):
        a = s*.171
        k.beam((a, -.422, .029), (.79*a, -.405, .379),
               .118, .089, 'stone', bevel=True)
        taper(k, s*.13, -.395, .317, .117, .14, .095, 'stone', -.012, .019)
    taper(k, 0, -.372, .402, .453, .153, .092, 'quarry', .018, .023)
    k.door(0, -.394, .047, .22, .298)
    cornice(k, 0, 0, .466, .84, .813, .091, 'quarry', 'sill')
    # The central field is pale stucco, wrapped around four dark reveals.
    taper(k, 0, 0, .55, .733, .733, .638, 'lime', .104, .109)
    for i in range(4):
        # Window jambs splay outward into the battered wall.
        base = [(-.083, .349, .712), (.093, .349, .712),
                (.074, .304, .996), (-.07, .304, .996)]
        lip = [(-.036, .346, .739), (.039, .346, .739),
               (.032, .302, .96), (-.039, .302, .96)]
        outer = [side(i, *p) for p in base]
        inner = [side(i, *p) for p in lip]
        k.join(outer, inner, 'stone')
        k.panel(inner, 'shade')
        block(k, i, .005, .298, .988, .19, .078, .053, 'oak')
        block(k, i, .008, .355, .712, .199, .081, .052, 'chalk')
        for s in (-1, 1):
            beam(k, i, (.245*s, .332, .545), (.176*s, .229, 1.21),
                 .085, .099, 'stone')
        beam(k, i, (0.,.257,1.108), (0.,.366,1.288), .119, .137,'sill')
    # A deeply corbelled gallery. The posts begin below the lip of the wall.
    taper(k, 0, 0, 1.15, .549, .549, .139, 'stone', -.114, .079)
    cornice(k, 0, 0, 1.276, .88, .88, .115, 'chalk', 'stone', 'oak')


def _walk(k):
    taper(k, 0, 0, 1.38, .788, .788, .197, 'stone', .026, .054)
    cornice(k, 0, 0, 1.516, .826, .826, .085, 'quarry', 'lime', 'oak')
    for i in range(4):
        x, y, _ = side(i, .283, .283, 0.)
        taper(k, x, y, 1.58, .151, .151, .434, 'chalk', .024, .025)
        taper(k, x, y, 1.999, .116, .116, .089, 'sill', -.034, .019)
        block(k, i, -.057, .285, 1.811, .047, .062, .436, 'oak')
        for s in (-1,1):
            beam(k, i, (.296*s,.28,1.89), (.144*s,.28,2.058),
                 .073, .057, 'cut')
        block(k, i, 0, .291, 2.076, .809, .179, .081, 'tar')
    for i in (0,3):
        cloth(k, i, 1.591, .436, .342, .591, 'step', 'honey', crest='meso_sun')
    cornice(k, 0, 0, 2.076, .939, .884, .134, 'quarry', 'stone', 'brick')


def _bowl(k):
    # A shallow stone cradle frames the fire; the gaps are true openings.
    for s in (-1,1):
        x = .284*s
        taper(k, x, .019, 2.203, .258, .583, .163, 'stone', .062, .039)
        for t in (-1,1):
            y = .156*t
            k.beam((x,y,2.318), (x*1.163,y*.796,2.541), .073, .092,
                   'quarry', bevel=True)
        taper(k, x*1.137, 0, 2.516, .147, .435, .071, 'stone', .016, .021)
        k.box((x*1.137, -.221, 2.55), (.068, .017, .06), 'gold')
    for s in (-1,1):
        k.beam((-.323,.272*s,2.253),(.323,.272*s,2.253),.093,.093,'sill',bevel=True)
    taper(k, 0, 0, 2.197, .338, .36, .209, 'brick', .045, .061)
    braziers(k, 0, 0, 2.369, .184)
    # Charred sticks in the receiver are dark against the sky.
    for j in range(7):
        a = j*tau/7
        k.beam((-.056*cos(a), .056*sin(a), 2.525),
               (.159*cos(a), .121*sin(a), 2.665+.053*sin(4*j)),
               .047, .055, 'tar' if j%3 else 'oak', bevel=True)
    # A sun carved into the face of the lintel, not a painted string course.
    taper(k, 0, -.346, 2.071, .297, .166, .214, 'sill', .025, .018)
    medallion(k, 0, -.439, 2.174, .115)


def solar_watch(k):
    _neck(k)
    _walk(k)
    _bowl(k)
    tuft(k,.323,-.407,.045,.091)
    tuft(k,-.369,.363,.037,.109,'straw')
