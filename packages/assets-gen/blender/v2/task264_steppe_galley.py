"""Khanate galley, a light lashed rowing raft on two sewn hide floats."""

from math import cos, pi, sin, tau

import numpy as np

from building_fittings import team_cloth
from mesh import beam, box, mesh, plain, profile_z, tube
from steppe_nomad import FELT, PALE_WOOD, TIMBER
from units_surface import atlas_surface, colored_texels


MOVES = {
    "idle": "Rock at anchor; the horsehair standard stirs.",
    "walk": "Row in a sweeping stroke as the twin floats pitch.",
    "gather": "Hold the long oars still while the signal drum sways.",
    "build": "Hold station with the long oars at rest.",
    "attack": "The wooden bow kicks aft as the raft recoils; oars stay still.",
    "death": "List into the water with the long oars at rest.",
}


def oiled_hide():
    sheets = [np.ones((128,128,4),dtype=np.float32) for _ in range(3)]
    for sheet, tile in zip(sheets,colored_texels("leather","987155",128),strict=True):
        sheet[:,:,:3] = tile
    return atlas_surface("Sewn chestnut hide of the rowing floats",sheets,metal=False)


def float_bag(side, hide):
    # Three inflated lobes share an envelope. Low necks at the lashings, a
    # tucked-up nose and tied leather ends give the raft a different sheer
    # line from a plank boat. The lowest skin lies just below the water plane.
    rows = [(-1.34,.019,.027,.184),(-1.27,.075,.075,.133),(-1.08,.143,.135,.087),
            (-.90,.153,.146,.082),(-.69,.145,.134,.084),(-.63,.133,.125,.086),
            (-.53,.153,.141,.084),(-.15,.161,.151,.084),(.16,.159,.146,.085),
            (.29,.136,.126,.088),(.39,.155,.142,.084),(.79,.153,.141,.088),
            (1.03,.135,.126,.105),(1.19,.091,.084,.132),(1.27,.029,.035,.157)]
    def vertex(section, a):
        y,rx,rz,z = section
        cx = side*(.292-.038*(abs(y)/1.34)**2)
        return (cx+rx*cos(a),y,z+rz*sin(a))
    sides = 14
    verts = [vertex(row,tau*j/sides) for row in rows for j in range(sides)]
    faces = [(i*sides+j,(i+1)*sides+j,(i+1)*sides+(j+1)%sides,i*sides+(j+1)%sides)
             for i in range(len(rows)-1) for j in range(sides)]
    faces.extend((tuple(reversed(range(sides))),tuple(range(len(verts)-sides,len(verts)))))
    mesh("Inflated oxhide float with cinched necks",verts,faces,hide,smooth=True)
    seam_angle = .36 if side > 0 else pi-.36
    tube("Rolled seam down the outside of the skin bag",
         [vertex(row,seam_angle) for row in rows],.009,TIMBER,sides=5)
    for i in (2,7,12):
        px,py,pz = vertex(rows[i],seam_angle)
        tube("Pale loop stitches across the rolled seam",[(px,py-.021,pz-.011),
             (px+side*.008,py,pz+.003),(px,py+.018,pz+.016)],.0046,PALE_WOOD,sides=5)
    for i in (5,9):
        tube("Braided collar gathering the hide", [vertex(rows[i],tau*j/10) for j in range(11)],
             .012,TIMBER,sides=4)


def raft_deck():
    # The parallel gaps leave both outer floats and the water between the
    # narrowed bows visible around the small central floor.
    for y in (-.91,-.59,-.18,.23,.66,.99):
        tube("Transverse larch yard", [(-.451,y,.214),(0,y+.011,.226),(.451,y,.214)],
             .031,TIMBER,sides=7)
        for s in (-1,1):
            x=s*.316
            tube("Crossed binding at the raft joint",[(x-.042,y-.038,.217),
                 (x+.036,y+.029,.256),(x+.045,y+.052,.222),(x-.035,y-.009,.187)],
                 .010,PALE_WOOD,sides=4)
    for i in range(7):
        x = (i-3)*.077
        forward = -1.01+.076*abs(i-3)
        aft = 1.15-.037*abs(i-3)
        box("Narrow bleached deck slat",(x,(forward+aft)/2,.260),
            (.073,aft-forward,.046),PALE_WOOD if i%3 else TIMBER,bevel=0)
    for side in (-1,1):
        tube("Flexible round larch rubbing strake",[(side*.317,-1.16,.244),
             (side*.389,-.67,.284),(side*.405,.15,.283),(side*.378,.88,.28),
             (side*.30,1.13,.268)],.026,TIMBER,sides=7)
    for y in (-.68,-.34,.00,.34):
        box("Pale transverse rowing seat",(0,y,.352),(.717,.092,.038),PALE_WOOD,bevel=0)
        for side in (-1,1):
            box("Seat foot on the larch deck",(side*.236,y,.309),(.048,.053,.078),TIMBER,bevel=0)


