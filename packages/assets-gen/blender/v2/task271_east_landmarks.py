"""Court astronomy, monastic bells, reading halls, the watch pagoda and the dynastic temple."""
from math import cos,pi,sin
from mesh import mesh,plain,profile_z,tube
from task271_east_forms import (EARTH,LIME,STONE,WOOD,block,clay,column,cover,crock,emblem,
                               hall,lacquer,steps,stick,wall,yard)
from task271_east_roofs import tile_surface


def brass():
    return plain("Patinated court bronze",(.245,.177,.087),.63,.56)


def armillary(x,y,z,r):
    for a in range(3):
        px=x+.62*r*cos(2*pi*a/3)
        py=y+.62*r*sin(2*pi*a/3)
        stick("Stand of the astronomical instrument",(px,py,z),(x,y,z+r*.70),.082,mat=brass())
    cz=z+r*1.45
    for tilt,az in ((0,0),(.71,.83),(pi/2,0),(pi/2,1.72)):
        pts=[]
        for j in range(29):
            a=2*pi*j/28
            u,v=r*cos(a),r*sin(a)*cos(tilt)
            pts.append((x+u*cos(az)-v*sin(az),y+u*sin(az)+v*cos(az),cz+r*sin(a)*sin(tilt)))
        tube("Cast meridian and ecliptic circle",pts,.032,brass(),sides=6)
    stick("Milled polar axle",(x-.22*r,y-.42*r,cz-r*1.02),(x+.22*r,y+.42*r,cz+r*1.02),.061,mat=brass())


def imperial_academy(fp,work):
    yard(fp,STONE)
    block("Tiered astronomical platform",(-.22,.24,.342),(1.84,1.88,.56),EARTH)
    block("Survey terrace coping",(-.22,.24,.64),(1.96,2.02,.115),STONE)
    steps(-.24,-.73,.06,.72,.635,.64,6)
    armillary(-.27,.28,.701,.61)
    hall(work,1.00,.65,.71,1.13,.061,.65,.34,hip=.53,open_shed=True)
    for x in (-1.11,.66):
        column("Small astronomical sighting stone",x,-.58,.69,.34,.056,mat=STONE)
    emblem(work,.76,-.89,1.19,.36,.52)


def monastery(fp,work):
    yard(fp,STONE)
    hall(work,-.27,.56,2.01,1.55,.24,.93,.52,hip=.56,up=.18,colonnade=True)
    block("Raised meditation hall platform",(-.27,.54,.159),(1.77,1.32,.19),STONE)
    steps(-.27,-.12,.061,.78,.18,.39)
    for x in (.50,1.18):
        column("Detached bell frame",x,-.55,.06,1.32,.082)
    stick("Beam above the hanging prayer bell",(.39,-.55,1.36),(1.29,-.55,1.36),.13)
    profile_z("Flared cast-bronze bell",[(.26,.48),(.251,.54),(.227,.59),(.171,1.00),(.11,1.11),(.06,1.16)],
              brass(),center=(.83,-.55),sides=16,cap=True)
    stick("Bell suspension",(.83,-.55,1.10),(.83,-.55,1.36),.051,mat=brass())
    for x in (-.96,-.59): crock(x,-.54,.06,.119,.27,STONE)
    emblem(work,-1.04,-.83,1.28,.34,.50)


def university(fp,work):
    yard(fp)
    hall(work,0,.67,2.40,1.19,.18,.90,.41,hip=.63,colonnade=True)
    hall(work,-.98,-.22,.73,1.17,.061,.61,.25,hip=.55,open_shed=True)
    # Rows of sloping writing desks enclose the human-scale open lecture court.
    for x in (-.47,.03,.53):
        for y in (-.76,-.34):
            block("Writing table trestle",(x,y,.235),(.26,.16,.33),WOOD)
            block("Scholar's writing board",(x,y,.421),(.38,.26,.05),WOOD)
            block("Unrolled light manuscript",(x+.025,y-.019,.452),(.21,.16,.013),LIME)
    steps(0,.13,.06,.84,.12,.29,2)
    emblem(work,.99,-.61,1.07,.30,.48)


def pagoda_beacon(fp,work):
    yard(fp,STONE)
    profile_z("Stepped octagonal pagoda terrace",[(.78,.061),(.78,.19),(.71,.21),(.68,.31)],STONE,
              center=(0,.10),sides=8,cap=True)
    for i,(z,r,h,w) in enumerate(((.31,.47,.78,1.58),(1.19,.41,.60,1.38),(1.99,.33,.50,1.13),
                                   (2.67,.24,.34,.86))):
        profile_z("Octagonal plaster and timber stage",[(r,z),(r*.96,z+h)],LIME,center=(0,.1),sides=8,cap=True)
        for k in range(8):
            a=2*pi*k/8
            stick("Painted pagoda pilaster",(r*cos(a),.1+r*sin(a),z),
                  (r*.96*cos(a),.1+r*.96*sin(a),z+h),.039,mat=lacquer())
        cover("Flared eave of the signal pagoda",work,0,.10,w,w,z+h,.28-.018*i,
              hip=.19,up=.117,detail=0,crown=.069)
    profile_z("Bronze flaming beacon crown",[(.144,3.18),(.20,3.32),(.177,3.41),(.079,3.49),(.035,3.65)],
              brass(),center=(0,.1),sides=10,cap=True)
    emblem(work,.58,-.49,1.00,.26,.41)


