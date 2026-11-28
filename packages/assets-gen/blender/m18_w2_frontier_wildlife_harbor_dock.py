"""Treadwheel wharf, net loft and open-front shipwright's warehouse."""
from math import cos, pi, sin, tau

from building_craft import Joinery, pennant
from royal_masonry import place, spun
from m18_w2_frontier_wildlife_harbor_craft import (
    PLANKS, SLATES, STONES, cargo, cask, cord, dressed_front, iron_eye, lantern,
)


def quay(g):
    x,y,w,d = 0,.45,2.61,1.74
    g.box(x,y,0,w-.021,d-.021,.36,'wetsill')
    for side,(cx,cy,length,angle) in enumerate(((x,y-d/2,w,0),(x+w/2,y,d,pi/2),
                                                (x,y+d/2,w,pi),(x-w/2,y,d,-pi/2))):
        f=Joinery()
        for row in range(4):
            count=round(length/(.175 if row<3 else .215))
            cuts=[0]+[(i+.5*(row%2))/count for i in range(count) if 0<(i+.5*(row%2))/count<1]+[1]
            for j,(a,b) in enumerate(zip(cuts,cuts[1:])):
                ink=(('wrack','wetsill','saltrock') if row==0 else
                     ('saltrock','tide','seaash') if row==1 else STONES)
                dressed_front(f,((a+b)*.5-.5)*length,-.015,row*.09+.002,
                              (b-a)*length-.004,.087,.045,ink[(row+3*j+side)%len(ink)])
        place(g,f,cx,cy,0,angle)
    for j in range(22):
        yy=y-d/2+(j+.5)*d/22
        split=(-.69,.38,-.21,.82)[j%4]
        for k,(a,b) in enumerate(((-w/2,split-.003),(split+.003,w/2))):
            g.box((a+b)/2,yy,.348,b-a,d/22-.003,.034,PLANKS[(j+k*2)%5])
    for x in (-1.10,-.31,.47,1.13):
        g.bevel_box(x,-.434,.17,.062,.023,.082,'sootmetal',.007)
        iron_eye(g,x,-.457,.161,.035,.0068,'sootmetal',True,18)


def bollard(g,x,y,top,deck):
    spun(g,x,y,[(.001,.051),(.080,.058),(.19,.052),(deck,.047),(top-.030,.047),
                (top-.008,.052),(top,.045)],12,['wrack','wetbeam','wood','fir','sawn','elm'])
    for i in range(3):
        g.pillar(x,y,deck+.012+i*.010,.050,.051,.0085,'hemp',14)


def jetty(g,x,front,back,width):
    length=back-front
    floor=.356
    for s in (-1,1):
        g.box(x+s*(width/2-.039),(front+back)/2,.255,.066,length,.085,'wetbeam')
    n=round(length/.079)
    for j in range(n):
        yy=front+length*(j+.5)/n
        g.bevel_box(x,yy,.331,width*(1+.014*sin(j*1.7)),length/n-.003,.035,PLANKS[(j*3)%5],.003)
    posts=round(length/.42)+1
    for s in (-1,1):
        px=x+s*(width*.5-.021)
        ys=[front+.031+i*(length-.062)/(posts-1) for i in range(posts)]
        for yy in ys:
            bollard(g,px,yy,floor+.143,floor)
        for a,b in zip(ys,ys[1:]):
            cord(g,[(px,a+(b-a)*i/8,floor+.099-.046*sin(pi*i/8))
                    for i in range(9)],.011,'hemp')
            g.stick((px,a,.14),(px,b,.26),.044,'wetbeam')


def open_roof(g,x,y,z,w,d,h,cols,rows):
    for s in (-1,1):
        def point(u,v,t):
            return x+s*w*.5*u, y+(v-.5)*d,z+h*(1-u)+t
        p=[point(u,v,0) for u,v in ((0,0),(0,1),(1,1),(1,0))]
        g.rings([p,[(xx,yy,zz-.033) for xx,yy,zz in p]],'wetbeam')
        for row in range(rows):
            cuts=[0]+[v for j in range(cols) if 0 < (v:=(j+.5*(row%2))/cols)<1]+[1]
            for j,(a,b) in enumerate(zip(cuts,cuts[1:])):
                u0,u1=row/rows,(row+1)/rows
                tip=.012+.003*((j+row)%4)
                p=[point(u,v,lift) for u,v,lift in ((u0,a+.001,.004),(u0,b-.001,.004),
                   (u1,b-.001,tip),(u1+.006,b-(b-a)*.13,tip),(u1+.004,a+(b-a)*.08,tip),(u1,a+.001,tip))]
                g.rings([[(xx,yy,zz-.007) for xx,yy,zz in p],p],SLATES[(j*7+row*3)%5])
        for v in (0,1):
            g.stick(point(0,v,.007),point(1,v,.008),.037,'fir')
    for j in range(cols):
        a,b=y-d/2+d*j/cols,y-d/2+d*(j+1)/cols
        g.stick((x,a,z+h+.020),(x,b-.002,z+h+.020),.058,'slatelichen',n=6)


