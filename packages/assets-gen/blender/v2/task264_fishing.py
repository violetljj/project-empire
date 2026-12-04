"""Small Aegis clinker boat with a dipping net and a low, loose-footed sail."""

from math import cos, pi, sin, tau

from building_fittings import team_cloth
from mesh import UV_SURFACE, box, mesh, plain, profile_z, tube


OAK = "wood_old_planks"
ASH = "wood_planed"
LINEN = "cloth_linen"
RIG = "wood_bark"

MOVES = {
    "idle": "Hull rocks at anchor; sail and pennon stir.",
    "walk": "Boat rides the swell under sail; stern sweep steers.",
    "gather": "Side net dips, then lifts its catch.",
    "build": "Crew tends the hauling frame and raises the net.",
    "attack": "Boat sheers away, drawing in its gear.",
    "death": "Hull heels and settles beneath the waterline.",
}

# Longitudinal station, half beam, height of the sheer. The stem faces -Y.
STATIONS = ((-.855,.018,.262),(-.779,.104,.226),(-.633,.187,.194),(-.467,.234,.175),
            (-.290,.258,.163),(-.075,.266,.158),(.145,.262,.160),(.349,.248,.170),
            (.528,.210,.184),(.669,.164,.198),(.791,.125,.222),(.841,.107,.235))
KEEL = -.102


def rod(label, points, radius, mat=ASH, sides=6):
    return tube(label, points, radius, mat, sides=sides)


def linen_panel(label, verts, front, edge, mat):
    n = len(verts)
    faces = front+[tuple(n+i for i in reversed(f)) for f in front]
    faces += [(i,j,j+n,i+n) for i,j in zip(edge,edge[1:]+edge[:1],strict=True)]
    return mesh(label, verts+[(x+.003,y,z) for x,y,z in verts], faces, mat, smooth=True)


def hull():
    # The repeating short outward ledge at each seam makes the laps catch light.
    outer = ((0,0),(.38,.14),(.630,.28),(.593,.29),(.812,.47),(.776,.48),
             (.938,.691),(.913,.700),(1.010,.936),(.979,.944),(1.,1.0))
    inside = ((.923,.991),(.891,.727),(.757,.495),(.562,.292),(.334,.212),(0,.196))
    cross = outer+inside
    n = len(cross)
    for side in (-1,1):
        vertices = []
        for y,hw,sheer in STATIONS:
            bottom = KEEL+.158*(abs(y)/.855)**3.4
            vertices.extend((side*hw*w,y,bottom+(sheer-bottom)*h) for w,h in cross)
        faces = [(row*n+i,(row+1)*n+i,(row+1)*n+i+1,row*n+i+1)
                 for row in range(len(STATIONS)-1) for i in range(n-1)]
        # The bow and transom recess close the two ends of the overlapping strakes.
        faces += [tuple(reversed(range(n))), tuple(range(len(vertices)-n,len(vertices)))]
        obj = mesh("Clinker planks and hollow inner skin",vertices,faces,OAK)
        layer = obj.data.uv_layers[UV_SURFACE]
        for face in obj.data.polygons:
            for loop_i in face.loop_indices:
                vertex = obj.data.loops[loop_i].vertex_index
                row,ring = divmod(vertex,n)
                layer.data[loop_i].uv = (STATIONS[row][0]*2, .79*cross[ring][1]+.018*ring)
        rod("Sapwood rubbing strake",[(side*hw,y,sheer-.020) for y,hw,sheer in STATIONS],.014,ASH)
        rod("Light oiled gunwale cap",[(side*hw*.973,y,sheer+.003) for y,hw,sheer in STATIONS],.012,ASH)
    rod("Curved false keel and raised stem", [(0,-.883,.292),(0,-.875,.225),(0,-.857,.054),
        (0,-.731,-.012),(0,-.577,-.066),(0,-.27,-.096),(0,.19,-.101),
        (0,.57,-.068),(0,.770,.009),(0,.849,.053),(0,.866,.251)],.012,OAK,sides=6)
    y,w,h = STATIONS[-1]
    bottom = KEEL+.158*(y/.855)**3.4
    outline = [(-w,h),(-w*.89,.168),(-w*.58,.098),(0,bottom),(w*.58,.098),(w*.89,.168),(w,h)]
    transom = [(x,cy,z) for cy in (y-.012,y+.003) for x,z in outline]
    faces=[tuple(reversed(range(7))),tuple(range(7,14))]+[(i,(i+1)%7,(i+1)%7+7,i+7) for i in range(7)]
    mesh("Carved oak transom",transom,faces,ASH)
    for row in (2,3,4,5,7,8,9):
        y,hw,sheer = STATIONS[row]
        rod("Bent oak floor timber",[(-.921*hw,y,sheer-.013),(-.759*hw,y,.049),(-.43*hw,y,-.029),
            (0,y,-.046),(.43*hw,y,-.029),(.759*hw,y,.049),(.921*hw,y,sheer-.013)],.010,ASH,sides=5)
    for i in (-1,0,1):
        box("Lift-out bottom board",(i*.053,.012,-.011),(.050,1.20,.027),ASH,bevel=0)
    for row in (3,6,8):
        y,hw,sheer = STATIONS[row]
        box("Transverse rowing thwart",(0,y,sheer-.057),(hw*1.79,.094,.028),ASH,bevel=0)
        for sign in (-1,1):
            box("Seat cleat",(sign*hw*.85,y,sheer-.081),(.041,.103,.028),OAK,bevel=0)


