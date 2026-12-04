"""Khanate river craft: a stitched fishing coracle and a lash-built freight ferry."""

from math import cos, pi, sin, sqrt, tau

from building_fittings import team_cloth
from mesh import box, mesh, plain, tube
from steppe_nomad import FELT, PALE_WOOD, TIMBER
from task264_steppe_galley import oiled_hide, paddle


MOVES = {
    "fishing_boat": {
        "idle": "The hide bowl rocks; the square lift net hangs off the bow.",
        "walk": "A pair of short paddles sweeps while the skin boat pitches.",
        "gather": "The forked boom lowers the four corners of the net, then lifts the catch.",
        "build": "The boom dips outboard to rinse the mesh and returns to its fork.",
        "attack": "The little coracle recoils with its net gathered clear of the water.",
        "death": "The dipping frame rolls over with the sinking coracle.",
    },
    "transport_ship": {
        "idle": "The loading apron rides above the bow; the aft pennant stirs.",
        "walk": "The paired sweeps pull the low freight deck through the water.",
        "gather": "The slatted loading ramp lowers to take cargo aboard, then rises.",
        "build": "The bow ramp unfolds to offer a landing, then returns to the deck.",
        "attack": "The lashed freight platform recoils with its bow ramp raised.",
        "death": "The cargo deck lists, taking the lashings and bow apron under.",
    },
}


def skin_shell():
    # The coracle has a single shallow, open bowl with a turned-in mouth.
    # The two slight points and the uneven rising sheer break the ellipse.
    sides = 28
    def point(angle, width, length, z):
        end = cos(angle)
        rise = max(0, end)**5 * .055 + max(0, -end)**5 * .023
        return (width*sin(angle)*(1-.15*abs(end)**3), -length*end, z+rise)
    rings = ((.135,.40,-.086),(.225,.535,-.070),(.289,.646,-.017),
             (.318,.691,.072),(.310,.690,.149),(.297,.681,.169),
             (.278,.656,.164),(.273,.642,.105),(.249,.573,.048),(.174,.449,.006))
    vertices = [point(tau*j/sides, *row) for row in rings for j in range(sides)]
    faces = [(i*sides+j, i*sides+(j+1)%sides, (i+1)*sides+(j+1)%sides, (i+1)*sides+j)
             for i in range(len(rings)-1) for j in range(sides)]
    faces.extend((tuple(reversed(range(sides))), tuple(range(len(vertices)-sides,len(vertices)))))
    mesh("Single hollow sewn hide stretched over willow", vertices, faces, oiled_hide(), smooth=True)
    for width,length,z,radius,mat in ((.299,.679,.170,.014,PALE_WOOD),(.315,.692,.112,.010,TIMBER)):
        tube("Bent willow lip and stitched sheer",
             [point(tau*j/sides,width,length,z) for j in range(sides+1)],radius,mat,sides=6)
    for j in range(0,sides,2):
        a=tau*j/sides
        tube("Rawhide whip over the gunwale",[point(a-.04,.312,.691,.104),
             point(a,.302,.685,.182),point(a+.04,.279,.655,.142)],.007,TIMBER,sides=4)
    for y in (-.49,-.30,-.08,.14,.35,.51):
        w=.263*sqrt(1-(y/.66)**2)
        tube("Hoop exposed inside the sewn hull",[(-w,y,.142),(-w*.86,y,.050),
             (-w*.53,y,.018),(0,y,.012),(w*.53,y,.018),(w*.86,y,.050),(w,y,.142)],
             .010,PALE_WOOD,sides=4)
    for x in (-.062,0,.062):
        box("Narrow removable footboard",(x,.01,.039),(.055,.78,.018),TIMBER,bevel=0)
    for y in (-.015,.34):
        w=.30*sqrt(1-(y/.69)**2)
        seat=box("Willow thwart for the fishing crew",(0,y,.163),(2*w,.078,.022),PALE_WOOD,bevel=0)
        if y > 0:
            # A single dyed felt seat cover keeps the adjacent net handler's bench in plain wood.
            seat.data.materials.append(team_cloth())
            for face in seat.data.polygons:
                if face.normal.z > .9 or abs(face.normal.y) > .9:
                    face.material_index = 1


