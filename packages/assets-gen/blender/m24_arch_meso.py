"""Limestone eagle lodge and open throwing court, after the two M24 turnaround sheets."""
from math import ceil, cos, pi, sin, tau
from mathutils import Vector
from building_craft import Joinery
from royal_masonry import place


PAINT = {
    'lime': ('d6c6a7', 'stone'), 'lime_light': ('e1d0af', 'stone'),
    'lime_warm': ('c8b593', 'stone'), 'lime_grey': ('bdbaa5', 'stone'),
    'joint': ('94856f', 'stone'), 'ochre': ('a35238', 'stone'),
    'ochre_lit': ('b56846', 'stone'), 'ochre_dark': ('824835', 'stone'),
    'jade': ('427869', 'stone'), 'jade_lit': ('6c9984', 'stone'),
    'goldleaf': ('d3a84e', 'gilt_bronze'), 'log': ('664c36', 'wood'),
    'log_lit': ('99754b', 'wood'), 'rushgold': ('c3a466', 'thatch'),
    'rushlight': ('d5ba7f', 'thatch'), 'rushdark': ('a68754', 'thatch'),
}
LIME = ('lime', 'lime_warm', 'lime_light', 'lime', 'lime', 'lime_grey', 'lime_light')
RUSH = ('rushgold', 'rushlight', 'rushgold', 'rushdark', 'rushgold')
CLAY = ('ochre', 'ochre_lit', 'ochre', 'ochre_dark', 'ochre_lit', 'ochre')


def bonds(g, x, y, z, width, depth, height, courses, count):
    """A thick bonded wall. Joints stop short of the darker core on both exposed faces."""
    g.box(x, y, z+.009, width-.019, depth-.019, height-.018, 'joint')
    h, w = height/courses, width/count
    for row in range(courses):
        cuts = [0] + [(j+(.5 if row % 2 else 1))*w for j in range(count)
                      if j+(.5 if row % 2 else 1) < count] + [width]
        for j, (a, b) in enumerate(zip(cuts, cuts[1:])):
            cx = x-width/2+(a+b)/2
            g.bevel_box(cx, y, z+row*h, b-a-.003, depth, h-.002,
                        LIME[(row*3+j*5) % len(LIME)], .009)


def sidework(g, x, y, z, span, depth, height, courses, count):
    part = Joinery()
    bonds(part, 0, 0, 0, span, depth, height, courses, count)
    place(g, part, x, y, z, pi/2)


def paving(g, x, y, z, width, depth, rows, cols):
    for row in range(rows):
        pitch = width/cols
        cuts = [0] + [(j+(.5 if row % 2 else 1))*pitch for j in range(cols)
                      if j+(.5 if row % 2 else 1) < cols] + [width]
        for j, (a, b) in enumerate(zip(cuts, cuts[1:])):
            g.bevel_box(x-width/2+(a+b)/2, y-depth/2+(row+.5)*depth/rows, z,
                        b-a-.003, depth/rows-.003, .035,
                        LIME[(row*5+j*3) % len(LIME)], .005)


def fret(g, x, y, z, length, height, count, angle=0):
    # Interlocking right-angle stone ribbons stand proud of the cinnabar ground.
    part = Joinery()
    part.box(0, 0, 0, length, .024, height, 'ochre')
    step, thick = length/count, height*.24
    for j in range(count):
        p = -length/2 + j*step
        for dx, dz, w, h in ((.03,.11,.40,.23),(.28,.29,.15,.57),(.40,.63,.48,.23),
                             (.74,.10,.14,.55),(.85,.10,.15,.22)):
            part.box(p+(dx+w/2)*step, -.015, dz*height, w*step, .014, h*height,
                     'jade' if dz < .28 else 'lime_light')
    part.box(0, -.001, -thick*.45, length+.006, .035, thick*.45, 'jade')
    place(g, part, x, y, z, angle)


