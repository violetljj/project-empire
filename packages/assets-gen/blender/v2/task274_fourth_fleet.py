"""Imperial Mediterranean galleys and timber-built craft of the iron guild."""
from math import cos, pi, sin

from building_fittings import team_cloth
from mesh import mesh, plain, profile_z, tube
from task264_galleon import BRONZE, DECK, LINEN, OAK, bar, board, canvas, spar
from task264_west_fleet import coaming, helm, oar, strip
from task271_fleet_forms import (bow_prop, broadside, ensign, fire_head, fishing_net,
                                hull, jar_raft, landing, rails, sweeps)


def sail(y, h, width, byz):
    # Long sloping Mediterranean yard versus the square, reef-banded cog sail.
    foot=.39
    spar("Shrouded sail mast",(0,y,.21),(0,y,foot+h),.029,.016,DECK,7)
    def point(u,v):
        if byz:
            d=(u-.5)*width*(1-.82*v)
            return (d+.18*width*v,y+d*.82-.121*sin(pi*u)*sin(pi*v),foot+h*(v+.20*u))
        x=(u-.5)*width*(1-.12*v)
        return (x,y+.28*x-.14*sin(pi*u)*sin(pi*v),foot+h*v+.07*(1-v)*cos(pi*u)**2)
    rows=[[point(i/9,j/6) for i in range(10)] for j in range(7)]
    dyed=[(i in (0,1) or j==0 if byz else i in (1,7) or j==5) for j in range(6) for i in range(9)]
    face=canvas("Strip-sewn imperial sail" if byz else "Broad guild cog sail",rows,dyed)
    a,b=(rows[0][0],rows[-1][-1]) if byz else (rows[-1][0],rows[-1][-1])
    yard=spar("Long raking yard" if byz else "Furled halyard rail",a,b,.024,.013,OAK,7)
    return "Sail",(0,y,foot+h),[face,yard]


def stern_shelter(y,half,length,byz,high,*,signal=False):
    floor=.29 if high else .24
    top=.69 if high else .48
    for side in (-1,1):
        for sign in (-1,1):
            spar("Timber gallery stanchion",(side*half*.91,y+sign*length*.42,floor),
                 (side*half*.91,y+sign*length*.42,top),.020,.016,DECK,6)
    crest=plain("Imperial oxblood canvas",(.33,.051,.042),.9) if byz else OAK
    rows=[]
    for j in range(5):
        row=[]
        for i in range(7):
            u=(i-3)/3
            z=top+(.113*(1-u*u) if byz else .097*(1-abs(u)))
            row.append((u*half,y+(j/4-.5)*length,z))
        rows.append(row+[(x,yy,z-.019) for x,yy,z in reversed(row)])
    strip("Barrel-vaulted stern awning" if byz else "Oak weather house",rows,crest)
    if signal:
        # No main sail on these workboats. Drape a separate owner's cloth across
        # one roof bay, with forked ends dropping outside both gunwales. Neither
        # the cabin nor the bare hull is recoloured with the pennon.
        sections=[]
        for u in (-1.04,-1.,-.67,-.33,0,.33,.67,1.,1.04):
            roof=(.113*(1-u*u) if byz else .097*(1-abs(u)))
            z=top+(.016+roof if abs(u)<=1 else -.161)
            span=length*(.285 if abs(u)<1.04 else .308)
            mid=y-.09*length+.022*u
            sections.append([(u*half,mid-span,z),(u*half,mid,z+(.048 if abs(u)>1 else 0)),
                             (u*half,mid+span,z)])
        surface=[v for row in sections for v in row]
        cloth=surface+[(x,y,z-.006) for x,y,z in surface]
        count=len(surface)
        quads=[(3*j+i,3*j+i+1,3*j+i+4,3*j+i+3) for j in range(len(sections)-1) for i in (0,1)]
        edge=[*range(0,count,3),count-2,*range(count-1,0,-3),1]
        faces=quads+[tuple(count+k for k in reversed(face)) for face in quads]
        faces += [(a,b,b+count,a+count) for a,b in zip(edge,edge[1:]+edge[:1])]
        mesh("Fork-ended signal cloth over the shelter",cloth,faces,team_cloth())
    for side in (-1,1):
        if byz:
            bar("Gilt canopy hem",(side*half,y-length*.51,top),(side*half,y+length*.51,top),.018,.024,BRONZE)
        else:
            for j in range(4):
                board("Lap-sided weather screen",(side*half*.94,y,top-.14+j*.043),
                      (.031,length*.9,.037),DECK)


def goods(byz,y):
    for i in (-1,0,1):
        x=i*.113
        if byz:
            profile_z("Amphora lashed below gunwale",[(.040,.24),(.066,.30),(.066,.337),(.026,.378)],
                      plain("Oxide amphora",(.36,.102,.045),.82),center=(x,y),sides=8,cap=True)
        else:
            board("Copper-pinned sea chest",(x,y,.304),(.103,.209,.156),OAK)
            for yy in (-.061,.064):
                board("Chest cord",(x,y+yy,.387),(.104,.024,.014),LINEN)


