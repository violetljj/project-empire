"""Hearthford lime, oak and limestone. Bake in swatch space, never at runtime."""
import numpy as np

if __package__:
    from .surfaces import channels, hash2, noise, sample, sat
else:
    from surfaces import channels, hash2, noise, sample, sat


WOOD = {'oak', 'cut', 'tar', 'oxblood'}
LIME = {'plaster', 'lime', 'honey'}
BLOCK = {'quarry', 'sill', 'fossil', 'chalk'}
FINISHES = WOOD | LIME | BLOCK | {'stone', 'heartwood'}


def wood(name, x, y, drift, dust):
    # The sawn end and the long face of an oak do not have the same figure.
    if name == 'heartwood':
        u, v = x-69., y-74.
        radius = np.hypot(u, v*.91)
        rings = radius+3.1*drift+.038*u+1.25*noise(x*.088, y*.084)
        line = sat(1.32-abs((rings/8.8) % 1.-.5)*4.9)
        split = sat(1.-abs(u-.38*v+drift*3.)*.49)*sat((v-6.)*.14)
        return (.18*dust+.22*drift-.24*line-.48*split, -.23*line-.54*split+.06*dust,
                194.+28.*line, .15*line+.52*split, 9.*drift)
    # A knot diverts the fibres around its eye. The latewood checks break
    # with the grain, rather than reading as parallel lines painted on top.
    dx, dy = (x-38.)*.62, y-43.
    eye = np.hypot(dx, dy)
    bow = 8.1*dy/np.maximum(eye, 1.)*np.exp(-eye**2/305.)
    w = y + bow + 4.6*noise(.013*x, .047*y)+1.1*np.sin(y*.19+x*.036)
    ray = noise(x*.031, w*.73)
    stripe = noise(x*.016, w*.18)
    check = sat((noise(x*.026, w*.31)+.15*ray-.23)*5.)
    knot = sat((6.-eye)*.43)+.38*sat(1.-abs(eye-7.7)*.55)
    pore = check*.31+.44*knot
    fade = sat((stripe+.48*drift-.13)*3.)
    tone = .33*stripe+.29*ray+.18*drift+.10*dust-.91*pore+.16*fade
    height = .39*ray+.22*stripe-.84*pore+.063*dust
    rough = (170. if name=='cut' else 190.)+49.*pore-22.*stripe+11.*ray
    return tone, height, rough, pore, 11.*stripe-9.*fade


def lime(x, y, drift, dust):
    # Shallow trowel arcs and lime over a darker, sandy first coat.
    sweep = y+.22*x+6.*drift
    stroke = noise(x*.05, sweep*.203)
    grit = noise(x*.38, y*.46)
    boundary = drift+.41*stroke+.21*grit+.15*dust
    substrate = sat(9.2*(boundary-.29))
    lip = sat(1.-15.*abs(boundary-.265))
    rain = sat(4.*(noise(x*.174, y*.018)+.67*drift-.25))
    tone = .11*stroke+.09*grit+.055*dust-.19*substrate+.064*lip-.12*rain
    height = .17*stroke+.14*grit+.086*dust-.49*substrate+.21*lip
    return tone, height, 218.+22.*substrate-12.*rain, .13*substrate+.04*rain, 16.*substrate-5.*rain


def limestone(name, x, y, drift, dust):
    # Blocks have inclusions and chisel marks, never miniature brick walls.
    rake = noise(.29*x, .36*y)
    bed = y+.128*x+6.*drift+1.45*rake
    shell = noise(.132*x, .29*bed)
    strata = noise(.042*x, .182*bed)
    pit = sat(5.9*(shell+.54*dust+.31*rake-.316))
    cut = np.sin((x-.37*y)*1.77+drift*2.)*sat(4.6*(strata-.06))
    vein = sat(1.-12.*abs(noise(x*.019, .073*bed)-.16))*sat(2.*drift+.28)
    tone = .24*strata+.2*shell+.15*drift+.08*cut-.24*pit+.16*vein
    height = .31*shell+.26*strata+.12*cut-.5*pit+.08*dust
    pore = .24*pit
    tint = 14.*drift+5.*rake
    if name == 'stone':
        # Course pitch is shared with the world-height datum in both exporters.
        v = y+.5*rake+.41*noise(x*.11, y*.22)
        course = np.floor(v/11.9)
        u = x+.62*rake+course*14.8+hash2(course, 8)*6.
        block = hash2(np.floor(u/28.), course)
        gap = np.minimum(abs((v+5.95)%11.9-5.95), abs((u+14.)%28.-14.))
        recess = sat((1.18+.32*dust-gap)*1.22)
        arris = sat(1.-abs(gap-1.51)*1.48)
        tone += .38*block-.38*recess+.11*arris
        height += .29*block-.87*recess+.092*arris
        pore += .44*recess
        tint += 16.*block
    return tone, height, 216.+32.*pore+12.*drift-14.*strata, pore, tint


def finish(name, colour, cell):
    # Keep wear at the same architectural scale at 144/240/288 px.
    y, x = np.mgrid[:cell, :cell].astype(float)
    seed = sum(map(ord, name)) % 97
    dust = hash2(x+seed, y)
    x *= 144./cell
    y *= 144./cell
    drift = noise(.038*x+seed, .046*y)
    if name in WOOD or name == 'heartwood':
        forms = wood(name, x, y, drift, dust)
        scan, amount = 'wood_planed', .51
    elif name in LIME:
        forms = lime(x, y, drift, dust)
        scan, amount = 'plaster_lime', .77
    else:
        forms = limestone(name, x, y, drift, dust)
        scan, amount = 'stone_rough', .54
    tone, height, rough, pore, warmth = forms
    dye, relief, orm = sample(scan, cell)
    albedo = colour*(1.+tone[..., None])+warmth[..., None]*[.72, .14, -.61]+amount*dye
    dv, du = np.gradient(height)
    slopes = -np.dstack((du, dv))*(.79*cell/144.)+.52*amount*relief
    rough += .38*(orm[:, :, 1]-orm[:, :, 1].mean())
    occlusion = 249.-153.*pore-.29*(255.-orm[:, :, 0])
    return channels(albedo, slopes, occlusion, rough, 0.)
