"""Middle-scale wear between the scanned fibres and the modelled folds.

Wood follows a spar's longest axis (+U); hanging cloth falls along +V. Each
face samples a crop, so no stains or seams are tied to the swatch boundary.
"""
import numpy as np


WEAR = {'cut': .43, 'oxblood': .64, 'tar': .85, 'oak': 1.}


def _limb(x, y, seed, shade, height, hue, rough):
    """Fluted outer bark on the living olive; no cuts or plank seams."""
    from surfaces import noise, sat

    fibre = y+4.2*noise(.032*x+seed, .078*y)
    cork = noise(.032*x, .168*fibre)
    peeling = noise(.067*x, .34*fibre+seed)
    cleft = sat(-4.1*(cork+.13+.43*peeling))
    shade = .63*shade+.24*cork+.083*peeling-.12*cleft
    height = .64*height+.59*cork+.19*peeling-.37*cleft
    return shade, height, .68*hue-.42*cork, rough+16.*cleft


def _spar(name, x, y, seed, shade, height, hue, rough):
    from surfaces import hash2, noise, sat

    # The original fine grain has a small eye on the left. This second,
    # older branch draws the surrounding annual layers away from its heart.
    a = x-102.-31.*hash2(seed, 43.)
    sway = 4.9*noise(.025*x+seed, .061*y)+1.8*np.sin(.053*x+.024*y)
    b = y-75.-81.*hash2(seed, 87.)+.5*sway
    r = np.hypot(.47*a, b+.049*a)
    fibre = y+sway-b*np.exp(-.005*r*r)
    growth = noise(.018*x+seed, .114*fibre)
    summer = noise(.031*x, .285*fibre+seed)
    core = sat(1.58-.34*r)
    burr = np.sin(2.16*r+.33*summer)*sat(1.-r/9.)

    # Tension opens one tapered check running out from the knot. Rain lifts
    # the exposed soft grain; intact hard ridges take a smoother polish.
    line = abs(b+.033*a+.74*summer+.81*growth)
    split = sat(1.55-line-.029*abs(a+12.))*sat((2.-a)*.25)
    wash = sat(2.3*(growth+.53*summer-.107))
    ridge = sat(3.2*(summer-.13))
    wear = WEAR[name]
    shade = .67*shade+.28*growth+.16*summer
    shade += wear*(.16*wash-.32*core+.20*burr-.38*split)
    height = .69*height+.44*growth+.41*summer
    height += wear*(.18*ridge-.08*wash-.25*core+.17*burr-.46*split)
    hue = .63*hue+wear*(.25*core-.43*wash)
    rough = rough+11.*wear-17.*ridge+wear*(24.*wash+32.*split-9.*core)
    if name == 'oxblood':
        # Worn lacquer exposes the warmer, less glossy wood underneath.
        bare = sat(2.9*wash-.98)
        shade += .12*bare
        hue += .23*bare
        rough += 32.*bare-9.
    return shade, height, hue, rough


def _cloth(name, x, y, seed, shade, height, hue, rough):
    from surfaces import noise, sat

    # Change spacing and tension together so the folds open out instead of
    # reading as stripes. Do not place ties: the swatch can be cropped.
    felt = name == 'felt'
    slack = noise(.046*x+seed, .017*y)
    bias = noise(.026*x, .019*y+seed)
    u = x+12.*bias+4.6*slack+.085*y
    wave = np.sin((.184 if felt else .247)*u+seed)
    crease = sat((.58 if felt else .33)-wave)**2
    fold = (.52+.83*slack)*(.69*wave-.64*crease)
    # Puckers soften into the body of the cloth; the compacted wool of a
    # yurt has broad soft valleys rather than the sharp pleats of a sail.
    pull = noise(.12*u+seed, .032*y)
    creaselet = sat(4.1*(pull+.18*slack-.16))*(.56+.44*wave)
    pucker = (.09 if felt else .38)*creaselet
    # A broken warp catches abrasion along the raised parts. Keep most
    # of the weave in relief, not dark pixels in the dye.
    nap = noise(.39*x+.57*bias, .127*y+seed)
    worn = sat(.26+.61*fold+.54*pull+.42*nap)
    light = name in ('linen', 'felt')
    shade = (.32 if felt else .46)*shade
    shade += .106*fold-.25*pucker+.076*bias+.044*nap
    shade += (.028 if light else .098)*(worn-.27)
    height = .51*height+.52*fold-.91*pucker+.082*nap
    if not felt:
        slub = sat(5.4*(nap+.16*pull-.2))
        shade += .049*slub
        height += .056*slub
    hue = .72*hue+.26*bias-.15*worn
    rough = rough+(-2. if felt else -16.)+19.*worn-16.*fold+23.*nap
    return shade, height, hue, rough


def finish(name, x, y, seed, shade, height, hue, rough, metal):
    from surfaces import WOVEN

    if name in WEAR:
        shade, height, hue, rough = _spar(name, x, y, seed, shade, height, hue, rough)
    elif name == 'olive_bark':
        shade, height, hue, rough = _limb(x, y, seed, shade, height, hue, rough)
    elif name in WOVEN and name != 'team':
        shade, height, hue, rough = _cloth(name, x, y, seed, shade, height, hue, rough)
    return shade, height, hue, rough, metal