def roof_skin(team):
    # A low barrel of felt over two hoops, with a shadowed space underneath.
    # The shell is turned under at the edges and travels as a single soft group.
    rows = (.43,.54,.65,.76,.87,.98,1.07)
    # Split each straight lower segment at a quarter of the hood's height.
    # Matching points on both skins keep the dyed hem inside the old profile.
    hem_height = .234/4
    hem_x = 1 - .23*hem_height/.145
    xs = (-1,-hem_x,-.77,-.44,0,.44,.77,hem_x,1)
    heights = (0,hem_height,.145,.208,.234,.208,.145,hem_height,0)
    cols = len(xs)
    roof = []
    for i,y in enumerate(rows):
        sag = .014*(i%2)
        for u,h in zip(xs,heights):
            roof.append((.34*u,y,.53+h-sag))
    n = len(roof)
    skin = roof+[(x*.975,y,z-.014) for x,y,z in roof]
    top = [(i*cols+j,(i+1)*cols+j,(i+1)*cols+j+1,i*cols+j+1)
           for i in range(len(rows)-1) for j in range(cols-1)]
    border = [*range(cols),*(cols*(i+1)-1 for i in range(1,len(rows))),
              *range(n-2,n-cols-1,-1),*(cols*i for i in range(len(rows)-2,0,-1))]
    faces = top+[tuple(n+j for j in reversed(f)) for f in top]
    faces.extend((a,b,n+b,n+a) for a,b in zip(border,border[1:]+border[:1]))
    hood = mesh("Gathered felt hood over the afterdeck",skin,faces,FELT,smooth=True)
    hood.data.materials.append(team)
    for face in hood.data.polygons:
        if all(abs(xs[index % cols]) >= hem_x for index in face.vertices):
            face.material_index = 1
    objects = [hood]
    for i in (0,4,6):
        seam = [roof[cols*i+j] for j in (0,2,3,4,5,6,8)]
        objects.append(tube("Rolled seam over a hoop",[(x,y,z+.007) for x,y,z in seam],
                            .010,PALE_WOOD,sides=5))
    for side in (-1,1):
        for y in (.44,1.035):
            beam("Small timber canopy leg",(side*.277,y,.272),(side*.323,y,.54),
                 .040,.039,TIMBER,bevel=0)
    return ("Sail",(0,.76,.53),objects)


def square_standard(team):
    x,y = -.19,-.48
    tube("Burnished riding standard mast",[(x,y,.21),(x,y,.95),(x+.008,y+.01,1.44)],
         .027,TIMBER,sides=8)
    beam("Carved crosspiece for the horsehair tails",(x-.112,y,1.343),(x+.207,y,1.35),
         .023,.030,PALE_WOOD,bevel=0)
    profile_z("Copper knot on the pole",[(.031,1.403),(.04,1.437),(.013,1.484)],
              "metal_copper",center=(x+.008,y+.01),sides=8,cap=True)
    objects=[]
    hair=plain("Cream horsehair of the raft standard",(.50,.395,.245),.91)
    for i in range(3):
        xx=x-.127+i*.044
        objects.append(profile_z("Gathered mane tassel",[(.015,1.04+.014*i),(.038,1.10),
                       (.031,1.21),(.011,1.27),(.016,1.31)],hair,
                       center=(xx,y+.005*i),sides=8,cap=True))
        objects.append(tube("Mane cord",[(xx,y+.005*i,1.30),(xx,y,1.35)],.007,PALE_WOOD,sides=5))
    # Cut the player's swallowtailed cloth from one thickened corrugated strip.
    verts=[]
    for i in range(9):
        u=i/8
        px=x+.012+u*.235
        py=y-.015+.020*sin(tau*u)
        verts.extend(((px,py,.857+.062*(1-abs(2*u-1))),(px,py-.008,1.335)))
    n=len(verts)
    front=[(2*i,2*i+2,2*i+3,2*i+1) for i in range(8)]
    perimeter=[*range(0,n,2),*range(n-1,0,-2)]
    faces=front+[tuple(n+j for j in reversed(f)) for f in front]
    faces.extend((a,b,n+b,n+a) for a,b in zip(perimeter,perimeter[1:]+perimeter[:1]))
    objects.append(mesh("Seat-coloured swallowtail",verts+[(px,py+.006,pz) for px,py,pz in verts],
                        faces,team))
    return ("Flag",(x,y,1.35),objects)


