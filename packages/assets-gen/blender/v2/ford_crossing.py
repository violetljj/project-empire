"""Two cutwater piers, three unequal spans and a small trade in wool & herbs."""
from math import sin, cos, pi
from random import Random
from ford_spur_wood import banner
from ford_river_kit import awning, cask, sheaf
from ford_botany import card


def rise(x):
    return .024+.69*cos(x*pi/8.4)


def crossing(k):
    for i in range(36):
        a,b=(i-18)*8.4/36,(i-17)*8.4/36
        for s in (-1,1):
            u,v=s*.718,s*.02*sin(17*i)
            mat='stone' if (i+s)%4==1 else 'chalk'
            points=[(a,u,rise(a)),(b,u,rise(b)),(b,v,rise(b)),(a,v,rise(a))]
            k.extrude(points if s>0 else points[::-1],(0,0,-.167),mat)
            k.beam((a,u,rise(a)+.059),(b,u,rise(b)+.059),.173,.14,'stone')
            k.beam((a,u,rise(a)+.153),(b,u,rise(b)+.153),.198,.074,'chalk')
    for x in (-4.026,-1.426,1.426,4.026):
        for s in (-1,1):
            k.box((x,.684*s,rise(x)+.207),(.249,.241,.453),'stone')
            k.box((x,.684*s,rise(x)+.446),(.306,.284,.062),'chalk')
            if abs(x)<3:
                k.box((x,.685*s,-.287),(.395,.482,.918),'stone')
                k.box((x,.722*s,.187),(.434,.477,.134),'chalk')
    for x,r,shoulder in [(-2.704,1.127,.629),(0,1.216,.811),(2.704,1.127,.629)]:
        def ring(t,y,w=0):
            u=x+(r+w)*cos(t)
            return u,y,rise(u)-.16-shoulder+(shoulder+w-.041)*sin(t)
        for i in range(13):
            a,b=i*pi/13,(i+1)*pi/13
            u,v=ring(a,.688),ring(b,.688)
            k.extrude([v,u,(u[0],.688,rise(u[0])-.135),(v[0],.688,rise(v[0])-.135)],
                      (0,-1.376,0),'stone')
            for s in (-1,1):
                y=s*.684
                pts=[ring(a+.004,y,.162),ring(b-.004,y,.162),ring(b-.004,y,-.025),ring(a+.004,y,-.025)]
                k.extrude(pts if s<0 else pts[::-1],(0,s*(.149 if i==6 else .102),0),
                          'stone' if i%3==1 else 'chalk')
    for x,w in [(-4.009,.393),(-1.426,.372),(1.426,.372),(4.009,.393)]:
        k.box((x,0,-.926+(rise(x)+.807)*.5),(w,1.418,rise(x)+.807),'stone')
    for x in (-1.426,1.426):
        y=-.917
        k.beam((x,y,.224),(x,y,1.727),.059,.059,'oak')
        k.box((x,y,1.746),(.081,.081,.111),'gold')
        banner(k,x,y-.054,1.644,.372,.666)


def wares(k,elm):
    awning(k,0,0,0,1.774,.875,'jade' if elm else 'madder')
    k.box((0,0,.422),(1.523,.61,.081),'cut')
    for s in (-1,1):
        k.box((.612*s,0,.199),(.079,.48,.397),'oak')
    for i in range(4):
        x=.367*(i-1.5)
        k.box((x,-.02,.505),(.351,.46,.109),'oak')
        if elm:
            card(k,(x,0,.502),.385,.481,.13,6+i%2)
        else:
            for j in range(2):
                sheaf(k,x,-.108+.214*j,.552,.531,'linen' if (i+j)%3 else 'reed')
    cask(k,-1.136,.014,.004,.907)
    cask(k,-.966,-.29,.003,.706,'cut')


def mill_house(k):
    from ford_river_kit import lathe,roof
    lathe(k,0,0,0,[(.922,.0),(.85,.461),(.894,.516),(.777,.603),
                   (.627,2.0),(.661,2.026),(.661,2.164),(.562,2.65)],
          ('stone','chalk','stone','plaster','cut','oak','oak'),12)
    roof(k,0,0,3.312,.92,.852,.746,'slate',sections=4,courses=4)
    for i in range(12):
        a=i*pi/6
        k.beam((.81*cos(a),.81*sin(a),.539),(.627*cos(a),.627*sin(a),2.027),.071,.071,'oak')
    k.box((0,-.819,.47),(.491,.235,.957),'oak')
    k.box((0,-.937,.5),(.375,.047,.832),'tar')
    for i in range(4):
        k.box((-.145+.099*i,-.971,.5),(.075,.034,.79),'oak' if i%3 else 'cut')
    k.beam((0,-1.38,2.32),(0,-.563,2.32),.181,.172,'oak',True)
    for s in (-1,1):
        k.beam((s*.492,-.491,1.597),(0,-1.06,2.32),.092,.095,'cut')
        sheaf(k,s*.612,-.67,0,1.09,'reed')


def sails(k):
    # Opposed pairs leave the geometric pivot exactly on the axle.
    for i in range(4):
        t=i*pi/2+.269
        def p(r,d,y=0):
            return cos(t)*r-sin(t)*d,y,sin(t)*r+cos(t)*d
        k.beam(p(.071,0),p(1.782,0),.062,.067,'oak')
        for j in range(6):
            a=.434+.212*j
            k.beam(p(a,-.067),p(a,.463,.066),.039,.033,'cut')
            for u,v in ((.029,.235),(.235,.454)):
                panel=[p(a,u,.114*u),p(a+.209,u,.114*u),p(a+.209,v,.114*v),p(a,v,.114*v)]
                k.panel(panel,'linen' if j%4 else 'reed')
                k.panel(panel[::-1],'linen')
        k.beam(p(1.703,-.067),p(1.703,.463,.066),.043,.044,'oak')
        k.beam(p(.427,.461,.066),p(1.703,.461,.066),.045,.049,'cut')
    k.beam((0,-.171,0),(0,.171,0),.292,.284,'gold',True)


def meadow(k):
    rng=Random(437)
    for i in range(86):
        x,y=rng.uniform(-2.61,2.61),rng.uniform(-.73,.73)
        h=rng.uniform(.092,.232)
        for j in (0,1):
            card(k,(x,y,-.037),h*1.86,h,j*1.26-.53,7 if i%7==1 else 4,.041,rng.uniform(.63,.95))
    for i in range(9):
        x,y=rng.uniform(-2.38,2.23),rng.uniform(-.67,.56)
        r=rng.uniform(.062,.178)
        top=(x+.021,y+.013,r*.63)
        def p(j):
            return x+1.43*r*cos(j*pi/3),y+r*sin(j*pi/3),-.033
        for j in range(6):
            k.panel([p(j),p(j+1),top],'stone' if j%3 else 'chalk')
