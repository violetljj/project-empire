"""Portable civic buildings of the Khanate's castle-age camp."""

from math import cos, pi, sin, tau

from building_fittings import banner, foundation
from mesh import beam, box, mesh, plain, profile_z, trim_uv, tube
from steppe_nomad import FELT, PALE_WOOD, TIMBER


STYLE = "steppe_nomad"


def timber(name, a, b, width, material=TIMBER):
    return beam(name, a, b, width, width, material, bevel=0)


def build_lot(footprint):
    foundation("Trodden clay beneath the demountable camp", footprint, .075, "earth_rammed")


def felt_vault(name, x, y, width, depth, spring, rise, *, ribs=4, floor=.075):
    """A wagon-bow roof, with overlapped felt and ribs lashed across its span."""
    xs = (-1, -.88, -.57, 0, .57, .88, 1)
    zs = (0, .55, .88, 1, .88, .55, 0)
    verts = []
    for i in range(ribs*2+1):
        v = i/(2*ribs)
        sag = .045*(i % 2)
        for u, h in zip(xs, zs):
            verts.append((x+width*u/2, y+depth*(v-.5), spring+rise*h-sag))
    faces = []
    for i in range(ribs*2):
        for j in range(6):
            a = i*7+j
            faces.append((a, a+1, a+8, a+7))
    mesh(name, verts, faces, FELT, smooth=True)
    for i in range(ribs+1):
        line = [(px, py, pz+.012) for px, py, pz in verts[i*14:i*14+7]]
        tube("Bent roof hoop under a sewn felt seam", line, .021, PALE_WOOD, sides=6)
    for sign in (-1, 1):
        xx = x+sign*width*.5
        timber("Continuous dark eave rail", (xx,y-depth*.51,spring-.025),
               (xx,y+depth*.51,spring-.025), .088)
        for yy in (y-depth*.46,y+depth*.46):
            timber("Raking hall post", (x+sign*width*.46,yy,floor),
                   (xx,yy,spring), .095)


def work_table(x, y, width, depth, top):
    box("Oiled plank counting table", (x,y,top), (width,depth,.077), PALE_WOOD)
    for sign in (-1,1):
        xx = x+sign*width*.35
        box("Trestle below the work surface", (xx,y,(top+.08)/2),
            (.074,depth*.81,top-.08), TIMBER, bevel=0)


def chest(x, y, width, depth, height, bottom=.075):
    box("Iron-bound remittance chest", (x,y,bottom+height*.5), (width,depth,height),
        TIMBER, bevel=.015)
    box("Rounded pale lid on the strongbox", (x,y,bottom+height+.02),
        (width+.025,depth+.024,.055), PALE_WOOD, bevel=.009)
    for sign in (-1,1):
        xx = x+sign*width*.32
        box("Bent-iron chest strap", (xx,y,bottom+height+.05),
            (.04,depth+.034,.025), "metal_iron", bevel=0)
        box("Strap end on the front", (xx,y-depth*.5-.013,bottom+height*.54),
            (.04,.022,height), "metal_iron", bevel=0)


def university(footprint, review):
    build_lot(footprint)
    # The teaching shelter opens onto an observation platform. A quadrant
    # uses the triangular interval above the canopy as its own silhouette.
    felt_vault("Reading tent of the travelling college", -.55,.08,1.42,2.10,1.17,.60)
    box("Wind screen at the back of the school", (-.55,.99,.67),
        (1.22,.075,1.14), FELT, bevel=0)
    work_table(-.55,-.13,.99,.48,.67)
    for xx in (-.84,-.48,-.30):
        box("Folded book of star readings", (xx,-.12,.747), (.14,.27,.062),
            "cloth_linen", bevel=.009)
    box("Planked observation terrace", (.75,.17,.19), (1.10,1.65,.22), TIMBER, bevel=.019)
    for sign in (-1,1):
        timber("Trestle carrying the quadrant pivot", (.73+sign*.36,-.07,.28),
               (.73,.13,1.94), .125)
    timber("Rear leg of sighting trestle", (.73,.81,.27), (.73,.13,1.94), .126)

    # Reader sees the arc against the sky from the usual three-quarter camera.
    cx,cy,cz=.67,.13,1.98
    def sight(r, ang):
        return (cx+.91*r*cos(ang), cy+.415*r*cos(ang), cz+r*sin(ang))
    start,end=pi*.32,pi*.86
    arc=[sight(1.16,start+(end-start)*i/15) for i in range(16)]
    tube("Sighting quadrant with brass-bound limb", arc,.071,PALE_WOOD,sides=8)
    for angle in (start,(2*start+end)/3,(start+2*end)/3,end):
        timber("Spokes of the open sighting quadrant", (cx,cy,cz),sight(1.16,angle), .068)
    for i in range(9):
        a=start+(end-start)*i/8
        timber("Pegs marking equal angles",sight(1.12,a),sight(1.21,a),.030,"metal_copper")
    timber("Sliding alidade extending past the arc", sight(-.21,pi*.64),
           sight(1.34,pi*.64),.064,"metal_copper")
    banner(STYLE,review,(-.84,-.984,1.25),.45,.62)


