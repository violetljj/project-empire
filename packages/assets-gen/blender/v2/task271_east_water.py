"""Waterfront, late masonry, enclosed civic wards and their unbuilt state."""
from mesh import mesh,plain,profile_z
from task271_east_forms import (EARTH,LIME,STONE,WOOD,awning,bins,block,column,cover,crock,
                               emblem,hall,lacquer,steps,stick,wall,yard)
from task271_east_military import furnace


def dock(fp,work):
    # The slice footprint includes submerged piles, not a filled square of ground over the water.
    for x in (-1.25,-.58,.10,.79,1.24):
        for y in (-1.28,.02,1.24):
            profile_z("River dock piles",[(.071,0),(.077,.49)],WOOD,center=(x,y),sides=7,cap=True)
    block("Bank edge of the stone quay",(0,1.13,.177),(3,.74,.354),STONE)
    for i in range(15):
        block("Boards of the long finger pier",(-.63,-1.432+i*.151,.38),(1.26,.134,.105),WOOD)
    for j in range(8):
        block("Short open mooring pontoon",(.81,-.78+j*.196,.37),(.78,.177,.094),WOOD)
    block("Squared toe of the gangplank",(-.63,-1.453,.31),(1.30,.094,.13),WOOD)
    hall(work,.08,.98,1.71,.79,.355,.74,.38,hip=.70,open_shed=True)
    for y in (-.67,.12): bins(-.87,y,.431,.41,.38,.35)
    emblem(work,.17,.52,1.30,.34,.51,post_base=.31)


def harbor_fort(fp,work):
    yard(fp,STONE)
    block("Waterline battery foundation",(0,.06,.287),(1.87,1.52,.45),STONE)
    for x in (-.66,.66):
        wall(x,-.40,.48,.53,mat=STONE,floor=.50)
    for x in (-.47,.47):
        block("Deep embrasure backing",(x,-.333,.74),(.30,.081,.27),WOOD)
        profile_z("Kiln-fired coastal signal basket",[(.094,1.02),(.12,1.12),(.095,1.16)],"metal_iron",
                  center=(x,-.40),sides=9,cap=True)
    hall(work,.02,.36,1.53,.99,.51,.93,.46,hip=.57,up=.102)
    steps(0,-.702,.061,.56,.44,.26,3)
    emblem(work,.55,-.63,1.27,.282,.47)


def arsenal(fp,work):
    yard(fp)
    # Twin flues and a roofed loading court distinguish the imperial foundry from the ward store.
    hall(work,-.30,.66,1.97,1.18,.12,.98,.46,hip=.65,open_shed=True)
    for i,(x,y,h) in enumerate(((.80,.39,1.76),(.99,-.26,1.44))):
        furnace(x,y,.065,.24,h)
        profile_z("Dark firing pot rim",[(.114,h+.08),(.143,h+.16),(.141,h+.215)],
                  "metal_iron",center=(x,y),sides=10,cap=True)
    block("Heavy yard scale platform",(-.26,-.57,.217),(.96,.77,.303),STONE)
    for x in (-.58,.03):
        block("Iron ingot on the load platform",(x,-.53,.394),(.32,.19,.095),"metal_iron")
    for j in range(3): bins(-1.01,-.94+j*.32,.064,.43,.27,.29)
    emblem(work,.42,-.90,1.36,.34,.53)


def stone_bastion(fp,work):
    yard(fp,"terrain_gravel")
    # Low flanked platform with a projecting angular nose, rather than an ordinary square keep.
    shape=((-1.33,-.59),(-.73,-1.15),(0,-1.38),(.80,-1.13),(1.32,-.57),
           (1.29,.63),(.82,1.17),(-.88,1.17),(-1.32,.65))
    rings=((1,.06),(.984,.30),(.82,1.15),(.86,1.24))
    n=len(shape)
    v=[(x*s,y*s,z) for s,z in rings for x,y in shape];f=[tuple(range(n))[::-1],tuple(range(3*n,4*n))]
    f.extend((j*n+i,j*n+(i+1)%n,(j+1)*n+(i+1)%n,(j+1)*n+i) for j in range(3) for i in range(n))
    mesh("Projecting stone-and-earth bastion",v,f,STONE)
    for i in range(n):
        a,b=shape[i],shape[(i+1)%n]
        stick("Mortared parapet on the bastion trace",(a[0]*.84,a[1]*.84,1.34),(b[0]*.84,b[1]*.84,1.34),.177,.19,EARTH)
    hall(work,-.09,.46,1.21,.89,1.25,.52,.32,hip=.53,open_shed=True)
    emblem(work,.63,-.27,1.91,.31,.41,post_base=1.24)


def ward_corner(x,y):
    block("Stone corner course",(x,y,.172),(.46,.46,.345),STONE)
    block("Square tamped corner return",(x,y,.69),(.40,.40,.80),EARTH)
    block("Dark coping at the outer corner",(x,y,1.14),(.46,.46,.109),STONE)


