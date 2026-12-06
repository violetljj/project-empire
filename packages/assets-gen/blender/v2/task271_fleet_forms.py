"""Shipyard forms shared by the two national fleets; forward is -Y, Z=0 is water."""
from math import cos, pi, sin, tau

from mathutils import Vector

from building_fittings import team_cloth
from mesh import mesh, plain, profile_z, tube
from task264_galleon import BRONZE, DECK, IRON, LINEN, OAK, bar, board, canvas, display_muzzle, spar
from task264_west_fleet import helm, oar, planked_body, strip
from vessel_ember import ember_material


def hull(w,d,stem,stern,transom,bow=.08):
    stations=[(-1.10,w*bow,stem),(-.86,w*.62,.23+stem*.19),(-.56,w*.92,.215),
              (-.16,w,.198),(.38,w*.98,.213),(.76,w*.86,.225+stern*.17),(1.04,w*transom,stern)]
    planked_body(stations,d)
    return stations


def rails(stations,paint):
    for s in (-1,1):
        rows=[]
        for y,w,z in stations:
            h=.040
            rows.append([(s*(w+.013),y,z-h),(s*(w+.035),y,z-h),
                         (s*(w+.035),y,z+.005),(s*(w+.013),y,z+.005)])
        strip("Painted line following the sheer",rows,paint)


def canopy(y,width,length,floor,top,east):
    """Hard upturned bamboo awning or soft striped market awning, never a land tile roof."""
    mat=plain("River reed mat",(.41,.295,.140),.86) if east else LINEN
    lacquer=plain("Reed shelter vermilion dowels",(.34,.063,.025),.73) if east else DECK
    for s in (-1,1):
        for end in (-1,1):
            x=s*width*.87
            yy=y+end*length*.43
            spar("Small awning upright",(x,yy,floor),(x,yy,top),.018,.014,lacquer,6)
    rows=[]
    for j in range(8):
        t=j/7
        row=[]
        for i in range(9):
            u=(i-4)/4
            h=(.168*(1-abs(u))+.086*abs(u)**4*(2*t-1)**4 if east
               else .11*(1-u*u)-.027*sin(pi*t))
            row.append((width*u,y+length*(t-.5),top+h))
        rows.append(row)
    # Thickness follows the roof normal approximately. The sail builder offsets
    # along Y, which collapses longitudinal end faces on a horizontal roof.
    front=[p for row in rows for p in row]
    k=len(front)
    back=[(x,y,z-.016) for x,y,z in front]
    quads=[(j*9+i,j*9+i+1,(j+1)*9+i+1,(j+1)*9+i) for j in range(7) for i in range(8)]
    edge=[*range(9),*[9*j+8 for j in range(1,8)],*[k-1-i for i in range(1,9)],
          *[9*j for j in range(6,0,-1)]]
    faces=quads+[tuple(n+k for n in reversed(q)) for q in quads]
    faces.extend((a,b,b+k,a+k) for a,b in zip(edge,edge[1:]+edge[:1]))
    obj=mesh("Woven shade over aft platform",front+back,faces,mat,smooth=True)
    obj.data.materials.append(team_cloth())
    for j in range(7):
        for i in range(8):
            if (i in (0,7) if east else j%3!=1):
                for idx in (j*8+i,len(quads)+j*8+i):obj.data.polygons[idx].material_index=1
    if east:
        obj.data.materials[0]=mat
        bar("Raised reed shelter ridge",rows[0][4],rows[-1][4],.028,.029,DECK)
        for station in (0,3,7):
            tube("Bamboo canopy sewing batten",rows[station],.009,DECK,sides=5)
        for i in (0,8):
            for j in range(7):
                a,b=rows[j][i],rows[j+1][i]
                strip("Dyed reed binding under the eave",
                      [[(x+d,y,z+h) for d,h in ((-.005,0),(.005,0),(.005,-.070),(-.005,-.070))]
                        for x,y,z in (a,b)],team_cloth())


def lantern(x,y,z):
    red=plain("Lacquered red paper",(.49,.074,.032),.86)
    profile_z("Pleated river lantern",[(.033,z),(.054,z+.028),(.057,z+.076),(.035,z+.104)],
              red,center=(x,y),sides=8,cap=True)
    for h in (.008,.091):
        profile_z("Dark lantern collar",[(.038,z+h),(.038,z+h+.009)],OAK,center=(x,y),sides=8,cap=True)


