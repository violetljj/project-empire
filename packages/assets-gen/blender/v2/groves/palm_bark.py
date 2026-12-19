"""Two kinds of palm wood: broken leaf bases and narrow abscission rings."""
from math import cos, exp, pi, sin, tau
from random import Random

import numpy as np

from bough import linear


UP = np.array((0.,0.,1.))


def ray(angle):
    return np.array((cos(angle),sin(angle),0.))


class Trunk:
    def __init__(self, variant):
        self.variant = variant
        self.height, self.thick, lean, bow = {
            1: (2.76,.145,(.069,-.105),(-.114,.085)),
            2: (3.25,.103,(.624,-.322),(.161,.127)),
            3: (2.42,.156,(-.336,.121),(.105,-.143)),
        }[variant]
        self.lean, self.bow = np.array(lean), np.array(bow)

    def at(self,t):
        u = max(t,0.)
        x,y = (.5-.5*cos(pi*u))*self.lean + sin(pi*u)*self.bow
        return np.array((x,y,t*self.height))

    def radius(self,t):
        u = max(t,0.)
        return self.thick*(1.05-.18*u+.57*exp(-18*u)+.37*exp(-13*(1.-u)))

    def rough(self,g):
        """Old frond heels in alternating spirals, sharing the zigzag edges.
        Creases are in the mesh, not a stripe texture down a straight tube.
        """
        count, rows = (8,22) if self.variant==1 else (8,19)
        angle = tau/count
        def ring(i,j):
            t = (i+.129*sin(j*4.6+i*2.78))/rows if i else .046/self.height
            direction = ray((j+.5*(i%2))*angle+.048*i)
            width = self.radius(t)*(.977+.042*sin(6.8*j+2.4*i)) if i else .94*self.thick
            return self.at(t)+direction*width
        rings = [[ring(i,j) for j in range(count)] for i in range(rows+1)]
        g.face(rings[0][::-1],'#553621')
        g.face(rings[-1],'#735330')
        for j in range(count):
            g.face([rings[0][j-1],rings[0][j],rings[1][j-1]],'#64412c')
            x = j-rows%2
            g.face([rings[-2][j],rings[-1][(x+1)%count],rings[-1][x]],'#926439')
        for i in range(1,rows):
            for j in range(count):
                x = j-i%2
                a,b = rings[i-1][j],rings[i][(x+1)%count]
                c,d = rings[i+1][j],rings[i][x]
                t = (i+.18*sin(j+4.3*i)+.14)/rows
                r = self.radius(t)+.004+.006*sin(7.7*j+2.41*i)
                crest = self.at(t)+ray((x+.5+.5*(i%2))*angle+.048*i)*r
                dark = i<=2 or i>=rows-3
                worn = (i+3*j)%5 in (0,2)
                colours = (('#563a28','#805732','#735033','#563721') if dark else
                           ('#805c3f','#a17a54','#916b47','#79523a') if worn else
                           ('#765339','#956e49','#886444','#6e4833'))
                for p,q,tone in zip((a,b,c,d),(b,c,d,a),colours):
                    g.face([p,q,crest],tone)

    def smooth(self,g,lod):
        """Low relief collars on island palms; the forest proxy retains
        the bowed centreline and the same root and head attachment points.
        """
        coastal = self.variant==2
        knots = [(-.090/self.height,1.13,'#483223'),(.013/self.height,1.19,'#69452b'),
                 (.052/self.height,1.12,'#755130')]
        if not lod:
            knots.append((.084/self.height,1.053,'#82613a'))
        if lod:
            for i in range(1,14):
                knots.append((i/14,1.+.051*(i%2),
                              ('#876848' if i%2 else '#674b36') if coastal else
                              ('#72503d' if i%2 else '#906947')))
        else:
            for i,t in enumerate((.048,.09,.147,.215,.271,.319,.386,.477,
                                  .513,.602,.64,.705,.766,.80,.865,.911,.953)):
                collar = 1.059+.043*sin(i*4.19)
                tone = ('#87684e','#7d5f44','#795945','#927556')[i%4]
                knots.extend(((t-.011,.998,tone),(t-.003,collar,'#8e704d'),
                              (t,collar-.019,'#533421'),(t+.008,.997,'#664633')))
        knots.append((1.,1.,'#6c4223'))
        g.twig([self.at(t) for t,_,_ in knots],
               [self.radius(t)*r for t,r,_ in knots],
               [colour for _,_,colour in knots],6 if lod else 12)
        if not lod:
            self.scars(g)

    def scars(self,g):
        # Broken oblique arcs interrupt the regular rings. Their two ends
        # turn back into the stem like the edges of a peeled leaf base.
        for i,t in enumerate((.105,.234,.392,.485,.644,.782,.853,.922)):
            def point(j,d,r):
                z = t+d+.007*sin(j*.71+3.57*i)+.001*(j-3)
                theta = i*2.399+(j-3)*.423
                scale = (.865 if j in (0,6) else r)
                return self.at(z)+ray(theta)*self.radius(z)*scale
            for j in range(6):
                a,b = point(j,0.,1.054),point(j+1,0.,1.054)
                g.face([point(j,-.008,.90),point(j+1,-.008,.90),b,a],'#523321')
                g.face([a,b,point(j+1,.006,.91),point(j,.006,.91)],'#876341')

    def roots(self, g):
        """A fibrous skirt, its top ring buried inside the leaf bases.

        Palm roots form a low hummock rather than the separate buttresses of an
        oak. Only the palms that retain old leaf scales need a separate skirt.
        """
        phase = self.variant*1.43
        n = 32
        levels = [(-.09, 1.78, '#493020'), (.02, 1.75, '#6b4833'),
                  (.084, 1.61, '#7b5135'), (.128, 1.50, '#7f583c'), (.20, .81, '#60412b')]
        points, colours = [], []
        for z, width, colour in levels:
            for i in range(n):
                a = i*tau/n + .51*z
                vein = .57*sin(5*a+phase) + .27*sin(7*a-.36*phase) + .16*cos(11*a+phase)
                s = (1. + .12*vein + .053*sin(3*a+phase+z*7.))
                d = z if z < 0. else z*(1.+.24*vein)
                pos = self.at(d/self.height) + ray(a)*self.thick*width*s
                points.append(pos)
                colours.append(linear(colour)*(.98+.46*vein))
        g.wood.sweep(points, colours, n)

    def build(self,g,lod):
        if lod or self.variant==2:
            self.smooth(g,lod)
        else:
            self.rough(g)
            self.roots(g)
        rng = Random(632+self.variant)
        # Splintered sheaths left under the green crown.
        for i in range(12):
            u = i*2.399
            t = .851+.009*i
            outer = ray(u)
            side = ray(u+pi/2)
            low = self.at(t)+outer*self.thick*.67
            neck = self.at(t+.064)+outer*self.thick*1.21
            tip = neck+outer*rng.uniform(.047,.17)+UP*rng.uniform(.079,.235)
            l,r = neck-.073*side,neck+.073*side
            if lod:
                if i%2:
                    g.twig([low,tip],[.082,.017],'#936431',3)
                continue
            heel = neck+outer*.061-UP*.019
            g.face([low,r,heel],'#79472a')
            g.face([low,heel,l],'#684226')
            g.face([r,tip,heel],'#a2743f')
            g.face([l,heel,tip],'#8c6035')
            g.face([l,tip,r,low],'#694228')