def gallery(width, byz):
    for side in (-1,1):
        for i in range(4):
            y=(i-1.5)*.23
            x=side*width*.91
            # Overlapping oxhide roundels versus the guild's black iron straps.
            if byz:
                spar("Gilt circular shield edge",(x,y,.251),(x+side*.029,y,.251),.077,.079,BRONZE,12)
                spar("Oxblood shield boss",(x+side*.030,y,.251),(x+side*.051,y,.251),
                     .061,.024,plain("Imperial oxblood leather",(.292,.049,.034),.72),10)
            else:
                board("Tar-dark clinker brace",(x,y,.183),(.030,.048,.127),OAK)


def build(key, style):
    byz=style=="byzantine_med"
    if key=="demolition_raft":
        groups=jar_raft(False)
        goods(byz,.48)
        if not byz:
            from task280_guild_vehicle_iron import vessel
            vessel([(-.80,.18,.155),(-.56,.35,.148),(.22,.39,.143),(.74,.23,.159)],raft=True)
        for side in (-1,1):
            bar("Gilt supply barge rails" if byz else "Iron-banded raft beam",
                (side*.286,-.48,.189),(side*.283,.53,.204),.039,.042,BRONZE if byz else OAK)
        return groups
    profile={"fishing_boat":(.246,.315,.279),"transport_ship":(.424,.268,.330),
             "war_galley":(.301,.408,.438),"fire_ship":(.312,.385,.338),
             "cannon_galleon":(.436,.424,.548),"dromon_fire_ship":(.341,.551,.502)}
    width,prow,stern=profile[key]
    if not byz: width*=1.07
    stops=hull(width,.103 if byz else .132,prow,stern,.17 if byz else .64,
               .43 if key=="transport_ship" else .073 if byz else .29)
    if not byz:
        from task280_guild_vehicle_iron import vessel
        vessel(stops)
    rails(stops,plain("Imperial vermilion sheer",(.40,.059,.033),.79) if byz else
          plain("Tarred red-brown wale",(.174,.065,.032),.75))
    if byz:
        for side in (-1,1):
            tube("Clipped gilded prow",[(side*width*.57,-.859,.257),(side*.091,-1.015,prow*.94),
                                       (side*.035,-1.176,prow+.064)],.014,BRONZE,sides=6)
    else:
        for side in (-1,1):
            bar("Cog stern knee",(side*width*.89,.72,.281),(side*width*.51,1.04,stern+.09),.037,.055,DECK)
    low_rig=key in {"fire_ship","transport_ship","fishing_boat"}
    groups=[helm(.974,stern),ensign(.75 if low_rig else .77,.29,1.00 if low_rig else .81,True,
                                    x=-width*.42,l=.44 if low_rig else .237)]
    if key=="fishing_boat":
        groups.append(fishing_net(-.23,.29,1))
        stern_shelter(.48,.18,.35,byz,False,signal=True)
        goods(byz,-.16)
        coaming(0,.09,.28,.23,.24)
    elif key=="transport_ship":
        groups.append(landing(.338))
        stern_shelter(.69,.31,.45,byz,False,signal=True)
        coaming(0,-.08,.58,.64,.233)
        goods(byz,-.22)
    elif key=="cannon_galleon":
        groups.extend(broadside(width,3))
        groups.append(sail(-.12,.91,1.12,byz))
        stern_shelter(.65,.268,.44,byz,True)
    elif key=="war_galley":
        groups.extend(sweeps(4,-.53,.47,width))
        groups.extend((bow_prop(-.73,.398),sail(.24,.73,.93,byz)))
        gallery(width,byz)
    else:
        count=5 if key=="dromon_fire_ship" else 3
        groups.extend(sweeps(count,-.56,.45,width))
        groups.append(fire_head(-.76,.42,False))
        stern_shelter(.60,.225,.44,byz,True,signal=low_rig)
        if key=="dromon_fire_ship":
            groups.append(sail(.15,.72,.82,True))
            for side in (-1,1):
                for i in range(3):
                    groups.append(oar(side,6+i,-.32+i*.225,width*.93,.391,.35))
            gallery(width,True)
            for side in (-1,1):
                spar("Bronze lion mane",(side*.06,-.942,.492),(side*.119,-.823,.726),
                     .040,.011,BRONZE,6)
    if not byz:
        from task280_guild_vehicle_iron import black_prop
        for joint,_,parts in groups:
            if joint.startswith("Broadside") or joint=="Nozzle":
                for prop in parts:
                    if prop.name.startswith(("Painted display gun","Blunt theatrical mouth")):
                        black_prop(prop)
    return groups
