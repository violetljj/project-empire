"""House of the Eight Winds: staggered dougong, bell strings, glazed roofs."""
from math import cos, sin, pi, tau
from gauge import fillet, lathe, point, board, jewel


def bells(k,x,y,z,s):
    def section(d,r,m):
        return z+d*s,r*s,m
    lathe(k,x,y,[section(d,r,m) for d,r,m in [
        (-.417,.014,'bronze'),(-.391,.039,'gold'),(-.353,.012,'gold'),
        (-.297,.009,'tar'),(-.294,.117,'gold'),(-.272,.117,'gold'),(-.231,.088,'bronze'),
        (-.145,.067,'bronze'),(-.113,.031,'gold'),(.02,.014,'tar')]],10)


def bracket(k, frame, w):
    for h, length, lift, mat in [(0,.18,.027,'gold'),(.064,.36,.124,'cinnabar'),
                                 (.131,.281,.244,'jade'),(.184,.503,.291,'cinnabar')]:
        board(k,frame,0,h*w,lift*w,length*w,.063*w,(.166+h)*w,mat)
    for s in (-1,1):
        k.beam(frame(0,0,.143*w),frame(.194*s*w,.194*w,.419*w),.069*w,.052*w,'cut')
        board(k,frame,s*w*.208,.216*w,.367*w,.094*w,.093*w,.217*w,'gold')


def lantern(k):
    cy=.739
    for i in range(8):
        a=i*pi/4
        b=a+pi/8
        f=point((1.282*cos(b),cy+1.282*sin(b),5.691),(cos(b),sin(b)))
        for q in (-1,1):
            board(k,f,q*.118,.221,.029,.021,.458,.033,'cinnabar')
            for z in (.061,.338):
                board(k,f,q*.274,z,.023,.356,.02,.04,'cut')
        bracket(k,point((1.498*cos(a),cy+1.498*sin(a),6.152),(cos(a),sin(a))),.96)
        bells(k,2.115*cos(a),cy+2.115*sin(a),6.913,1.12)
        # Eight tile fans, divided on precisely the underlying roof's breaks.
        def corner(u,t):
            r=.113+2.039*t
            h=6.586+1.023*(1.-t)**1.84+.391*t*t*abs(2*u-1)**3
            return r*((1-u)*cos(a)+u*cos(a+pi/4)),cy+r*((1-u)*sin(a)+u*sin(a+pi/4)),h
        def ridge(u,t):
            ls=[0.,.258,.50,.742,1.]
            left,right=next((l,r) for l,r in zip(ls,ls[1:]) if l<=u<=r)
            q=(u-left)/(right-left)
            x,y,z=(c+q*(d-c) for c,d in zip(corner(left,t),corner(right,t)))
            return x,y,z+.007
        for s in range(1,12):
            path=[ridge(s/12,t) for t in (.36,.688,1.)]
            fillet(k,path,.024,'jade' if s%3 else 'copper',5)
            x,y,z=path[-1]
            k.drum((x,y,z-.039),.023,.026,.053,6,'gold')
        x,y,z=corner(0,1)
        # Five-clawed ceramic dragons rise against the sky at the hips.
        def p(d,h):
            return (x+cos(a)*d,y+sin(a)*d,z+h)
        for j in range(3):
            k.drum(p(-.216*j,-.079-.056*j),.078-.014*j,.043,.154,6,'copper')
        fillet(k,[p(-.264,-.089),p(-.071,.013),p(.054,.211),p(.149,.181)],.052,'gold')
        fillet(k,[p(.04,.161),p(-.046,.28),p(-.133,.291)],.023,'gold')
    for i in range(24):
        a=tau*i/24
        fillet(k,[(r*cos(a),cy+r*sin(a),z) for r,z in [(.245,7.49),(.324,7.671),(.24,7.727)]],.019,'gold')


def wing(k,z,width,depth,rise,curl,hip,colour):
    cy=.739
    half,deep=width/2,depth/2
    top=half-depth*hip
    for j in range(4):
        count=36 if j%2==0 else 24
        def p(s,t):
            u,v=((s,-1),(1,s),(-s,1),(-1,-s))[j]
            a=top+(half-top)*t
            h=z+rise*((1-t)**1.68+.066*(1-t)*u**4)+curl*abs(s)**3*t*t
            return a*u,cy+deep*t*v,h
        def lift(s,t):
            # Contact the facets of the kit rather than the smooth generating arc.
            n=6 if j%2==0 else 2
            l=min(n-1,int((s+1)*n/2))*2/n-1
            r=l+2/n
            q=(s-l)/(r-l)
            x,y,h=(a+(b-a)*q for a,b in zip(p(l,t),p(r,t)))
            return x,y,h+.017
        for n in range(1,count):
            s=n*2/count-1
            path=[lift(s,t) for t in (.3,.67,1.)]
            fillet(k,path,.031,'copper' if n%5==0 else colour,5)
            x,y,h=path[-1]
            normal=[(0,-1),(1,0),(0,1),(-1,0)][j]
            frame=point((x,y,h),normal)
            jewel(k,frame,0,-.036,.018,.049,.048,'gold' if n%3==0 else 'cinnabar',7)
            k.beam(lift(s,.67),(x,y,h-.116),.052,.074,'cinnabar')
        x,y,h=p(-1,1.)
        bells(k,x*.981,cy+.976*(y-cy),h-.035,1.27)
        k.beam((x*.828,cy+.828*(y-cy),h-.146),(x,y,h+.114),.107,.104,'gold')
        lathe(k,x,y,[(h+.011,.074,'copper'),(h+.152,.084,'gold'),(h+.203,.028,'gold'),
                     (h+.275,.012,'copper')],8)


def carve(k):
    lantern(k)
    wing(k,3.151,6.541,5.025,.926,.41,.283,'slate')
    wing(k,4.886,5.524,4.539,.793,.392,.329,'moss_tile')
    for s in (-1,1):
        for x in (-2.57,-1.526,-.615,.615,1.526,2.57):
            bracket(k,point((x,.739+s*1.958,2.572),(0,s)),1.22)
        for y in (-.236,.709,1.681):
            bracket(k,point((2.651*s,y,2.542),(s,0)),1.16)
        for x in (-1.779,-.913,0,.913,1.779):
            f=point((x,.739+s*1.618,3.932),(0,s))
            for j in (-1,1):
                board(k,f,j*.171,.208,0,.026,.437,.029,'cinnabar')
                board(k,f,0,.24+j*.134,.009,.555,.024,.027,'cinnabar')
            bracket(k,point((x,.739+s*1.758,4.444),(0,s)),1.03)
        for x in (-.577,.577):
            bracket(k,point((s*2.437+x,-3.097,1.562),(0,-1)),.69)
        for j in range(16):
            y=-1.357+j*.278
            lathe(k,s*3.126,y,[(1.217,.051,'chalk'),(1.27,.042,'chalk'),
                               (1.393,.025,'plaster'),(1.466,.04,'chalk')],6)
