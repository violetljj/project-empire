"""Khanate shore works, field redoubt and imperial armourers' compound."""

from math import cos, pi, sin, tau

from building_fittings import banner, foundation
from mesh import beam, box, mesh, plain, profile_z, tube
from steppe_nomad import FELT, PALE_WOOD, TIMBER
from task263_steppe_civic import felt_vault, work_table


STYLE = "steppe_nomad"
BARK = "wood_bark"
EARTH = "earth_rammed"
ROCK = "stone_rough"


def terraced_solid(name, outline, courses, surface):
    """Follow a stepped or battered footprint with closed end courses."""
    n = len(outline)
    vertices = [(x*scale,y*scale,z) for scale,z in courses for x,y in outline]
    last = (len(courses)-1)*n
    faces = [tuple(reversed(range(n))),tuple(range(last,last+n))]
    for level in range(len(courses)-1):
        a = n*level
        faces.extend((a+i,a+(i+1)%n,a+n+(i+1)%n,a+n+i) for i in range(n))
    return mesh(name,vertices,faces,surface)


def post(x, y, radius, floor, top):
    return profile_z("Dark larch binding post",[(radius,floor),(radius,top-.065),
                     (radius*.88,top-.025),(radius*.67,top)],BARK,
                     center=(x,y),sides=8,cap=True)


def harbor_fort(footprint, review):
    foundation("Cut loam below the estuary fort",footprint,.083,EARTH)
    # The return walls step back from the arc to form a full earthen shoulder
    # around the watch-house. The small inner court can be seen from above.
    shore = [(-.96,.63),(-.97,.02),(-.84,-.48),(-.52,-.78),(-.13,-.93),
             (.36,-.87),(.73,-.66),(.94,-.28),(.96,.50),(.82,.91),(-.79,.92)]
    terraced_solid("Battered base of the harbor earthwork",shore,
                   [(1,.074),(.995,.23),(.96,.54),(.89,.89)],EARTH)
    terraced_solid("Broad fighting deck at the head of the bank",shore,[(.91,.84),(.89,.97)],TIMBER)

    angles = [-.31+(pi+.62)*i/20 for i in range(21)]
    def arc(r,a,z):
        return (r*cos(a),.085-r*sin(a),z)
    for i in range(10):
        aa = angles[2*i:2*i+3]
        shape = [arc(r,a,z) for r,z in ((.88,.90),(.88,1.23),(.64,1.24),(.62,.93)) for a in aa]
        faces = [(3*k+j,3*k+j+1,3*((k+1)%4)+j+1,3*((k+1)%4)+j)
                 for k in range(4) for j in (0,1)]
        mesh("Packed earth of the curved breastwork",shape,faces+[(0,3,6,9),(2,11,8,5)],EARTH)
    for z,r in ((.47,.936),(.84,.91),(1.16,.892)):
        tube("Round larch waler round the shoreline", [arc(r,a,z) for a in angles],.044,TIMBER,sides=7)
    for i,a in enumerate(angles):
        xx,yy,_ = arc(.917,a,0)
        post(xx,yy,.055,.30,1.27+.036*cos(i*1.78))
    for a in (.30*pi,.70*pi):
        cx,cy,_ = arc(.53,a,0)
        profile_z("Broad timber turntable on the terreplein",[(.21,.962),(.23,1.06),(.197,1.10)],
                  TIMBER,center=(cx,cy),sides=12,cap=True)
        # A solid casting in silhouette; no internal barrel or moving parts.
        tube("Iron silhouette above the parapet", [arc(.43,a,1.19),arc(.62,a,1.30),
             arc(.91,a,1.41)],.091,"metal_iron",sides=10)
        tube("Cast band at the muzzle", [arc(.835,a,1.378),arc(.91,a,1.412)],.112,"metal_iron",sides=10)

    x,y = -.12,.39
    profile_z("Stout larch watch-house wall",[(.43,.92),(.46,1.08),(.42,2.06),
              (.47,2.15)],TIMBER,center=(x,y),sides=8,cap=True)
    for i in range(8):
        a = tau*i/8
        dx,dy = cos(a),sin(a)
        beam("Raking timber rib of the watch house",(x+.435*dx,y+.435*dy,1.01),
             (x+.44*dx,y+.44*dy,2.10),.082,.089,PALE_WOOD,bevel=.007)
        beam("Open lookout gallery post",(x+.39*dx,y+.39*dy,2.13),
             (x+.41*dx,y+.41*dy,2.65),.066,.069,TIMBER,bevel=.006)
    profile_z("Projecting timber gallery and rim",[(.46,2.065),(.545,2.14),
              (.545,2.24),(.49,2.28)],PALE_WOOD,center=(x,y),sides=8,cap=True)
    profile_z("Low, flared felt roof over the estuary lookout",[(.565,2.62),(.582,2.685),
              (.43,2.77),(.245,2.97),(.09,3.12)],FELT,center=(x,y),sides=16,cap=True)
    for i in range(8):
        a = tau*i/8
        tube("Raised sewn seam on close-fitted lookout hood",[(x+r*cos(a),y+r*sin(a),z)
             for r,z in ((.57,2.69),(.435,2.78),(.245,2.98),(.09,3.13))],.014,PALE_WOOD,sides=5)
    profile_z("Small iron weather toggle",[(.10,3.10),(.11,3.17),(.025,3.29)],
              "metal_iron",center=(x,y),sides=8,cap=True)
    banner(STYLE,review,(x,y-.478,2.07),.40,.56)
    banner(STYLE,review,(.52,-.62,1.22),.32,.39)


