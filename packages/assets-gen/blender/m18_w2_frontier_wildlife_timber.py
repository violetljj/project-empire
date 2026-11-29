"""Cleft-oak curtain, modular stockade gate and the M18 beacon tower."""
from math import cos, pi, sin, tau
from mathutils import Vector
from building_craft import Joinery
from royal_masonry import clipped, place, spun
from m18_w2_frontier_wildlife_timber_craft import (
    BOARDS, ladder, laid_rope, lamp, nail, pennon, ring_front, shake_courses, trunk,
)


def roof_bed(g, corners):
    g.rings([[(x,y,z-.012) for x,y,z in corners],[(x,y,z-.001) for x,y,z in corners]],'oldwood')


def cleft_pale(g, x, y, width, depth, top, phase):
    """A split oak stake with uneven adze facets and a weather-darkened buried end."""
    shape = [(-.5,-.29),(-.35,-.46),(.22,-.5),(.46,-.33),
             (.5,.22),(.30,.47),(-.30,.5),(-.48,.31)]
    loops = []
    stages = [(0,.99),(.065,1),(.16,.97),(top-.115,.91),(top-.062,.61),(top,.025)]
    for row,(level,scale) in enumerate(stages):
        tip = .009*sin(phase) if row >= 4 else 0
        loops.append([(x+a*width*scale+tip,y+b*depth*scale,
                       level+(.014*sin(phase+j*1.7) if row == 3 else 0))
                      for j,(a,b) in enumerate(shape)])
    ridges = [('burr','timber','goldwood','burr','oldwood','burr','deep_bark','timber')[(j+phase)%8]
              for j in range(8)]
    tip_colors = ['sapwood','endwood','goldwood','sapwood']*2
    g.rings(loops,['deep_bark']+['deep_bark']*8+ridges*2+tip_colors*2+['endwood'])


def rail_lashing(g,x,y,z,direction):
    # Two crossed hide bands bind the horizontal waler against the picket.
    for lean in (-1,1):
        a=x+.022*lean
        b=x-.022*lean
        path=[(a,y-direction*.054,z-.040),(a,y,z-.031),
              (b,y,z+.031),(b,y-direction*.054,z+.040)]
        for start,end in zip(path,path[1:]):
            g.stick(start,end,.012,'oldwood',n=6,squash=.64)


def stockade(g):
    # Staggered rows of split palings make a thick curtain. Both continuous
    # rails terminate at the tile boundary, including on the inner face.
    for side in (-1,1):
        count = 12 if side == -1 else 11
        step = 1/count
        for i in range(count):
            phase = i*3 + (side+1)*2
            x = -.5 + (i+.5)*step
            top = .61+.033*cos(i*1.8)+.023*sin(phase)+(.034 if i in (0,count-1) else 0)
            cleft_pale(g,x,side*.089,step*.985,.153,top,phase)
        for z in (.17,.435):
            clipped(g,0,side*.170,z,1,.066,.054,'goldwood',.008)
            for x in (-.394,-.141,.145,.394):
                rail_lashing(g,x,side*.205,z+.027,side)
    # A short strip of dyed cloth on one inner picket identifies the owner.
    g.stick((-.378,.091,.54),(-.378,.091,.722),.017,'timber',n=8)
    pennon(g,-.378,.091,.702,.144,.066)


