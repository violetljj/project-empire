"""The march stockade, shingled postern and beacon tower, from the M18 turnarounds."""
from math import cos, pi, sin, tau
from mathutils import Vector
from building_craft import Joinery
from royal_masonry import clipped, place, spun
from m18_w2_frontier_wildlife_timber_craft import (
    BOARDS, boulder, ladder, laid_rope, lamp, nail, pennon, ring_front, shake_courses, trunk,
)


def rail(g, x0,x1,y,z,r):
    trunk(g,(x0,y,z),(x1,y,z+.002),r,2.1,sides=10)


def tread(g, width, depth):
    # A feathered earthen toe with irregular edges between the supporting stones.
    outline=[]
    for side in (-1,1):
        for i in range(10):
            t=i/9
            x=side*width*(t-.5)
            y=side*depth*(.45+.055*sin(i*2.3+side))
            outline.append((x,y))
    g.rings([[(x*s,y*s,z) for x,y in outline]
             for s,z in ((1,0),(.97,.007),(.84,.022))],'earthbed')


def roof_bed(g, corners):
    g.rings([[(x,y,z-.012) for x,y,z in corners],[(x,y,z-.001) for x,y,z in corners]],'oldwood')


def stockade(g):
    # One repeatable span. The wall ends meet flush and the rear gallery sits inside the tile.
    tread(g,1.045,.42)
    for i in range(16):
        x = (i-7.5)*.0634
        large = i in (0,15)
        r = .044 if large else .0335+.002*cos(i)
        top = .675 if large else .565+.037*sin(i*2.83)+.028*cos(i*1.79)
        y = -.112+.005*cos(i*2.7)
        trunk(g,(x,y,.009),(x+.006*sin(i),y,top),r,i*.91,pointed=True,sides=18)
        if large:
            for z in (.13,.42):
                laid_rope(g,x,y,z,r*1.01,.0055,2.65,i)
    for z in (.137,.420):
        rail(g,-.503,.503,-.144,z,.027)
        for i in range(8):
            x = (i-3.5)*.123
            clipped(g,x,-.164,z-.022,.032,.014,.050,'forge',.003)
            nail(g,x,-.173,z,.009)
    for x in (-.37,0,.37):
        trunk(g,(x,.133,.015),(x,.122,.337),.024,1.2,sides=10)
        trunk(g,(x,.174,.020),(x,-.079,.34),.022,1.1,sides=10)
        clipped(g,x,.140,.011,.074,.072,.036,'pebble',.009)
    for y in (-.056,.121):
        rail(g,-.49,.49,y,.342,.026)
    for i in range(21):
        x=(i-10)*.046
        clipped(g,x,.038,.353,.045,.237,.021,BOARDS[(i+i//2)%5],.003)
    ladder(g,(.267,.204,.018),(.267,.12,.414),.105,5)
    for i in range(48):
        x=(i%24-11.5)*.040+.007*sin(i*6.55)
        y=(-.176 if i<24 else .176)+.017*sin(i*2.7)
        boulder(g,x,y,.014,.016+.012*(1+sin(i*4.1)),i*.75,('lichen','pebble','schist')[i%3])
    for i in range(17):
        x=.455*sin(i*2.3)
        y=-.18+.01*cos(i)
        for j in range(4):
            a=i+j*2.3
            g.stick((x,y,.02),(x+.016*cos(a),y+.019*sin(a),.038+.016*(j%2)),
                    .005,'reed',end_width=.0004,n=3)
    g.stick((-.414,-.101,.53),(-.414,-.101,.712),.015,'timber',n=8)
    pennon(g,-.414,-.101,.701,.168,.068)


def gate_doors(g):
    for s in (-1,1):
        for i in range(6):
            x=s*(.022+i*.040)
            clipped(g,x,-.038,.024,.039,.047,.514+.003*cos(i),BOARDS[(i+2)%5],.003)
        for y in (-.072,-.002):
            for z in (.064,.501):
                clipped(g,s*.119,y,z,.228,.027,.038,'goldwood',.004)
            g.stick((s*.214,y,.124),(s*.022,y,.467),.045,'sapwood',squash=.72)
        for z in (.174,.407):
            outline=[(s*x,z+h) for x,h in
                     ((.224,-.013),(.094,-.013),(.084,0),(.094,.013),(.224,.013))]
            g.front(outline,-.090,.011,'forge')
            for x in (.111,.152,.199):
                nail(g,s*x,-.091,z,.0067)
            spun(g,s*.222,-.083,[(z-.022,.009),(z-.018,.012),(z+.018,.012),(z+.022,.009)],
                 9,['pewter','forge','pewter'])
        g.front([(s*.012,.259),(s*.031,.247),(s*.046,.261),(s*.044,.286),
                 (s*.029,.303),(s*.014,.284)],-.079,.010,'forge')
        ring_front(g,s*.029,-.083,.264,.015,.0039)
    for x in (-.246,.246):
        clipped(g,x,-.038,.012,.063,.072,.550,'timber',.008)


def postern(g):
    tread(g,1.08,.48)
    for s in (-1,1):
        for i in range(4):
            x=s*(.341+i*.050)
            for j in (0,1):
                y=-.118 if j==0 else .107
                top=.629+.037*cos(i*2+j+s)
                trunk(g,(x,y,.016),(x,y,top),.027,i+s+j,pointed=True,sides=14)
        for i in (0,1):
            trunk(g,(s*.494,(i-.5)*.076,.016),(s*.494,(i-.5)*.076,.63+.017*i),
                  .027,i+.4,pointed=True,sides=14)
        for z in (.133,.422):
            rail(g,s*.315,s*.518,-.150,z,.020)
            for x in (s*.343,s*.485):
                laid_rope(g,x,-.123,z-.009,.035,.0034,2.1,s)
        for y in (-.108,.108):
            clipped(g,s*.283,y,.010,.083,.085,.86,'goldwood',.006)
            clipped(g,s*.283,y,.624,.088,.090,.029,'team',.004)
            for z in (.079,.512):
                clipped(g,s*.283,y,z,.086,.089,.018,'forge',.002)
        g.stick((s*.282,.210,.025),(s*.282,.113,.433),.057,'timber')
        g.stick((s*.283,-.111,.762),(s*.192,-.111,.86),.047,'timber')
    gate_doors(g)
    for i in range(16):
        x=(i-7.5)*.038
        clipped(g,x,0,.544,.037,.304,.022,BOARDS[i%5],.0025)
    for s in (-1,1):
        y=s*.14
        clipped(g,0,y,.511,.66,.047,.035,'goldwood',.005)
        for x in (-.219,0,.219):
            clipped(g,x,y,.563,.022,.026,.095,'goldwood',.003)
        for z in (.599,.652):
            clipped(g,0,y,z,.61,.022,.018,'timber',.003)
        clipped(g,0,s*.111,.852,.69,.045,.048,'goldwood',.006)
    pennon(g,0,-.17,.547,.16,.082,vertical=True)
    for x in (-.245,.245):
        g.stick((x,-.115,.522),(x,-.197,.522),.015,'forge',n=6)
        lamp(g,x,-.195,.52,.024)
    for i in range(13):
        x=(i-6)*.053
        for s in (-1,1):
            g.stick((x,0,1.003),(x,s*.185,.841),.026,'timber')
    for s in (-1,1):
        def point(u,v):
            return ((u-.5)*.770,s*(1-v)*.201,.848+v*.200)
        roof_bed(g,[point(u,v) for u,v in ((0,0),(1,0),(1,1),(0,1))])
        shake_courses(g,point,6,24,('shake','shake_gold','shake_grey','shake','oldwood'))
    rail(g,-.397,.397,0,1.059,.018)
    for x in (-.36,-.21,0,.21,.36):
        for j in range(2):
            px=x+.005*j
            g.stick((px-.0015,0,1.059),(px+.0015,0,1.059),.039,'twine',n=12)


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
