"""The Golden Audience: a tetraconch palace with a sunburst tympanum and covered walks."""
from math import cos, pi, sin, tau

from building_craft import Joinery
from civ6_details import face
from gen_m10_domed_courts import arch, base, drape, round_windows, steps
from m18_w2_courts_landmarks_domed import archivolt, column, crown, facing, golden_scales, march_floor
from royal_masonry import clipped, place, spun


def roof(g,x,y,z,width,length,rise,bays,rows=3,gold=False):
    """Ribbed overlapping ceramic imbrices cap the exposed seams in each roof slope."""
    for side in (-1,1):
        def point(u,t,lift):
            return (x+side*t*width/2,y+u*length,z+rise*(1-t)+lift)
        g.solid([point(-.5,0,0),point(.5,0,0),point(.5,1,0),point(-.5,1,0)],
                [(0,1,2,3)],'dusky')
        for row in range(rows):
            for k in range(bays):
                u=(k+.5)/bays-.5
                half=.5/bays-.001/bays
                inn=row/rows
                out=(row+1)/rows
                lip=.018+.003*sin(k*3+row)
                pts=[point(u-half,inn,.008),point(u,inn,.023),point(u+half,inn,.010),
                     point(u-half,out,lip),point(u,out,lip+.016),point(u+half,out,lip),
                     point(u-half,out,.002),point(u,out,.009),point(u+half,out,.002)]
                faces=[(0,1,4,3),(1,2,5,4),(3,4,7,6),(4,5,8,7)]
                mat=('agedgold','goldleaf','copper') if gold else ('plum','wine','mulberry')
                g.solid(pts,faces,mat[(k+k//5+row*2)%len(mat)])
        for end in (-.5,.5):
            g.stick(point(end,0,.024),point(end,1,.024),.026,'copper' if gold else 'porphyry',n=5)


def covered_walk(g,length,count):
    # Each arc carries a complete open passage down the outside of the palace.
    span=length/count
    for i in range(count+1):
        xx=-length/2+i*span
        column(g,xx,-.056,.18,.41,.034)
    for i in range(count):
        xx=-length/2+(i+.5)*span
        archivolt(g,xx,-.097,.59,span-.055,.16,.085)
    clipped(g,0,.033,.777,length+.083,.34,.065,'rosebrick')
    shape=Joinery()
    roof(shape,0,0,.834,.44,length+.14,.123,count*3)
    place(g,shape,0,.036,0,pi/2)


def half_apse(g):
    r=.576
    def loop(z,rr):
        return [(rr*cos(pi+pi*j/16),rr*sin(pi+pi*j/16),z) for j in range(17)]
    levels=[(.18,r-.016),(.24,r),(.29,r),(.98,r),(1.015,r+.015),
            (1.08,r+.015),(1.12,r),(1.18,r+.035),(1.22,r+.036)]
    mats=['porphyry','pale','rosebrick','lime','redbrick','pale','sandwork','pale']
    g.rings([loop(z,radius) for z,radius in levels],
            [mats[0]]+[m for m in mats for _ in range(17)]+[mats[-1]])
    for j in range(3):
        z=.41+j*.19
        g.rings([loop(z,r+.008),loop(z+.030,r+.008)],'chalkband')
    # Windows lie along the chord of the curved drum; projecting hood moulds throw real shade.
    for j in range(9):
        a=pi+(j+.5)*pi/9
        panel=Joinery()
        arch(panel,0,-.014,.54,.065,.242,.092,.020,.025,glazed=True)
        panel.bevel_box(0,-.009,.525,.19,.054,.032,'lime',.005)
        place(g,panel,r*cos(a),r*sin(a),0,a+pi/2)
    golden_scales(g,0,0,1.218,r+.037,.346,6,19,True)


def turret(g,x,y):
    levels=[(.18,.204),(.26,.221),(.29,.208),(.98,.208),(1.02,.221),(1.12,.210),
            (1.45,.210),(1.49,.224),(1.53,.238),(1.552,.229)]
    spun(g,x,y,levels,12,['porphyry','lime','russet','pale','redbrick','rosebrick',
                          'marblegray','pale','agedgold'],pi/12)
    for row in range(5):
        z=.37+row*.148
        spun(g,x,y,[(z,.211),(z+.023,.211)],12,['chalkband'],pi/12)
    for j in range(8):
        a=tau*j/8
        pane=Joinery()
        arch(pane,0,-.004,1.13,.048,.169,.072,.019,.026,glazed=True)
        place(g,pane,x+.211*cos(a),y+.211*sin(a),0,a+pi/2)
    golden_scales(g,x,y,1.55,.234,.168,4,16,green=True)
    crown(g,x,y,1.717,.35)


def porch(g):
    width=1.56
    # Narthex reaches into the central crossing; a sunburst of inlaid tesserae faces the stairs.
    for x in (-.707,-.235,.235,.707):
        column(g,x,-1.424,.364,.569,.056)
    for x in (-.471,0,.471):
        archivolt(g,x,-1.499,.925,.385,.239,.128)
        inner=Joinery()
        arch(inner,0,0,.363,.183,.422,.207,.025,.030,glazed=True)
        place(g,inner,x,-1.112,0)
    for s in (-1,1):
        g.box(s*.716,-1.233,.359,.062,.302,.58,'porphyry')
        turret(g,s*.931,-1.231)
        drape(g,s*.931,-1.448,1.009,.208,.614)
    clipped(g,0,-1.294,1.186,width,.458,.075,'pale',.019)
    pediment=[(-.815,1.25),(.815,1.25),(0,1.574)]
    g.front(pediment,-1.532,.132,'pale')
    g.front([(-.719,1.272),(.719,1.272),(0,1.539)],-1.540,.026,'porphyry')
    for i in range(16):
        # Individual gold and amber rays tile the pitched tympanum without piercing its rake.
        x=-.683+i*.091
        h=.244*(1-abs(x)/.72)
        if h>.02:
            face(g,[(x*.10,-1.545,1.28),(x-.025,-1.545,1.28+h),(x+.020,-1.545,1.28+h)],
                 'goldleaf' if i%3 else 'lightgold',(0,-1,0))
    for s in (-1,1):
        g.stick((0,-1.548,1.572),(s*.83,-1.548,1.245),.035,'agedgold',n=8)
    roof(g,0,-.87,1.262,1.63,1.31,.313,15,4,True)
    steps(g,0,-1.922,.012,1.45,7,.075,.053,'pale')


def build(g):
    cy=.36
    base(g,'basalt','marblegray')
    march_floor(g,'pale','porphyry')
    clipped(g,0,cy,.176,1.92,1.87,1.47,'rosebrick',.030)
    for side in range(4):
        a=side*pi/2
        piece=Joinery()
        facing(piece,0,0,.188,.932,1.39,11,12,True)
        for j in range(5):
            piece.box(0,-.008,.34+j*.249,1.877,.034,.039,'chalkband')
        for s in (-1,1):
            arch(piece,s*.738,-.036,.89,.071,.288,.096,.025,.047,glazed=True)
        rr=.939 if side%2==0 else .963
        place(g,piece,rr*sin(a),cy-rr*cos(a),0,a)
        if side:
            apse=Joinery()
            half_apse(apse)
            place(g,apse,.908*sin(a),cy-.908*cos(a),0,a)
    for z,w,h,tag in ((1.61,1.99,.059,'lime'),(1.66,2.045,.065,'copper'),(1.718,1.997,.047,'goldleaf')):
        clipped(g,0,cy,z,w,w,h,tag,.033)
    # Four gabled crossing arms break the horizontal skyline beneath the dome.
    for j in range(4):
        a=j*pi/2
        part=Joinery()
        roof(part,0,0,1.77,.87,.53,.183,7,2,True)
        place(g,part,.78*sin(a),cy-.78*cos(a),0,a)
    spun(g,0,cy,[(1.758,.879),(1.80,.91),(1.845,.891),(2.116,.891),(2.140,.906),
                 (2.17,.939),(2.203,.924)],32,['porphyry','pale','sandwork','marblegray','pale','copper'],pi/32)
    round_windows(g,0,cy,1.845,.895,32,.272)
    golden_scales(g,0,cy,2.201,.919,.574,11,46)
    crown(g,0,cy,2.774,.63,True)
    for s in (-1,1):
        side=Joinery()
        covered_walk(side,2.77,7)
        place(g,side,s*1.68,-.014,0,s*pi/2)
        front=Joinery()
        covered_walk(front,.68,2)
        place(g,front,s*1.337,-1.426,0)
    porch(g)