def postern_pier(g,s):
    x = s*.399
    # Corner arrises and a four-sided adzed crown echo the section's axe-cut tops.
    for y in (-.119,.119):
        clipped(g,x,y,0,.157,.154,.779,'goldwood',.009)
        shape=[(x-.076,y-.074),(x+.076,y-.074),(x+.076,y+.074),(x-.076,y+.074)]
        g.rings([[(px,py,.776) for px,py in shape],
                 [(x+(px-x)*.94,y+(py-y)*.94,.798) for px,py in shape],
                 [(x+(px-x)*.05,y+(py-y)*.05,.881) for px,py in shape]],
                ['timber']+['goldwood']*4+['sapwood','endwood','goldwood','sapwood']+['endwood'])
        for z in (.136,.425):
            clipped(g,s*.414,y+.054*(1 if y>0 else -1),z,.172,.074,.047,'timber',.005)
    for z in (.119,.456,.716):
        clipped(g,x,0,z,.111,.385,.050,'oldwood',.005)
    for y in (-.10,.10):
        cleft_pale(g,s*.482,y,.024,.114,.605,4)
    if s == 1:
        g.stick((.408,-.064,.771),(.408,-.064,.95),.020,'timber',n=10)
        pennon(g,.408,-.064,.93,-.149,.074)
    # Fixed pintle brackets stay on the jamb when the leaves swing outwards.
    for z in (.171,.385,.598):
        clipped(g,s*.348,-.148,z-.017,.104,.025,.033,'forge',.004)
        spun(g,s*.294,-.123,[(z-.039,.012),(z-.033,.016),(z-.020,.016),(z-.018,.012)],
             12,['pewter','forge','pewter'])


def postern_leaf(g,s):
    outer = .294
    for i in range(6):
        x=s*(.026+i*.0477)
        clipped(g,x,-.06,.014,.047,.087,.669-.003*cos(i),BOARDS[(i+2)%5],.003)
    for y in (-.114,.001):
        for z in (.042,.649):
            clipped(g,s*.146,y,z,.282,.025,.040,'goldwood',.005)
        g.stick((s*.253,y,.099),(s*.033,y,.649),.048,'sapwood',squash=.66)
    for z in (.171,.385,.598):
        outline=[(s*x,z+h) for x,h in [(outer,-.012),(.137,-.012),(.123,-.022),
                 (.092,0),(.123,.022),(.137,.012),(outer,.012)]]
        g.front(outline,-.139,.012,'forge')
        for x in (.123,.182,.253):
            nail(g,s*x,-.140,z,.007)
        spun(g,s*outer,-.123,[(z-.018,.010),(z-.016,.016),(z+.020,.016),(z+.024,.011)],
             12,['pewter','forge','pewter'])
    g.front([(s*.020,.275),(s*.058,.275),(s*.066,.308),(s*.040,.335),
             (s*.012,.306)],-.122,.017,'forge')
    ring_front(g,s*.039,-.137,.282,.022,.0045)


def postern(g):
    # Record contiguous ranges before the common AO/atlas bake. Each door's
    # translation is its true pintle axis, so the GLB opens from the hinge.
    parts=[]
    for name,s in [('gate_pier_left',-1),('gate_pier_right',1)]:
        first=len(g.verts)
        postern_pier(g,s)
        parts.append((name,first,len(g.verts),(s*.399,0,0)))
    first=len(g.verts)
    for y in (-.120,.120):
        clipped(g,0,y,.686,.786,.093,.085,'goldwood',.009)
        for x in (-.342,.342):
            g.stick((x,y-.062,.731),(x,y+.062,.731),.031,'endwood',n=8)
    for x in (-.199,.199):
        clipped(g,x,0,.723,.045,.28,.044,'oldwood',.005)
    parts.append(('gate_span',first,len(g.verts),(0,0,0)))
    for name,s in [('gate_leaf_left',-1),('gate_leaf_right',1)]:
        first=len(g.verts)
        postern_leaf(g,s)
        parts.append((name,first,len(g.verts),(s*.294,-.123,0)))
    return parts