def loft(g):
    x,y=-.60,.62
    z,top=.382,1.045
    w,d=1.16,1.24
    front,back=y-d/2,y+d/2
    for s in (-1,1):
        xx=x+s*w/2
        g.box(xx,y,z,.040,d,top-z,'limewash')
        for j in range(4):
            yy=front+d*j/3
            g.box(xx,yy,z,.077,.071,.69,'wood')
            if j<3:
                g.stick((xx,yy,z+.061),(xx,yy+d/3,top-.028),.043,'fir')
        for hh in (z+.051,top-.053):
            g.box(xx,y,hh,.078,d+.043,.046,'fir')
    g.box(x,back,z,w,.048,top-z,'limewash')
    for yy in (front,back):
        g.front([(x-w/2,top-.01),(x+w/2,top-.01),(x,top+.415)],yy-.023,.045,'limewash')
        for i in range(-2,3):
            xx=x+i*.174
            g.box(xx,yy-.024,top,.032,.045,.406*(1-abs(i*.174)/(w*.5)),'fir')
        g.box(x,yy,top-.049,w+.074,.079,.070,'wetbeam')
        for s in (-1,1):
            g.stick((x+s*(w*.5-.012),yy,top-.008),(x,yy,top+.399),.048,'fir')
    g.bevel_box(x,front-.043,top+.004,.244,.036,.263,'wetbeam',.008)
    for j in range(5):
        g.box(x+(j-2)*.041,front-.065,top+.019,.039,.018,.232,PLANKS[j])
    g.box(x,front-.083,top+.047,.218,.02,.020,'sootmetal')
    for s in (-1,1):
        g.stick((x+s*.563,front,z+.479),(x+s*.423,front,top-.035),.075,'fir')
        lantern(g,x+s*.504,front-.075,top-.012,.93)
    open_roof(g,x,y,top+.012,w+.17,d+.16,.460,16,9)
    for s in (-1,1):
        g.box(x+s*.38,y,top-.026,.044,d,.049,'wetbeam')
    # An open, lower returnshed joins the warehouse crosswise. Its interior stays visible.
    wing=Joinery()
    for xx in (-.295,.295):
        for yy in (-.34,0,.34):
            wing.box(xx,yy,z,.059,.064,.53,'fir')
        wing.box(xx,0,.873,.065,.75,.064,'wetbeam')
    open_roof(wing,0,0,.926,.76,.87,.233,11,7)
    place(g,wing,.245,.74,0,pi/2)
    for j in range(4):
        g.bevel_box(-.83+(j%2)*.085,.99+(j//2)*.08,1.30,.083,.078,.21,'saltrock',.004)
    g.bevel_box(-.787,.03+1,1.495,.191,.176,.039,'marl',.008)
    g.box(-.787,1.03,1.532,.114,.090,.002,'dusk')
    pennant(g,x,front+.029,1.49,.188,.225)


def treadwheel(g,x,y,z):
    r=.365
    for a in range(24):
        u,v=tau*a/24,tau*(a+1)/24
        def p(t,rr,dy): return x+rr*cos(t),y+dy,z+rr*sin(t)
        for dy in (-.093,.093):
            q=[p(t,rr,dy-.021) for t,rr in ((u,r-.044),(v,r-.044),(v,r),(u,r))]
            g.rings([q,[(xx,yy+.042,zz) for xx,yy,zz in q]],PLANKS[a%5])
            if a%3==0:
                g.stick(p(u,.041,dy),p(u,r-.030,dy),.045,'fir')
                g.stick(p(u,r-.025,dy-.03),p(u,r-.025,dy+.03),.019,'sootmetal',n=8)
        g.stick(p(u,r-.020,-.094),p(u,r-.020,.094),.033,'sawn')
    g.stick((x,y-.151,z),(x,y+.19,z),.145,'wetbeam',n=16)
    for dy in (-.12,.119):
        g.stick((x,y+dy-.014,z),(x,y+dy+.014,z),.169,'hammered',n=18)


def crane(g):
    x,y=.78,.42
    for sy in (-1,1):
        yy=y+sy*.255
        g.bevel_box(x,yy,.385,.71,.107,.074,'wood',.009)
        for sx in (-1,1):
            g.stick((x+sx*.267,yy,.45),(x+sx*.061,yy,1.399),.076,'fir',.057)
            for tz in (.53,.98):
                xx=x+sx*(.267-(tz-.45)*.217)
                g.stick((xx,yy-.055,tz),(xx,yy+.055,tz),.020,'hammered',n=8)
        g.box(x,yy,.852,.49,.078,.064,'fir')
        g.stick((x-.214,yy,.49),(x+.142,yy,1.086),.051,'elm')
    g.stick((x,y-.299,1.403),(x,y+.299,1.403),.155,'wood',n=8)
    wheel=Joinery()
    treadwheel(wheel,0,0,0)
    place(g,wheel,x-.024,y-.262,.889,.25)
    tip=(1.395,.695,1.941)
    for dy in (-.043,.043):
        g.stick((x-.139,y+dy,.899),(tip[0],tip[1]+dy,tip[2]),.099,'elm',.059)
        g.stick((x-.020,y+dy,1.422),(tip[0],tip[1]+dy,tip[2]),.069,'fir',.042)
        cord(g,[(x-.024,y+dy,.903),(x+.011,y+dy,1.462),(tip[0],tip[1]+dy,tip[2]+.034)],.013)
    g.stick((tip[0],tip[1]-.078,tip[2]),(tip[0],tip[1]+.078,tip[2]),.103,'hammered',n=16)
    cord(g,[tip,(tip[0],tip[1],1.384)],.013)
    cargo(g,tip[0],tip[1],1.114,.195,.173,.124)
    for sx in (-1,1):
        for sy in (-1,1):
            cord(g,[(tip[0]+sx*.094,tip[1]+sy*.082,1.122),(tip[0]+sx*.094,tip[1]+sy*.082,1.237),
                    (tip[0],tip[1],1.385)],.009)


def net_frame(g):
    y=.208
    for x in (.02,.449):
        g.stick((x,y,.384),(x,y,.856),.026,'fir',n=8)
    g.stick((-.011,y,.824),(.482,y,.824),.030,'elm',n=8)
    def knot(u,v):
        return (.028+.411*u+.011*sin(pi*v), y-.037*sin(pi*u)*v,
                .823-.046*sin(pi*u)-v*(.263+.084*sin(pi*u)))
    for i in range(11):
        for j in range(7):
            for a,b in (((i/11,j/7),((i+1)/11,(j+1)/7)),(((i+1)/11,j/7),(i/11,(j+1)/7))):
                g.stick(knot(*a),knot(*b),.0056,'hemp' if i%3 else 'darkhemp',n=5)
    cord(g,[knot(i/15,1) for i in range(16)],.011,'darkhemp')


def dock(g):
    quay(g)
    jetty(g,-.857,-1.435,-.399,.455)
    jetty(g,1.104,-1.372,-.399,.387)
    loft(g)
    crane(g)
    net_frame(g)
    for x,y,r,h in ((-.91,.115,.107,.22),(-.673,.128,.119,.248),(-.428,.122,.100,.223),
                    (-.793,.155,.111,.217),(-.182,-.084,.105,.222),(.006,-.112,.089,.190),
                    (.643,1.108,.101,.211),(.868,1.075,.106,.231)):
        cask(g,x,y,.382+(.224 if y==.155 else 0),r,h)
    for x,y,w in ((-1.16,-.212,.140),(-.990,-.197,.143),(-1.144,-.201,.120),(.354,1.108,.151)):
        cargo(g,x,y,.382+(.123 if w==.120 else 0),w,w*.87,w*.8)
    for x,y in ((-.63,-.268),(.725,-.236),(1.173,.81)):
        cord(g,[(x+(.025+.066*j/96)*cos(tau*j/24),y+(.025+.066*j/96)*sin(tau*j/24),
                 .389+.002*j/24) for j in range(97)],.012)