def diagonal_yard(cx, cy):
    """The loom and the yard hoist each face the road on the diagonal."""
    def point(across, forward, height):
        return (cx+.7071*(across+forward), cy+.7071*(across-forward), height)
    return point


def guild_hall(footprint, review):
    build_lot(footprint)
    # A lower dye shelter occupies the southwest pad. Beyond it the long
    # daylight loom stands clear: one half loaded, the other ready to thread.
    felt_vault("Small dyer's cover on the edge of the guild",-.84,-.64,1.03,1.34,.75,.31,ribs=2)
    box("Dye shelter wind screen",(-.84,-.035,.39),(.88,.079,.62), FELT,bevel=0)
    work_table(-.82,-.70,.70,.43,.43)
    banner(STYLE,review,(-.89,-1.23,.84),.34,.40)
    point = diagonal_yard(.47,.39)
    for u in (-.82,.82):
        timber("Raked fork of the guild loom",point(u,.14,.08),point(u,-.04,2.13),.154)
        timber("Rear foot of the loom trestle",point(u,-.41,.08),point(u,.01,1.45),.103,PALE_WOOD)
        timber("Exposed loom tenon at the crown",point(u,-.04,1.98),point(u,-.04,2.19),.137)
    beam("Full-span pale warp beam",point(-1.02,-.02,1.93),point(1.03,-.02,1.93),
         .152,.169,PALE_WOOD,bevel=.012)
    timber("Through-beam under the two loom bays",point(-.92,.095,.44),point(.93,.095,.44),.109)
    # A narrow woven rug leaves the complete right bay empty between beams.
    for name, bottom, top, material in (("Hanging wool web",.45,1.39,"cloth_wool"),
            ("Dyed diamond hem",.55,.76,STYLE),("Narrow upper selvage",1.22,1.33,STYLE)):
        gap=.066 if material==STYLE else .052
        corners=[point(a,gap,z) for a,z in ((-.69,bottom),(.03,bottom),(.03,top),(-.69,top))]
        item=mesh(name,corners,[(0,1,2,3)],material)
        if material==STYLE:
            trim_uv(item,STYLE,"woven_diamond")
    for i in range(7):
        u=-.66+.109*i
        timber("Pale unfinished warp",point(u,.052,1.385),point(u,-.02,1.88),.017,"cloth_linen")
    tube("Finished rug coiled on its winding stick",
         [point(-.73,.075,.445),point(.07,.075,.445)],.080,"cloth_wool",sides=12)