def platform(g, width, rear, front, z, stair_width, rich):
    depth, cy = rear-front, (front+rear)/2
    g.bevel_box(0, cy, 0, width, depth, z-.025, 'joint', .017)
    for sy in (front+.05, rear-.05):
        bonds(g, 0, sy, 0, width, .104, z-.043, 2, 12)
    for sx in (-1, 1):
        sidework(g, sx*(width/2-.043), cy, 0, depth-.21, .092, z-.039, 2, 10)
        if rich:
            fret(g, sx*(width/2-.002), cy, z*.37, depth-.025, .097, 9, sx*pi/2)
    paving(g, 0, cy, z-.045, width+.014, depth+.014, 9, 10)
    if rich:
        for side in (-1, 1):
            span = (width-stair_width)/2
            fret(g, side*(width/2-span/2), front, z*.37, span, .097, 3)
    count = 5 if rich else 4
    for k in range(count):
        y = front-(count-k-.5)*.087
        h = (z-.010)*(k+1)/count
        for j in range(5):
            x = stair_width*((j+.5)/5-.5)
            g.bevel_box(x,y,0,stair_width/5-.002,.089,h,LIME[(k+j*2)%7],.006)
        for side in (-1,1):
            g.bevel_box(side*(stair_width/2+.039), y, 0, .082,.088,h+.038,'lime_light',.007)


def reed_shade(g, x, y, z, width, depth, height, pairs):
    # Adjacent reed poles run across the canopy; longitudinal lacings divide it into panels.
    def cap(xx):
        return z+height+.16*(xx-x)
    for i in range(pairs):
        yy = y-depth/2+.064+(depth-.128)*i/(pairs-1)
        for sx in (-1,1):
            xx = x+sx*(width/2-.043)
            g.bevel_box(xx,yy,z,.125,.133,.12,'lime_warm',.009)
            g.bevel_box(xx,yy,z+.105,.098,.109,.060,'lime_light',.009)
            g.stick((xx,yy,z+.157),(xx,yy,cap(xx)),.065,'log',.052,8)
            for k in range(3):
                g.pillar(xx,yy,z+.175+k*.015,.036,.036,.010,'rushgold',9)
            for s in (-1,1):
                tip = yy+s*.114
                if y-depth/2 < tip < y+depth/2:
                    g.stick((xx,yy,cap(xx)-.115),(xx,tip,cap(xx)-.026),.033,'log_lit',n=6)
    for sx in (-1,1):
        xx = x+sx*(width/2-.035)
        g.stick((xx,y-depth/2-.025,cap(xx)),(xx,y+depth/2+.025,cap(xx)),.057,'log',n=8)
    count = ceil(depth/.027)
    for j in range(count):
        yy = y-depth/2+(j+.5)*depth/count
        wobble = .009*sin(j*2.23)
        left, right = x-width/2+wobble, x+width/2+.65*wobble
        g.stick((left,yy,cap(left)+.035),(right,yy,cap(right)+.035),
                .030+.003*sin(j*.84), RUSH[j%5], n=6)
    for k in range(6):
        xx = x+width*((k+.5)/6-.5)
        for j in range(7):
            y0=y+depth*(j/7-.5)
            g.stick((xx,y0,cap(xx)+.05),(xx,y0+depth/7+.002,cap(xx)+.05),
                    .012,'rushdark',n=5)


