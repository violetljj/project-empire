"""National siege-carriage exteriors around retained wheels and display props."""
from math import pi, sin

import numpy as np
from mathutils import Vector

from building_fittings import team_cloth
from mesh import mesh, plain, profile_z, tube
from single_mesh import Glb
from task264_galleon import DECK, IRON, LINEN, OAK, bar, board, display_muzzle, spar
from task271_fleet_forms import ensign


def donor_parts(path,key,speed):
    source=Glb(path)
    doc=source.document
    part,=doc["meshes"][0]["primitives"]
    attr=part["attributes"]
    skin,=doc["skins"]
    labels=np.asarray([doc["nodes"][i]["name"] for i in skin["joints"]])
    weights=source.array(attr["WEIGHTS_0"])
    joints=source.array(attr["JOINTS_0"])
    name=labels[np.take_along_axis(joints,weights.argmax(1)[:,None],axis=1)[:,0]]
    pts=source.array(attr["POSITION"])[:,[0,2,1]].astype(float)
    pts[:,1]*=-1
    tris=source.array(part["indices"]).reshape(-1,3)
    acc=source.source_accessors[skin["inverseBindMatrices"]]
    inverse=np.frombuffer(source.view(acc["bufferView"]),dtype="<f4",count=16*acc["count"],
                          offset=acc.get("byteOffset",0)).reshape(-1,4,4).transpose(0,2,1)
    pivots=np.linalg.inv(inverse)[:,:3,3][:,[0,2,1]]
    pivots[:,1]*=-1
    groups=[]
    for tag,pivot in zip(labels,pivots,strict=True):
        if tag!="Mechanism" and not tag.startswith("Wheel"):continue
        faces=tris[(name[tris]==tag).all(1)]
        vertices,remap=np.unique(np.round(pts[faces].reshape(-1,3),6),axis=0,return_inverse=True)
        local=remap.reshape(-1,3)
        # Earlier armored vehicles duplicated backs globally. Only import a
        # single side per original triangle and retain the actual patterned wheels.
        _,first=np.unique(np.sort(local,axis=1),axis=0,return_index=True)
        local=local[np.sort(first)]
        paint=OAK if key!="bombard_cannon" else IRON
        if tag.startswith("Wheel"):
            paint=DECK
            radius=(vertices[:,2].max()-vertices[:,2].min())/2
            frames=round(30*2*pi*radius/speed)
            exact_radius=speed*frames/(30*2*pi)
            pivot=pivot.copy()
            old=pivot.copy()
            pivot[2]=exact_radius
            vertices[:,1:]=(vertices[:,1:]-old[1:])*exact_radius/radius+pivot[1:]
        obj=mesh("Retained carriage "+tag,vertices.tolist(),local.tolist(),paint)
        if tag.startswith("Wheel"):
            obj.data.materials.append(plain("Dark forged wheel tyre",(.082,.08,.068),.62,.49))
            for f in obj.data.polygons:
                if (f.center.y-pivot[1])**2+(f.center.z-pivot[2])**2>(exact_radius*.94)**2:
                    f.material_index=1
        pieces=[obj]
        if tag=="Mechanism" and key=="bombard_cannon":
            # The old prop's end is a flat disk. A dark painted recess and
            # flared lip identify the cannon at sprite scale without a working bore.
            nose=vertices[vertices[:,1]<vertices[:,1].min()+.011].mean(axis=0)
            collar=Vector((0,nose[1]+.066,nose[2]-.010))
            end=Vector((0,nose[1]-.023,nose[2]+.006))
            pieces.append(display_muzzle("Painted black powder-cart mouth",collar,end,.085))
        groups.append((str(tag),Vector(pivot),pieces))
    return groups,frames,exact_radius


