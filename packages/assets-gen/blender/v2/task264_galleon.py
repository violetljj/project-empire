"""Broad Aegis galleon, bow on -Y, with the waterline through Z=0."""

from math import cos, pi, sin, tau

from mathutils import Vector

from building_fittings import team_cloth
from mesh import beam, box, mesh, plain, profile_z, tube

OAK = "wood_old_planks"
DECK = "wood_planed"
IRON = "metal_iron"
BRONZE = "metal_copper"
LINEN = "cloth_linen"

MOVES = {
    "idle": "Rock at anchor; the canvas and stern flag breathe.",
    "walk": "Heel under sail; the yards and rudder trim to the wind.",
    "gather": "Hold station while the deck capstan turns.",
    "build": "Work the capstan as the ship rolls alongside.",
    "attack": "The four starboard muzzles kick inward as the hull recoils to port. The port battery stays still.",
    "death": "Lose way, heel over and settle into the water.",
}

# Stations along the keel: distance aft, half beam at the wale, height of the rail.
# The raised quarterdeck grows from the hull's sheer and ends in a wide transom.
STATIONS = (
    (-1.59,.025,.67),(-1.48,.197,.60),(-1.27,.359,.51),(-1.01,.456,.45),
    (-.68,.515,.40),(-.30,.550,.39),(.08,.560,.40),(.45,.545,.44),
    (.78,.516,.49),(1.05,.487,.58),(1.32,.448,.68),(1.52,.413,.74),
)

PORT_CENTERS = (-.94,-.32,.30,.92)
PORT_HALF_WIDTH = .167
PORT_SILL = .259
PORT_HEAD = .465


def gunwale_lift(y):
    # Raise just the sides at the waist; the original deck, forecastle and stern levels stay put.
    return .16*min(1, max(0, (1.50-abs(y))/.36))


def spar(name, start, end, r0, r1, surface=OAK, sides=8):
    a,b = Vector(start),Vector(end)
    direction = (b-a).normalized()
    side = direction.cross(Vector((0,1,0)) if abs(direction.y)<.85 else Vector((1,0,0))).normalized()
    up = direction.cross(side)
    verts = [p+r*(side*cos(tau*i/sides)+up*sin(tau*i/sides))
             for p,r in ((a,r0),(b,r1)) for i in range(sides)]
    faces = [tuple(reversed(range(sides))),tuple(range(sides,2*sides))]
    faces.extend((i,(i+1)%sides,(i+1)%sides+sides,i+sides) for i in range(sides))
    return mesh(name,verts,faces,surface,smooth=True)


def bar(name, a, b, width, height=None, surface=OAK):
    return beam(name,a,b,width,height if height is not None else width,surface,bevel=0)


def board(name, center, dims, surface):
    return box(name,center,dims,surface,bevel=0)


def hull_section(w, rail):
    half = ((0,-.157),(.43,-.137),(.78,-.056),(.94,.038),(1,.14),
            (.995,.245),(.975,rail-.056),(.965,rail))
    return [(w*f,z) for f,z in half]+[(-w*f,z) for f,z in reversed(half[1:])]


def hull():
    count = len(hull_section(1,.5))
    verts = [(x,y,z) for y,w,rail in STATIONS for x,z in hull_section(w,rail)]
    faces = [tuple(reversed(range(count))),tuple(range(len(verts)-count,len(verts)))]
    for row in range(0,len(verts)-count,count):
        faces.extend((row+i,row+(i+1)%count,row+(i+1)%count+count,row+i+count)
                     for i in range(count))
    mesh("Carvel hull from shallow keel to sheer",verts,faces,OAK)
    # Long cladding bands follow the hull rather than crossing the waist in straight lines.
    for side in (-1,1):
        for scale,z_bias,height,surf in ((1.001,.017,.048,IRON),(.989,.217,.037,DECK),
                                        (.969,None,.052,DECK)):
            ribbon=[]
            for y,w,rail in STATIONS:
                z=rail+gunwale_lift(y)-.012 if z_bias is None else z_bias+.049*(abs(y)/1.59)**2
                x=side*(w+.047) if z_bias is None else side*w*scale
                ribbon.extend(((x,y,z-height/2),(x+side*.022,y,z-height/2),
                               (x+side*.022,y,z+height/2),(x,y,z+height/2)))
            faces=[(3,2,1,0),tuple(range(len(ribbon)-4,len(ribbon)))]
            for row in range(0,len(ribbon)-4,4):
                faces.extend((row+i,row+(i+1)%4,row+(i+1)%4+4,row+i+4) for i in range(4))
            mesh("Continuous strake following the rising sheer",ribbon,faces,surf)
    # Slight camber across the main deck and exposed planks to either side of the deckhouses.
    deck = [(x*w,y,rail+dz) for y,w,rail in STATIONS for x,dz in
            ((-.953,-.008),(-.953,.008),(0,.033),(.953,.008),(.953,-.008))]
    faces=[(4,3,2,1,0),tuple(range(len(deck)-5,len(deck)))]
    for row in range(0,len(deck)-5,5):
        faces.extend((row+i,row+(i+1)%5,row+5+(i+1)%5,row+i+5) for i in range(5))
    mesh("Cambered weather deck",deck,faces,DECK)