def cloth(g, x, y, top, w, h, emblem=False):
    g.stick((x-w*.67,y,top+.025),(x+w*.67,y,top+.025),.032,'log_lit',n=8)
    for i in range(9):
        def point(j, bottom):
            u = j/9
            return (x+w*(u-.5), y-.006-.012*cos(tau*u*2.0),
                    top-bottom*h+bottom*.010*sin(pi*u))
        face = [point(i,0),point(i+1,0),point(i+1,1),point(i,1)]
        g.rings([face,[(a,b+.008,c) for a,b,c in face]], 'team')
    for j in range(6):
        xx=x+w*((j+.5)/6-.5)
        g.stick((xx,y,top-h+.012),(xx,y-.010,top-h-.055+.013*(j%2)),.013,'team',n=4)
    if emblem:
        # Stylized spread eagle in seven cut-out gold pieces against the banner.
        z=top-h*.53
        g.front([(x-.017,z+.028),(x,z+.073),(x+.039,z+.059),(x+.013,z+.04),
                 (x+.016,z-.027),(x,z-.065),(x-.016,z-.022)],y-.026,.009,'goldleaf')
        for s in (-1,1):
            for j in range(3):
                dx=w*(.39-j*.074)
                g.front([(x+s*.008,z+.014),(x+s*dx,z+.078-j*.036),
                         (x+s*(dx-.020),z+.014-j*.036),(x+s*.006,z-.015)],y-.027,.007,'goldleaf')


def sun(g,x,y,z,r):
    g.stick((x,y+.01,z),(x,y-.02,z),r*1.15,'goldleaf',n=18)
    for i in range(8):
        a = i*tau/8
        g.stick((x+r*.60*cos(a),y,z+r*.60*sin(a)),(x+r*cos(a),y,z+r*sin(a)),
                r*.25,'goldleaf',r*.17,n=4)


def feather_fan(g,x,y,z,h,lean):
    # Three independent fans reproduce the stepped crown's central and two splayed plumes.
    g.bevel_box(x,y,z,.15,.10,.071,'goldleaf',.015)
    for i in range(5):
        a=lean+(i-2)*.144
        ex, ez = sin(a), cos(a)
        ht=h*(1-abs(i-2)*.070)
        def blade(t,w,d):
            return (x+t*ht*ex+w*ez,y+d,z+.041+t*ht*ez-w*ex)
        out=[blade(.03,-.019,0),blade(.68,-.028,0),blade(.95,-.020,0),blade(1,0,0),
             blade(.96,.020,0),blade(.62,.028,0),blade(.03,.019,0)]
        g.rings([out,[(a,b+.037,c) for a,b,c in out]],'goldleaf')
        face=[blade(.036,-.013,-.004),blade(.64,-.023,-.008),blade(.93,-.014,-.006),
              blade(.978,0,-.005),blade(.91,.014,-.006),blade(.61,.023,-.004),blade(.04,.013,-.004)]
        mid=blade(.58,0,-.016)
        g.solid(face+[mid],[(j,(j+1)%7,7) for j in range(7)],'jade' if i%2 else 'jade_lit')