def treasury_vault(footprint, review):
    build_lot(footprint)
    # A strongroom lashed on two skids. The low, flat weather cover exposes
    # the iron straps and the square sliding shutter from the roadway.
    x,y=.48,.63
    for yy in (y-.39,y+.39):
        box("Hardwood skid with iron-shod nose",(x,yy,.16),(1.92,.13,.16),TIMBER,bevel=.022)
    box("Planked vault body under iron binding",(x,y,.61),(1.74,1.03,.83),TIMBER,bevel=.026)
    box("Weather felt compressed under lid battens",(x,y,1.05),(1.84,1.12,.14),FELT,bevel=.025)
    for xx in (x-.76,x-.29,x+.34,x+.77):
        box("Iron plate across the removable lid",(xx,y,1.13),(.074,1.14,.042),"metal_iron",bevel=.006)
        box("Strap returning down the face of the safe",(xx,y-.525,.63),
            (.074,.035,.84),"metal_iron",bevel=.005)
    door_y=y-.544
    box("Square oak locking shutter",(x+.18,door_y,.63),(.54,.075,.76),PALE_WOOD,bevel=.010)
    for z in (.39,.65,.91):
        box("Forged sliding bar",(x+.18,door_y-.05,z),(.61,.052,.068),"metal_iron",bevel=.006)
    box("Copper face of the lock",(x+.17,door_y-.089,.65),(.13,.033,.16),"metal_copper",bevel=.007)
    banner(STYLE,review,(x-.58,door_y-.08,1.04),.32,.43)

    # Two independent scissor trestles support the chain hoist. The open
    # V above the crossing is prominent even with both cargo slings loaded.
    point=diagonal_yard(-.70,-.68)
    for f in (-.17,.15):
        for s in (-1,1):
            beam("Heavy crossed hoist spar",point(-s*.53,f,.09),point(s*.69,f-.025,2.13),
                 .166,.153,PALE_WOOD if f>0 else TIMBER,bevel=.009)
    timber("Toggle through the crossed hoist legs",point(0,-.28,.99),point(0,.25,.99),.192)
    timber("Spindle for the hanging ingot pan",point(.63,-.28,2.02),point(.63,.34,2.02),.145)
    tube("Twisted sling from the outboard spindle",
         [point(.63,.27,2.02),point(.66,.35,1.51),point(.63,.35,1.36)],.027,TIMBER,sides=6)
    cx,cy,_=point(.63,.35,1.36)
    profile_z("Copper-banded suspended ingot pan",[(.085,1.18),(.21,1.24),(.26,1.34),
              (.255,1.365)], "metal_copper", center=(cx,cy),sides=14,cap=True)
    for s in (-1,1):
        timber("Bridle of the ingot pan",point(.63,.35,1.56),point(.63+s*.22,.35,1.35),.033)
    chest(-.53,-1.01,.63,.44,.32)


def cart_wheel(x,y,z,radius):
    points = [(x,y+radius*cos(tau*i/16),z+radius*sin(tau*i/16)) for i in range(17)]
    tube("Steam-bent felloe of the weighing cart", points,.036,TIMBER,sides=6)
    for i in range(4):
        angle=pi*i/4
        dy, dz = radius*.96*cos(angle), radius*.96*sin(angle)
        timber("Spoke through the cart hub", (x,y-dy,z-dz),(x,y+dy,z+dz),.043,PALE_WOOD)
    timber("Axle peg", (x-.053,y,z),(x+.053,y,z),.092)


def trade_waystation(footprint, review):
    build_lot(footprint)
    # Two long forward shafts identify the roadside cart from high up.
    for x in (-.32,.32):
        timber("Cart shaft resting on the ground", (x*.77,-.925,.117),
               (x,.68,.48),.088,PALE_WOOD)
    box("Axletree bolted under the cart", (0,.25,.41),(1.20,.11,.11),TIMBER,bevel=.013)
    for sign in (-1,1):
        cart_wheel(sign*.62,.25,.41,.32)
    box("Open-ended tally cart floor", (0,.25,.54),(1.07,1.04,.115),TIMBER,bevel=.013)
    for x in (-.50,.50):
        box("Shallow side board", (x,.31,.70),(.07,.91,.26),PALE_WOOD,bevel=.008)
    felt_vault("Short awning on the weighing cart",0,.40,1.08,.78,1.10,.22,ribs=2,floor=.597)
    chest(-.14,.24,.53,.35,.20,bottom=.597)
    timber("Leaning waymark standard", (.68,-.45,.077), (.59,-.39,1.47),.079)
    timber("Raised roadside sign beam", (.58,-.39,1.40), (.16,-.47,1.59),.067,PALE_WOOD)
    banner(STYLE,review,(.35,-.45,1.48),.32,.41)