def shield_panel(start, end, top, team):
    dx,dy=end[0]-start[0],end[1]-start[1]
    length=(dx*dx+dy*dy)**.5
    nx,ny=dy/length,-dx/length
    def point(u,out,z):
        return (start[0]+dx*u+nx*out,start[1]+dy*u+ny*out,z)
    shape=((.03,.61),(.18,.565),(.51,.531),(.84,.574),(.97,.64),
           (.96,top-.04),(.80,top),(.19,top),(.04,top-.055))
    n=len(shape)
    verts=[point(u,out,z) for out in (-.024,.026) for u,z in shape]
    faces=[tuple(reversed(range(n))),tuple(range(n,2*n))]
    faces.extend((i,(i+1)%n,n+(i+1)%n,n+i) for i in range(n))
    shield=mesh("Dyed felt shield with a raw felt edge",verts,faces,FELT)
    shield.data.materials.append(team)
    for face in shield.data.polygons:
        if len(face.vertices) == n:
            face.material_index = 1
    tube("Leather-bound shield crown",[point(u,.03,z) for u,z in shape[5:]],
         .015,TIMBER,sides=4)
    center=point(.50,.032,.724)
    rim=[point(.50+.042*cos(tau*k/8)/length,.033,.724+.042*sin(tau*k/8)) for k in range(8)]
    mesh("Weathered bronze shield boss",rim+[(center[0]+.024*nx,center[1]+.024*ny,center[2])],
         [(k,(k+1)%8,8) for k in range(8)]+[tuple(range(8))],"metal_copper")


def foredeck(team):
    rail=[(-.36,-.49),(-.41,-.81),(-.32,-1.12),(0,-1.23),
          (.32,-1.12),(.41,-.81),(.36,-.49),(0,-.41)]
    for side in (-1,1):
        for y in (-.98,-.53):
            beam("Splayed foredeck support",(side*.252,y,.228),(side*.318,y,.525),
                 .076,.081,TIMBER,bevel=0)
        beam("Visible forward platform knee",(side*.27,-.82,.239),(side*.36,-1.045,.522),
             .060,.064,PALE_WOOD,bevel=0)
    n=len(rail)
    deck=[(x,y,z) for z in (.488,.584) for x,y in rail]
    faces=[tuple(reversed(range(n))),tuple(range(n,n*2))]
    faces.extend((i,(i+1)%n,n+(i+1)%n,n+i) for i in range(n))
    mesh("Raised larch fighting deck",deck,faces,PALE_WOOD)
    for i,start in enumerate(rail):
        end=rail[(i+1)%n]
        shield_panel(start,end,.90 if 1<=i<=4 else .86,team)

    # A carved, non-functional bow silhouette for the game unit. One closed
    # cutout carries both outstretched arms and the centre spine.
    pivot=(0,-.842,.875)
    box("Dark pedestal with a broad top",(0,-.84,.742),(.16,.235,.309),TIMBER,bevel=0)
    box("Pale carved saddle at the top of the pedestal",(0,-.84,.890),(.25,.20,.043),
        PALE_WOOD,bevel=0)
    silhouette=[(-.056,-.60),(-.065,-.86),(-.24,-.86),(-.40,-.810),(-.505,-.71),
                (-.528,-.729),(-.452,-.86),(-.272,-.956),(-.103,-.976),(-.067,-.989),
                (-.04,-1.232),(.04,-1.232),(.067,-.989),(.103,-.976),(.272,-.956),
                (.452,-.86),(.528,-.729),(.505,-.71),(.40,-.810),(.24,-.86),
                (.065,-.86),(.056,-.60)]
    def crown(x,y):
        return .966+.23*abs(x)+.045*(-y-.84)
    pts=[(x,y,crown(x,y)+dz) for dz in (-.067,.014) for x,y in silhouette]
    k=len(silhouette)
    faces=[tuple(reversed(range(k))),tuple(range(k,k*2))]
    faces.extend((i,(i+1)%k,k+(i+1)%k,k+i) for i in range(k))
    carved=mesh("Single lashed wooden bow effigy",pts,faces,PALE_WOOD)
    straps=[]
    for y in (-.895,-.852):
        straps.append(box("Broad rawhide stripe on carved wood",(0,y,crown(0,y)+.012),
                          (.154,.029,.013),TIMBER,bevel=0))
    return ("BowRig",pivot,[carved,*straps])


