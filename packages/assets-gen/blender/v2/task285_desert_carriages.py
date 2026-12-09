"""Crescent merchant-city hirelings: four different datewood wagon bodies."""
from building_fittings import team_cloth
from mesh import mesh, plain, profile_z, tube
from task264_galleon import DECK, LINEN, OAK, bar, board, spar
from task271_fleet_forms import ensign
from task285_desert_crew import seated_master


def palette():
    return {
        "date": plain("Sun-polished datewood", (.242, .108, .045), .72),
        "cut": plain("Honey acacia end grain", (.390, .222, .094), .78),
        "brass": plain("Hammered warm brass", (.41, .225, .071), .53, .62),
        "rope": plain("Unbleached palm fibre", (.431, .292, .150), .91),
        "edge": plain("Madder selvage", (.215, .052, .033), .80),
        "henna": plain("Madder-dyed linen robe", (.287,.085,.040), .90),
        "sage": plain("Olive linen robe", (.165,.185,.098), .90),
        "umber": plain("Burnt almond travel coat", (.295,.169,.085), .90),
    }


def side_cutwork(label, x, outline, hole, depth, material):
    """Timber silhouette with daylight through the carved side instead of a painted hole."""
    n = len(outline)
    verts = [(u, y, z) for u in (x-depth/2,x+depth/2) for loop in (outline,hole) for y,z in loop]
    faces = []
    for i in range(n):
        j = (i+1)%n
        faces.extend(((i,j,n+j,n+i), (2*n+i,3*n+i,3*n+j,2*n+j),
                      (i,2*n+i,2*n+j,j), (n+i,n+j,3*n+j,3*n+i)))
    return mesh(label,verts,faces,material)