def deckhouse(name, start, end, fore_width, aft_width, floor, top, surface):
    verts=[(s*w,y,z) for z in (floor,top) for y,w in ((start,fore_width),(end,aft_width)) for s in (-1,1)]
    faces=[(0,2,3,1),(4,5,7,6),(0,1,5,4),(1,3,7,5),(3,2,6,7),(2,0,4,6)]
    return mesh(name,verts,faces,surface)


def station_at(y):
    for (a,wa,ha),(b,wb,hb) in zip(STATIONS,STATIONS[1:]):
        if a<=y<=b:
            f=(y-a)/(b-a)
            return wa+(wb-wa)*f, ha+(hb-ha)*f
    raise ValueError(f"Broadside station {y} is outside the hull")


def bulwark_panel(side, a, b, bottom, top):
    # Each jamb returns inward at the opening. The dark rear plate sits behind the outer planking.
    verts=[]
    for y in (a,b):
        w,rail=station_at(y)
        high=rail+gunwale_lift(y) if top is None else top
        for depth,z in ((.008,bottom),(.053,bottom),(.050,high),(.004,high)):
            verts.append((side*(w+depth),y,z))
    mesh("Raised oak bulwark around the open port",verts,
         [(0,1,2,3),(7,6,5,4),(0,4,5,1),(1,5,6,2),(2,6,7,3),(3,7,4,0)],OAK)


def display_muzzle(name, start, end, radius):
    """A closed silhouette with a recessed black spot on its face."""
    a,b=Vector(start),Vector(end)
    direction=(b-a).normalized()
    across=direction.cross(Vector((0,0,1))).normalized()
    up=direction.cross(across)
    iron=plain("Blackened iron of the painted muzzles",(.034,.038,.041),.56,.39)
    rim=plain("Weathered lip of the black iron",(.116,.119,.114),.54,.46)
    mouth=plain("Unlit muzzle faces",(.004,.005,.006),.98)
    profile=((0,.97),(.25,1.04),(.32,.93),(.75,.81),(.82,1.06),(1,1.06),(1,.69),(.962,.68))
    n=10
    verts=[a+(b-a)*t+r*radius*(across*cos(tau*i/n)+up*sin(tau*i/n))
           for t,r in profile for i in range(n)]
    faces=[tuple(reversed(range(n)))]
    for row in range(len(profile)-1):
        faces.extend((row*n+i,row*n+(i+1)%n,(row+1)*n+(i+1)%n,(row+1)*n+i) for i in range(n))
    faces.append(tuple(range(len(verts)-n,len(verts))))
    model=mesh(name,verts,faces,iron)
    model.data.materials.append(rim)
    model.data.materials.append(mouth)
    for face in model.data.polygons[1+4*n:1+6*n]:
        face.material_index=1
    for face in model.data.polygons[1+6*n:]:
        face.material_index=2
    return model


def broadside(side):
    cuts=sorted({y for y,w,r in STATIONS} | {c+s*PORT_HALF_WIDTH for c in PORT_CENTERS for s in (-1,1)})
    for a,b in zip(cuts,cuts[1:]):
        inside=any(abs((a+b)/2-c)<PORT_HALF_WIDTH for c in PORT_CENTERS)
        bulwark_panel(side,a,b,.214,PORT_SILL if inside else None)
        if inside:
            bulwark_panel(side,a,b,PORT_HEAD,None)
    backing=plain("Shadow behind the broadside ports",(.014,.012,.011),.94)
    barrels=[]
    for y in PORT_CENTERS:
        w,_=station_at(y)
        z=(PORT_SILL+PORT_HEAD)/2
        board("Fixed shadow behind the muzzle",(side*(w+.012),y,z),
              (.018,PORT_HALF_WIDTH*2+.032,PORT_HEAD-PORT_SILL+.023),backing)
        board("Raised port shutter",(side*(w+.080),y,PORT_HEAD+.035),
              (.132,PORT_HALF_WIDTH*2+.034,.037),DECK)
        barrels.append(display_muzzle("Black broadside muzzle",(side*(w-.040),y,z),
                                      (side*(w+.282),y,z+.016),.084))
    return barrels