def ensign(y,base,top,east,x=0,l=.34):
    # A short merchant flag with a sewn contrasting sign on both faces.
    spar("Signal staff",(x,y,base),(x,y,top+.018),.015,.010,DECK,7)
    dx,dy=.80*l,.54*l
    def at(u,v,d=0):
        return (x+dx*u+.70*d,y+dy*u-d+.025*sin(pi*u)*v,top-.02*u-v*l*.56)
    rows=[[at(i/6,j/4) for i in range(7)] for j in range(5)]
    cloth=canvas("Dyed trading burgee",rows,[True]*24)
    parts=[cloth]
    for depth in (-.008,.013):
        for i in range(8 if not east else 1):
            if east:
                uv=[(.26,.48),(.48,.18),(.73,.48),(.48,.78)]
            else:
                def arc(k,h):return (.50-.28*cos(pi*k/8),.29+h*sin(pi*k/8))
                uv=[arc(i,.41),arc(i+1,.41)]
                if i<7:uv.append(arc(i+1,.22))
                if i>0:uv.append(arc(i,.22))
            pts=[at(u,v,depth) for u,v in uv]
            pts+= [(a+.001,b-.001,c) for a,b,c in pts]
            n=len(uv)
            faces=[tuple(range(n)),tuple(range(n,2*n))]
            faces += [(j,(j+1)%n,(j+1)%n+n,j+n) for j in range(n)]
            parts.append(mesh("Ivory shop or river seal",pts,faces,LINEN))
    return ("Flag",(x,y,top),parts)


def fishing_net(y,z,side):
    pivot=(side*.23,y,z)
    center=Vector((side*.58,y-.08,z+.04))
    rope=plain("Tarred mesh twine",(.145,.122,.074),.91)
    def at(i,j):
        u,v=i/3,j/3
        return center+Vector((.21*u,.19*v,-.085*(1-u*u)*(1-v*v)))
    moving=[bar("Net dipping boom",pivot,center,.032,.032,DECK)]
    for i in (-3,3):
        moving.append(spar("Net wooden square frame",at(i,-3),at(i,3),.011,.011,DECK,5))
        moving.append(spar("Net wooden square frame",at(-3,i),at(3,i),.011,.011,DECK,5))
    for i in range(-2,3):
        for trans in (False,True):
            line=[at(i,j) if trans else at(j,i) for j in range(-3,4)]
            moving.append(tube("Net pocket weave",line,.0048,rope,sides=4))
    return ("Work",pivot,moving)


def sweeps(n,y0,y1,width):
    return [oar(s,i+1,y0+(y1-y0)*i/(n-1),width,.265,.48)
            for s in (-1,1) for i in range(n)]


def landing(width):
    p=(0,-.87,.255)
    parts=[]
    for x in (-.8,-.4,0,.4,.8):
        parts.append(bar("Hinged landing board",(x*width,p[1],p[2]),(x*width,-1.07,.69),
                         width*.37,.046,DECK))
    for v in (.22,.64,.91):
        y,z=p[1]-.20*v,p[2]+.435*v
        parts.append(bar("Cross-cleat on landing board",(-width,y-.012,z),(width,y-.012,z),.022,.022,OAK))
    return ("Ramp",p,parts)


def fire_head(y,z,east):
    color=plain("Patinated copper figurehead",(.225,.217,.125),.55,.6)
    board("Raised nozzle platform",(0,y+.10,z-.076),(.27,.37,.149),OAK)
    parts=[display_muzzle("Blunt theatrical mouth",(0,y+.13,z),(0,y-.36,z+.13),.115)]
    if east:
        for s in (-1,1):
            crest=[(s*.063,y-.185,z+.189),(s*.105,y-.110,z+.33),(s*.157,y+.060,z+.405)]
            parts.append(tube("Carved sweep of dragon horns",crest,.029,color,sides=7))
        parts.append(bar("Lacquered lower dragon jaw",(0,y-.380,z+.037),(0,y-.224,z+.052),
                         .19,.056,plain("Red carved lower jaw",(.36,.067,.023),.72)))
    for s in (-1,1):
        parts.append(spar("Flared figurehead cheek",(s*.070,y-.10,z+.073),
                          (s*.145,y+.015,z+(.235 if east else .155)),.037,.009,color,7))
    return ("Nozzle",(0,y+.08,z),parts)


