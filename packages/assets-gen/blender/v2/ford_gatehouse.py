"""High-water arch: a raised spring, bell lantern and the shield of the ford.

Only the clear opening between two stores. No new pier, step or prop on
the cart road. All bearings are relative to the stores' 1.302 high spring.
"""
from math import cos, pi, sin
from random import Random
from ford_gallery import DECK, SPRING
from ford_masonry import arch
from ford_quays import belfry
from ford_elm_grove import spray


def badge(k, front, h, size):
    """The keel of a river boat in the negative space of the shield."""
    shape = [(0,-.461),(.234,-.267),(.339,-.037),(.345,.294),
             (.067,.277),(0,.355),(-.067,.277),(-.345,.294),
             (-.339,-.037),(-.234,-.267)]
    def plaque(scale, y, dye):
        ring = [(x*scale*size,y*front,h+z*scale*size) for x,z in shape]
        k.extrude(ring[::-front],(0,.037*front,0),dye)
    plaque(1.,.996,'gold')
    plaque(.825,1.032,'bluecloth')
    for s in (-1,1):
        k.beam((0,1.08*front,h-.222*size),(s*.192*size,1.08*front,h+.086*size),
               .047*size,.043,'gold')
        k.beam((s*.193*size,1.08*front,h+.086*size),(s*.041*size,1.08*front,h-.022*size),
               .047*size,.043,'linen')
    k.box((0,1.081*front,h+.051*size),(.043*size,.047,.303*size),'gold')


def portal(k, w):
    r = w*.5+.027
    n = 4*w+7
    lift = .23+.083*w
    top = DECK-SPRING+lift
    rise = .57+.073*w+lift
    arch(k,r,rise,0,top-.068,n,.751,True,29+w)
    belfry(k,w,top)
    for side in (-1,1):
        # Stone on edge above the vault, not an enlarged version of the
        # neighbouring flat lintel. Its crown meets the projecting keystone.
        def roll(a,delta):
            d = .193 + delta
            return ((r+d)*cos(a),.94*side,(rise+d)*sin(a))
        for i in range(n):
            a,b = i*pi/n,(i+1)*pi/n
            k.beam(roll(a,0),roll(b,0),.088,.087,'sill')
            k.beam(roll(a,.046),roll(b,.046),.053,.082,'fossil')
        k.box((0,.972*side,top+.065),(.483,.13,.417),'quarry')
        badge(k,side,top+.084,min(1.,w*.714))
        for direction in (-1,1):
            # Split timber knees pick up the higher plinth. On broad archways
            # there are planting pockets beside the bell's two cheeks.
            x = direction*w*.5
            k.beam((x,.886*side,top-lift-.116),
                   (.641*x,.882*side,top-.111),.11,.132,'oak')
            k.box((.834*x,.915*side,top-.135),(.247,.21,.151),'cut')
            if w == 1:
                continue
            rng=Random(446+w+side+direction*3)
            for i in range(5):
                t = rng.uniform(.46,.87)
                y = (.937-.152*rng.random())*side
                z = top+.211-.094*i+.15*sin(i+direction)
                spray(k,rng,(x*t,y,z),.117,.164,'leaf','turf' if i%3 else 'herb')