def pennant(x,y,base,height,length,*,drop=.88):
    top=base+height
    tube("Short willow flagstaff",[(x,y,base),(x,y,top+.027)],.013,TIMBER,sides=7)
    team=team_cloth()
    # Shaped fly with a central bite. The two faces carry the same identity.
    def cloth(u,v):
        bottom=top-height*drop+height*(.094*u+.14*max(0,1-abs(u-.83)/.17))
        return (x+.020*sin(tau*u-.35)*u,y+length*u,bottom+(top-bottom-.023*u)*v)
    segments=8
    verts=[cloth(i/segments,v) for i in range(segments+1) for v in (0,1)]
    n=len(verts)
    front=[(2*i,2*i+2,2*i+3,2*i+1) for i in range(segments)]
    edge=[*range(0,n,2),*range(n-1,0,-2)]
    faces=front+[tuple(n+j for j in reversed(face)) for face in front]
    faces.extend((a,b,b+n,a+n) for a,b in zip(edge,edge[1:]+edge[:1]))
    pieces=[mesh("Seat-dyed forked wool pennant", verts+[(vx+.005,vy,vz) for vx,vy,vz in verts],faces,team)]
    cord=plain("Undyed bone-coloured applique",(.60,.47,.29),.89)
    for side in (-.006,.011):
        for v in (.26,.52):
            path=[]
            for u,h in ((.18,v),(.39,v+.18),(.60,v)):
                xx,yy,zz=cloth(u,h)
                path.append((xx+side,yy,zz))
            pieces.append(tube("Double chevron of the river clan",path,.0055,cord,sides=4))
    return ("Flag",(x,y,top),pieces)


def lift_net():
    pivot=(.047,-.019,.323)
    for x in (-.019,.112):
        tube("Fork carrying the net lever",[(x,-.115,.153),(x,-.043,.292),(x,-.017,.347)],
             .018,TIMBER,sides=6)
    tube("Transverse pivot of the lifting arm",[(-.032,-.019,.323),(.129,-.019,.323)],
         .017,PALE_WOOD,sides=6)
    tip=(-.285,-.396,.842)
    members=[tube("Bent willow net boom",[(.140,.142,.212),pivot,(-.079,-.194,.576),tip],
                  .024,PALE_WOOD,sides=7)]
    rope=plain("Ochre flax cord soaked with river water",(.27,.179,.088),.87)
    # Four springy ribs share the load. Their free ends hold open a square
    # mouth; the cord surface descends to a rounded pocket in the middle.
    def pocket(u,v):
        drop=.19*(1-u*u)*(1-v*v)
        return (-.30+.228*u,-.423+.277*v,.541+.063*v+.029*u-drop)
    for u,v in ((-1,-1),(-1,1),(1,-1),(1,1)):
        corner=pocket(u,v)
        members.append(tube("Bent rib from boom to net corner",[tip,
                    (tip[0]+u*.145,tip[1]+v*.153,.752+.021*v),corner],.0125,PALE_WOOD,sides=5))
    mouth=[pocket(u,v) for u,v in ((-1,-1),(-1,1),(1,1),(1,-1),(-1,-1))]
    members.append(tube("Dyed handline around the square mouth",mouth,.010,team_cloth(),sides=5))
    for k in range(1,8):
        fixed=k/4-1
        series=[i/4-1 for i in range(9)]
        for path in ([pocket(fixed,v) for v in series],[pocket(u,fixed) for u in series]):
            members.append(tube("Sunk square mesh of the lifting net",path,.0043,rope,sides=4))
    return ("Work",pivot,members)


def fishing_boat():
    skin_shell()
    groups=[lift_net(),pennant(-.15,.353,.154,.305,.225,drop=.62)]
    # The sweep pivots sit close to the sheer so that the outer blade just
    # brushes the water at the end of a stroke.
    for side,mark in ((-1,"L"),(1,"R")):
        loc=(side*.287,.154,.155)
        tube("Leather thole for a short paddle",[(side*.280,.134,.146),
             (side*.294,.152,.177),(side*.28,.179,.15)],.007,TIMBER,sides=5)
        groups.append(paddle("Oar"+mark+"1",loc,(side*.154,.229,-.153),.036,PALE_WOOD))
    return groups


def freight_float(x,y,hide):
    rows=((-1,.013,.015,.104),(-.90,.070,.073,.068),(-.73,.111,.098,.038),
          (-.51,.124,.107,.036),(-.24,.128,.109,.036),(.12,.124,.109,.036),
          (.44,.126,.108,.036),(.71,.114,.103,.043),(.91,.076,.077,.067),(1,.015,.018,.097))
    sides=12
    def seam(row,a):
        pos,rx,rz,h=row
        return (x+rx*cos(a),y+.447*pos,h+rz*sin(a))
    verts=[seam(row,tau*j/sides) for row in rows for j in range(sides)]
    faces=[(i*sides+j,(i+1)*sides+j,(i+1)*sides+(j+1)%sides,i*sides+(j+1)%sides)
           for i in range(len(rows)-1) for j in range(sides)]
    faces.extend((tuple(reversed(range(sides))),tuple(range(len(verts)-sides,len(verts)))))
    mesh("Individually stoppered oxhide pontoon",verts,faces,hide,smooth=True)
    outer=.31 if x>0 else pi-.31
    tube("Outer folded welt on each skin",[seam(row,outer) for row in rows],.009,TIMBER,sides=5)
    for row in (rows[3],rows[6]):
        tube("Harness cinch around individual float",[seam(row,tau*j/10) for j in range(11)],
             .010,TIMBER,sides=5)


