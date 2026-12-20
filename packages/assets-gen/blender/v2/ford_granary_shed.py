"""The original twin tithe sheds. No bridge, deck or upper road in this age."""
from math import sin, cos

from ford_granary_goods import BOTH, stock, balance


def straw(k,x):
    # Crown and eaves sag between tie frames; the hipped ends are tucked
    # back below the short ridge. Course widths taper round the corners.
    panels=19
    def point(i,v,bias=0):
        u=i/panels*2-1
        h=abs(v)
        droop=.048*sin(x+9*u)+.032*cos(u*13)+.085*u*u
        rag=sin(i*8.62+x)
        z=2.237-.898*h**.84+droop+h**3*rag*.067
        return x+(2.346+.767*h)*u,v*(1.419+.065*rag),z+bias

    for i in range(panels):
        for s in BOTH:
            a,b=(i,i+1) if s>0 else (i+1,i)
            for j in range(4):
                p=s*j/4
                q=s*(j+1)/4
                k.panel([point(a,p),point(b,p),point(b,q,.041),point(a,q,.041)],'reed')
                k.panel([point(a,q,.041),point(b,q,.041),point(b,q,-.012),point(a,q,-.012)],'cut')
            k.panel([point(b,0,-.069),point(a,0,-.069),
                     point(a,s,-.153),point(b,s,-.153)],'oak')
            k.panel([point(a,s),point(b,s),point(b,s,-.157),point(a,s,-.157)],'reed')
            # Wind-combed straw at the exposed front edge.
            if s<0:
                p,q=point(i,-1),point(i+1,-1)
                def end(u,dz):
                    return tuple(v+(w-v)*u+t for v,w,t in zip(p,q,(0,-.018,dz),strict=True))
                for r in range(4):
                    depth=.147+.086*abs(cos(14.81*i+7*r))
                    k.panel([end(r/4,.015),end((r+.34)/4,-depth),
                             end((r+.95)/4,-depth*.876),end((r+1)/4,.015)],
                            'reed' if (r+i)%5 else 'cut')
        k.beam(point(i,0,.037),point(i+1,0,.037),.183,.105,'cut' if i%4==0 else 'reed')
    for i in (0,panels):
        s=1 if i else -1
        for j in range(4):
            p=j/4
            q=(j+1)/4
            quad=[point(i,q,.028),point(i,-q,.028),point(i,-p,.005),point(i,p,.005)]
            if not j:
                quad.pop()
            k.panel(quad if s<0 else quad[::-1],'reed')
            low,high=point(i,q,.03),point(i,-q,.03)
            k.beam(low,high,.043,.037,'cut')
            for t in BOTH:
                k.beam(point(i,t*p),point(i,t*q),.069,.063,'cut')
        k.beam(point(i,-1,-.102),point(i,1,-.102),.117,.168,'reed')


def shed(k,s):
    x=s*4.81
    k.box((x,0,.094),(5.936,2.407,.188),'stone')
    for j in range(10):
        k.box((x+.588*(j-4.5),-1.159,.178),(.578,.177,.152),'chalk' if j%3 else 'stone')
    for side in BOTH:
        for j in range(6):
            a=x+(j-2.5)*1.129
            y=side*1.032
            k.box((a,y,.216),(.204,.194,.259),'stone')
            k.beam((a,y,.293),(a+.032*cos(j),y,1.531),.11,.112,'oak')
            k.box((a,y,1.023),(.136,.126,.065),'cut')
            for b in BOTH:
                if 0<=j+b<=5:
                    k.beam((a,y,.885),(a+b*.378,y,1.359),.087,.101,'cut')
            if side==1:
                k.box((a,0,1.293),(.098,2.298,.094),'tar')
        k.box((x,side*1.036,1.361),(5.958,.129,.127),'oak')
        k.box((x+side*2.822,0,.665),(.089,2.079,.103),'oak')
        k.box((x,side*.946,.403),(5.692,.077,.086),'cut')
    for j in range(5):
        a=x+(j-2)*1.129
        stock(k,a,-.556,.203,j+(3 if s>0 else 0))
        stock(k,a+.016,.582,.203,5-j)
    a=x+.898*s
    # Ladder projects below the eaves at the side away from the weigh frame.
    for t in BOTH:
        k.beam((a+t*.226,-1.666,.02),(a+t*.226,-1.466,1.312),.055,.059,'cut')
    for n in range(7):
        k.box((a,-1.64+n*.027,.19+n*.175),(.478,.052,.041),'oak')
    straw(k,x)


def compact(k):
    for s in BOTH:
        shed(k,s)
    balance(k,2.211,-1.453)