def paddle(name, pivot, vector, broad, wood):
    # Facets across both sides of the blade keep the broad leaf readable at a
    # grazing angle. The given pivot is the pin at the edge of the deck.
    px,py,pz=pivot
    dx,dy,dz=vector
    length=(dx*dx+dy*dy)**.5
    nx,ny=-dy/length,dx/length
    def point(t, offset=0, raise_by=0):
        return (px+dx*t+nx*offset,py+dy*t+ny*offset,pz+dz*t+raise_by)
    shaft=tube("Single carved ash oar loom",[point(-.31),point(.29),point(.64)],
               .0155,wood,sides=7)
    rings=((.50,.014),(.65,broad*.78),(.81,broad),(1.0,broad*.60),(1.04,.012))
    verts=[point(t,span*u,h) for t,span in rings for u,h in ((-1,0),(0,.012),(1,0),(0,-.012))]
    faces=[(4*i+j,4*i+4+j,4*i+4+(j+1)%4,4*i+(j+1)%4)
           for i in range(len(rings)-1) for j in range(4)]
    faces.extend(((3,2,1,0),tuple(range(len(verts)-4,len(verts)))))
    blade=mesh("Leaf-ended paddle blade",verts,faces,wood)
    return (name,pivot,[shaft,blade])


def build():
    hide=oiled_hide()
    for s in (-1,1):
        float_bag(s,hide)
    raft_deck()
    team=team_cloth()
    groups=[roof_skin(team),square_standard(team),foredeck(team)]
    for idx,y in enumerate((-.70,-.36,-.02,.32),1):
        for side,mark in ((-1,"L"),(1,"R")):
            pivot=(side*.397,y,.307)
            tube("Leather loop around the oar pin",[(side*.38,y-.023,.276),
                 (side*.404,y-.014,.321),(side*.407,y+.028,.291)],.009,TIMBER,sides=5)
            groups.append(paddle(f"Oar{mark}{idx}",pivot,(side*.438,.177,-.302),.052,PALE_WOOD))
    groups.append(paddle("Helm",(.24,1.03,.308),(.19,.281,-.304),.066,TIMBER))
    # A pitched call drum sits between the bow ends. Its two heads form a
    # short static prop in neutral pose and move together in the work cycles.
    cx,cy=.006,.145
    drum=[profile_z("Bound skin of the bow signal drum",[(.082,.337),(.106,.356),
                    (.111,.416),(.094,.446)],hide,center=(cx,cy),sides=16,cap=True)]
    for z,r in ((.352,.108),(.433,.104)):
        drum.append(tube("Braided hoop of the call drum",[(cx+r*cos(tau*i/10),
                         cy+r*sin(tau*i/10),z) for i in range(11)],.008,TIMBER,sides=4))
    for dx in (-.067,.067):
        box("Stool beneath the raft drum",(cx+dx,cy,.306),(.042,.082,.055),TIMBER,bevel=0)
    groups.append(("Work",(cx,cy,.337),drum))
    return groups