def striped_shade(x, y, width, depth, eave, crown, dyes, *, scalloped):
    """Open-sided, sagging strip-woven sunshade over a side platform; not a tent over the prop."""
    def at(u, v, thickness=0):
        arch = 1-u*u
        z = eave + crown*arch - .017*(1-v*v)*(.45+.55*arch) + .006*v
        return (x+width*u/2, y+depth*v/2, z+thickness)

    for side in (-1,1):
        for end in (-1,1):
            top = at(side,end)
            spar("Light acacia shade stake",(top[0]-.012*side,top[1],.284),top,.008,.006,dyes["cut"],7)
    nx, ny = 5, 6
    verts = [at(2*i/nx-1,2*j/ny-1,offset) for offset in (0,-.006)
             for j in range(ny+1) for i in range(nx+1)]
    n = len(verts)//2
    quads = [(j*(nx+1)+i,j*(nx+1)+i+1,(j+1)*(nx+1)+i+1,(j+1)*(nx+1)+i)
             for j in range(ny) for i in range(nx)]
    edge = [*range(nx+1),*[j*(nx+1)+nx for j in range(1,ny+1)],
            *[n-1-i for i in range(1,nx+1)],*[j*(nx+1) for j in range(ny-1,0,-1)]]
    faces = quads + [tuple(n+i for i in reversed(q)) for q in quads]
    faces.extend((a,b,b+n,a+n) for a,b in zip(edge,edge[1:]+edge[:1],strict=True))
    cloth = mesh("Undulating merchant stripe canvas",verts,faces,LINEN,smooth=True)
    cloth.data.materials.append(team_cloth())
    for i in range(nx*ny):
        cloth.data.polygons[i].material_index = cloth.data.polygons[len(quads)+i].material_index = (i//nx)%2
    for u in (-1,1):
        tube("Madder-edged selvedge", [at(u,2*j/ny-1) for j in range(ny+1)], .005,dyes["edge"],sides=5)
        if scalloped:
            for j in range(3):
                a,b = 2*j/3-1,2*(j+1)/3-1
                ay,az = at(u,a)[1:]
                by,bz = at(u,b)[1:]
                outline = [(ay,az),(by,bz),(by,bz-.013),((ay+by)/2,(az+bz)/2-.040),(ay,az-.013)]
                l = len(outline)
                points = [(at(u,a)[0]+offset,yy,zz) for offset in (-.003,.003) for yy,zz in outline]
                faces = [tuple(range(l)),tuple(range(l,2*l))]+[(i,(i+1)%l,l+(i+1)%l,l+i) for i in range(l)]
                mesh("Small pendant cut in the woven valance",points,faces,LINEN if j%2 else team_cloth())
    for v in (-1,1):
        tube("Palm rib visible under the shade",[at(2*i/nx-1,v,-.009) for i in range(nx+1)],
             .007,dyes["cut"],sides=6)


def banded_roll(x1, x2, y, z, p):
    spar("Furled canvas awning",(x1,y,z),(x2,y,z),.029,.028,LINEN,10)
    for i in (1,2,4,5):
        u = x1+(x2-x1)*i/6
        spar("Woven stripes around rolled canvas",(u-.009,y,z),(u+.010,y,z),.030,.030,team_cloth(),10)
    for x in (x1+.010,x2-.010):
        spar("Roll lash",(x-.003,y,z),(x+.003,y,z),.032,.032,p["edge"],10)


def apron(x, y, z, width, p):
    # Compact tapered saddlebag cloth hangs outside the rear quarter, above the tyre.
    pts=[(-.50,.02),(.50,.02),(.47,-.30),(.19,-.38),(0,-.47),(-.24,-.40),(-.46,-.31)]
    n=len(pts)
    vertices=[(x+offset,y+dy*width,z+dz*width) for offset in (-.004,.004) for dy,dz in pts]
    faces=[tuple(range(n)),tuple(range(n,2*n))]+[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]
    mesh("Merchant saddlebag pennon",vertices,faces,team_cloth())
    tube("Undyed fringe braid",[(x+(.006 if x>0 else -.006),y+dy*width,z+dz*width)
                                 for dy,dz in pts[2:]],.006,p["rope"],sides=5)


def bed(groups, p):
    wheels = [pivot for bone,pivot,_ in groups if bone.startswith("Wheel")]
    # Bed and side stations leave the original articulated wheel tracks exposed.
    for side in (-1,1):
        outline=[(-.416,.179),(-.349,.247),(.233,.262),(.385,.324),(.373,.208),(.225,.174)]
        hole=[(-.291,.205),(-.259,.219),(.235,.231),(.308,.264),(.298,.236),(.215,.203)]
        side_cutwork("Upswept pierced caravan runner",side*.170,outline,hole,.055,p["date"])
    for y in sorted({round(v.y,3) for v in wheels}):
        z=next(v.z for v in wheels if abs(v.y-y)<.001)
        spar("Wagon axle under travelling deck",(-.280,y,z),(.280,y,z),.031,.031,OAK,8)
    for i in range(7):
        y = -.333+i*.103
        board("Close laid palm decking",(0,y,.253),(.385 if i<5 else .456,.097,.028),DECK)
    for side in (-1,1):
        for y in (-.265,.261):
            board("Hammered runner corner", (side*.201,y,.219),(.011,.037,.062),p["brass"])
    board("Rear side saddle platform",(.126,.322,.275),(.215,.164,.031),p["date"])
    board("Woven seat cushion",(.159,.324,.303),(.142,.101,.031),p["edge"])


def fittings(key, groups):
    p = palette()
    bed(groups,p)
    pivot = next(point for label,point,_ in groups if label=="Mechanism")
    if key == "trebuchet":
        for side in (-1,1):
            summit=(side*.137,pivot.y,pivot.z)
            for y in (-.338,.260):
                bar("Crescent tower tapering hardwood leg",(side*.177,y,.262),summit,.046,.055,p["date"])
            bar("Low honeywood tie of tower",(side*.163,-.215,.402),(side*.163,.151,.402),.029,.038,p["cut"])
            tube("Tower gilded pin cap",[(side*.141,pivot.y,pivot.z),(side*.165,pivot.y,pivot.z)],
                 .038,p["brass"],sides=10)
            apron(side*.180,.082,.413,.190,p)
        striped_shade(-.180,.312,.167,.194,.466,.051,p,scalloped=True)
        robe = p["umber"]
    elif key == "mangonel":
        for side in (-1,1):
            outer=[(-.319,.258),(-.175,.416),(pivot.y,.481),(.188,.270),(.194,.252)]
            inner=[(-.218,.285),(-.143,.370),(pivot.y,.424),(.103,.288),(.094,.282)]
            side_cutwork("Pointed arch of the low thrower cart",side*.143,outer,inner,.035,p["date"])
            apron(side*.205,.061,.317,.199,p)
        striped_shade(-.167,.299,.208,.221,.466,.076,p,scalloped=True)
        for y in (-.12,.006):
            profile_z("Clay water flask carried in the shade",[(.030,.275),(.046,.307),(.039,.350),(.018,.368)],
                      p["henna"],center=(.146,y),sides=9,cap=True)
        robe = p["sage"]
    elif key == "springald":
        for side in (-1,1):
            outer=[(-.251,.267),(-.227,.341),(-.160,.407),(.191,.301),(.198,.264)]
            inner=[(-.159,.294),(-.153,.324),(-.133,.359),(.088,.302),(.076,.289)]
            side_cutwork("Moulded stock of the low cross-cart",side*.125,outer,inner,.043,p["cut"])
            apron(side*.210,.105,.309,.202,p)
        striped_shade(-.166,.317,.168,.161,.382,.046,p,scalloped=False)
        banded_roll(-.220,-.098,.234,.385,p)
        robe = p["henna"]
    else:
        for side in (-1,1):
            outline=[(-.252,.269),(-.181,.398),(-.091,.412),(.171,.315),(.265,.256)]
            cutout=[(-.165,.294),(-.131,.347),(-.078,.363),(.101,.312),(.135,.292)]
            side_cutwork("Hammered and pierced bombard side cheek",side*.128,outline,cutout,.055,p["date"])
            apron(side*.208,.061,.306,.209,p)
        for y in (.181,.365):
            bar("Rear saddle cradle",(-.21,y,.26),(-.206,y,.381),.022,.020,p["cut"])
        # This heavy piece travels with its shade furled; keep the muzzle silhouette open.
        spar("Canopy tucked on the left side",(-.207,.142,.385),(-.207,.412,.385),.036,.033,LINEN,12)
        for y in (.169,.232,.311,.384):
            spar("Team weave across the folded shade",(-.207,y-.012,.385),(-.207,y+.012,.385),
                 .037,.036,team_cloth(),12)
        robe = p["sage"]
    seated_master(.159,.324,.317,robe)
    # No new motion contract: this small merchant flag still responds to the commissioned Flag bone.
    return ensign(.337,.272,.592 if key=="trebuchet" else .541,False,x=-.133,l=.155)