def bow_prop(y,z):
    board("Forecastle dais",(0,y+.035,z-.066),(.40,.39,.13),DECK)
    a=(0,y+.115,z)
    grip=spar("Decorative stock",a,(0,y-.26,z+.050),.053,.036,OAK,7)
    arc=tube("Sculpted archer ship badge",[(-.27,y+.025,z+.027),(-.15,y-.090,z+.058),
             (0,y-.135,z+.068),(.15,y-.090,z+.058),(.27,y+.025,z+.027)],.023,OAK,sides=7)
    return ("BowRig",a,[grip,arc])


def broadside(width,n):
    out=[]
    for s in (-1,1):
        guns=[]
        for i in range(n):
            y=-.39+.80*i/(n-1)
            z=.335
            board("Side battery bedding",(s*(width-.12),y,z-.067),(.24,.15,.11),OAK)
            guns.append(display_muzzle("Painted display gun",(s*(width-.16),y,z),
                                      (s*(width+.16),y,z+.045),.062))
        out.append(("BroadsideR" if s>0 else "BroadsideL",(s*width,0,.34),guns))
    return out


def jar_raft(east):
    """Display-only ceramic cargo with an integral pitch lid and a cosmetic ember."""
    deck=DECK if east else OAK
    if east:
        for n in range(-5,6):
            x=n*.071
            spar("Lashed bamboo raft culm",(x,-.73,-.018),(x,.72+.030*cos(2*n),-.018),
                 .043,.041,DECK,8)
    else:
        planked_body([(-.80,.18,.155),(-.56,.35,.148),(.22,.39,.143),(.74,.23,.159)],.090)
    for y in (-.53,-.22,.13,.46):
        board("Low stowage platform",(0,y,.085 if east else .158),(.74,.26,.053),deck)
    mats=[plain("Glazed celadon jar",(.19,.34,.245),.45) if east else plain("Iron-red clay",(.41,.18,.066),.80),
          plain("Pale slipware",(.56,.43,.26),.74)]
    bottom=.12 if east else .19
    parts=[]
    pots=[(0,-.31,.212,.60),(-.16,.23,.129,.38),(.16,.32,.119,.35)]
    for i,(x,y,r,h) in enumerate(pots):
        shape=[(.60,0),(.80,.09),(1,.40),(.95,.62),(.76,.74),(.37,.84),(.35,.93),(.59,.94),(.59,1)]
        parts.append(profile_z("Glazed storage jar with broad rolled rim",[(r*w,bottom+h*v) for w,v in shape],
                                mats[i%2],center=(x,y),sides=14,cap=True))
        parts.append(profile_z("Dark glazed seal",[(r*.46,bottom+h),(r*.31,bottom+h+.018)],
                               OAK,center=(x,y),sides=10,cap=True))
        parts.append(profile_z("Dyed cargo-band on the jar belly",
                               [(r*1.002,bottom+h*.40),(r*.968,bottom+h*.59)],
                               team_cloth(),center=(x,y),sides=14))
        line=[(x,y,bottom+h+.020),(x+r*.6,y+r*.1,bottom+.77*h),
              (x+r*1.01,y+r*.2,bottom+.47*h),(x+r*.72,y+r*.36,bottom+.063),
              (x+r*.66,y+r*.55,bottom+.010),(.18,.50,bottom+.016),(.13,.56,bottom+.044)]
        parts.append(tube("Braided jar ornament",line,.010,LINEN,sides=5))
    parts.append(profile_z("Small glowing stern bead",[(.012,bottom+.031),(.026,bottom+.049),
                           (.005,bottom+.084)],ember_material(),center=(.13,.56),sides=7,cap=True))
    return [("Cargo",(0,0,bottom),parts),ensign(.52,bottom,bottom+.43,east,x=-.24,l=.28)]
