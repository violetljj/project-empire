"""Military buildings as occupied compounds, not eight reskins of a hall."""
from math import cos,pi,sin
from building_fittings import team_cloth
from mesh import mesh,plain,profile_z
from task271_east_forms import (EARTH,LIME,STONE,WOOD,awning,bins,block,column,cover,crock,
                               emblem,hall,lacquer,steps,stick,wall,wheel,yard)


def rack(x,y,z,w,items):
    for side in (-1,1):
        stick("Foot of equipment trestle",(x+side*w*.44,y-.13,z),(x+side*w*.44,y+.085,z+.53),.058)
    stick("Cross rail for equipment",(x-w*.53,y,z+.49),(x+w*.53,y,z+.49),.052)
    for i in range(items):
        xx=x+(i/(items-1)-.5)*w*.83
        stick("Stored drill stave",(xx-.025,y-.079,z+.025),(xx+.035,y+.012,z+.89),.031,mat=WOOD)


def target(x,y,z,r):
    """Flat woven practice butt on its own easel, facing the long axis of the yard."""
    for side in (-1,1):
        stick("Target easel",(x+side*r*.74,y+.05,z),(x+side*r*.23,y,z+r*2.50),.047)
    for scale,surface,dy in ((1,"thatch_straw",0),(.62,EARTH,-.02),(.29,lacquer(),-.039)):
        verts=[(x+r*scale*cos(i*pi/8),y+dy,z+r*1.75+r*scale*sin(i*pi/8)) for i in range(16)]
        rim=verts+[(xx,yy+.037,zz) for xx,yy,zz in verts]
        faces=[tuple(range(16)),tuple(reversed(range(16,32)))]
        faces.extend((i,(i+1)%16,(i+1)%16+16,i+16) for i in range(16))
        mesh("Woven archery butt",rim,faces,surface)


def barracks(fp,work):
    yard(fp)
    hall(work,0,.67,2.39,1.31,.14,.96,.46,hip=.62,colonnade=True)
    for x in (-1.23,1.23):
        wall(x,-.33,1.47,.47,"y")
    for x in (-.90,-.25): rack(x,-.36,.06,.62,3)
    awning(.72,-.39,.79,.72,.71)
    steps(0,.10,.061,.63,.12,.27)
    emblem(work,.17,-1.10,1.39,.34,.51)


def archery_range(fp,work):
    yard(fp)
    hall(work,-.73,.67,1.14,1.12,.06,.65,.30,open_shed=True)
    wall(.66,.99,1.42,.67)
    for x in (.32,1.015): target(x,.74,.06,.276)
    for y in (-.89,-.48,-.07):
        block("Sunken marker for the firing line",(.57,y,.071),(1.40,.055,.022),STONE)
    rack(-.95,-.12,.06,.65,4)
    emblem(work,-.81,-.89,1.06,.34,.47)


def stable(fp,work):
    yard(fp)
    hall(work,-.04,.67,2.49,1.10,.06,.97,.41,hip=.62,open_shed=True)
    for x in (-.87,-.28,.31,.90):
        block("Oak stall divider",(x,.53,.38),(.074,.79,.61),WOOD)
    for x in (-.97,.97):
        stick("Horse yard fence",(x,-.86,.49),(x,.26,.49),.068)
        for y in (-.87,-.22): stick("Fence post",(x,y,.06),(x,y,.64),.086)
    for z in (.28,.52):
        stick("Split yard hurdle",(-.97,-.87,z),(-.34,-.87,z),.052)
    bins(.65,-.67,.07,.43,.78,.26)
    for i in range(3):
        block("Bound fodder bale",(-.83+i*.18,-.28,.23),(.16,.43,.32),"thatch_straw")
    emblem(work,.08,-.05,1.11,.37,.46)