def counting_hall(review):
    center = (0,.27)
    outline = [(.99,.22), (1.035,.42), (1.022,1.50)]
    profile_z("Pale felt hall on the old merchant court",outline,FELT,
              center=center,sides=32,omit=lambda i: i in (22,23,24,25))
    profile_z("Dark larch dais of the manuscript hall",
              [(1.05,.077),(1.10,.17),(1.09,.27)],TIMBER,center=center,sides=32,cap=True)
    belt=profile_z("Woven merchant girdle enlarged for the higher landmark",
                   [(1.033,1.22),(1.026,1.44)],STYLE,center=center,sides=32,
                   omit=lambda i:i in (22,23,24,25))
    trim_uv(belt,STYLE,"woven_step_chevron",closed=True)
    canopy=[(1.12,1.47),(1.13,1.54),(.98,1.67),(.72,1.89),(.47,2.05)]
    profile_z("Flared roof around the upper scriptorium",canopy,FELT,center=center,sides=32)
    for i in range(12):
        angle=tau*i/12
        tube("Radial binding of the merchant court's ger",
             [((r+.003)*cos(angle),center[1]+(r+.003)*sin(angle),z+.012) for r,z in canopy],
             .014,TIMBER,sides=5)
    for x in (-.43,.43):
        box("Lintelled entry to the chart and alms hall", (x,-.70,.86),
            (.12,.17,1.23),TIMBER,bevel=.01)
    box("Shadowed rear door curtain", (0,-.51,.89),(.81,.036,1.19),
        plain("Shadowed brown felt of the alms hall",(.088,.065,.042)),bevel=0)
    box("Double entry head", (0,-.72,1.51),(1.07,.20,.17),PALE_WOOD,bevel=.013)
    for i in range(3):
        box("Demountable broad forestep", (0,-1.14+i*.13,.105+i*.032),
            (1.09,.21,.062+i*.036),TIMBER,bevel=.008)

    # A street-facing scribe's counter repeats the weighing bench beside
    # the feudal vault. Its companion bench dispenses provisions.
    for sign in (-1,1):
        x=sign*.91
        work_table(x,-.81,.72,.45,.71)
        box("Bound ledger on the scribe's counter", (x,-.80,.782),
            (.29,.26,.071),"cloth_wool",bevel=.008)
        for y in (-1.0,-.61):
            timber("Outer awning fork", (x+sign*.34,y,.08),
                   (x+sign*.34,y,1.43),.065)
        awning = [(x-sign*.39,-1.06,1.61),(x+sign*.41,-1.06,1.40),
                  (x+sign*.41,-.38,1.42),(x-sign*.39,-.38,1.67)]
        mesh("Trader's lean-to of unbleached felt",awning,[(0,1,2,3)],FELT)
    banner(STYLE,review,(.13,-.86,1.46),.49,.67)


def landmark_castle_eco(footprint, review):
    build_lot(footprint)
    counting_hall(review)
    y=.35
    # A long raised chamber spans the archive. Two high, splayed mastheads
    # put the steep outer folds of its suspension roof against the sky.
    box("Planked floor of the raised charter gallery",(0,y,2.11),
        (1.78,.98,.18),TIMBER,bevel=.018)
    for x in (-.77,0,.77):
        for sign in (-1,1):
            timber("Through-post of the charter gallery", (x,y+sign*.36,1.71),
                   (x,y+sign*.36,2.78),.102)
    box("Felt-lined shelves under the raised gallery", (0,y,2.38),
        (1.57,.68,.41),"cloth_wool",bevel=.018)
    for sign in (-1,1):
        beam("Tall paired support at the end of the gallery", (sign*.86,y,.18),
             (sign*1.08,y,3.94),.114,.13,TIMBER,bevel=.008)
        timber("Curved canopy fork, forward tine", (sign*1.047,y,3.29),
               (sign*1.116,y-.32,3.76),.086,PALE_WOOD)
        timber("Curved canopy fork, rear tine", (sign*1.047,y,3.29),
               (sign*1.116,y+.32,3.76),.086,PALE_WOOD)
        anchor=(sign*1.33,.87,.205)
        tube("Diagonal rawhide guy at the gallery masthead",
             [(sign*1.08,y,3.87),(sign*1.20,.57,1.98),anchor],.017,TIMBER,sides=6)
        timber("Cross peg for the masthead rope", (sign*1.31,.84,.075),
               (sign*1.36,.90,.28),.061,PALE_WOOD)

    xs=(-1.12,-.96,-.72,-.40,0,.40,.72,.96,1.12)
    roof=[]
    for x in xs:
        curve=(abs(x)/1.12)**2.4
        for row in (-1,0,1):
            half_depth=.67-.35*curve
            z=2.67+.34*(1-abs(row))+curve*(1.08-.17*(1-abs(row)))
            roof.append((x,y+row*half_depth,z))
    faces=[(3*i+j,3*i+3+j,3*i+4+j,3*i+1+j) for i in range(len(xs)-1) for j in range(2)]
    mesh("Suspended canopy gathered to the two mastheads",roof,faces,FELT,smooth=True)
    for row in (0,1,2):
        tube("Corded seam beneath the suspended canopy", roof[row::3],.030,TIMBER,sides=6)
    for i in (0,2,4,6,8):
        tube("Cross-lashing across the full felt width",roof[3*i:3*i+3],.020,PALE_WOOD,sides=5)
    timber("Socketed flag arm on the forward mast", (1.04,y,3.20),(1.04,-.13,3.18),.065)
    banner(STYLE,review,(.90,-.11,3.16),.47,.74)
