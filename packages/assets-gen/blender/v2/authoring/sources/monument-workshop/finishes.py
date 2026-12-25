"""Workshop glazes: fired and gilded relief, not colour stamps on a final render."""
import numpy as np

from pigments import swatch
from surfaces import hash2, noise, channels

# Primer, body, inlay. Patterns are sampled in the tangent frame of the
# masonry / textile piece; raised ribs still need to be real geometry.
GLAZES = {
    'sapphire': ('smalt', [30,59,97], [68,150,160]),
    'pomegranate': ('smalt', [110,38,48], [214,102,59]),
    'well': ('smalt', [26,91,117], [75,178,155]),
    'knot': ('oak', [107,58,30], [202,146,76]),
    'silkroad': ('wine', [109,33,47], [217,139,60]),
    'quill': ('copper', [31,104,99], [98,183,152]),
    'cinnabar': ('oxblood', [134,43,24], [195,81,40]),
    'millscale': ('iron', [52,56,57], [112,78,51]),
    'granite': ('quarry', [134,124,116], [193,174,150])
}


def enamel(style, name, cell):
    if name not in GLAZES:
        return swatch(name,cell)
    primer, body, edge = GLAZES[name]
    rgb, n, orm = [a.astype(np.float32) for a in swatch(primer,cell)]
    seed = sum(map(ord,style))
    y, x = np.mgrid[0:cell,0:cell].astype(float)*10/cell
    pit = noise(3*x+seed, 5*y)
    fault = noise(x*.7, y*.76+.17*pit)
    x += .015*pit
    y += .014*fault
    age = hash2(x//.2,y//.2)
    u,v = abs(x%1-.5), abs(y%1-.5)
    if name in ('sapphire', 'well', 'pomegranate'):
        # Cloisonné in a field of small tilted tesserae.
        stroke = np.minimum(abs(u+v-.46),abs(np.maximum(u,v)-.329))
        if name == 'pomegranate':
            stroke = abs(np.hypot(u,v)-.317)
        if name == 'sapphire':
            stroke = np.minimum(abs(np.hypot(u,v)-.34), abs(u-v)*.72)
        raised = np.clip((.078-stroke)*20.,0,1)
        seam = np.clip((np.maximum(abs(5*x%1-.5),abs(5*y%1-.5))-.403)*14.,0,1)
        shape = .224*raised-.18*seam+.15*age
        base = .15*age+.052*pit-.206*seam
        rough = 105+24.*age+79.*seam
        metal = 12.
    elif name in ('knot','silkroad','cinnabar'):
        # Two crossing bands with alternate underpasses, and a pierced eye.
        warp = np.sin(x*np.pi)*.245
        line = np.minimum(abs((y+.5)%1-.5+warp),abs((y+.5)%1-.5-warp))
        border = abs(v-.085)
        raised = np.clip((.082-np.minimum(line,border))*26.,0,1)
        shape = raised*.20
        base = .078*pit+.082*fault
        rough = 162+26.*pit+31.*(name=='silkroad')-34*raised
        metal = raised*48.
    elif name == 'quill':
        rachis = abs(v-.42)
        notch = np.cos(43*x+21*v)
        raised = .5+.41*notch
        shape = .14*raised+.18*np.exp(-1450*rachis*rachis)
        base = .14*pit-.53*v
        rough = 139.+28.*pit
        metal = raised*71
    elif name == 'granite':
        veins = abs(np.sin(x*.96+y*1.92+2.56*fault+pit*.24))
        raised = np.exp(-17*veins)
        shape = .082*raised
        base = .22*fault+.08*pit
        rough = 184.-19*pit
        metal = 0.
    else:
        blue = noise(x*2.51,y*.76)
        raised = np.clip((blue+pit*.48-.094)*5.,0,1)
        shape = .22*raised-.17*age
        base = .21*fault+.11*pit
        rough = 123.+84.*raised
        metal = 177.-121*raised
    dye = body+(np.subtract(edge,body)*raised[...,None])
    colour = dye*(1.+base[...,None])+.42*(rgb-rgb.mean((0,1)))
    dy,dx = np.gradient(shape)
    slope = (n[:,:,:2]-127.5)/np.maximum(n[:,:,2:]-127.5,15.)*.61
    slope -= np.stack((dx,dy),axis=2)*cell/120.
    return channels(colour,slope,orm[:,:,0]+54.*np.minimum(0,shape),rough,metal)
