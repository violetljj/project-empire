"""Courtyard masonry and timber-bay proportions; individual workshops supply the contents."""
from math import cos, pi, sin
from building_fittings import foundation
from mesh import beam, mesh, plain, profile_z, tube
from task271_east_joinery import EARTH,LIME,STONE,TILE,WOOD,block,flag,lacquer,lattice
from task271_east_roofs import clay,cover


def yard(footprint,surface=EARTH):
    foundation("Worn city parcel",footprint,.06,surface)


def stick(name,a,b,w,depth=None,mat=WOOD):
    return beam(name,a,b,w,depth or w,mat,bevel=0)


def column(name,x,y,z,h,r=.065,mat=None):
    block(name+" stone pad",(x,y,z+.045),(r*2.48,r*2.48,.09),STONE)
    profile_z(name,[(r*1.1,z+.075),(r,z+.145),(r*.86,z+h)],mat or lacquer(),
              center=(x,y),sides=8,cap=True)


def steps(x, front, z, width, height, depth=.43,n=3):
    for i in range(n):
        h=height*(i+1)/n
        block("Axial flight of cut stone",(x,front-depth+(i+.5)*depth/n,z+h/2),
              (width,depth/n+.004,h),STONE)


def hall(work,x,y,width,depth,floor,height,rise,*,hip=.51,colonnade=False,open_shed=False,detail=0,up=None):
    """Roof width/depth specify the outer eaves, not a procedural rectangle's wall size."""
    post_x=width*.39
    front=y-depth*.34
    rear=y+depth*.34
    body_w=width*.73
    wall_front=front+depth*.12 if colonnade or open_shed else front
    body_d=rear-wall_front
    paint=lacquer()
    block("Pavilion stem wall",(x,y,floor+.065),(width*.85,depth*.80,.13),STONE)
    if not open_shed:
        block("Infill plaster behind framing",(x,(rear+wall_front)/2,floor+height*.50),
              (body_w,body_d,height*.85),LIME)
        block("Dark opening under lintel",(x,wall_front-.024,floor+height*.385),
              (width*.24,.065,height*.61),WOOD)
        for side in (-1,1):
            xx=x+side*width*.279
            block("Flanking lattice shutter",(xx,wall_front-.041,floor+height*.55),
                  (width*.13,.046,height*.36),WOOD)
            block("Shutter mullion",(xx,wall_front-.07,floor+height*.55),
                  (.029,.029,height*.36),paint)
        block("Raised rear wall girt",(x,rear+.013,floor+height*.6),(body_w,.047,.052),WOOD)
        for sign in (-1,1):
            block("Side dark window",(x+sign*(body_w*.5+.012),y+.08*depth,floor+height*.54),
                  (.033,depth*.28,height*.27),WOOD)
    for px in (-post_x,post_x):
        for py in (front,rear):
            column("Painted corner bearing",x+px,py,floor,height,max(.035,min(.091,width*.031)))
    if colonnade:
        for px in (-width*.185,width*.185):
            column("Intermediate porch support",x+px,front,floor,height,max(.035,width*.023))
    for py in (front,rear):
        block("Carved eaves rail",(x,py,floor+height-.037),(width*.87,.110,.123),paint)
    block("Shadowed soffit",(x,y,floor+height+.007),(width*.89,depth*.84,.05),WOOD)
    return cover("Stone-grey hall roof",work,x,y,width,depth,floor+height+.04,rise,
                 hip=hip,up=up if up is not None else min(.174,.083*depth),detail=detail)


def wall(x,y,length,h,along="x",*,mat=EARTH,floor=.06):
    def part(name,width,depth,level,height,surface):
        size=(width,depth,height) if along=="x" else (depth,width,height)
        block(name,(x,y,floor+level),size,surface)
    d=min(.32,max(.16,h*.30))
    part("Stone foundation of earth wall",length,d+.04,.085,.17,STONE)
    part("Tamped body in compact lifts",length-.012,d,.13+(h-.15)*.5,h-.15,mat)
    part("Continuous wall coping",length,d+.052,h+.019,.074,clay())


def crock(x,y,z,r,h,mat=EARTH):
    profile_z("Wheel-thrown storage jar",[(r*a,z+h*b) for a,b in
             ((.54,0),(.85,.13),(1,.48),(.83,.78),(.51,.87),(.53,.98),(.45,1))],
             mat,center=(x,y),sides=10,cap=True)


def emblem(work,x,y,z,w=.33,h=.44,post_base=.06):
    flag(work,x,y,z,w,h,WOOD,foot=post_base)


def awning(x,y,z,w,d,mat=None):
    from building_fittings import team_cloth
    mat=mat or team_cloth()
    top=[(x-w*.5,y+d*.5,z+.12),(x+w*.5,y+d*.5,z+.12),
         (x+w*.5,y-d*.5,z),(x-w*.5,y-d*.5,z)]
    mesh("Canvas canopy with scalloped valance",top+[ (x+w*.5,y-d*.5,z-.083),(x-w*.5,y-d*.5,z-.092)],
         [(0,1,2,3),(3,2,4,5)],mat)
    for sign in (-1,1):
        stick("Canopy upright",(x+sign*w*.48,y-d*.46,.062),(x+sign*w*.48,y-d*.46,z+.035),.046)


def wheel(name,x,y,z,r,axis="y",spokes=8,mat=WOOD):
    def at(a,b,aside=0):
        return (x+a,y+aside,z+b) if axis=="y" else (x+aside,y+a,z+b)
    pts=[at(r*cos(2*pi*i/16),r*sin(2*pi*i/16)) for i in range(17)]
    tube(name+" rim",pts,max(.025,r*.093),mat,sides=5)
    for i in range(spokes):
        a=i*pi/spokes
        stick(name+" crossing spoke",at(-r*cos(a),-r*sin(a)),at(r*cos(a),r*sin(a)),.035,mat=mat)
    block(name+" hub",(x,y,z),(.11,.14,.11),mat)


def bins(x,y,z,w,d,h):
    block("Raised timber bin",(x,y,z+h*.5),(w,d,h),WOOD)
    for side in (-1,1):
        block("Strengthened bin corner",(x+side*w*.43,y-d*.5,z+h*.52),(.055,.06,h*1.07),lacquer())


def ring(name,x,y,z,r,mat=WOOD):
    tube(name,[(x+r*cos(2*pi*i/16),y+r*sin(2*pi*i/16),z) for i in range(17)],.036,mat,sides=5)