def hood(east,style):
    """East: raised ridge and turned ends; oasis: rolled woven barrel shade."""
    nord=style=="nordic_viking"
    sun=style=="meso_sun"
    w,l=.267,.375
    for s in (-1,1):
        for t in (-1,1):
            bar("Roof post",(s*.205,t*.30,.23),(s*.215,t*.30,.52),.035,.035,DECK)
    rows=[]
    for j in range(7):
        t=(j-3)/3
        row=[]
        for i in range(9):
            u=(i-4)/4
            z=(.514+.13*(1-abs(u))+.035*abs(t)**3*abs(u)**2 if east
               else .478+.161*(1-u*u)-.014*sin(pi*j/6))
            if nord:
                z=.48+.166*(1-abs(u)**1.23)+.032*t*t
            row.append((u*w,t*l,z))
        rows.append(row)
    top=[p for row in rows for p in row];n=len(top)
    quads=[(j*9+i,j*9+i+1,(j+1)*9+i+1,(j+1)*9+i) for j in range(6) for i in range(8)]
    edge=[*range(9),*[j*9+8 for j in range(1,7)],*[n-1-i for i in range(1,9)],*[j*9 for j in range(5,0,-1)]]
    faces=quads+[tuple(n+i for i in reversed(q)) for q in quads]+[(a,b,b+n,a+n) for a,b in zip(edge,edge[1:]+edge[:1])]
    canopy=mesh("Raised protective carriage cover",top+[(x,y,z-.016) for x,y,z in top],faces,DECK if nord else LINEN if not east else OAK)
    canopy.data.materials.append(team_cloth())
    for i in range(len(quads)):
        if (i%8 in (0,1,6,7) if east else i//8 in (0,2,3,5)):
            canopy.data.polygons[i].material_index=1
            canopy.data.polygons[i+len(quads)].material_index=1
    if east:
        tube("Hardwood central crest",[r[4] for r in rows],.014,DECK,sides=6)
    else:
        for j in (0,3,6):
            tube("Banded canopy scarf" if nord else "Wicker canopy hoop",rows[j],.010,DECK,sides=6)
        if sun:
            rim=plain("Burnished limestone-madder textile",(.405,.095,.039),.85)
            for i in (0,8):
                tube("Red mineral hem",[r[i] for r in rows],.012,rim,sides=5)


def frame(key,east,pivot,*,style=None):
    red=plain("Seal-red lacquer",(.291,.045,.026),.70)
    hue=red if east else plain("Oiled date-palm timber",(.285,.142,.058),.76)
    nord=style=="nordic_viking"
    sun=style=="meso_sun"
    if nord:
        hue=plain("Pitch dark oak stocks",(.077,.045,.024),.67)
    elif sun:
        hue=plain("Pale hardwood with green lashings",(.276,.209,.097),.81)
    elif style=="byzantine_med":
        hue=plain("Oxblood painted imperial undercarriage",(.267,.058,.037),.78)
    elif style=="ironforge_guild":
        hue=plain("Oil-dark workshop oak",(.129,.075,.042),.70)
    for x in (-.177,.177):
        board("Longitudinal carriage timber",(x,0,.218),(.069,.81,.086),hue)
    for y in (-.275,.270):
        spar("Dark axle tree",(-.294,y,.149),(.294,y,.149),.034,.034,OAK,8)
    for j in range(6):
        board("Spaced bed board",(0,-.30+.12*j,.265),(.421,.105,.032),DECK)
    if key=="battering_ram":
        if style in ("byzantine_med","ironforge_guild"):
            from task274_fourth_carriages import ram_roof
            ram_roof(style=="byzantine_med")
        else:
            hood(east,style)
        for s in (-1,1):
            for y in (-.18,.18):
                bar("Ram sling",(s*.083,y,.535),(s*.052,y+.014,.363),.019,.018,OAK)
    elif key=="trebuchet":
        for s in (-1,1):
            summit=(s*.162,pivot.y,pivot.z)
            for y in (-.345,.331):
                bar("Tall framed tower upright",(s*.188,y,.265),summit,.045,.061,hue)
            board("Dyed tower apron",(s*.189,.105,.409),(.014,.257,.196),team_cloth())
            bar("Braced outer apron",(s*.202,-.013,.317),(s*.202,.219,.497),.019,.019,DECK)
        spar("Tower crosshead",(-.185,pivot.y,pivot.z),(.185,pivot.y,pivot.z),.042,.040,OAK,8)
    elif key=="mangonel":
        for s in (-1,1):
            for y in (-.32,.21):
                bar("Thrower cheek support",(s*.158,y,.259),(s*.132,pivot.y,pivot.z),.047,.061,hue)
            board("Side storage panel",(s*.183,.12,.342),(.024,.257,.120),team_cloth())
        for x in (-.105,.075):
            for y in (.15,.26):
                profile_z("Round clay practice load",[(.043,.283),(.065,.329),(.044,.368)],
                          plain("Siltstone training weights",(.28,.279,.243),.89),center=(x,y),sides=8,cap=True)
    elif key=="springald":
        for s in (-1,1):
            bar("Carved fork of the stock",(s*.18,.230,.26),(s*.112,-.195,.443),.053,.050,hue)
            board("Lacquered side plate",(s*.214,.121,.346),(.024,.172,.125),team_cloth())
        board("Upright back of the carriage",(0,.209,.354),(.263,.060,.180),hue)
    else:
        for s in (-1,1):
            bar("Sloping gun-carriage cheek",(s*.136,.207,.260),(s*.131,-.145,.397),.064,.11,hue)
            board("Dyed rear carriage apron",(s*.208,.191,.311),(.025,.250,.100),team_cloth())
        for y in (-.325,.302):board("Bronze carriage clasp",(0,y,.265),(.448,.021,.052),IRON)
    if nord:
        from task274_pilot_buildings import shield
        for s in (-1,1):
            shield(s*.228,.159,.339,.107,s*pi/2,DECK,IRON)
    elif sun:
        bindings=plain("Mineral green rope binds axle to stock",(.106,.309,.194),.82)
        for side in (-1,1):
            for y in (-.241,.251):
                bar("Carriage lash passes over the plank",(side*.129,y-.048,.265),(side*.214,y+.037,.278),
                    .023,.021,bindings)
    elif style in ("byzantine_med","ironforge_guild"):
        from task274_fourth_carriages import cheek_plates
        cheek_plates(key,style=="byzantine_med")
    return ensign(.253,.249,.57 if key!="trebuchet" else .663,east or nord or style in
                  ("byzantine_med","ironforge_guild"),x=-.199,l=.20)