def barracks(g):
    platform(g,2.78,1.40,-1.02,.33,1.13,True)
    z, cx, front, rear = .315, .13, -.42, 1.28
    eave = 1.33
    for s in (-1,1):
        sidework(g,cx+s*.989,(front+rear)/2,z,rear-front,.143,eave-z,7,7)
        bonds(g,cx+s*.699,front,z,.730,.16,eave-z,7,3)
        for j in range(2):
            yy=-.80+j*.32
            sidework(g,s*1.31,yy,z,.31,.125,.175,2,2)
            g.bevel_box(s*1.31,yy,z+.172,.144,.316,.035,'ochre',.006)
        bonds(g,s*.992,-.964,z,.70,.136,.168,2,4)
        g.bevel_box(s*.992,-.964,z+.167,.72,.143,.038,'ochre',.006)
    bonds(g,cx,rear,z,2.12,.17,eave-z,7,9)
    for s in (-1,1):
        fret(g,cx+s*1.063,(front+rear)/2,eave-.217,rear-front+.141,.131,7,s*pi/2)
        fret(g,cx+s*.720,front-.086,eave-.217,.678,.131,3)
    fret(g,cx,rear+.088,eave-.217,2.10,.131,8,pi)
    # Actual recessed doorway and interior fit-out remain visible in the elevation.
    for j in range(11):
        x = cx+(j-5)*.055
        g.bevel_box(x,front+.36,z,.053,.045,.66,'log' if j%3 else 'log_lit',.007)
    for zz in (.52,.843):
        g.box(cx,front+.327,zz,.63,.037,.039,'log_lit')
    for s in (-1,1):
        x=cx+s*.354
        for j in range(5):
            g.bevel_box(x+s*(4-j)*.013,front-.091,z+j*.145,
                        .175-j*.008,.225,.144,LIME[(j+(s+1))%7],.009)
            g.box(x,front-.208,z+j*.145+.023,.045,.015,.102,'jade' if j%2 else 'jade_lit')
        cloth(g,cx+s*.661,front-.128,1.133,.233,.401,True)
    for w,lev,ht in ((2.22,1.265,.065),(2.26,1.323,.054)):
        g.bevel_box(cx,(front+rear)/2,lev,w,1.90,ht,'log' if lev<1.3 else 'goldleaf',.012)
    # Broad low ridge roof of overlapping red stone plates with a raised polychrome cap.
    half, rows, cols = 1.14, 6, 8
    for s in (-1,1):
        for r in range(rows):
            u0,u1=r/rows,(r+1)/rows
            for j in range(cols):
                yy=front-.098+j*1.91/cols
                poly=[(cx+s*half*u0,1.56-.19*u0),(cx+s*half*u1,1.56-.19*u1),
                      (cx+s*half*u1,1.535-.19*u1),(cx+s*half*u0,1.535-.19*u0)]
                g.front(poly,yy,.238,CLAY[(r*3+j)%6])
    g.bevel_box(cx,.435,1.546,.071,1.98,.050,'jade',.009)
    g.bevel_box(cx,.435,1.591,.083,1.99,.037,'ochre_lit',.009)
    for j,(w,h) in enumerate(((1.14,.144),(.91,.093),(.71,.081),(.49,.068))):
        lev=1.037+sum((.144,.093,.081)[:j])
        g.bevel_box(cx,front-.137,lev,w,.203,h,'lime_light',.009)
    fret(g,cx,front-.241,1.105,.99,.087,3)
    sun(g,cx,front-.277,1.273,.147)
    g.bevel_box(cx,front-.123,1.420,.323,.189,.082,'lime_light',.009)
    g.bevel_box(cx,front-.123,1.501,.226,.178,.055,'lime_warm',.007)
    for s in (-1,0,1):
        feather_fan(g,cx+s*.335,front-.135,1.391 if s else 1.554,.30 if s else .40,s*.58)
    reed_shade(g,-.954,-.622,.318,.57,.65,.624,2)


