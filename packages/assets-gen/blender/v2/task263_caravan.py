"""The imperial exchange: an open court encircled by four folding merchant gers."""

from math import atan2, cos, pi, sin, tau

from building_fittings import banner
from mesh import box, mesh, plain, profile_z, trim_uv, tube
from steppe_nomad import FELT, PALE_WOOD, TIMBER
from task263_steppe_civic import STYLE, build_lot, timber


def charter_ger(x, y, radius, height, weave):
    # The felt walls open inwards so each counter addresses the same court.
    sides=24
    heading=atan2(-y,-x)
    entrance=round(heading*sides/tau)
    def skip(i):
        return (i-entrance)%sides in (sides-2,sides-1,0,1)

    base=.087
    def point(ahead, side, high):
        return (x+ahead*cos(heading)-side*sin(heading),
                y+ahead*sin(heading)+side*cos(heading), high)

    profile_z("Oak floor ring of the merchants' ger",
              [(radius*.91,base),(radius*.978,.15),(radius*.979,.22)],
              TIMBER,center=(x,y),sides=sides,cap=True)
    walltop=height*.61
    profile_z("Felt panels laced to willow screens",[(radius*.934,.22),(radius*.953,walltop*.64),
              (radius*.939,walltop)],FELT,center=(x,y),sides=sides,omit=skip)
    band=profile_z("Trade-house woven waist belt",[(radius*.958,walltop*.67),
                   (radius*.955,walltop*.84)],STYLE,center=(x,y),sides=sides,omit=skip)
    trim_uv(band,STYLE,weave,closed=True)
    roof=[(radius*.978,walltop-.018),(radius,walltop+.035),
          (radius*.78,height*.76),(radius*.43,height*.90),(radius*.18,height*.97)]
    profile_z("Shallow felt cap over the trade booth",roof,FELT,center=(x,y),sides=sides)
    profile_z("Dark crown ring with a smoke opening",[(radius*.181,height*.955),
              (radius*.196,height*.989),(radius*.17,height),(radius*.12,height),
              (radius*.116,height*.974)],TIMBER,center=(x,y),sides=18)
    for i in range(8):
        a=tau*i/8
        tube("Hand-stitched seam of a roof gore",
             [(x+r*cos(a),y+r*sin(a),z+.012) for r,z in roof[1:]],.012,PALE_WOOD,sides=5)
    for sign in (-1,1):
        side=sign*radius*.43
        timber("Double jamb to accept the folded shutters",point(radius*.86,side,.19),
               point(radius*.86,side,walltop+.034),.075)
    timber("Wide hewn door head",point(radius*.86,-radius*.51,walltop),
           point(radius*.86,radius*.51,walltop),.104)
    door=[point(radius*.62,side,z) for side,z in (
        (-radius*.46,.20),(radius*.46,.20),(radius*.46,walltop),(-radius*.46,walltop))]
    mesh("Dark wool inner screen set behind the opening",door,[(0,1,2,3)],"cloth_wool")
    counter=radius*1.06
    timber("Sill of the inward-facing trading counter",point(counter,-radius*.47,.49),
           point(counter,radius*.47,.49),.108,PALE_WOOD)
    for side in (-radius*.32,radius*.32):
        timber("Trestle below the low counter",point(counter,side,base),
               point(counter,side,.45),.062)


