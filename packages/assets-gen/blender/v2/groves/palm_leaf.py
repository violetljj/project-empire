"""Feather palms, painted from the petiole (top) towards the tip (bottom).

The long strips use different leaf spacing and age, not just different tints.
Pairing and small groups make gaps survive the reduced shadow and colour mips.
"""
from random import Random

import numpy as np
from PIL import Image


UV = {
    'jade': (0., 0., .25, 1.),
    'lime': (.25, 0., .50, 1.),
    'sea': (.50, 0., .75, 1.),
    'bud': (.75, 0., .875, .5),
    'rush': (.875, 0., 1., .5),
    'dry': (.75, .5, 1., 1.),
}


def pinna(image, side, y, length, rise, arch, half, base, glint, worn):
    """One leaflet and its midrib. Paint a sunward and a shadowed half."""
    h, w = image.shape[:2]
    # A little overlap under the rachis keeps even the finest tips anchored.
    start = .5-side*.012
    end = start + side*length
    x0, x1 = int(w*min(start,end)), int(w*max(start,end))+1
    y0, y1 = int(h*(y-half-.01)), min(h, int(h*(y+rise+abs(arch)+half))+2)
    part = image[y0:y1, x0:x1]
    t = np.clip((((np.arange(x0, x1)+.5)/w-start)*side/length)[None,:], 0., 1.)
    height = (np.arange(y0, y1)[:,None]+.5)/h
    mid = y + rise*t + arch*4*t*(1.-t) + .003*np.sin(8*t)
    radius = half*(.72+.57*np.sin(np.pi*t))*(1.-t**2.3)
    q = (height-mid)/np.maximum(radius, .00001)
    inside = np.abs(q)<1.
    a, u = q[inside], np.broadcast_to(t, q.shape)[inside]
    # Longitudinal glints follow the fold. Avoid uncorrelated pixel grain,
    # which turns into noise when a whole canopy covers only a few pixels.
    light = .93+.13*(a<0.)-.13*np.abs(a)+.095*np.sin(13*a+3*u)
    light += .08*np.sin(30*a+u*7.) + .18*np.exp(-140*a*a)
    light *= .69+.41*np.sqrt(u)
    colour = light[:,None]*base + (glint*u)[:,None]*[23.,17.,4.]
    if worn:
        edge = np.clip((u-.79-.054*a)*5.,0.,1.)[:,None]
        colour = colour*(1.-edge) + edge*[160.,120.,61.]
    part[inside,:3] = np.clip(colour, 0., 255.)
    part[inside,3] = 255


def spray(image, rng, shade, count, name):
    h, w = image.shape[:2]
    dry = name=='dry'
    young = name in ('bud','rush')
    for side in (-1,1):
        # A nick through an old leaflet, a whole missing pair on the outer
        # wind-beaten sails. The opposite side needn't suffer the same tear.
        nick = rng.randrange(count//3, count-2)
        for i in range(count):
            if (name=='sea' and i==nick) or (dry and rng.random()<.17):
                continue
            t = (i+rng.uniform(-.14,.14)+.18*side)/count
            y = .106+.81*t
            if i%4 in (0,3):
                y += (.14 if i%4==0 else -.14)/count
            span = (.15+.31*np.sin(np.pi*max(0.,t)**.87)**.66)*(1.-t**5*.60)
            span *= rng.uniform(.89,1.055)
            if i==nick-1 and not young:
                span *= .55
            reach = (.08+.059*np.sin(t*3.2))*rng.uniform(.84,1.18)
            reach = min(.97-y,reach)
            palette = np.array(shade)*rng.uniform(.83,1.15)
            palette += rng.uniform(-1.,1.)*np.array([12.,5.,-4.])
            worn = dry or (not young and rng.random()<.075)
            pinna(image,side,y,span,reach,rng.uniform(-.027,.014),
                  rng.uniform(.44,.62)/count,palette,rng.uniform(.45,1.),worn)

    # A raised centre with a dark contact line either side and a fine lance
    # past the last pinnae. Its shading bridges into the modelled petiole.
    yy, xx = np.mgrid[:h,:w]
    t = (yy+.5)/h
    offset = (xx+.5)/w-.5
    tail = 1.-np.clip((t-.955)/.039,0.,1.)
    radius = (.014+.037*(1.-t)**2+.027*np.exp(-((t-.94)*17)**2))*tail
    keep = (np.abs(offset)<radius)&(t>.008)
    u = offset[keep]/radius[keep]
    value = (.71+.29*(u<0.)+.14*np.cos(7.*u)-.23*np.abs(u))
    body = np.array([170.,130.,77.] if dry else [137.,146.,73.])
    image[keep,:3] = value[:,None]*body
    image[keep,3] = 255


def foliage():
    raw = np.zeros((1024,1024,4),dtype=np.uint8)
    for seed,(name,tone,n) in enumerate((
            ('jade',(41,86,57),25), ('lime',(82,121,56),26),
            ('sea',(47,110,75),22), ('bud',(112,139,60),18),
            ('dry',(141,98,55),17), ('rush',(69,128,79),19))):
        x,y,r,b = [int(1024*f) for f in UV[name]]
        spray(raw[y:b,x:r],Random(5083+seed),tone,n,name)
    # The shared sheet is embedded in all six GLBs. Group near-identical
    # pigments for the PNG filter without changing any cutout texels.
    raw[:,:,:3] = np.minimum(255.,np.rint(raw[:,:,:3]*.25)*4.)
    return Image.fromarray(raw)