def skin_boat(x, y):
    # The rails, thwarts, stitching and visible interior distinguish a moored
    # hide boat from the low wharf deck beside it.
    sections = [(-.78,.018,.52),(-.63,.18,.39),(-.37,.285,.325),
                (0,.31,.31),(.38,.278,.33),(.64,.153,.42),(.76,.023,.51)]
    hull, lining = [], []
    for dy,width,rim in sections:
        lift = .080*abs(dy/.78)**2
        section = ((-1,rim),(-.89,rim-.115),(-.54,.079+lift),(0,.052+lift),
                   (.54,.079+lift),(.89,rim-.115),(1,rim))
        hull.extend((x+width*u,y+dy,z) for u,z in section)
        # The skin turns over both gunwales. Leave the full hollow below the
        # thwarts, with a continuous inside surface visible to a culled renderer.
        lining.extend((x+(width-min(.024,width*.37))*u,y+.972*dy,z+.035-.046*abs(u))
                      for u,z in section)
    n = len(hull)
    outer = [(7*i+j,7*i+7+j,7*i+8+j,7*i+j+1) for i in range(len(sections)-1) for j in range(6)]
    outer.extend((tuple(range(6,-1,-1)),tuple(range(n-7,n))))
    faces = outer+[tuple(n+v for v in reversed(face)) for face in outer]
    for i in range(len(sections)-1):
        a = 7*i
        faces.extend(((a,a+7,n+a+7,n+a),(a+13,a+6,n+a+6,n+a+13)))
    faces.extend(((6,0,n,n+6),(n-7,n-1,2*n-1,2*n-7)))
    hide = plain("Oiled oxhide hull",(.215,.117,.075),.83)
    mesh("Sewn hide ferry hull with an open lined cockpit",hull+lining,faces,hide,smooth=True)
    for k in (0,6):
        tube("Turned-up wooden gunwale",hull[k::7],.026,PALE_WOOD,sides=7)
    for i in (1,2,3,4,5):
        tube("Bent willow boat rib",[(a,b,c+.012) for a,b,c in lining[i*7:i*7+7]],
             .016,TIMBER,sides=5)
    for dy,w in ((-.31,.47),(.22,.51)):
        box("Light boat thwart",(x,y+dy,.281),(w,.095,.045),PALE_WOOD,bevel=.009)