def freight_cart(x, y, heading, size, *, wool):
    def point(across, fore, height):
        return (x+size*(across*cos(heading)-fore*sin(heading)),
                y+size*(across*sin(heading)+fore*cos(heading)),.08+size*height)

    def prism(name, cx, cy, cz, width, depth, height, mat):
        corners=[point(cx+sx*width/2,cy+sy*depth/2,cz+sz*height/2)
                 for sz in (-1,1) for sx,sy in ((-1,-1),(1,-1),(1,1),(-1,1))]
        mesh(name,corners,[(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],mat)

    for s in (-1,1):
        timber("Forward shaft of the detached merchant cart",point(s*.22,-1.18,.09),
               point(s*.33,.45,.35),.064*size,PALE_WOOD)
        rim=[point(s*.45,.13+.29*cos(tau*i/16),.31+.29*sin(tau*i/16)) for i in range(17)]
        tube("Cart wheel with a steam-bent felloe",rim,.042*size,TIMBER,sides=6)
        for i in range(4):
            a=pi*i/4
            timber("Radial ash spoke",point(s*.45,.13-.27*cos(a),.31-.27*sin(a)),
                   point(s*.45,.13+.27*cos(a),.31+.27*sin(a)),.034*size,PALE_WOOD)
        timber("Locking pin in the wheel hub",point(s*.39,.13,.31),
               point(s*.51,.13,.31),.093*size)
        prism("Shallow hardwood cart side",s*.365,.08,.53,.06,.99,.22,PALE_WOOD)
    prism("Slatted load bed",0,.08,.39,.77,1.04,.12,TIMBER)
    if wool:
        for f,z in ((-.17,.59),(.21,.59),(.04,.81)):
            tube("Coiled bolt of caravan wool", [point(-.30,f,z),point(.30,f,z)],
                 .152*size,"cloth_wool",sides=14)
            for side in (-.19,.19):
                strap=[point(side,f+.157*cos(tau*i/12),z+.157*sin(tau*i/12)) for i in range(13)]
                tube("Rawhide strap around the wool load",strap,.013*size,TIMBER,sides=4)
    else:
        for f,h in ((-.18,.31),(.23,.41)):
            prism("Bound caravan strongbox",0,f,.46+h/2,.63,.35,h,TIMBER)
            prism("Pale lid of the cargo chest",0,f,.48+h,.66,.37,.055,PALE_WOOD)
            for side in (-.20,.20):
                prism("Iron strap across the lid",side,f,.522+h,.042,.383,.025,"metal_iron")


def exchange_standard():
    # A tripod shoe and hinged scarf joint let the tall mast be lowered
    # between fairs. The coloured guy ropes dip between the mast and pegs.
    x,y=.03,-.04
    profile_z("Foot of the removable fair mast",[(.22,.075),(.22,.17),(.15,.24)],
              TIMBER,center=(x,y),sides=10,cap=True)
    profile_z("Tall tapered larch exchange mast",[(.118,.15),(.112,1.55),(.094,3.49),
              (.073,4.58),(.046,4.97)],PALE_WOOD,center=(x,y),sides=14,cap=True)
    profile_z("Copper cap on the caravan standard",[(.052,4.83),(.069,4.90),(.038,5.015)],
              "metal_copper",center=(x,y),sides=12,cap=True)
    for z,r in ((.54,.126),(1.52,.125),(3.44,.112),(4.40,.098)):
        profile_z("Binding at a scarf joint",[(r,z),(r,z+.092)],TIMBER,center=(x,y),sides=14)
    for a in (0,tau/3,2*tau/3):
        timber("Splay supporting the exchange pole", (x+.39*cos(a),y+.39*sin(a),.09),
               (x+.075*cos(a),y+.075*sin(a),1.06),.087)
    earth_red=plain("Madder-dyed caravan cords",(.32,.095,.056),.88)
    juniper=plain("Weathered juniper-blue cords",(.061,.189,.164),.87)
    flax=plain("Undyed flax hitches",(.48,.389,.248),.88)
    outer=((-1.72,.32,1.35,earth_red),(.48,1.73,1.46,juniper),
           (1.73,.12,1.30,flax),(-.64,-1.52,1.12,juniper))
    for i,(ex,ey,ez,dye) in enumerate(outer):
        timber("Pegged shore for the coloured guy",(ex,ey,.08),(ex,ey,ez+.14),.103)
        top=4.50+.06*(i%2)
        def line(t):
            return (x+(ex-x)*t, y+(ey-y)*t, top+(ez-top)*t-.49*sin(pi*t))
        tube("Bound wool plait from exchange pole to yard stake",
             [line(k/8) for k in range(9)],.023,dye,sides=6)
        for j in range(3):
            t=.19+.17*j
            px,py,pz=line(t)
            # Short folded wool ties have thickness and distinct knotted tips.
            tube("Loop and short trailing end of a merchant's tally cord",
                 [(px-.018,py,pz+.015),(px+.038,py-.009,pz-.047),
                  (px+.074,py-.029,pz-.13),(px+.105,py-.037,pz-.211)],
                 .024,flax if j%2 else dye,sides=5)
    timber("Dark spar for charter and arrival pennants",(-.41,y,4.54),(.41,y,4.54),.068)


def landmark_imperial_eco(footprint, review):
    build_lot(footprint)
    charter_ger(-1.03, 1.03, .86, 2.02, "woven_step_chevron")
    charter_ger(1.13, 1.06, .76, 1.68, "woven_diamond")
    charter_ger(-1.29,-.71, .63, 1.44, "woven_diamond")
    charter_ger(1.42,-.37, .50, 1.18, "woven_step_chevron")
    # Both carts occupy the outer edge with their wheels chocked and shafts
    # lowered, leaving the middle entrance and patch of court fully open.
    freight_cart(1.10,-1.38,-pi/2,.83,wool=True)
    freight_cart(-1.17,-1.62,pi/2,.66,wool=False)
    exchange_standard()
    banner(STYLE,review,(-.212,-.065,4.49),.245,.61)
    for x in (-.44,.45):
        box("Paired tally stones flanking the fair entrance",(x,-1.77,.149),
            (.19,.23,.15),TIMBER,bevel=.022)
    for x,y in ((1.53,-1.06),(-1.66,-1.17),(.12,1.67)):
        profile_z("Lidded consignment hamper",[(.108,.08),(.158,.16),(.165,.35),
                  (.14,.40),(.092,.422)],"thatch_reed",center=(x,y),sides=14,cap=True)