def war_camp(fp,work):
    yard(fp)
    linen=plain("Undyed field canvas",(.53,.44,.30),.91)
    def sewn(name,points,mat,axis):
        n=len(points)
        back=[tuple(p[k]+axis[k] for k in range(3)) for p in points]
        faces=[tuple(range(n)),tuple(reversed(range(n,2*n)))]
        faces.extend((i,(i+1)%n,(i+1)%n+n,n+i) for i in range(n))
        mesh(name,points+back,faces,mat)
    # A long sloping wedge, its front flap spread apart. Only the upper ridge belongs to the player.
    for x0,x1,mat in ((-.78,-.34,linen),(-.34,.06,team_cloth()),(.06,.58,linen)):
        verts=[(x0,-.34,.117),(x1,-.34,.117),(x1,.29,.98),(x0,.29,.98),
               (x0,.87,.117),(x1,.87,.117)]
        sewn("Front pitch of field shelter",verts[:4],mat,(0,.014,-.008))
        sewn("Back pitch of field shelter",[verts[j] for j in (3,2,5,4)],mat,(0,-.014,-.008))
    # Closed rear and an open front doorway with its linen tied to the front poles;
    # otherwise the positive-X review angle looks straight through a one-sided wedge.
    verts=[(-.78,-.34,.117),(-.78,.87,.117),(-.78,.29,.98)]
    sewn("Rear hide panel",verts,linen,(.013,0,0))
    for side in (-1,1):
        outer=.29+side*(.63 if side<0 else .58)
        verts=[(.572,outer,.12),(.58,.29+side*.215,.12),(.59,.29+side*.094,.51),(.58,.29,.97)]
        sewn("Split doorway flap",verts,linen,(-.013,0,0))
    for side in (-1,1):
        stick("Tent eaves along the stretcher",(-.78,.29+side*.60,.122),(.58,.29+side*.60,.122),.038)
    for x in (-.79,.57):
        stick("Tent ridge standard",(x,.29,.06),(x,.29,1.03),.062)
        for y in (-.47,.95):
            stick("Short tent line",(x,.29,.93),(x,y,.10),.021,mat=WOOD)
    bins(-.45,-.68,.06,.48,.33,.33)
    crock(.13,-.67,.065,.101,.24)
    emblem(work,.58,-.49,1.21,.30,.47)


def ward_drill(fp,work):
    yard(fp)
    # Broad sand ring: a drill yard must not look like another production hall or a roofed arsenal.
    profile_z("Beaten sand practice circle",[(.67,.065),(.67,.088)],"terrain_sand",center=(-.10,-.10),sides=24,cap=True)
    for x in (-.55,.29):
        column("Training dummy on wooden foot",x,.09,.087,.70,.071,mat=WOOD)
        stick("Padded practice crosspiece",(x-.176,.09,.56),(x+.176,.09,.56),.084)
        profile_z("Padded head",[(.081,.74),(.087,.81),(.061,.89)],"thatch_straw",center=(x,.09),sides=8,cap=True)
    block("Viewing dais",(.15,.68,.20),(1.16,.40,.28),STONE)
    awning(.15,.67,1.02,1.19,.53)
    emblem(work,-.71,-.50,1.17,.252,.47)


def ward_arsenal(fp,work):
    yard(fp,STONE)
    hall(work,-.09,.37,1.66,1.06,.12,.81,.39,hip=.60)
    for x in (-.58,0,.58):
        bins(x,-.29,.062,.46,.31,.38)
        # Stacked lacquered shield covers remain visible in front of the closed store.
        verts=[(x-.16,-.476,.46),(x+.16,-.476,.46),(x+.13,-.495,.22),
               (x,-.49,.145),(x-.13,-.495,.22)]
        mesh("Lacquered shield-case lid",verts,[(0,1,2,3,4)],lacquer())
    rack(-.29,-.69,.06,.63,4)
    emblem(work,.64,-.59,1.02,.28,.39)


def furnace(x,y,z,r,h):
    profile_z("Built-up blackened kiln",[(r*1.08,z),(r*1.10,z+.12),(r*.89,z+h*.58),
               (r*.48,z+h*.86),(r*.44,z+h),(r*.37,z+h+.045)],EARTH,center=(x,y),sides=12,cap=True)
    block("Black mouth of the furnace",(x,y-r*.94,z+h*.29),(r*.84,.071,h*.40),
          plain("Soot in cold hearth",(.027,.022,.018),.99))


def blacksmith(fp,work):
    yard(fp)
    hall(work,-.39,.57,1.87,1.37,.06,.88,.35,open_shed=True)
    furnace(.74,.23,.07,.394,1.34)
    for i in range(2): bins(-.91+i*.48,-.44,.064,.42,.34,.27)
    block("Anvil stump",(.015,-.67,.247),(.35,.33,.36),WOOD)
    block("Smith's anvil",(.015,-.67,.445),(.49,.17,.11),"metal_iron")
    crock(.78,-.67,.06,.20,.34,STONE)
    emblem(work,-.78,-.74,1.04,.33,.43)


def siege_workshop(fp,work):
    yard(fp)
    hall(work,0,.62,2.39,1.41,.09,1.12,.48,hip=.62,open_shed=True)
    for side in (-1,1):
        wheel("Finished cartwheel awaiting transport",side*.75,-.42,.50,.407,axis="y",spokes=4)
    for x in (-.94,.94):
        stick("Joiners' hoisting post",(x,-.75,.06),(x,-.75,1.34),.111)
    stick("Yard lifting gantry",(-1.09,-.75,1.35),(1.09,-.75,1.35),.12)
    for i in range(5):
        block("Stack of prepared beams",(-.14,-1.13+i*.113,.154+(i%2)*.04),(1.29,.096,.153),WOOD)
    emblem(work,-1.07,.10,1.29,.32,.48)
