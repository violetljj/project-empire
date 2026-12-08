"""Frostwolf clinker and Solaris reed-trim fleets on the common waterline rig."""
from math import pi, sin

from mesh import plain, tube
from task264_galleon import DECK, IRON, LINEN, OAK, bar, board, canvas, spar
from task264_west_fleet import coaming, helm, planked_body
from task271_fleet_forms import (bow_prop,broadside,canopy,ensign,fire_head,fishing_net,hull,
                                jar_raft,landing,rails,sweeps)
from task274_pilot_buildings import shield
from task274_pilot_longboat import square_sail


def solares_sail(y,floor,h,w):
    reed=plain("Pale dried reeds bound to sail foot",(.405,.295,.142),.85)
    spar("Reed-board mast and lashed collar",(0,y,.19),(0,y,floor+h*1.02),.025,.014,reed,7)
    rows=[]
    for j in range(7):
        v=j/6
        row=[]
        for i in range(11):
            u=i/10
            x=w*(u-.5)*(1-.26*v)
            row.append((x,y+(.132*sin(pi*u)*sin(pi*v)+x*.31),floor+h*(v+.09*sin(pi*u))))
        rows.append(row)
    sail=canvas("Reed-trim strip-sewn sail",rows,[(j in (0,1,3) or (i in (0,9) and j<5))
                                                   for j in range(6) for i in range(10)])
    battens=[spar("Seamed overbound sail batten",r[0],r[-1],.009,.008,reed,5) for r in (rows[0],rows[-1])]
    return ("Sail",(0,y,floor+h),[sail,*battens])


def fishing(groups,w,nord):
    canopy(.38,w*.70,.62,.23,.51,nord)
    groups.append(fishing_net(-.32,.29,1))
    coaming(0,-.19,.28,.42,.224)


def build(role,nord):
    if role=="demolition_raft":
        return jar_raft(nord)
    wide={"fishing_boat":.256,"transport_ship":.446,"war_galley":.342,
          "fire_ship":.315,"cannon_galleon":.453}[role]
    if nord:
        stations=[(-1.15,.041,.435),(-.86,wide*.59,.29),(-.47,wide*.9,.218),
                  (-.10,wide,.192),(.44,wide*.92,.21),(.82,wide*.60,.31),(1.07,.044,.48)]
        planked_body(stations,.107)
        mat=plain("Salted pitch and dark red upper strake",(.104,.048,.029),.70)
        rails(stations,mat)
        tube("Curved scarf timber at stern",[(0,1.03,.39),(0,1.19,.54),(0,1.23,.705)],.024,DECK,sides=7)
    else:
        stations=hull(wide,.121,.38,.33,.53,bow=.136)
        rails(stations,plain("Copper green painted sheer",(.115,.276,.182),.82))
        reed=plain("Tightly bound ochre bulrush",(.389,.240,.092),.88)
        for side in (-1,1):
            points=[(side*(w+.025),y,z-.055) for y,w,z in stations]
            tube("Row of laced flotation bundles",points,.063,reed,sides=8)
            for place in (-.70,-.46,-.21,.05,.32,.55,.77):
                spar("Dark strap station",(side*(wide*.92),place,.131),
                    (side*(wide*.99),place,.243),.012,.010,OAK,5)
    groups=[helm(.86,wide*.71),ensign(.68,.23,.74,nord,l=.28)]
    if role=="fishing_boat":
        fishing(groups,wide,nord)
    elif role=="transport_ship":
        groups.append(landing(.35))
        for k in range(4):
            board("Troop bench",(0,-.44+k*.273,.247),(wide*1.65,.104,.043),DECK)
        canopy(.58,.35,.43,.27,.54,nord)
    elif role=="fire_ship":
        groups.extend(sweeps(3,-.48,.43,wide))
        groups.append(fire_head(-.77,.37,nord))
        canopy(.43,.24,.43,.265,.49,nord)
    else:
        if role=="cannon_galleon":
            groups.extend(broadside(wide,3))
            board("Raised lower guns deck",(0,.34,.281),(wide*1.66,.54,.036),DECK)
        else:
            groups.extend(sweeps(4,-.57,.54,wide))
            groups.append(bow_prop(-.74,.40))
        groups.append(square_sail() if nord else solares_sail(.16,.431,.84,1.17 if role=="cannon_galleon" else .87))
        if nord:
            for side in (-1,1):
                for i in range(3):
                    shield(side*(wide-.019),-.42+i*.325,.239,.113,side*pi/2,DECK,IRON)
    return groups