def castles():
    deckhouse("Rounded forecastle cheeks",-1.48,-.85,.182,.46,.405,.615,OAK)
    deckhouse("Foredeck rail cap",-1.485,-.83,.195,.469,.612,.649,DECK)
    deckhouse("Officer's high quarterdeck",.60,1.53,.505,.408,.43,.812,OAK)
    deckhouse("Moulding beneath the half-deck",.59,1.56,.52,.432,.80,.85,DECK)
    deckhouse("Tall stern cabin",.99,1.56,.443,.406,.83,1.065,OAK)
    deckhouse("Overhanging gallery deck",.97,1.61,.464,.457,1.055,1.108,DECK)
    glass=plain("Galleon dark amber stern lights",(.092,.068,.032),.44,.16)
    for x in (-.27,-.09,.09,.27):
        board("Leaded light in the stern gallery",(x,1.564,.953),(.132,.021,.131),glass)
        board("Lintel over the gallery light",(x,1.583,1.028),(.154,.040,.023),BRONZE)
        board("Stern light mullion",(x,1.579,.956),(.015,.023,.13),DECK)
    for side in (-1,1):
        for y,w in ((.73,.508),(1.05,.476),(1.33,.446),(1.53,.418)):
            x=side*w
            bar("Post of the open quarter rail",(x,y,.84),(x,y,.985),.034)
        bar("Quarter rail sheer",(side*.508,.73,.984),(side*.418,1.54,.984),.049,.039,DECK)
        for y in (.99,1.24,1.53):
            w=.46-(y-.99)*.02
            bar("Post above the stern gallery",(side*w,y,1.098),(side*w,y,1.244),.031)
        bar("Upper handrail on the gallery",(side*.46,.98,1.245),(side*.447,1.575,1.245),.039,.035)
    bar("Gallery's stern rail",(-.45,1.57,1.245),(.45,1.57,1.245),.040,.036)
    for side in (-1,1):
        tube("Rail curving over the beakhead",[(side*.36,-1.22,.63),(side*.20,-1.48,.66),
             (side*.045,-1.73,.75),(0,-1.79,.82)],.024,DECK,sides=5)
    spar("Tapered bowsprit",(0,-1.19,.62),(0,-2.015,1.024),.058,.019)
    # A static foredeck gun shares no meshes with either animated broadside.
    board("Oak mounting below the bow gun",(.17,-1.24,.696),(.269,.384,.12),OAK)
    display_muzzle("Foredeck chase gun",(.144,-1.047,.779),(.202,-1.838,.945),.120)
    for y in (-.20,.16):
        board("Low oak hatch coaming",(0,y,.445),(.30,.25,.058),OAK)
        for i in range(4):
            board("Hatch grating slat",((i-1.5)*.062,y,.479),(.030,.20,.021),DECK)


def canvas(name, rows, colored):
    """Closed, lightly quilted canvas with an inset team stripe sharing the same folds."""
    n,m = len(rows),len(rows[0])
    front=[p for row in rows for p in row]
    k=len(front)
    back=[(x,y+.008,z) for x,y,z in front]
    quads=[(j*m+i,j*m+i+1,(j+1)*m+i+1,(j+1)*m+i) for j in range(n-1) for i in range(m-1)]
    edges=[*range(m),*[j*m+m-1 for j in range(1,n)],*[k-1-i for i in range(1,m)],
           *[j*m for j in range(n-2,0,-1)]]
    faces=quads+[tuple(t+k for t in reversed(face)) for face in quads]
    faces.extend((a,b,b+k,a+k) for a,b in zip(edges,edges[1:]+edges[:1],strict=True))
    obj=mesh(name,front+back,faces,LINEN,smooth=True)
    obj.data.materials.append(team_cloth())
    for i,paint in enumerate(colored):
        if paint:
            obj.data.polygons[i].material_index=1
            obj.data.polygons[i+len(quads)].material_index=1
    return obj


def square_sail(y, head, foot, half, yaw, *, topsail=False):
    stand=.037
    yard = spar("Tapered horizontal yard",(-half*1.08,y-yaw*half,head),
                (half*1.08,y+yaw*half,head),.026 if topsail else .032,.019,sides=8)
    rows=[]
    levels=(0,.21,.52,.84,1)
    for v in levels:
        row=[]
        for i in range(9):
            u=(i-4)/4
            width=half*(.87+.13*v)
            x=u*width
            fullness=(1-u*u)*(.06+.13*sin(pi*v))
            belly=fullness*(.71 if topsail else 1)+.012*sin(i*pi*.73)*sin(pi*v)
            z=foot+v*(head-foot)-.093*(1-u*u)*(1-v)
            row.append((x,y+yaw*x-stand-belly,z))
        rows.append(row)
    dyed=[(i in (1,6) and not topsail) or (topsail and j==2)
          for j in range(len(levels)-1) for i in range(8)]
    sail=canvas("Reefed topsail" if topsail else "Bowed broad lower course",rows,dyed)
    return [yard,sail]