def ward_complete(fp,work):
    # Interior is entirely open: when overlaid on a populated 12x12 district this geometry
    # neither adds a floor under houses nor fills the avenue. Bounds come from the wall returns.
    half=fp[0]/2
    line=half-.23
    def bays(x,y,span,height,axis="x"):
        # Build repeated rammed-earth formwork bays instead of projecting 12 metres of wall as
        # one UV triangle. This keeps 1:1 material scale and physical texture phase before packing.
        from math import ceil
        count=ceil(span/1.85)
        length=span/count
        for i in range(count):
            shift=(i+.5)*length-span/2
            wall(x+(shift if axis=="x" else 0),y+(shift if axis=="y" else 0),length,height,axis,floor=0)
    for x in (-line,line):
        bays(x,0,line*2,.98,"y")
        for y in (-line,line): ward_corner(x,y)
    bays(0,line,line*2,1.00)
    opening=1.47
    for sign in (-1,1):
        bays(sign*(line+opening)*.5,-line,line-opening,.99)
        for x in (sign*opening,sign*3.43):
            block("Engaged southern wall pier",(x,-line,.65),(.27,.36,1.29),EARTH)
    # Gate roof sits within the grid boundary; its visually continuous axis opens in both directions.
    gy=-half+.91
    for sign in (-1,1):
        for dy in (-.43,.43): column("Authority-gate pillar",sign*1.03,gy+dy,0,1.85,.12)
        block("Earth gate cheek",(sign*1.39,gy-.19,.62),(.54,.96,1.23),EARTH)
    for py in (-.44,.44):
        block("Gate tie across the avenue",(0,gy+py,1.84),(2.49,.17,.19),lacquer())
    cover("Ceremonial gate of a complete ward",work,0,gy,3.10,1.72,1.97,.68,hip=.47,up=.25,crown=.245)
    for x in (-1.24,1.24):
        emblem(work,x,gy-.72,1.60,.364,.68,post_base=.04)
    for i in range(3):
        block("Thin threshold paving confined to the gate",(0,gy-.69+i*.49,.024),(1.67,.43,.048),STONE)


def ward_incomplete(fp,work):
    from math import ceil
    e = fp[0]/2-.23
    # Interrupted survey perimeter, not a playable wall or a gate. Short tamped
    # lifts also let the atlas reuse small areas of masonry at full texel scale.
    for x,y,axis,span,h in ((-e,2.20,"y",5.50,.38),(-3.33,e,"x",4.77,.37),
                            (e,-2.0,"y",4.42,.29),(-e,-3.52,"y",2.78,.17)):
        count = ceil(span)
        bay = span/count
        for i in range(count):
            offset = (i+.5)*bay-span/2
            cx,cy = (x+offset,y) if axis == "x" else (x,y+offset)
            base = (bay,.36,.16) if axis == "x" else (.36,bay,.16)
            fill = (bay-.018,.31,h) if axis == "x" else (.31,bay-.018,h)
            block("Uncapped survey plinth",(cx,cy,.08),base,STONE)
            block("Exposed unfinished lift",(cx,cy,.15+h/2),fill,EARTH)
    for x in (-e,e):
        for y in (-e,e):
            block("Surveyed corner stone",(x,y,.087),(.46,.46,.174),STONE)
            stick("Lean setting-out stake",(x-.05,y-.05,.04),(x+.034,y+.033,.72),.067)
    for x in (-4.24,-2.87,.93):
        block("Unfinished earth footing",(x,-e,.067),(.84,.20,.134),EARTH)

    # One working corner carries the silhouette. The mould has been struck at
    # its eastern end, exposing successive battered lifts and a descending end.
    ox,y = 3.93,-4.97
    loam = plain("Fresher ochre lift in the mould",(.43,.26,.135),.97)
    for i,lifts in enumerate((3,4,3,2)):
        x = ox+(i-1.5)*.85
        block("Rubble sole under the wall mould",(x,y,.12),(.85,1.64,.24),STONE)
        for level in range(lifts):
            width = 1.56-.11*level
            block("Exposed compacted earth course",(x,y,.23+(level+.5)*.36),
                  (.85,width,.36),loam if level == 1 else EARTH)
    for side in (-1,1):
        for x in (ox-1.28,ox-.43):
            for level in range(3):
                block("Retained side board",(x,y+side*(.79-.025*level),.43+.34*level),
                      (.86,.092,.31),WOOD)
        for x in (ox-1.58,ox-.84,ox-.10):
            block("Wedge post against the mould",(x,y+side*.86,.83),(.13,.12,1.66),WOOD)
        stick("Raking shore on the end board",(ox+.32,y+side*.92,.06),
              (ox-.10,y+side*.80,1.23),.13)
    # A survey cloth fixed immediately in front of the working bay reads as
    # colour at game scale without creating a gate in the empty centre.
    emblem(work,ox-.09,-5.90,2.73,1.92,1.40,post_base=.02)
