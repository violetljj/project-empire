"""Windbound steppe cairn, painted felt ger and the two small animals in its paddock."""
from math import cos, pi, sin, sqrt, tau
from random import Random
from building_craft import Joinery
from royal_masonry import clipped, place, spun
from m18_w2_civ_landmarks_east_surfaces import cord, oval, skin, streamer


def slab(g,x,y,z,w,d,h,yaw,rng,mat,n=9):
    # One outline per stone; matching rings preserve natural fracture faces and flat cleavage.
    perimeter=[]
    for i in range(n):
        a=(i+rng.uniform(-.18,.18))*tau/n
        dx,dy=w*cos(a)*rng.uniform(.87,1.08), d*sin(a)*rng.uniform(.87,1.08)
        perimeter.append((dx*cos(yaw)-dy*sin(yaw),dx*sin(yaw)+dy*cos(yaw),rng.uniform(-.10,.10)*h))
    tx,ty=rng.uniform(-.17,.17)*w,rng.uniform(-.17,.17)*d
    g.rings([[(x+dx*scale+tx*t,y+dy*scale+ty*t,z+h*t+dz) for dx,dy,dz in perimeter]
             for scale,t in ((.64,0),(1,.27),(.90,.78),(.61,1.))],mat)


def cairn(g,cx,cy):
    rng=Random(8047)
    hues=('hornStone','lichenGranite','hornStone','slateShard','sandLichen','hornStone','lichenGranite')
    for row in range(13):
        r=.362*(1-row/15.3); z=.027+.070*row
        n=round(5+25*r/.362)
        if row<2: n+=3
        for i in range(n):
            a=tau*(i+rng.uniform(-.14,.14))/n+.51*row; rr=r*rng.uniform(.92,1.03)
            slab(g,cx+rr*cos(a),cy+rr*.90*sin(a),z+rng.uniform(-.012,.008),
                 max(.045,pi*r/n*1.43),.064+.030*(1-row/13),rng.uniform(.067,.110),
                 a+pi/2+rng.uniform(-.25,.25),rng,rng.choice(hues))
        if row in (0,4,7,10,12):
            slab(g,cx,cy,z+.022,max(.073,r),max(.062,.9*r),.08,.2*row,rng,'slateShard',13)
    for j in range(3):
        target=.260+j*.235
        rows=[]
        for v in range(5):
            points=[]
            for k in range(73):
                a=tau*k/72; h=target+.040*sin(a+.5*j)+v*.013
                r=.452-h*.349+.006*cos(v*pi/2)+.005*sin(4*a)
                points.append((cx+r*cos(a),cy+r*.91*sin(a),h))
            rows.append(points)
        # Split the circular sheet into quadrants to keep outward-facing cloth normals.
        for q in range(4):
            a=(q+.5)*pi/2
            skin(g,[row[q*18:q*18+19] for row in rows],'team',(cos(a),sin(a),0))
        for k in range(3):
            r=.452-target*.349
            streamer(g,(cx+r*.75,cy-r*.60,target+.03),(cx+r*.95,cy-r*.49,target+.03),
                     .104+.03*k,'skySilk',j+k)
    # Two tapered, antler-like forks retain bark and end-grain at their tips.
    cord(g,[(cx,cy,.80),(cx-.014,cy,.969),(cx+.010,cy,1.16),(cx-.006,cy+.008,1.37)],.029,'roughPole',9)
    for s in (-1,1):
        path=[(cx,cy,1.12),(cx+s*.075,cy+.012,1.23),(cx+s*.104,cy+.018,1.35),
              (cx+s*.095,cy+.004,1.429-.029*(s>0))]
        for j in range(len(path)-1): g.stick(path[j],path[j+1],.041-j*.008,'roughPole',.034-j*.008,n=8)
    for j in range(5):
        spun(g,cx,cy,[(1.101+.012*j,.039),(1.113+.012*j,.042)],13,['skySilk'])