def cargo_deck():
    hide=oiled_hide()
    for x in (-.286,.286):
        for y in (-.408,.431):
            freight_float(x,y,hide)
    for x in (-.293,.293):
        tube("Long hewn runner bridging both skins",[(x,-.780,.129),(x,0,.159),(x,.818,.137)],
             .039,TIMBER,sides=7)
    for i in range(14):
        y=-.687+.107*i
        width=.844-.064*(abs(y)/.75)**3
        box("Split larch cargo tread",(0,y,.193),(width,.101,.055),
            TIMBER if i in (0,5,11) else PALE_WOOD,bevel=0)
    for x in (-.405,.405):
        tube("Long dark rubbed edge of the loading floor",[(x*.95,-.733,.186),(x,-.49,.201),
             (x,.43,.201),(x*.94,.777,.186)],.022,TIMBER,sides=6)
        for y in (-.55,-.21,.20,.55):
            side=1 if x>0 else -1
            tube("Visible figure-eight lashing over the edge board",[(x-side*.112,y-.032,.223),
                 (x,y+.032,.225),(x+side*.012,y+.04,.173),(x-side*.06,y+.004,.132)],
                 .009,TIMBER,sides=4)
    # A short hurdle and two wool bales are confined to the stern quarter.
    # The full-width bow and the centre remain clear for loading.
    for x in (-.358,.358):
        for y in (.41,.72):
            tube("Bowed hurdle stanchion",[(x,y,.195),(x*1.04,y,.319)],.015,TIMBER,sides=6)
        tube("Side keep rail",[(x*1.04,.405,.302),(x*1.04,.727,.302)],.014,PALE_WOOD,sides=6)
    tube("Low rear stop", [(-.376,.722,.288),(0,.74,.284),(.376,.722,.288)],.017,TIMBER,sides=6)
    for x,y,wrap in ((-.203,.565,FELT),(.020,.584,team_cloth())):
        rad=.076
        tube("Rolled felt blanket under two cargo straps",[(x,y-.104,.275),(x,y+.108,.275)],
             rad,wrap,sides=10)
        for offset in (-.061,.070):
            tube("Dark woven band around the felt",[(x+(rad+.003)*cos(tau*j/10),y+offset,
                 .275+(rad+.003)*sin(tau*j/10)) for j in range(11)],.009,TIMBER,sides=4)


def loading_apron():
    # Positive rotation about the transverse pin brings the upper lip down.
    pivot=(0,-.716,.226)
    tube("Crosswise hinge pin of the loading ramp",[(-.371,pivot[1],pivot[2]),
         (.371,pivot[1],pivot[2])],.025,TIMBER,sides=7)
    dy,dz=-.325,.222
    def at(x,u,rise=0):
        return (x,pivot[1]+dy*u,pivot[2]+dz*u+rise)
    moving=[]
    # Solid, double-faced treads meet two side stiles and a raised toe-board.
    for i in range(7):
        x=(i-3)*.085
        hw=.041
        verts=[at(x+offset,u,h) for h in (-.021,.015) for u,offset in
               ((.025,-hw),(1,-hw),(.981 if abs(i-3)==3 else 1,hw),(.025,hw))]
        faces=[(0,1,2,3),(4,7,6,5),(0,4,5,1),(1,5,6,2),(2,6,7,3),(3,7,4,0)]
        moving.append(mesh("Separate hardwood tread of the ramp",verts,faces,PALE_WOOD))
    for x in (-.274,.274):
        moving.append(tube("Stiffening stile under the ramp",[at(x,.015,-.023),at(x,1,-.024)],
                           .026,TIMBER,sides=6))
    for u in (.23,.57,.91):
        moving.append(tube("Transverse anti-slip cleat",[at(-.295,u,.024),at(.295,u,.024)],
                           .017,TIMBER,sides=5))
    return ("Ramp",pivot,moving)


def transport_ship():
    cargo_deck()
    groups=[loading_apron(),pennant(.336,.398,.209,.302,.260)]
    for side,mark in ((-1,"L"),(1,"R")):
        pivot=(side*.411,.050,.213)
        tube("Leather sleeve on the sweep pin",[(side*.400,.026,.194),
             (side*.422,.048,.234),(side*.399,.076,.199)],.011,TIMBER,sides=5)
        groups.append(paddle("Oar"+mark+"1",pivot,(side*.155,.293,-.206),.041,PALE_WOOD))
    return groups


def build(key):
    return {"fishing_boat": fishing_boat, "transport_ship": transport_ship}[key]()
