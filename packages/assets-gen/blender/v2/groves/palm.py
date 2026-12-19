"""Date, wind-bent coast palm and a short, weathered grove palm.

Each level samples the same branches, rather than replacing the crown
with a cross of cards. The centre column is always the curved midrib.
"""
from math import cos, pi, sin, tau
from random import Random

import numpy as np

from bough import unit
from palm_bark import UP, Trunk, ray
from palm_leaf import UV, foliage


# Leaves, bearing, reach, lift, tip height, spread, age. Lower whorls carry
# the old fronds; only the unfurling green spears rise above the whole crown.
CROWNS = {
    1: (
        (4,.06,1.05,.41,-1.19,.54,('jade','dry','jade','sea')),
        (7,.48,1.74,.85,-.69,.66,('jade','sea','jade','lime')),
        (6,.15,1.47,1.18,.21,.61,('lime','sea','jade')),
        (3,.72,.91,1.39,.88,.51,('lime','sea','rush')),
        (1,2.8,.38,1.24,1.34,.33,('bud',)),
    ),
    2: (
        (3,.91,1.09,.34,-1.42,.58,('dry','jade','jade')),
        (6,.17,1.78,.76,-.85,.70,('sea','jade','sea')),
        (5,.86,1.59,1.11,.09,.68,('sea','jade','lime','sea','sea')),
        (2,2.32,1.07,1.32,.94,.49,('sea','lime')),
        (1,.42,.56,1.15,1.17,.32,('rush',)),
    ),
    3: (
        (4,1.94,.99,.45,-1.14,.49,('dry','jade','dry','jade')),
        (6,-.26,1.63,.68,-.72,.64,('jade','sea','jade')),
        (5,.49,1.41,1.12,.18,.64,('lime','jade','lime')),
        (3,1.21,1.06,1.31,.85,.51,('lime','bud','jade')),
        (1,3.72,.42,1.19,1.13,.31,('lime',)),
    ),
}


def frond(g,base,angle,reach,lift,tip,width,age,wind,rng,lod):
    along = ray(angle)
    across = ray(angle-pi/2)
    curve = rng.uniform(-.23,.23)
    twist = rng.uniform(-.57,.57)
    flip = rng.randrange(2)
    # The last controls run *past* the outer tip. Gravity turns the rachis
    # down at the end while the more upright, still folded spear barely bows.
    a = base
    b = base+along*(.28*reach)+UP*lift
    spear = reach<.62
    c = (base+along*((.76 if spear else 1.073)*reach)+UP*((.69 if spear else .84)*lift+.28*tip)
         +across*curve+wind*.33)
    d = base+along*reach+UP*tip+wind+across*(.47*curve)
    def row(t):
        s = 1.-t
        mid = a*s**3 + 3.*b*s*s*t + 3.*c*s*t*t + d*t**3
        axis = unit((b-a)*s*s+2*(c-b)*s*t+(d-c)*t*t)
        normal = unit(np.cross(across,axis))
        tilt = twist*(.23+.84*t)+.113*sin(7*t+angle)
        wing = np.cross(axis,normal)*cos(tilt) + normal*sin(tilt)
        # Arch the pinnae off the rachis. Let old blades droop; the fresh
        # leaflets still meet in a V along the emerging spear.
        sag = (.33 if spear else -.38 if age=='dry' else -.27)
        fall = normal*sag - (.028 if spear else .145)*UP
        half = width*.50*(.39+.67*sin(pi*t)**.62)
        return [mid+half*(u*wing+abs(u)**1.53*fall)
                for u in ((-1.,0.,1.) if lod else (-1.,-.5,0.,.5,1.))]

    grid = [row(i/12) for i in range(0,13,2 if lod else 1)]
    x,y,r,v = UV[age]
    g.patch(grid,(r,y,x,v) if flip else (x,y,r,v))
    # A rounded petiole gives the inner crown weight in silhouette. Its tip
    # is buried in the painted rib, not left dangling in empty alpha.
    tone = {'jade':'#546231','sea':'#596836','lime':'#798b41',
            'dry':'#916a35','bud':'#8d9745','rush':'#64843f'}[age]
    if lod:
        g.twig([a,grid[1][1]],[.047,.022],['#805630',tone],3)
    else:
        g.twig([level[2] for level in grid[:4]],[.054,.044,.030,.013],
               ['#56371e','#735727',tone,tone],4)


def fruit(g,trunk,lod):
    """Low-hanging dates sheltered by the skirt, or a clutch of green nuts."""
    heart = trunk.at(.989)
    if trunk.variant==2:
        for i in range(5):
            offset = ray(i*2.399)*(.107+.022*i)
            top = heart+offset*.57
            low = heart+offset*1.47-UP*(.23+.046*(i%3))
            mid = top*.37+low*.63
            if lod:
                g.twig([top,mid,low],[.036,.11,.071],'#878237',3)
            else:
                g.twig([top,mid,low,low-.058*UP],[.038,.117,.092,.031],
                       ['#5b5822','#999135','#797527','#624728'],5)
        return

    for i in range(2):
        angle = (-1.91,.38)[i] if trunk.variant==1 else (-.82,2.1)[i]
        arm = ray(angle)
        elbow = heart+arm*.31+UP*.016
        high = heart+arm*.457-UP*(.32+.085*i)
        low = high-UP*.246
        g.twig([heart,elbow,high],[.033,.024,.018],'#ae7728',3)
        if lod:
            g.twig([high,high-.09*UP,low],[.061,.129,.037],
                   ['#805426','#c87d23','#83421e'],4)
        else:
            g.twig([high,high-.117*UP,low],[.08,.094,.039],'#773916',5)
            for j in range(11):
                u = j/11
                p = (high*(1.-u)+low*u)+ray(j*2.399)*(.087-.038*u*u)
                g.twig([p+.045*UP,p,p-.069*UP],[.016,.045,.024],
                       ['#b76516','#df8d21' if j%3 else '#c07117','#8e451c'],4)


def build(g,variant,lod):
    trunk = Trunk(variant)
    trunk.build(g,lod)
    rng = Random(6617+variant)
    wind = {1:(.033,-.082),2:(.21,.064),3:(-.177,.054)}[variant]
    for layer,(n,start,reach,lift,tip,width,ages) in enumerate(CROWNS[variant]):
        for i in range(n):
            angle = start+tau*(i+rng.uniform(-.14,.14))/n
            base = trunk.at(.977+.007*layer)+ray(angle)*.058
            frond(g,base,angle,reach*rng.uniform(.938,1.061),lift*rng.uniform(.89,1.106),
                  tip*rng.uniform(.82,1.118),width*rng.uniform(.95,1.095),ages[i%len(ages)],
                  np.array((*wind,0.))*rng.uniform(.65,1.29),rng,lod)
    fruit(g,trunk,lod)
