"""The land walls: timber outworks, tiered masonry, gates, towers and strongpoints."""
from math import cos, sin, tau
from mathutils import Vector

from mesh import beam, box, mesh, plain, profile_z
from task271_desert_kit import wall
from task274_byzantine_buildings import course


FORTS={"palisade_gate","palisade_wall","field_stakes","stone_gate","stone_wall","castle",
       "harbor_fort","keep_tower","outpost","watch_tower","stone_bastion"}


def curtain(c,x,y,w,d,h,*,merlons=True):
    wall("Battered curtain face",x,y,w,d,.063,h,c.stone,taper=min(.042,d*.09))
    course("Continuous triple brick bond",(x,y,h*.67),(w+.009,d+.008,.066),c.brick)
    course("White limestone coping",(x,y,h),(w+.026,d+.051,.078),c.chalk)
    if merlons:
        count=max(3,round(w/.34))
        for i in range(count):
            xx=x+w*((i+.5)/count-.5)
            box("Separated merlon",(xx,y,h+.118),(w/count*.48,d*.66,.177),c.chalk,bevel=.008)


def tower(c,x,y,w,d,h,*,canopy=False):
    wall("Tapered artillery tower",x,y,w,d,.065,h,c.lime,taper=min(.045,w*.06))
    for z,thick in ((h*.30,.051),(h*.64,.067),(h-.075,.043)):
        course("Bond courses around tower return",(x,y,z),(w+.008,d+.008,thick),c.brick)
    course("Overhanging stone parapet deck",(x,y,h),(w+.093,d+.089,.10),c.chalk)
    for sign in (-1,1):
        course("Narrow splayed archers' light",(x+sign*w*.23,y-d/2-.013,h*.74),
               (.033,.021,.134),c.dark)
        course("Side arrow loop",(x+w/2+.008,y+sign*d*.18,h*.75),(.018,.035,.152),c.dark)
    for sx in (-1,1):
        for sy in (-1,1):
            course("Corner tooth of the tower",(x+sx*w*.414,y+sy*d*.412,h+.140),
                   (w*.201,d*.197,.211),c.chalk)
    if canopy:
        for sx in (-1,1):
            for sy in (-1,1):
                course("Watch roof upright",(x+sx*w*.34,y+sy*d*.32,h+.244),(.043,.043,.411),c.wood)
        c.roof(x,y,w*1.26,d*1.26,h+.453,min(.34,d*.39))


def field_stakes(c):
    exposed=plain("Pale newly cut oak at the spike tips",(.51,.335,.169),.83)
    def pointed(start,end,*,bound=False):
        start,end=Vector(start),Vector(end)
        axis=(end-start).normalized()
        side=axis.cross(Vector((0,0,1))).normalized()
        up=axis.cross(side)
        vertices=[]
        sides=7
        for centre,radius in ((start,.048),(end-axis*.184,.059)):
            for i in range(sides):
                angle=tau*i/sides
                vertices.append(centre+radius*(cos(angle)*side+sin(angle)*up))
        tip=len(vertices)
        vertices.append(end)
        barrel=[(i,(i+1)%sides,(i+1)%sides+sides,i+sides) for i in range(sides)]
        faces=[tuple(reversed(range(sides))),*barrel,
               *((sides+i,sides+(i+1)%sides,tip) for i in range(sides))]
        timber=mesh("Adzed oak with exposed hewn point",vertices,faces,c.wood)
        timber.data.materials.append(exposed)
        for poly in list(timber.data.polygons)[1+sides:]:
            poly.material_index=1
        if bound:
            wrap=[end-axis*distance+.0605*(cos(tau*i/sides)*side+sin(tau*i/sides)*up)
                  for distance in (.267,.195) for i in range(sides)]
            mesh("Dyed rope wrap below the freshly cut point",wrap,barrel,c.dye)
    # Open diagonal gaps between three irregular crosses. Lay out the front
    # and rear feet separately, so the shafts do not collapse into a shelf.
    for x,y,yaw,h in ((-.31,-.29,.54,.51),(0,.035,.89,.635),(.31,.276,.39,.534)):
        along=Vector((cos(yaw),sin(yaw),0))
        normal=Vector((-sin(yaw),cos(yaw),0))
        for sign in (-1,1):
            foot=Vector((x,y,.059))+sign*.139*along+sign*.077*normal
            tip=Vector((x,y,h+.049*sign))+(-sign*.190)*along+sign*.013*normal
            pointed(foot,tip,bound=sign==1)
        pointed((x+.169,y-.161,.061),(x-.096,y+.080,h*.73))
    beam("Rough bridging spine between the three crosses",(-.38,-.376,.275),(.38,.364,.282),
         .054,.057,c.wood,bevel=0)


def fort(c,role):
    w,d=c.w,c.d
    if role=="field_stakes":
        field_stakes(c)
    elif role in {"palisade_wall","palisade_gate"}:
        gate=role=="palisade_gate"
        for i in range(11):
            if gate and 3<i<7:
                continue
            x=w*(i/10-.5)*.89
            z=.38+.067*((i*7)%5)/4
            r=.049
            profile_z("Split pointed stockade post",[(r,.06),(r,z),(r*.17,z+.096)],
                      c.wood,center=(x,.057),sides=6,cap=True)
        if gate:
            course("Overhead timber lintel",(0,.055,.49),(w*.42,.13,.075),c.wood)
        course("Horizontal rear binding",(-w*.31 if gate else 0,.118,.244),
               (w*(.32 if gate else .93),.068,.065),c.brick)
        c.standard(-w*.302,.001,.456,.122)
    elif role in {"stone_wall","stone_gate"}:
        if role=="stone_gate":
            c.arch(0,0,w*.410,.064,.396,.225)
            for sign in (-1,1):
                tower(c,sign*w*.369,0,w*.245,d*.381,.752)
            c.standard(w*.379,-d*.205,.735,.111)
        else:
            curtain(c,0,.035,w*.965,d*.406,.701)
            c.standard(-w*.227,-d*.178,.656,.145)
    elif role in {"castle","stone_bastion","harbor_fort"}:
        maritime=role=="harbor_fort"
        height=1.03 if role=="castle" else .655
        for y in (-d*.295,d*.294):
            curtain(c,0,y,w*.813,d*.108,height)
        for x in (-w*.34,w*.34):
            for y in (-d*.296,d*.297):
                tower(c,x,y,w*.177,d*.218,height+.345,canopy=maritime and x>0 and y>0)
            course("White stone gallery linking the ranges",(x,0,height*.38),(w*.117,d*.562,height*.7),c.stone)
        if role=="castle":
            c.hall(0,d*.104,w*.436,d*.286,height+.51)
            c.dome(0,d*.128,height+.606,w*.105)
        if role=="stone_bastion":
            curtain(c,0,-d*.433,w*.63,d*.063,.322,merlons=False)
        c.standard(-w*.17,-d*.356,height-.027,.265 if role=="castle" else .166)
    else:
        watch=role=="watch_tower"
        h={"outpost":.654,"watch_tower":.91,"keep_tower":1.32}[role]
        tower(c,0,.054,w*.60,d*.58,h,canopy=watch or role=="outpost")
        if role=="keep_tower":
            for s in (-1,1):
                curtain(c,s*w*.312,-d*.167,w*.196,d*.142,.418,merlons=False)
        c.standard(-w*.19,-d*.251,h-.058,min(.227,w*.15))