def ger(g,x,y):
    r=.371; n=48; floor=.025
    rings=[(.030,r*.90),(.052,r),(.096,r*1.01),(.415,r*.995),(.451,r*.98),
           (.477,r*.94),(.524,r*.75),(.590,r*.48),(.636,r*.245)]
    def section(z,radius):
        return [(x+radius*(1+.008*cos(12*a))*cos(a),y+radius*(1+.008*cos(12*a))*sin(a),z)
                for a in (tau*j/n for j in range(n))]
    g.rings([section(z,rad) for z,rad in rings],['warmFelt']*(1+len(rings[:-1])*n+1))
    # Cap and smoke crown are open: radial roof poles meet a narrow wooden compression ring.
    for j in range(16):
        a=tau*j/16+.1
        cord(g,[(x+(rad+.005)*cos(a),y+(rad+.005)*sin(a),z+.003) for z,rad in rings[4:]],.0048,'horseRope',5)
        if j%2==0:
            cord(g,[(x+.094*cos(a),y+.094*sin(a),.636),(x+.064*cos(a),y+.064*sin(a),.666),
                    (x+.025*cos(a),y+.025*sin(a),.680)],.006,'roughPole',6)
    spun(g,x,y,[(.635,.093),(.646,.098),(.652,.093),(.653,.078)],32,['roughPole','horseRope','roughPole'])
    g.pillar(x,y,.632,.077,.077,.004,'doorShadow',32)
    for z,width,tag in ((.068,.010,'horseRope'),(.330,.061,'skySilk'),(.398,.009,'horseRope'),(.447,.012,'horseRope')):
        spun(g,x,y,[(z,r*1.016),(z+width,r*1.014)],n,[tag])
    # Continuous woven meander, relief embroidery following the round side rather than flat decals.
    for j in range(24):
        if j in (16,17,18,19): continue
        path=[(x+(r+.010)*cos(a),y+(r+.010)*sin(a),.336+v*.043)
              for u,v in ((0,0),(.20,0),(.20,1),(.83,1),(.83,.34),(.52,.34))
              for a in [(j+u)*tau/24]]
        cord(g,path,.0054,'warmFelt',5)
    front=y-r-.016
    for k in range(2):
        xx=x+(k-.5)*.1
        g.bevel_box(xx,front,.034,.100,.038,.29,'redBeam',.008)
        for i in range(2):
            zz=.068+i*.118
            for s in (-1,1):
                g.stick((xx+s*.028,front-.022,zz+.038),(xx,front-.022,zz+.072),.008,'oldGold',n=5)
                g.stick((xx+s*.028,front-.022,zz+.038),(xx,front-.022,zz+.007),.008,'oldGold',n=5)
    for s in (-1,1):
        g.box(x+s*.107,front,.027,.021,.056,.306,'roughPole')
    clipped(g,x,front,.325,.244,.071,.026,'roughPole',.004)


def sheep(g,x,y,heading,head_down):
    p=Joinery()
    oval(p,(0,0,.155),(.087,.152,.096),'woolCream',16,11)
    rng=Random(320)
    # Relief locks follow the outside of the body; the face and legs remain smooth.
    for j in range(8):
        a=tau*j/8
        for k in range(3):
            yy=(k-1)*.065; scale=sqrt(1-(yy/.17)**2)
            oval(p,(.080*scale*cos(a),yy,.156+.083*scale*sin(a)),(.024,.039,.029),
                 'woolIvory' if rng.random()<.35 else 'woolCream',7,4)
    for s in (-1,1):
        for t in (-1,1):
            p.stick((s*.048,t*.094,.117),(s*.052,t*.10,.042),.023,'woolCream',.018,n=7)
            p.stick((s*.052,t*.10,.045),(s*.052,t*.106,.014),.018,'hoof',.019,n=6)
    h=.132 if head_down else .209
    oval(p,(0,-.146,h),(.044,.056,.051),'woolIvory',12,7)
    oval(p,(0,-.177,h-.022),(.031,.044,.031),'hornStone',9,6)
    for s in (-1,1):
        oval(p,(s*.045,-.149,h+.02),(.031,.014,.013),'hornStone',9,5,s*.28)
        oval(p,(s*.033,-.171,h+.011),(.009,.008,.008),'doorShadow',8,5)
    place(g,p,x,y,.013,heading)


