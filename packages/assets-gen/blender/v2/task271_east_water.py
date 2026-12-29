"""Waterfront, late masonry, enclosed civic wards and their unbuilt state."""
from mesh import mesh,profile_z
from task271_east_forms import (EARTH,STONE,WOOD,bins,block,
                               emblem,hall,steps,stick,wall,yard)
from task271_east_military import furnace
import task271_east_wards as baysmith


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
            baysmith.finished(work, x+(shift if axis == "x" else 0),
                              y+(shift if axis == "y" else 0), length, height, axis)
    for x in (-line,line):
        bays(x,0,line*2,.98,"y")
        for y in (-line,line): baysmith.pier(x, y, .46, .46, 1.177)
    bays(0,line,line*2,1.00)
    opening=1.47
    for sign in (-1,1):
        bays(sign*(line+opening)*.5,-line,line-opening,.99)
        baysmith.pier(sign*3.43, -line, .319, .405, 1.183)
    baysmith.gateway(work, -half+.91)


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
            baysmith.unfinished(cx, cy, bay, h, axis, i, count)
    for x in (-e, e):
        for y in (-e, e):
            block("Surveyed corner stone", (x, y, .087), (.46, .46, .174), STONE)
            block("Chiseled stone plinth", (x, y, .194), (.38, .38, .055), STONE)
            baysmith.stake(x, y, .18, .59)
    for i, x in enumerate((-4.24, -2.87, .93)):
        baysmith.trace(x, -e, i)

    baysmith.mould(work, 3.93, -4.97)
