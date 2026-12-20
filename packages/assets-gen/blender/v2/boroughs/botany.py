"""Botanical cutouts for the farm and arcade atlases, composed in the plant's local frame.
A stroke is a tapered lozenge with a warm ridge. Paint the whole tuft, not
individual alpha-sorted blades. At oblique views many tufts share one draw.
"""
from functools import lru_cache
from math import sin, cos, pi
from random import Random
import numpy as np
from olive_sprays import OLIVES, paint

GARDEN = {'rice_gold', 'rice_sun', 'rice_green', 'rye_gold', 'rye_sun', 'rye_green',
          'vine_ochre', 'vine_green', 'wreath_pearl', 'wreath_violet', 'wreath_wine', 'wreath_zinnia'}
HERBS = GARDEN.union(OLIVES)


class Brush:
    def __init__(self, size, top, root):
        self.scale = size*.01
        y = np.arange(size)[:, None, None]/(size-1)
        self.plate = np.broadcast_to((1.-y)*np.array(top)+y*np.array(root),
                                     (size, size, 3)).copy()
        self.cover = np.zeros((size, size))
        self.size = size

    def mark(self, a, b, width, colour, taper=.7):
        # Squared distance from the spine in a small bounding rectangle.
        x, y = np.array(a)*self.scale
        u, v = np.array(b)*self.scale
        w = width*self.scale
        ext = int(w+2.5)
        box = np.s_[min(self.size,max(0,int(min(y,v))-ext)):min(self.size,max(0,int(max(y,v))+ext)),
                    min(self.size,max(0,int(min(x,u))-ext)):min(self.size,max(0,int(max(x,u))+ext))]
        j, i = np.ogrid[box]
        dx, dy = u-x, v-y
        t = ((i-x)*dx+(j-y)*dy)/max(.0001, dx*dx+dy*dy)
        r = np.clip(t, 0., 1.)
        d = np.hypot(i-x-r*dx, j-y-r*dy)
        radius = w*(1.-taper+taper*np.sqrt(4.*r*(1.-r)))
        alpha = np.clip(radius+.62-d, 0., 1.)
        self.cover[box] = np.maximum(self.cover[box], alpha)
        tint = (.79+.21*r+.13*np.exp(-d/w*3.)-.18*np.minimum(1.,d/w)**2)
        col = self.plate[box]
        col += alpha[...,None]*(tint[...,None]*colour-col)

    def blade(self, start, control, tip, width, colour):
        a, b, c = map(np.array,(start, control, tip))
        p = a
        for j in range(1,9):
            t = j*.125
            q = a*(1.-t)**2+b*(2.*t*(1.-t))+c*t*t
            self.mark(p, q, (.12+sin((t+.2)*pi/1.29))*width, colour, .07)
            p = q

    def stalks(self, rng, crop, stage):
        """Cluster the culms, not the leaves. The wet furrows are visible
        through negative spaces at the bottom and through declining ears."""
        green, warm = stage=='green', stage=='sun'
        if green:
            blades = [(105,131,44), (132,152,54), (161,169,72), (173,169,75)]
        else:
            blades = [(164,117,46), (196,147,53), (191,170,57), (151,148,46)]
        for j in range(20):
            sign = (-1)**j
            x = rng.uniform(16.,84.)
            root = (x,99.6)
            rice = crop=='rice'
            left = j<6
            y = rng.uniform(42.,69.) if left else rng.uniform(15.8,29.)+7.*cos(x*.079+1.)
            top = np.clip(x+rng.uniform(-11.,19.),13.,87.)
            if not rice:
                y += 8.
            knee = (top, y)
            shade = rng.uniform(.67,1.01)
            colour = np.array((121,126,37) if green else (166,123,44))*shade
            self.blade(root,(x,71.),knee,.75,colour)
            for n, h in enumerate((.09,.36,.61)):
                side = sign if n!=1 else -sign
                p = np.array(root)*(1.-h)+np.array(knee)*h
                reach = rng.uniform(5.,28.)
                q = (np.clip(p[0]+side*reach,4.,96.),p[1]-rng.uniform(9.,26.))
                ctrl = p[0]+side*reach*.25, p[1]-rng.uniform(31.,45.)
                self.blade(p,ctrl,q,rng.uniform(.68,1.32),np.array(rng.choice(blades))*shade)
                self.blade(p,ctrl,q,.21,np.array([225,190,81])*shade)
            if left: continue
            lit = np.array((204,187,79) if green else (235,171,60) if warm else (255,198,85))*shade
            # Stagger two ranks of pendant kernels; the outer awns see sky.
            spread = rng.uniform(9.,18.) * (1 if top<29. else -1 if top>71. else sign)
            last = knee
            for m in range(1,16):
                t = m/15
                if rice:
                    tip = top+spread*t, y-32.*t*(1.-t)+8.*t*t
                    d = np.array([spread, -32.+80.*t])
                else:
                    tip = top+.49*spread*t, y-18.*t
                    d = np.array([spread*.49,-18.])
                d /= np.linalg.norm(d)
                wing = np.array([d[1],-d[0]])*((-1)**m)
                stalk = np.array(tip)
                end = stalk+(d+wing)*rng.uniform(1.5,2.08)
                self.mark(last,tip,.68,lit,.03)
                self.mark(stalk,end,1.13,lit*[.65,.51,.43],.44)
                self.mark(stalk-.48,end-.48,.79,lit*1.18,.38)
                self.mark(end-.48,end+d*2.6+wing,.32,(242,202,109),.22)
                last = tip

    def vine(self, rng, fresh):
        for j in range(4):
            x = rng.uniform(17.,84.)
            y = rng.uniform(51.,69.)
            self.mark((x+6.,y-29.), (x,y), 1.25,(201,160,64))
            for q in range(18):
                v = rng.uniform(0.,1.)
                u = x+rng.uniform(-8.,8.)*(1.-.89*v)
                z = y+21*v
                self.mark((u,z+1.), (u-1.,z-1.8),2.65,
                          rng.choice([(125,59,80),(111,51,76),(173,86,91)]),.09)
        for i in range(38):
            x = rng.uniform(14.,86.)
            y = rng.uniform(16.,56.)+4.*cos(.18*x)
            d = rng.uniform(.5,2.6)
            c = rng.choice([(84,106,43), (121,138,49), (161,157,64),
                            (154,161,82) if fresh else (213,164,70)])
            r = rng.uniform(6.,13.)
            for a in [d-1.23,d+1.23,d-.62,d+.62,d]:
                v = 1.-abs(a-d)*.23
                self.mark((x,y),(x+r*cos(a)*v, y+r*sin(a)*v),r*.32,c,.86)
            self.mark((x,y),(x+r*cos(d)*.91,y+r*sin(d)*.91),.43,(193,181,76))

    def bower(self, rng, tint):
        """Back-lit leaf fans, compound flower heads and a few dusty gaps.
        A canopy spreads; a raceme falls from the top edge of its swatch.
        """
        tree = tint == "pearl"
        ochre = (174, 140, 75)
        sprig = [(65,85,42), (88,111,51), (119,137,55), (153,157,66),
                 (184,178,88), (151,167,77)]
        bloom = ([(218,201,150), (238,220,170), (252,243,210), (255,250,228)]
                 if tree else [(116,82,134), (145,95,166), (192,138,184), (215,185,210)])
        if tint == 'wine':
            # Bougainvillea bracts around a cool, dusty leaf mass.
            sprig = [(47,70,55), (58,90,56), (83,110,63), (124,137,60),
                     (162,172,86), (146,155,88)]
            bloom = [(127,47,70), (161,61,91), (211,91,124), (255,173,161)]
        elif tint == 'zinnia':
            bloom = [(151,71,33), (204,81,39), (229,128,49), (252,195,83)]
        # Paired leaves on the hidden woody structure, lightest on the tips.
        for n in range(23 if tree else 12):
            a = rng.uniform(-2.78, -.34)
            p = 50+rng.uniform(-10,10), 72 if tree else 28
            d = rng.uniform(19.,47.)
            q = 50+d*cos(a), (53+d*sin(a) if tree else 28+.42*d*sin(a))
            self.mark(p,q,rng.uniform(.76,1.51),ochre)
            for i in range(12):
                t = rng.uniform(.19,1.04)
                x = p[0]+(q[0]-p[0])*t+rng.uniform(-4.,4.)
                y = p[1]+(q[1]-p[1])*t+rng.uniform(-6.,6.)
                b = a+(-1 if i%2 else 1)*rng.uniform(.32,1.22)
                r = rng.uniform(3.7,10.)
                pal = rng.choice(sprig[:4] if t<.64 else sprig[2:])
                self.mark((x,y),(x+r*cos(b),y+r*sin(b)), r*.326,pal,.92)
        for j in range(19 if tree else 8):
            a = rng.uniform(-2.84, -.36)
            r = rng.uniform(14.,40.)
            x = 50+r*cos(a) if tree else 14+j*10.+rng.uniform(-4.,4.)
            y = 54+r*sin(a) if tree else rng.uniform(19.,38.)
            d = rng.uniform(28.,62.)
            if tint in ('wine','zinnia'):
                # Shortening the lower sprays makes a dense, uneven mass.
                d *= .48 if tint == 'zinnia' else .69
                y -= 4.*sin(j*2.31)
            if not tree:
                self.mark((x,y-8.),(x,y+d),.82,(141,129,53))
            for _ in range(34):
                t = rng.random()
                dx = rng.uniform(-1.,1.)*(11. if tree else (7.-4.7*t))
                if tint in ('wine','zinnia'):
                    dx *= 1.74
                p = x+dx, (y+rng.uniform(-8.,8.) if tree else y+t*d)
                radius = rng.uniform(1.16,3.2)*(1. if tree else 1.-.32*t)
                pigment = rng.choice(bloom[1:] if dx<1.8 else bloom[:3])
                self.mark(p,(p[0]-.75,p[1]+1.9),radius,pigment,.29)

    def output(self):
        # Carry the actual pigments into the transparent fringe so that
        # bilinear filtering and mipmaps do not halo the canopy.
        c = self.plate.copy()
        a = self.cover
        valid = a > .68
        for _ in range(4):
            before = valid.copy()
            for axis, step in ((0,1),(1,1),(0,-1),(1,-1)):
                gain = ~valid & np.roll(before,step,axis)
                c[gain] = np.roll(c,step,axis)[gain]
                valid |= gain
        return np.clip(np.rint(c/3.)*3,0,255).astype('u1'),np.rint(a*255).astype('u1')


