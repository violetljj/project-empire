"""Xuan-Yao riverboats: battened fan sails, bamboo joinery and lacquered stern galleries."""
from math import pi, sin

from mesh import plain
from task264_galleon import DECK, OAK, bar, board, canvas, spar
from task264_west_fleet import coaming, helm
from task271_fleet_forms import (bow_prop, broadside, canopy, ensign, fire_head, fishing_net, hull,
                                jar_raft, landing, lantern, rails, sweeps)


def fan(name,y,foot,height,width):
    """An offset lug sail, divided horizontally by tapered, visible bamboo battens."""
    pivot=(0,y,foot+height*.77)
    spar("Axial river mast",(0,y,.21),(0,y,foot+height*1.04),.028,.018,DECK,8)
    rows=[]
    for j in range(7):
        v=j/6
        # The upper leech rakes forward; canvas is full at the belly and narrower at the head.
        leech=.72-.27*v+.075*sin(pi*v)
        luff=-.37+.21*v
        row=[]
        for i in range(8):
            u=i/7
            s=(luff+(leech-luff)*u)*width
            row.append((.64*s+.105*sin(pi*u)*sin(pi*v),y+.79*s+.06,
                        foot+height*(v+.115*u*v+.043*u*(1-v))))
        rows.append(row)
    obj=canvas(name,rows,[j in (0,1,4) for j in range(6) for i in range(7)])
    battens=[spar("Bamboo sail batten",row[0],row[-1],.011 if j not in (0,6) else .016,
                  .007 if j not in (0,6) else .012,DECK,6) for j,row in enumerate(rows)]
    return (name,pivot,[obj,*battens])


def gallery(y,w,l,base,z,paint):
    board("Raised timber afterdeck",(0,y,base+.030),(2*w,l,.063),DECK)
    for s in (-1,1):
        for i in range(5):
            yy=y+l*(i/4-.5)
            bar("Lacquered afterdeck post",(s*w,yy,base),(s*w,yy,z),.028,.029,paint)
        bar("Gallery rail",(s*w,y-l/2,z),(s*w,y+l/2,z),.031,.027,OAK)
    for s in (-1,1):
        lantern(s*w,y-.45*l,z-.105)


def build(key):
    if key=="demolition_raft":
        return jar_raft(True)
    paint=plain("Weathered vermilion hull lacquer",(.255,.053,.027),.70)
    w,front,rear,transom={
        "fishing_boat":(.276,.31,.27,.54), "transport_ship":(.47,.27,.30,.79),
        "war_galley":(.336,.44,.33,.60), "fire_ship":(.37,.34,.33,.61),
        "cannon_galleon":(.445,.37,.43,.66), "treasure_junk":(.485,.50,.54,.84),
    }[key]
    stops=hull(w,.103 if key=="fishing_boat" else .123,front,rear,transom,
               .54 if key=="transport_ship" else .17)
    rails(stops,paint)
    groups=[helm(1.01,rear)]
    if key=="fishing_boat":
        # An inshore sampan; no full mast. Its fishing gear and curved shelter dominate.
        canopy(.37,.225,.61,.224,.46,True)
        groups.extend((fishing_net(-.33,.32,1),ensign(.64,.25,.79,True,l=.25)))
        coaming(0,-.25,.26,.37,.229)
    elif key=="transport_ship":
        groups.extend((landing(.35),ensign(.74,.26,.93,True,l=.30)))
        canopy(.59,.36,.46,.265,.58,True)
        coaming(0,-.06,.67,.81,.245)
        for s in (-1,1):
            board("Long passenger bench",(s*.294,-.08,.281),(.105,.76,.065),DECK)
    elif key=="war_galley":
        groups.extend(sweeps(4,-.53,.48,w))
        groups.extend((bow_prop(-.70,.43),fan("Sail",.21,.39,.63,.91),ensign(.79,.26,.96,True)))
        gallery(.69,.245,.38,.29,.46,paint)
    elif key=="fire_ship":
        groups.extend(sweeps(3,-.49,.42,w))
        canopy(.48,.29,.51,.25,.54,True)
        groups.extend((fire_head(-.72,.37,True),ensign(.76,.27,.83,True,l=.30)))
    elif key=="cannon_galleon":
        groups.extend(broadside(w,3))
        groups.extend((fan("SailFore",-.48,.53,.67,.86),fan("SailMain",.24,.54,.92,1.05),
                       ensign(.84,.33,1.14,True)))
        gallery(.78,.31,.42,.39,.59,paint)
    else:
        # Broad imperial cargo hull with rising stern; the tiered gallery and
        # three separated fans read above, not as a scaled ordinary gun vessel.
        groups.extend(broadside(w,2))
        groups.extend((fan("SailFore",-.76,.49,.64,.62),fan("SailMain",-.19,.58,1.19,.94),
                       fan("SailMizzen",.48,.82,.71,.65),ensign(.89,.77,1.44,True,l=.35)))
        gallery(.77,.343,.52,.49,.75,paint)
        gallery(.79,.261,.39,.72,.938,paint)
        canopy(.80,.326,.46,.79,1.02,True)
        for s in (-1,1):
            board("Raised treasure-court side",(s*.346,.74,.465),(.055,.60,.23),paint)
    return groups