def ovoo_pasture(g):
    rng=Random(105)
    ground=[(cos(tau*j/46)*(.94+.014*sin(j*3)),sin(tau*j/46)*(.94+.015*cos(j*2))) for j in range(46)]
    g.rings([[(x*.97,y*.97,0) for x,y in ground],[(x,y,.014+.004*sin(i)) for i,(x,y) in enumerate(ground)],
             [(x*.91,y*.91,.030+.008*cos(i*2)) for i,(x,y) in enumerate(ground)]],'pastureDust')
    cx,cy=-.277,.104
    cairn(g,cx,cy)
    ger(g,.445,.221)
    sheep(g,.185,-.322,1.91,False)
    sheep(g,.457,-.357,-.62,True)
    # Rough stock fence with a single gate gap and mortised, staggered rails.
    posts=[(-.80,.18),(-.81,-.15),(-.72,-.43),(-.52,-.64),(-.22,-.77),
           (.04,-.78),(.25,-.75),(.49,-.66),(.70,-.49),(.825,-.24),(.85,.02)]
    for j,(x,y) in enumerate(posts):
        tip=(x+.012*sin(j),y+.010*cos(j),.233+.016*cos(2*j))
        g.stick((x,y,.014),tip,.036,'roughPole',.032,n=8)
        for h in (.112,.178):
            spun(g,x,y,[(h,.022),(h+.014,.023)],8,['horseRope'])
        if j and j!=6:
            ox,oy=posts[j-1]
            for k in range(3):
                z=.066+k*.058
                g.stick((ox,oy,z+.009*sin(j)),(x,y,z+.011*cos(j+k)),.030,'logCut',.026,n=7)
    for j,(x,y,h) in enumerate(((-.827,.205,.54),(.816,.352,.62),(.49,-.66,.467))):
        g.stick((x,y,.018),(x,y,h),.033,'roughPole',.024,n=8)
        def sag(t):
            return (cx+(x-cx)*t,cy+(y-cy)*t+.032*sin(t*pi),1.177+(h-1.177)*t-.16*sin(t*pi))
        cord(g,[sag(i/16) for i in range(17)],.0045,'horseRope',6)
        n=8 if j==2 else 9
        for k in range(n):
            streamer(g,sag((k+.21)/n),sag((k+.87)/n),.067+.020*cos(k*2+j),
                     ('team','saffronSilk','warmFelt','skySilk')[(k+2*j)%4],k*.52)
        for k in range(3):
            spun(g,x,y,[(h-.057+k*.016,.022),(h-.043+k*.016,.023)],9,['skySilk'])
    for j in range(80):
        a=rng.uniform(0,tau); r=rng.uniform(.77,.92)
        slab(g,r*cos(a),r*sin(a),.016,rng.uniform(.018,.037),rng.uniform(.013,.023),
             rng.uniform(.014,.032),a,rng,'sandLichen',7)
    for j in range(60):
        a=rng.uniform(0,tau); r=rng.uniform(.61,.90); x,y=r*cos(a),r*sin(a)
        for k in range(4):
            angle=tau*k/4+a; h=rng.uniform(.027,.065)
            dx,dy=.018*cos(angle),.018*sin(angle)
            rows=[[(x-dy*.28,y+dx*.28,.022),(x+dy*.28,y-dx*.28,.022)],
                  [(x+dx*1.1-dy*.04,y+dy*1.1+dx*.04,h),(x+dx*1.1+dy*.04,y+dy*1.1-dx*.04,h)]]
            skin(g,rows,'drySedge',(dx,dy,.2))