@lru_cache(None)
def herb(name, size):
    if name in OLIVES:
        return paint(Brush(size, (140, 154, 91), (79, 92, 51)), name)
    crop, tint = name.split('_')
    rng = Random(126+sorted(GARDEN).index(name))
    brush = Brush(size, (153,153,59) if tint=='green' or crop=='vine' else (224,170,78),
                  (83,72,34))
    if crop=='wreath':
        brush.bower(rng, tint)
    elif crop=='vine':
        brush.vine(rng,tint=='green')
    else:
        brush.stalks(rng,crop,tint)
    return brush.output()


def festoon(k, x, y, z, r, dye):
    """One woody crown, with sprays lying across the sill and falling from it.
    The paired sheets turn with the branch, not with the camera.
    """
    phase = x*1.75 + y*2.32
    for i in range(6):
        a = phase + 2.4*i
        u, v = cos(a), sin(a)
        dx, dy = u*.61*r, v*.61*r
        rise = r*(.18+.34*sin(3.*a+.4))
        k.beam((x,y,z),(x+dx,y+dy,z+rise),.078*r,.068*r,'leaf')
        p, q, t = x+dx*1.1, y+dy*1.1, z+rise
        half = r*(.91+.13*cos(4.1*a))
        tx, ty = -v*half, u*half
        hang = r*(1.72+.41*sin(a)) if dye!='zinnia' else 1.12*r
        pitch = .38 if i%2 else .97
        k.sheet([(p-tx+dx*pitch, q-ty+dy*pitch, t-hang),
                 (p+tx+dx*pitch, q+ty+dy*pitch, t-.88*hang),
                 (p+tx-dx*.63, q+ty-dy*.63, t+.45*r),
                 (p-tx-dx*.54, q-ty-dy*.54, t+.37*r)], 'wreath_'+dye)