def lateen(y):
    lower=(-.42,y-.15,1.14)
    upper=(.36,y+.15,2.00)
    gaff=spar("Slanting mizzen yard",lower,upper,.028,.012)
    rows=[]
    for v in (0,.30,.72,1):
        row=[]
        for i in range(6):
            u=i/5
            x=-.413+u*.75
            head=1.16+.815*u
            foot=1.12+.064*u
            row.append((x,y+(u-.5)*.30-.055-.085*sin(pi*u)*sin(pi*v),foot+(head-foot)*v))
        rows.append(row)
    colored=[i==4 for _ in range(3) for i in range(5)]
    return [gaff,canvas("Slanted mizzen steering canvas",rows,colored)]


def rigging(y,head,deck_height,half):
    spar("Tapered oak lower mast",(0,y,deck_height),(0,y,head),.052,.020,sides=8)
    if head>2.19:
        profile_z("Fighting top and masthead band",[(.061,head-.62),(.135,head-.54),
                  (.135,head-.49)],OAK,center=(0,y),sides=10,cap=True)
    for side in (-1,1):
        for dy in (-.154,.18):
            a=(side*half,y+dy,deck_height+.01)
            b=(side*.032,y,head-.42)
            spar("Shroud to the chain wale",a,b,.014,.010,IRON,sides=5)
        for f in (.18,.36,.53,.70):
            x=side*(half*(1-f)+.032*f)
            z=deck_height+.01+(head-.42-deck_height-.01)*f
            bar("Ratline in the shrouds",(x,y-.154*(1-f),z),(x,y+.18*(1-f),z),
                .014,.013,DECK)


def build():
    hull()
    castles()
    starboard=broadside(1)
    port=broadside(-1)
    fore,main,mizzen = -.79,.18,1.22
    rigging(fore,2.12,.625,.42)
    rigging(main,2.68,.437,.545)
    rigging(mizzen,2.055,1.099,.40)
    spar("Headstay from bowsprit",(0,-1.956,.995),(0,fore,2.08),.014,.011,IRON,sides=5)
    spar("Stay between the fore and main tops",(0,fore,1.84),(0,main,2.56),.012,.010,IRON,sides=5)
    spar("Aft stay",(0,main,2.51),(0,mizzen,1.91),.012,.009,IRON,sides=5)
    course = square_sail(main,1.95,.99,.655,.18)+square_sail(main,2.54,2.041,.453,.18,topsail=True)
    forward = square_sail(fore,1.64,.94,.511,-.15)+square_sail(fore,2.02,1.70,.318,-.15,topsail=True)
    aft=lateen(mizzen)
    # The swallowtail flies astern, above the main top. Its hem is closed so both sides read.
    ends = [(0,2.60,2.79),(.14,2.55,2.755),(.34,2.52,2.727),(.49,2.569,2.68),(.54,2.53,2.66)]
    verts=[(dx+.034*sin(t*15),main+t,z) for dx in (-.004,.004) for t,lo,hi in ends for z in (lo,hi)]
    n=len(ends)*2
    faces=[]
    for a in range(0,n-2,2):
        faces.extend(((a,a+2,a+3,a+1),(n+a+1,n+a+3,n+a+2,n+a),
                      (a,n+a,n+a+2,a+2),(a+1,a+3,n+a+3,n+a+1)))
    faces.extend(((0,1,n+1,n),(n-2,2*n-2,2*n-1,n-1)))
    spar("Bronze pennant staff",(0,main,2.62),(0,main,2.81),.021,.013,BRONZE,sides=6)
    flag=mesh("Long swallowtail at the masthead",verts,faces,team_cloth(),smooth=True)
    rudder=mesh("Oak rudder on the sternpost",
                [(x,y,z) for x in (-.035,.035) for y,z in ((1.49,.34),(1.61,.38),
                  (1.67,-.09),(1.60,-.145),(1.48,-.091))],
                [(4,3,2,1,0),(5,6,7,8,9)]+[(i,(i+1)%5,(i+1)%5+5,i+5) for i in range(5)],OAK)
    pivot=(0,.69,.86)
    capstan=profile_z("Capstan on the half-deck",[(.082,.847),(.064,.894),(.065,.971),
                      (.093,.985),(.086,1.010)],DECK,center=pivot[:2],sides=10,cap=True)
    handles=[bar("Capstan handspike",(-.145,.69,.964),(.145,.69,.964),.026),
             bar("Capstan handspike",(0,.55,.964),(0,.83,.964),.026)]
    return [("Sail",(0,main,1.95),course),("Sail2",(0,fore,1.64),forward),
            ("Sail3",(0,mizzen,1.58),aft),("Flag",(0,main,2.68),[flag]),
            ("Helm",(0,1.51,.32),[rudder]),("Work",pivot,[capstan,*handles]),
            ("BroadsideR",(.56,0,.362),starboard),("BroadsideL",(-.56,0,.362),port)]