def basket(x,y):
    weave = plain("Oiled willow creel",(.297,.161,.058),.87)
    for z,radius in ((.025,.061),(.046,.073),(.075,.079),(.107,.085),(.127,.088)):
        points = [(x+radius*cos(tau*i/12),y+.82*radius*sin(tau*i/12),z) for i in range(13)]
        rod("Horizontal wicker course",points,.0052,weave,sides=4)
    for i in range(8):
        a = tau*i/8
        rod("Upright willow stake",[(x+.060*cos(a),y+.050*sin(a),.024),
            (x+.086*cos(a+.09),y+.071*sin(a+.09),.126)],.0039,weave,sides=4)
    rod("Bent creel handle",[(x+.070*cos(pi*i/8), y, .125+.056*sin(pi*i/8)) for i in range(9)],
        .0054,weave,sides=5)
    profile_z("Creel interior",[(.060,.003),(.062,.019),(.071,.043),(.079,.099),(.077,.111)],OAK,
              center=(x,y),sides=10,cap=True)
    silver = plain("Mackerel flank",(.355,.398,.353),.45,.23)
    for cy,shift in ((y-.025,-.006),(y+.007,.007),(y+.037,-.004)):
        cx=x+shift
        verts=[(cx-.052,cy,.118),(cx-.030,cy-.012,.117),(cx+.017,cy-.017,.121),
               (cx+.049,cy,.122),(cx+.017,cy+.014,.121),(cx-.030,cy+.011,.117),
               (cx+.003,cy,.136),(cx-.066,cy-.012,.122),(cx-.065,cy+.013,.123)]
        mesh("Silver catch in the creel",verts,[(i,(i+1)%6,6) for i in range(6)]+[(0,7,8)],silver)


def sailcloth():
    mast_y = -.318
    heel, head = .249,.944
    rod("Fitted ash mast",[(0,mast_y,-.022),(0,mast_y,.545),(.014,mast_y+.026,.994)],.016,ASH,sides=8)
    rod("Forestay tied into stem",[(.009,mast_y+.023,.935),(.003,-.599,.591),(0,-.844,.245)],.0048,RIG,sides=4)
    pivot = (.009,mast_y+.022,head)
    # u runs from the luff to the clew; rows run upwards from the sail's foot.
    def point(u,v):
        x = .021+.166*u+.079*sin(pi*u)*(.29+.71*sin(pi*v))*(1-.40*v)
        y = mast_y+.022+u*.756
        bottom = heel+.009*sin(pi*u)+u*.078
        top = head+(bottom-head)*u
        return (x,y,bottom+(top-bottom)*v)

    us = [i/7 for i in range(7)]
    rows = (0,.205,.52,.79,1.)
    n = len(us)
    verts = [point(u,v) for v in rows for u in us]+[point(1,0)]
    tip = len(verts)-1
    faces = [(r*n+i,r*n+i+1,(r+1)*n+i+1,(r+1)*n+i) for r in range(4) for i in range(n-1)]
    faces += [(r*n+n-1,tip,(r+1)*n+n-1) for r in range(4)]
    edge = [*range(n),tip,*reversed(range(4*n,5*n)),3*n,2*n,n]
    canvas = linen_panel("Loose flax sail with sewn foot stripe",verts,faces,edge,LINEN)
    canvas.data.materials.append(team_cloth())
    for i in (*range(n-1),4*(n-1)):
        canvas.data.polygons[i].material_index = 1
        canvas.data.polygons[len(faces)+i].material_index = 1
    yard = rod("Tapered sprit at sail head",[point(0,1),point(.47,1),point(1,0)],.011,ASH)
    foot = rod("Foot rope along the bunt",[point(i/7,0) for i in range(8)],.0037,RIG,sides=4)
    return ("Sail",pivot,[canvas,yard,foot])