def treasury_vault(fp,work):
    yard(fp,STONE)
    block("Ashlar secure chest building",(0,.33,.67),(1.86,1.56,1.21),STONE)
    for x in (-.86,.86):
        block("Faded red corner chain",(x,.32,.91),(.18,1.62,1.47),EARTH)
    cover("Sealed treasury tiled canopy",work,0,.33,2.34,2.03,1.47,.52,hip=.63,up=.169)
    block("Vault bronze double door",(0,-.48,.685),(.767,.095,.94),brass())
    for x in (-.37,0,.37):
        block("Iron strap on the vault door",(x,-.536,.681),(.041,.03,.91),"metal_iron")
    steps(0,-.51,.061,.94,.174,.32,3)
    for x in (-.96,.96):
        wall(x,-.85,.45,.46)
        emblem(work,x,-.91,1.06,.268,.44)


def castle(fp,work):
    yard(fp,STONE)
    for side in (-1,1):
        wall(side*2.14,.05,3.89,1.32,"y",mat=EARTH)
        wall(side*1.43,-1.76,1.42,1.16,mat=EARTH)
        for y in (-1.72,1.77):
            x=side*1.95
            block("Projecting castle corner platform",(x,y,.86),(.70,.73,1.63),STONE)
            cover("Corner watch roof",work,x,y,.82,.90,1.70,.34,hip=.43,up=.105,detail=-1,crown=.077)
    wall(0,1.92,4.20,1.27,mat=EARTH)
    for x in (-.52,.52): block("Open gate jamb",(x,-1.72,.71),(.26,.55,1.32),STONE)
    cover("Castle foregate canopy",work,0,-1.72,1.57,.87,1.43,.34,hip=.50,up=.094,detail=-1)
    block("Central earthen citadel",(0,.61,.67),(2.53,1.63,1.22),EARTH)
    hall(work,0,.60,2.80,1.88,1.29,.73,.52,hip=.64,detail=0)
    hall(work,0,.64,1.67,1.29,2.32,.44,.43,hip=.52,detail=0)
    for x in (-.91,.91): emblem(work,x,-1.92,1.49,.33,.57)


def wonder(fp,work):
    yard(fp,STONE)
    # Altar of the celestial calendar: nested square terraces around a round sky altar.
    for i,(w,z,h) in enumerate(((5.91,.06,.38),(4.91,.44,.40),(3.88,.84,.42))):
        block("Square terrace of white ceremonial stone",(0,.33,z+h*.5),(w,w*.84,h),STONE)
        for s in (-1,1):
            block("Stepped marble terrace coping",(s*(w*.5-.07),.34,z+h+.018),(.14,w*.82,.068),LIME)
    steps(0,-1.27,.063,1.39,1.19,1.81,8)
    floor=1.26
    for i,(radius,h,w,rise) in enumerate(((1.38,1.03,3.66,.577),(.93,.70,2.85,.54),(.63,.55,2.02,.57))):
        profile_z("Axial red timber sanctuary",[(radius,floor),(radius*.95,floor+h)],lacquer(),
                  center=(0,.34),sides=12,cap=True)
        for j in range(8):
            a=j*pi/4
            stick("Square lacquer pilasters on upper circular hall",
                  (radius*cos(a),.34+radius*sin(a),floor),
                  (radius*.97*cos(a),.34+radius*.97*sin(a),floor+h),.104,mat=lacquer())
        # These concentric covers are round, unlike the square eaves of the military beacon.
        # The dome follows three slopes; the raised meridians converge at its gold axis.
        bottom=floor+h
        r=w*.51
        profile_z("Circular tile canopy of the ancestral sky altar",
                  [(r,bottom-.055),(r*1.018,bottom),(r*.81,bottom+rise*.13),
                   (r*.54,bottom+rise*.39),(r*.27,bottom+rise*.78),(r*.185,bottom+rise)],
                  tile_surface(work),center=(0,.34),sides=28,cap=True)
        for j in range(16):
            a=j*2*pi/16
            pts=[(r*factor*cos(a),.34+r*factor*sin(a),bottom+rise*level+.022)
                 for factor,level in ((1.012,0),(.81,.13),(.54,.39),(.27,.78),(.185,1))]
            verts=[]
            for vx,vy,vz in pts:
                verts.extend(((vx-.030*sin(a),vy+.030*cos(a),vz-.021),(vx,vy,vz+.012),
                              (vx+.030*sin(a),vy-.030*cos(a),vz-.021)))
            faces=[(k,k+1,k+4,k+3) for base in range(0,12,3) for k in (base,base+1)]
            mesh("Sunray rolls around the roof drum",verts,faces,clay())
        floor+=h+rise-.16
    profile_z("Gilt sky spire",[(.22,floor+.12),(.237,floor+.24),(.149,floor+.34),
              (.122,floor+.51),(.065,floor+.55),(.012,floor+.88)],brass(),center=(0,.34),sides=12,cap=True)
    for x in (-2.45,2.45):
        hall(work,x,-1.92,1.05,1.12,.29,.70,.36,hip=.36,open_shed=True,detail=-1)
        emblem(work,x,-2.57,1.57,.46,.72)