def lookout(g):
    # Four splayed feet, articulated knees and two storeys of open cross-bracing.
    for sx in (-1,1):
        for sy in (-1,1):
            x,y=sx*.290,sy*.290
            clipped(g,x,y,0,.108,.108,.052,'schist',.013)
            clipped(g,x,y,.048,.103,.105,.030,'pebble',.014)
            trunk(g,(x,y,.071),(sx*.196,sy*.196,1.041),.040,sx*2.6+sy,sides=16)
            for z in (.15,.485,.862):
                t=(z-.071)/.97
                px,py=x-sx*.094*t,y-sy*.094*t
                if z>.2:
                    laid_rope(g,px,py,z,.040*(1-.13*t),.0058,2.55,sx+sy,pitch_samples=20)
                else:
                    spun(g,px,py,[(z-.025,.042),(z-.020,.044),(z+.008,.043),(z+.011,.040)],
                         12,['forge','pewter','forge'])
    for side in range(4):
        panel=Joinery()
        for z,w in ((.19,.558),(.53,.493),(.922,.427)):
            panel.stick((-w/2,-w/2,z),(w/2,-w/2,z),.046,'goldwood')
        for sign in (-1,1):
            panel.stick((sign*.279,-.278,.199),(-sign*.245,-.243,.516),.045,'timber')
            panel.stick((sign*.245,-.245,.542),(-sign*.211,-.208,.90),.045,'goldwood')
            panel.stick((sign*.215,-.203,.817),(sign*.278,-.275,1.035),.047,'goldwood')
        for x in (-.195,-.064,.064,.195):
            clipped(panel,x,-.266,.987,.029,.102,.055,'timber',.004)
        clipped(panel,0,-.274,1.012,.606,.043,.045,'goldwood',.006)
        for i in range(9):
            if side==2 and i in (3,4,5):
                continue
            clipped(panel,(i-4)*.060,-.267,1.09,.059,.034,.195+.009*cos(i),BOARDS[i%5],.004)
        for z in (1.102,1.27):
            lengths = ((-.18,.163),(.18,.163)) if side==2 else ((0,.575),)
            for x,w in lengths:
                clipped(panel,x,-.293,z,w,.016,.022,'forge',.003)
            for x in (-.246,-.156,.156,.246):
                nail(panel,x,-.304,z+.010,.008)
        for s in (-1,1):
            clipped(panel,s*.251,-.247,1.058,.039,.044,.391,'goldwood',.003)
            panel.stick((s*.249,-.247,1.371),(s*.168,-.247,1.449),.035,'timber')
        clipped(panel,0,-.248,1.447,.602,.053,.033,'goldwood',.005)
        place(g,panel,0,0,yaw=side*pi/2)
    for i in range(11):
        clipped(g,(i-5)*.051,0,1.053,.050,.563,.033,BOARDS[(i+2)%5],.005)
    ladder(g,(0,.418,.004),(0,.265,1.113),.126,12)
    pennon(g,.015,-.307,1.27,.099,.172,vertical=True)
    for side in range(4):
        panel=Joinery()
        def point(u,v):
            return ((u-.5)*.674*(1-v),-.337*(1-v),1.438+.329*v)
        roof_bed(panel,[point(0,0),point(1,0),point(.5,1)])
        shake_courses(panel,point,8,24,('russet','russet_dark','russet_red','shake','russet'))
        panel.stick((-.337,-.337,1.435),(0,0,1.774),.035,'timber')
        for i in range(7):
            x=(i-3)*.087
            panel.stick((x,-.333,1.425),(x*.32,-.106,1.656),.023,'goldwood')
        place(g,panel,0,0,yaw=side*pi/2)
    spun(g,0,0,[(1.751,.032),(1.788,.025),(1.806,.01),(1.909,.008),(1.938,.002)],
         12,['forge','pewter','goldwood','pewter'])
    pennon(g,0,0,1.906,.172,.068)
    g.stick((.257,-.242,1.302),(.410,-.240,1.302),.017,'forge',n=8)
    g.stick((.263,-.242,1.235),(.364,-.240,1.302),.013,'forge',n=8)
    lamp(g,.405,-.240,1.300,.038)


def center_mesh(g):
    """Center the final silhouette, including the asymmetric beacon and rear ladders."""
    low=Vector(tuple(min(v[i] for v in g.verts) for i in range(3)))
    high=Vector(tuple(max(v[i] for v in g.verts) for i in range(3)))
    shift=Vector((-(low.x+high.x)/2,-(low.y+high.y)/2,-low.z))
    for point in g.verts:
        point += shift
    return shift