def dock(footprint, review):
    w,d = footprint
    half, rear = w/2,d/2
    bank = [(-half,.33),(-.94,.25),(-.21,.40),(.30,.35),(.81,.52),(half,.43),
            (half,rear),(-half,rear)]
    terraced_solid("Cut bank behind an open water berth",bank,[(1,0),(1,.22)],EARTH)
    # The free end of the plank jetty reaches the front edge of the data tile.
    for i in range(17):
        box("Transverse bleached wharf board",(-.66,-rear+.0625+.125*i,.348),(.83,.125,.072),
            PALE_WOOD if i%4 else TIMBER,bevel=0)
    for x in (-.97,-.36):
        beam("Jetty stringer over open water",(x,-1.45,.267),(x,.64,.267),.114,.105,TIMBER,bevel=0)
        for y in (-1.28,-.77,-.21,.47):
            post(x,y,.073,0,.51 if y in (-1.28,-.21) else .34)
    for y in (.52,.72,.92,1.12,1.32):
        box("Shore-side loading platform",(-.54,y,.31),(1.59,.195,.075),TIMBER,bevel=0)
    skin_boat(.27,-.56)
    tube("Loose painter between bow and mooring post",[(.26,.20,.479),(.03,.22,.35),
         (-.24,.035,.31),(-.36,-.21,.47)],.016,"cloth_wool",sides=5)
    # Arched hoops cover a compact freight bay. The crane and cargo sling
    # stand over the wharf where the viewer can see the boat under the load.
    felt_vault("Felt hood of the quayside weigh hut",.63,.94,1.30,.91,1.08,.33,ribs=2,floor=.21)
    for dx in (-.36,0,.36):
        box("Low bundled freight under hide covers",(.61+dx,1.06,.405),(.31,.38,.338),
            "cloth_linen" if dx else BARK,bevel=.025)
    for x in (-1.16,-.42):
        beam("Raking mast of the dock derrick",(x,.65,.31),(-.81,.59,1.82),
             .113,.105,TIMBER,bevel=.008)
    tube("Peeled boom over the berth",[(-.92,.86,1.55),(-.58,.32,1.74),(-.18,-.32,1.93)],
         .058,PALE_WOOD,sides=8)
    tube("Block rope and loop", [(-.18,-.32,1.93),(-.18,-.32,.93),(-.112,-.28,.85),
         (-.069,-.29,.95),(-.14,-.30,1.90)],.016,"cloth_wool",sides=5)
    banner(STYLE,review,(-.90,.23,1.48),.40,.45,support=TIMBER)


def stone_bastion(footprint, review):
    foundation("Shallow terrace under the field redoubt",footprint,.084,EARTH)
    shape = [(0,-1.38),(.98,-.86),(1.26,-.95),(1.38,-.45),(1.10,.08),(1.24,.94),
             (.66,1.25),(-.74,1.25),(-1.24,.94),(-1.09,.11),(-1.38,-.45),(-1.24,-.93),(-.99,-.85)]
    # Loose fieldstone under a lattice casing, angled to a broad point in plan.
    terraced_solid("Sloping rubble toe",shape,[(1,.08),(.99,.21),(.94,.46)],ROCK)
    terraced_solid("Earth core inside a timber casing",shape,[(.95,.39),(.925,.59),(.84,1.10)],EARTH)
    terraced_solid("Planked parapet walk",shape,[(.848,1.055),(.86,1.17)],TIMBER)
    for i,p in enumerate(shape):
        q = shape[(i+1)%len(shape)]
        for z,r in ((.48,.949),(.96,.883)):
            beam("Tie log around the angular outer wall",(p[0]*r,p[1]*r,z),(q[0]*r,q[1]*r,z),
                 .066,.070,TIMBER,bevel=0)
        for t in (.19,.50,.81):
            xx,yy = p[0]*(1-t)+q[0]*t,p[1]*(1-t)+q[1]*t
            beam("Sloping larch retaining stave",(xx*.981,yy*.981,.22),(xx*.85,yy*.85,1.19),
                 .081,.083,PALE_WOOD if t==.50 else TIMBER,bevel=0)
        if i in (0,1,2,6,9,10,11,12):
            start=(p[0]*.83,p[1]*.83,1.31)
            end=(q[0]*.83,q[1]*.83,1.31)
            beam("Thick squared mantlet on the open fighting walk",start,end,.24,.29,TIMBER,bevel=.012)
    # Stack a square corner block opposite the open fighting deck. In both the
    # front and game projections its parapet steps up on just one side.
    x,y = .53,.48
    box("Broad earth-filled corner crib",(x,y,1.45),(1.14,1.07,.66),EARTH,bevel=.023)
    box("Dark larch tie course below the upper storey",(x,y,1.77),(1.21,1.13,.13),
        TIMBER,bevel=.010)
    for dx in (-.50,.50):
        for dy in (-.46,.46):
            box("Larch quoin binding the corner crib",(x+dx,y+dy,1.59),(.123,.125,.90),
                TIMBER,bevel=.008)
            beam("Outward knee supporting the projecting upper block",(x+dx*.94,y+dy*.91,1.67),
                 (x+dx*1.17,y+dy*1.16,2.01),.095,.099,PALE_WOOD,bevel=.005)
    box("Projected platform on the four timber knees",(x,y,2.00),(1.32,1.20,.16),
        PALE_WOOD,bevel=.012)
    box("Dark covered wall behind the corner shutters",(x,y,2.22),(.95,.86,.36),TIMBER,bevel=.008)
    for dx in (-.52,0,.52):
        for dy in (-.47,.47):
            box("Squarish vertical boards around lookout slits",(x+dx,y+dy,2.23),
                (.19,.12,.38),PALE_WOOD,bevel=.006)
    box("Solid upper fighting floor",(x,y,2.45),(1.25,1.14,.15),TIMBER,bevel=.011)
    for dx in (-.43,.43):
        for dy in (-.40,.40):
            box("Thick squared timber parapet with wide gaps",(x+dx,y+dy,2.64),
                (.39,.35,.33),BARK,bevel=.012)
            box("Weathered cap on the corner parapet",(x+dx,y+dy,2.809),
                (.41,.37,.067),PALE_WOOD,bevel=.006)
    for dx in (-.28,.18):
        beam("Ladder stile up to the corner platform", (dx,-.33,1.16),
             (dx+.09,-.03,2.02),.057,.061,TIMBER,bevel=.003)
    for i in range(4):
        xx,yy,zz = .018*i,-.29+.064*i,1.27+.16*i
        beam("Trodden ladder rung",(xx-.28,yy,zz),(xx+.18,yy,zz),.052,.058,PALE_WOOD,bevel=.003)
    banner(STYLE,review,(.13,-.81,1.35),.50,.47)
    banner(STYLE,review,(x+.14,y-.611,2.43),.33,.43,support=TIMBER)