def target(g,x,y,z,r):
    g.stick((x,y+.022,z),(x,y-.026,z),2*r,'rushdark',n=28)
    # A spiral strand, with flat-pigmented stitches following its real curved surface.
    loops=[]
    turns, steps, sides=7,154,5
    for j in range(steps+1):
        t=j/steps; a=tau*turns*t; rad=r*(.065+.885*t); cord=r*.071
        ring=[]
        for k in range(sides):
            b=tau*k/sides
            ring.append((x+(rad+cord*cos(b))*cos(a),y-.032+cord*sin(b),z+(rad+cord*cos(b))*sin(a)))
        loops.append(ring)
    # Joinery's convex-solid normal test cannot orient the inside of a spiral.
    # Sweep the tube in cross-section order; consecutive turns share no hidden caps.
    start=len(g.verts)
    g.verts.extend(Vector(p) for loop in loops for p in loop)
    g.faces.append(tuple(start+k for k in reversed(range(sides))))
    g.materials.append('rushdark')
    for j in range(steps):
        for k in range(sides):
            a=start+j*sides+k
            b=start+j*sides+(k+1)%sides
            g.faces.append((a,b,b+sides,a+sides))
            g.materials.append(RUSH[(j//4+j//17)%5])
    g.faces.append(tuple(start+steps*sides+k for k in range(sides)))
    g.materials.append('rushdark')
    for j in range(18):
        a=tau*j/18
        for q in (0,.02):
            g.stick((x+r*.83*cos(a+q),y-.043,z+r*.83*sin(a+q)),
                    (x+r*.99*cos(a+.07+q),y-.026,z+r*.99*sin(a+.07+q)),.007,'rushdark',n=5)


def totem(g,x,y,z,h,index):
    w=.30 if index else .34
    g.bevel_box(x,y,z,w+.072,.175,.086,'lime_warm',.009)
    g.bevel_box(x,y,z+.078,w,.163,h-.08,'ochre',.011)
    g.box(x,y-.088,z+.101,w*.37,.030,h*.74,'jade')
    for s in (-1,1):
        g.box(x+s*w*.40,y-.089,z+.12,w*.11,.031,h*.46,'lime_light')
    top=z+h
    for dz,s,mat in ((-.29,1.03,'ochre_dark'),(-.155,1.13,'lime_warm'),(-.11,1.16,'jade'),(-.058,1.22,'ochre')):
        g.bevel_box(x,y,top+dz,w*s,.206,.067,mat,.008)
    for s in (-1,1):
        for frac,depth,mat in ((.41,.045,'lime_light'),(.23,.06,'ochre_dark'),(.12,.074,'jade')):
            g.bevel_box(x+s*w*.24,y-.108-depth*.35,top-.268+(w*.41-w*frac)/2,
                        w*frac,depth,w*frac,mat,.005)
    g.bevel_box(x,y-.137,top-.316,.061,.072,.093,'lime_light',.01)
    g.bevel_box(x,y-.119,top-.347,.155,.051,.044,'lime_warm',.008)
    for j in range(-2,3):
        a=j*.20; length=.10 if index else .157
        g.stick((x+j*.042,y,top),(x+j*.042+length*sin(a),y,top+length*cos(a)),
                .041,'ochre',.050,n=4)
    target(g,x,y-.112,z+h*.40,.150 if index else .171)


def archery_range(g):
    width, front, rear, z = 2.54, -1.09, 1.45, .236
    platform(g,width,rear,front,z,.98,False)
    bonds(g,0,1.352,z-.018,width-.02,.171,.92,6,11)
    g.bevel_box(0,1.352,z+.888,width,.189,.048,'ochre',.009)
    fret(g,0,1.26,z+.19,width-.11,.19,7)
    for i,x in enumerate((-.54,0,.54)):
        totem(g,x,1.195,z,.92 if i!=1 else 1.17,i-1)
    for side in (-1,1):
        cloth(g,side*.978,1.222,z+.87,.164,.333)
        g.bevel_box(side*1.204,.101,z-.012,.128,2.39,.094,'ochre_dark',.011)
        for j in range(30):
            yy=-1.027+(j+.5)*.076
            g.bevel_box(side*1.204,yy,z+.069,.138,.076,.026,'ochre',.003)
            part=Joinery()
            part.front([(-.029,.062),(.029,.062),(0,.013)],-.004,.010,'lime_light')
            place(g,part,side*1.270,yy,z,side*pi/2)
    reed_shade(g,-.947,.022,z+.022,.52,2.17,.83,4)
    # A jade trapezoidal wicket on the right deliberately leaves the central lane unobstructed.
    xx,yy=.872,-.958
    for s in (-1,1):
        g.front([(xx+s*.12,z),(xx+s*.27,z),(xx+s*.207,z+.42),(xx+s*.12,z+.42)],yy,.132,'jade')
        g.bevel_box(xx+s*.139,yy+.047,z,.045,.143,.275,'ochre',.004)
        g.bevel_box(xx+s*.192,yy+.020,z+.040,.078,.152,.092,'jade_lit',.005)
    g.bevel_box(xx,yy+.067,z+.271,.307,.148,.050,'ochre',.005)
    g.bevel_box(xx,yy+.067,z+.323,.410,.146,.096,'jade',.007)
    g.bevel_box(xx,yy+.067,z+.412,.453,.155,.043,'jade_lit',.005)
    for j in (-1,0,1):
        g.bevel_box(xx+j*.121,yy+.067,z+.45,.078,.13,.075,'jade',.006)
