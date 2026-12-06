"""Oasis fleet with sewn high-prowed hulls, lateen silhouettes and striped shade."""
from math import pi, sin

from building_fittings import team_cloth
from mesh import plain, profile_z, tube
from task264_galleon import DECK, LINEN, OAK, bar, board, canvas, spar
from task264_west_fleet import coaming, helm
from task271_fleet_forms import (bow_prop, broadside, canopy, ensign, fire_head, fishing_net, hull,
                                jar_raft, landing, rails, sweeps)


def lateen(name,y,foot,h,w):
    pivot=(0,y,foot+.71*h)
    spar("Raked dhow mast",(0,y+.08,.225),(0,y-.035,foot+.96*h),.026,.016,DECK,8)
    def xyz(u,v):
        along=-.48+(1.13-.68*v)*u+.19*v
        return (.76*along*w+.075*sin(pi*u)*sin(pi*v),y+.77*along*w+.050,
                foot+h*(.06*u+v*(1.09-.97*u)))
    rows=[[xyz(i/8,j/6) for i in range(9)] for j in range(7)]
    face=canvas("Broad lateen with sewn stripe",rows,[j in (1,2) or (j==5 and i<5)
                 for j in range(6) for i in range(8)])
    yard=spar("Long sloping yard",rows[-1][0],rows[-1][-1],.019,.012,OAK,7)
    return name,pivot,[face,yard]


def prow(stops):
    w=stops[1][1]; y,_,z=stops[0]
    for s in (-1,1):
        tube("Raised dhow prow cheek",[(s*w,-.86,.255),(s*.09,y+.045,z-.012),
             (s*.031,y-.075,z+.110)],.020,DECK,sides=6)


def bins(y):
    for s in (-1,1):
        x=.14*s
        board("Linen bale",(x,y,.30),(.236,.33,.144),LINEN)
        for d in (-.08,.09):
            board("Woven bale lashing",(x,y+d,.375),(.235,.028,.009),OAK)


def build(key):
    if key=="demolition_raft":
        return jar_raft(False)
    w,front,rear,transom={
        "fishing_boat":(.247,.32,.27,.19),"transport_ship":(.437,.255,.34,.48),
        "war_galley":(.289,.42,.33,.22),"fire_ship":(.329,.35,.36,.26),
        "cannon_galleon":(.419,.37,.46,.52),"mamluk_dhow":(.325,.465,.43,.26),
    }[key]
    ivory=plain("Limewashed sheer band",(.62,.52,.37),.83)
    stops=hull(w,.094 if key=="fishing_boat" else .121,front,rear,transom,
               .44 if key=="transport_ship" else .064)
    rails(stops,ivory)
    if key!="transport_ship":
        prow(stops)
    groups=[helm(.99,rear)]
    if key=="fishing_boat":
        groups.extend((lateen("Sail",-.13,.25,.51,.91),fishing_net(.11,.27,1),
                       ensign(.68,.28,.66,False,l=.25)))
        for x,y in ((-.085,.41),(.099,.46)):
            profile_z("Broad woven catch bowl",[(.067,.228),(.105,.295),(.098,.314),
                      (.077,.304)],DECK,center=(x,y),sides=10,cap=True)
    elif key=="transport_ship":
        canopy(.55,.32,.59,.26,.55,False)
        groups.extend((landing(.34),ensign(.77,.29,.91,False,l=.29)))
        coaming(0,-.19,.62,.81,.241)
        for s in (-1,1):
            board("Open-deck side bench",(s*.263,-.12,.27),(.085,.77,.054),DECK)
    elif key=="war_galley":
        groups.extend(sweeps(4,-.46,.48,w))
        groups.extend((bow_prop(-.68,.402),lateen("Sail",.13,.35,.62,.90),
                       ensign(.77,.27,.84,False)))
    elif key=="fire_ship":
        groups.extend(sweeps(3,-.41,.45,w))
        canopy(.38,.26,.57,.25,.49,False)
        groups.extend((fire_head(-.73,.36,False),ensign(.71,.29,.78,False)))
    elif key=="cannon_galleon":
        groups.extend(broadside(w,3))
        groups.extend((lateen("SailFore",-.44,.49,.68,.87),lateen("SailMain",.23,.52,.86,.99),
                       ensign(.82,.33,1.04,False)))
        canopy(.78,.291,.36,.39,.62,False)
    else:
        # A high-ended, deep merchant runner with one uninterrupted great sail;
        # unlike either the oared galley or the two-masted heavy gun ship.
        groups.extend((lateen("SailGreat",-.10,.38,1.19,1.70),bow_prop(-.68,.39),
                       ensign(.86,.36,1.12,False,l=.34)))
        bins(.10)
        canopy(.61,.234,.42,.32,.555,False)
        for s in (-1,1):
            spar("High stern trading gallery rail",(s*.24,.49,.457),(s*.14,.94,.57),
                 .020,.017,DECK,7)
    return groups