def pennon():
    pivot = (.015,-.295,.976)
    x,y,z = pivot
    verts=[(x,y,z),(x+.055,y+.111,z+.012),(x+.062,y+.227,z-.010),
           (x+.046,y+.159,z-.054),(x+.056,y+.227,z-.086),
           (x+.045,y+.111,z-.079),(x,y,z-.086)]
    fabric = linen_panel("Split pennon at the mast truck",verts,[(0,1,5,6),(1,2,3,5),(3,4,5)],
                         list(range(7)),team_cloth())
    return ("Flag",pivot,[fabric])


def dipping_net():
    pivot=(.201,.344,.178)
    rod("Fork at the net roller",[(.190,.307,.044),(.205,.343,.186),(.229,.350,.213)],.014,ASH)
    # The suspended net sits beside the stern so the deck and baskets remain visible.
    def point(u,v):
        sag = sin(pi*u)
        return (.299+.074*u+.048*sag*v, .063+.641*u,
                .239+.072*u-.016*sag-v*(.046+.171*sag))

    members=[rod("Net hauling lever",[pivot,(.247,.364,.254),point(.53,0)],.012,ASH),
             rod("Long upper spar above net",[point(0,0),point(.45,0),point(1,0)],.009,ASH),
             rod("Seine weighted foot line",[point(i/12,1) for i in range(13)],.0048,RIG,sides=4)]
    for u in (0,1):
        members.append(rod("Seine corner lash",[point(u,0),point(u,1)],.0045,RIG,sides=4))
    # Clip both sets of diagonal cords to the four sides of the hanging panel.
    for slope in (-3,3):
        for j in range(-12,13):
            v0 = j*.25
            lo,hi=sorted((-v0/slope,(1-v0)/slope))
            lo,hi=max(0,lo),min(1,hi)
            if hi-lo > .01:
                path = [point(u,v0+slope*u) for u in (lo,(lo+hi)/2,hi)]
                members.append(rod("Knotted mesh of the dip net",path,.0038,RIG,sides=4))
    cork = plain("Weathered oak net floats",(.425,.268,.109),.87)
    for u in (.06,.26,.46,.66,.86):
        xx,yy,zz=point(u,0)
        members.append(rod("Cork float on the upper rope",[(xx,yy-.020,zz-.005),
                           (xx,yy+.020,zz+.005)],.012,cork,sides=7))
    return ("Work",pivot,members)


def stern_sweep():
    pivot=(-.096,.652,.199)
    shaft=rod("Single long steering sweep",[(-.039,.441,.281),pivot,(-.208,.797,.054)],.011,ASH)
    verts=[(-.200,.786,.065),(-.228,.790,.037),(-.295,.834,-.038),(-.288,.862,-.065),
           (-.256,.871,-.050),(-.186,.803,.053)]
    verts += [(x+.007,y+.002,z-.004) for x,y,z in verts]
    faces=[tuple(range(6)),tuple(reversed(range(6,12)))]+[(i,(i+1)%6,(i+1)%6+6,i+6) for i in range(6)]
    blade=mesh("Worn paddle of the steering sweep",verts,faces,ASH)
    return ("Helm",pivot,[shaft,blade])


def build():
    hull()
    basket(-.087,-.090)
    basket(.073,-.064)
    return [sailcloth(),pennon(),dipping_net(),stern_sweep()]
