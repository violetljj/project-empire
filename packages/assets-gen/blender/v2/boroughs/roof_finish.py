"""Overlapping roof skins, in the horizontal U / downslope V frame of course_uv."""
import numpy as np

from surfaces import hash2, noise, pitch, sat


def _courses(name, x, y, seed, rolled):
    """Cut each course along the toes of the tiles *above* it.

    V has a shared pitch across hips, but the cut of each tile is local. Both
    faces use the same edge so clipped corners expose the lower course instead
    of leaving a sawtooth gap. U stays in register for continuous barrel runs.
    """
    h = pitch(name)
    w = (8.5 if name == 'terra' else 6.8) if rolled else 12.1
    if name == 'umber_tile':
        w = 10.8
    wash = noise(.048*x+seed, .051*y)
    waviness = .86*wash + .33*noise(.31*x, .24*y+seed)
    drift = x + 1.54*noise(.069*x, .026*y+seed)

    def line(row):
        if rolled:
            u = drift/w + .044*hash2(row, seed)
        else:
            u = (drift+1.5*noise(.115*x+seed, row))/w + .5*row + .29*hash2(row, seed)
        unit = hash2(np.floor(u)+seed, row)
        cross = u % 1. - .5
        if rolled:
            toe = .83*unit + .45*np.cos(2.*np.pi*cross)
        elif name == 'umber_tile':
            # Half-round beavertails have no fluted runnel.
            toe = 1.38*unit + .83 - 10.*cross**2
        else:
            clipped = sat(1. - (.5-abs(cross))*w/1.85)
            toe = 1.56*unit - clipped*(1.35+unit+cross) + .23
        return (row+1.)*h+toe+waviness, cross, unit

    # The nearest nominal boundary selects the visible course. A toe never
    # reaches half a pitch, including the chip and the gradual wave of the bed.
    near = np.floor(y/h+.5)
    row = near - (y < line(near-1.)[0])
    top = line(row-1.)[0]
    bottom, cross, unit = line(row)
    return y-top, bottom-y, cross, unit, w


def _thatch(x, y, seed, shade, height, hue):
    """Loose tips and rain-dark creases follow bent handfuls, not ruled rows."""
    drift = noise(x*.067+seed, y*.037)
    u = x + 2.4*drift
    bundle = noise(.152*u, .042*y+seed)
    shaft = noise(.72*u+seed, .054*y+.31*bundle)
    fray = noise(.39*u, .18*y)
    cut = (y + 8.4*bundle + 4.2*shaft + 3.2*fray + 6.7*drift) % 26.
    hollow = sat(1.-cut/6.) * (.83+.8*fray)
    tips = sat(1.-(26.-cut)/4.7) * sat(.59+1.4*shaft+fray)
    split = sat(4.8*(-.279-bundle-.48*shaft))
    shade += .38*shaft + .24*bundle - .25*hollow + .16*tips - .13*split
    height += .49*shaft + .51*bundle - .46*hollow + .21*tips - .27*split
    hue += .88*bundle - 1.2*tips - .55*split
    rough = 221. + 34.*shaft + 19.*tips + 24.*hollow - 17.*split
    return shade, height, hue, rough


def finish(name, x, y, seed, shade, height, hue, rough, metal):
    """Shape the lap and place colour, height and roughness in the same grain."""
    if name == 'reed':
        return (*_thatch(x, y, seed, shade, height, hue), metal)

    glazed = name in ('jade', 'peacock')
    rolled = glazed or name == 'terra'
    head, toe, cross, unit, width = _courses(name, x, y, seed, rolled)
    down = head/(head+toe)
    rain = noise(x*.124+seed, y*.032)
    bloom = noise(x*.036, y*.043+seed)
    grit = noise(x*.38+seed, y*.28)
    joint = sat(1.22 - (.5-abs(cross))*width + .45*grit)
    lap = sat(1.-head/(2.45+1.22*rain))
    rim = sat(1.-toe/(1.89+.92*grit))
    loss = sat(3.25*(grit+.56*rain-.14)) * sat(rim+.64*joint)
    run = sat(3.5*(rain+.66*bloom-.16)) * (.38+.62*down)

    # The cut edge bleaches while the sheltered head stays dark. Keep this
    # asymmetric; embossing a line on both sides reads as mortared brick.
    shade += .22*unit + .243*bloom - .29*lap + .11*rim + .13*loss - .14*run
    height += .51*down - .34*lap + .16*unit - .09*rim - .24*loss
    hue += .68*unit + .54*bloom - .65*run
    if rolled:
        # A rounded cap and a shallower runnel. The glaze wears away on the
        # exposed lip; only sheltered patches of intact glaze take a glint.
        radius = .289 + .058*unit + .057*down + .053*rain
        cap = np.sqrt(sat(1.-(cross/radius)**2))
        crown = cap - .47 - .33*joint
        shade += .116*crown - .046*joint
        height += (.47+.18*unit)*crown + .17*down*cap
        rough = (156. if glazed else 198.) - 22.*crown - 18.*unit - 29.*bloom
        rough += 29.*lap + (63. if glazed else 27.)*loss + 16.*joint - 18.*run
        hue += (.83 if glazed else -.74)*loss
    elif name == 'umber_tile':
        # Oxide-rich clay, softly convex and pale where the slip has rubbed off.
        belly = .34-4.*cross**2
        shade += .074*belly - .091*joint + .09*grit
        height += .29*belly - .13*joint + .148*grit
        hue += .56*unit - 1.18*loss
        rough = 191. + 32.*lap + 21.*joint + 28.*grit + 34.*loss - 26.*run - 18.*unit
    else:
        # Split slate has broad flakes, fine cleavage and scattered mineral
        # bloom; rough patches break across a few neighbours, not one per tile.
        cleft = noise(.163*x+seed, .456*y+cross+unit)
        scurf = sat(4.6*(bloom+.51*grit+.29*cleft-.264))
        shade += .114*cleft - .116*joint + .113*scurf
        height += .12*cleft - .19*joint + .27*unit*cross + .08*scurf
        rough = 191. + 34.*lap + 18.*joint + 36.*cleft + 28.*loss + 31.*scurf - 24.*run
        hue += (.66 if name == 'moss_tile' else .27)*scurf - .62*loss
    return shade, height, hue, rough, metal
