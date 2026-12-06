"""Independent field furniture, timber stockades, stone circuits and signal towers."""
from math import sin
from mesh import mesh,plain,profile_z
from task271_east_forms import (EARTH,LIME,STONE,WOOD,block,clay,column,cover,emblem,hall,
                               lacquer,stick,wall,yard)


def palings(x0,x1,y,z,h,count):
    gap=(x1-x0)/count
    for i in range(count):
        x=x0+(i+.5)*gap
        top=z+h*(.95+.05*sin(i*1.79))
        profile_z("Sapwood paling",[(gap*.41,z),(gap*.43,top-.19),(gap*.19,top-.055),
                   (gap*.035,top)],"wood_bark",center=(x,y),sides=5,cap=True)
    for zh in (.30,.64):
        block("Hewn horizontal wale",((x0+x1)*.5,y-.055,z+h*zh),(x1-x0,.06,.075),WOOD)


def palisade_wall(fp,work):
    yard(fp)
    palings(-.50,.50,.02,.061,1.08,9)
    for x in (-.39,.38): stick("Buried wall shore",(x,-.34,.07),(x,-.02,.59),.077)
    emblem(work,-.17,-.09,.86,.208,.29)


def palisade_gate(fp,work):
    yard(fp)
    for s in (-1,1):
        profile_z("Stockade gatepost",[(.084,.061),(.083,.93),(.046,1.10)],
                  "wood_bark",center=(s*.363,0),sides=7,cap=True)
        palings(s*.36-.106,s*.36+.106,.16,.06,.79,3)
        block("Inner plank door folded to the cheek",(s*.311,.096,.403),(.057,.49,.67),WOOD)
    stick("Wooden gateway tie",(-.46,0,.945),(.46,0,.945),.105,mat=lacquer())
    emblem(work,.253,-.23,1.08,.181,.27)


def stone_wall(fp,work):
    yard(fp,STONE)
    wall(0,.03,1,.90,mat=EARTH)
    block("Wide stone foot trench",(0,.025,.21),(1,.58,.31),STONE)
    for i in range(4):
        block("Parapet merlon",(-.38+i*.251,0,1.025),(.142,.29,.205),LIME)
    emblem(work,-.109,-.25,1.12,.188,.30)


def stone_gate(fp,work):
    yard(fp,STONE)
    for x in (-.338,.338):
        block("Set-back stone jamb",(x,.02,.53),(.24,.53,.95),STONE)
        block("Grey gatehouse architrave",(x,-.22,.94),(.26,.09,.148),LIME)
        block("Red door opened into the passage",(x+(.12 if x<0 else -.12),.079,.41),
              (.049,.42,.68),lacquer())
    block("Broad bridging gatebeam",(0,.015,1.028),(.84,.44,.15),WOOD)
    cover("Small tiled gate canopy",work,0,0,.92,.70,1.12,.29,hip=.56,up=.071,detail=0,crown=.085)
    emblem(work,.28,-.27,1.13,.184,.36)


def field_stakes(fp,work):
    yard(fp)
    for x in (-.33,.02,.33):
        for s in (-1,1):
            stick("Crossed weathered field timber",(x,-s*.35,.077),(x+.018,s*.28,.512),.069,mat="wood_bark")
    stick("Spine of the portable barrier",(-.454,0,.32),(.454,0,.32),.086)
    from building_fittings import team_cloth
    mesh("Small identification pennon",[(-.19,-.05,.345),(.061,-.05,.345),(-.064,-.075,.119)],
         [(0,1,2)],team_cloth())


def outpost(fp,work):
    yard(fp)
    for x in (-.274,.274):
        for y in (-.22,.22):
            stick("Splayed observation platform leg",(x*1.23,y*1.36,.06),(x,y,1.19),.09)
        for s in (-1,1):
            stick("Cross brace of the observation trestle",(x,-s*.231,.29),(x,s*.231,1.02),.046)
    block("Raised observation deck",(0,0,1.16),(.72,.60,.095),WOOD)
    for y in (-.26,.26):
        block("Light lookout rail",(0,y,1.43),(.69,.038,.094),lacquer())
    for x in (-.27,.27):
        for y in (-.22,.22): stick("Hood post",(x,y,1.17),(x,y,1.73),.055)
    cover("Small watch hood",work,0,0,.88,.84,1.73,.29,hip=.44,up=.091,detail=0,crown=.082)
    emblem(work,.157,-.30,1.45,.22,.30)


def watch_tower(fp,work):
    yard(fp,STONE)
    s=.38
    rings=((s,.06),(s,.22),(.294,1.47),(.321,1.57))
    vertices=[(dx*a,dy*a,z) for a,z in rings for dx,dy in ((-1,-1),(1,-1),(1,1),(-1,1))]
    faces=[(0,3,2,1),tuple(range(12,16))]
    faces.extend((4*j+i,4*j+(i+1)%4,4*j+4+(i+1)%4,4*j+4+i) for j in range(3) for i in range(4))
    mesh("Battered beacon tower base",vertices,faces,EARTH)
    block("Stone watch door",(0,-.365,.387),(.221,.046,.485),WOOD)
    hall(work,0,0,.88,.84,1.57,.47,.31,hip=.47,open_shed=True)
    emblem(work,.105,-.344,1.47,.255,.47)


def keep_tower(fp,work):
    yard(fp,STONE)
    for level,(w,d,h,z) in enumerate(((1.52,1.37,1.13,.06),(1.26,1.18,1.02,1.19))):
        block("Square masonry keep lift",(0,.092,z+h/2),(w,d,h),STONE if level==0 else EARTH)
        block("Corbelled brick gallery",(0,.092,z+h-.036),(w+.13,d+.13,.115),STONE)
        for x in (-w*.27,0,w*.27):
            block("Slit recessed in the keep",(x,.09-d/2-.011,z+h*.65),(.063,.027,.215),WOOD)
    hall(work,0,.09,1.62,1.52,2.19,.52,.395,hip=.52,open_shed=True,up=.13)
    block("Stone-surrounded keep door",(0,-.607,.424),(.389,.069,.613),WOOD)
    for x in (-.57,.57): emblem(work,x,-.571,1.52,.232,.47)