def arsenal(footprint, review):
    foundation("Darkened clay of the armourers' court",footprint,.085,EARTH)
    box("Continuous sill under the twin stores",(-.03,.22,.178),(2.63,2.13,.18),TIMBER,bevel=.019)
    # The paired felt tunnels fuse into one long industrial profile. Each
    # opens into a separate bay; the flues and packed stock are visible outside.
    for x,w,h in ((-.62,1.20,1.48),(.59,1.06,1.30)):
        felt_vault("Lashed felt tunnel over the armourers' stores",x,.28,w,1.75,h,.38,ribs=3,floor=.265)
        for side in (-1,1):
            box("Larch casing round stock bay",(x+side*(w/2-.07),.27,.71),(.089,1.55,.87),
                BARK,bevel=.006)
        box("Dark interior stockroom wall",(x,1.04,.87),(w-.14,.101,1.18),TIMBER,bevel=.006)
        beam("Worn threshold at the mouth of the bay",(x-w*.46,-.58,.302),(x+w*.46,-.58,.302),
             .089,.094,PALE_WOOD,bevel=.007)
    hearth = [(-.46,.27),(.43,.27),(.49,.47),(.38,.96),(-.43,.96),(-.54,.71)]
    terraced_solid("Rough clay stack set between the stores",hearth,[(.99,.25),(.97,1.46),(.77,1.67)],EARTH)
    for x,y,height,radius in ((-.27,.62,2.44,.17),(.14,.70,2.12,.13)):
        profile_z("Collared iron flue",[(radius*1.29,1.5),(radius,1.70),(radius*.86,height-.18),
                  (radius*1.12,height-.13),(radius*1.11,height-.065),(radius*.92,height),
                  (radius*.60,height),(radius*.60,height-.12)],"metal_iron",center=(x,y),sides=12)
        profile_z("Copper seam band around the flue",[(radius*1.015,height-.39),(radius*1.02,height-.34)],
                  "metal_copper",center=(x,y),sides=12)
    for x in (-.94,-.45,.13):
        box("Stacked iron-bound supply case",(x,-.94,.28),(.39,.45,.32),TIMBER,bevel=.013)
        for dx in (-.12,.12):
            box("Black iron binding over store chest",(x+dx,-.94,.449),(.041,.454,.026),
                "metal_iron",bevel=.003)
    work_table(.78,-.84,.81,.42,.72)
    for i in range(3):
        box("Dull forged plate on the bench",(.74+.068*i,-.85,.79+.025*i),(.33,.19,.034),
            "metal_iron",bevel=.005)
    banner(STYLE,review,(-.68,-.638,1.50),.34,.52)
    banner(STYLE,review,(.99,-.648,1.29),.28,.36)
