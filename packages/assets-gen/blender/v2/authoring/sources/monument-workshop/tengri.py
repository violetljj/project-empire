"""Felt city. Embroidered saddle-cloths follow the actual 72 folded roof panels."""
from math import sin, cos, pi, tau
from gauge import fillet, polar, lathe, point, jewel
from wonder_felt_hall import CY
from wonder_felt_court import tug


def seam(i, j):
    # Correspond exactly to the rafters cut by wonder_felt_hall.great_roof.
    r,z = [(2.071,3.042),(1.946,3.172),(1.667,3.393),(1.172,3.72),
           (.853,3.982),(.658,4.181),(.571,4.269)][j]
    a=tau*i/72
    gather=(.5-.5*cos(pi*i/2))*r*(.021+.007*cos(pi*i/4))
    swell=(.018*sin(8*a+.37)+.023*cos(4*a))*r*.5
    return polar(0,CY,r-.50*gather,z-gather+swell,a)


def cloth(k,i):
    # Interpolate within a panel; both halves of the binding turn along the ridge.
    def stitch(q,t,delta=.014):
        j=int(t)
        u=q-int(q)
        out=[]
        for a in (int(q),int(q)+1):
            start,end=seam(a,j),seam(a,j+1)
            out.append([v+(w-v)*(t-j) for v,w in zip(start,end)])
        x,y,z=[v+u*(w-v) for v,w in zip(*out)]
        return x*(1+.28*delta), CY+(y-CY)*(1+.28*delta),z+delta
    for s in (0,1,2,3):
        a=i+s
        b=a+1
        low=[2.12,1.71,1.44,1.71,2.12]
        high=[2.54,2.29,2.11,2.29,2.54]
        for y1,y2,v1,v2,m in [(.31,.31,.48,.48,'honey'),
                               (.48,.48,.84,.84,'silkroad'),
                               (.84,.84,.94,.94,'honey'),
                               (low[s],low[s+1],high[s],high[s+1],'indigo')]:
            k.panel([stitch(a,y1),stitch(b,y2),stitch(b,v2),stitch(a,v1)],m)
        fillet(k,[stitch(a,high[s],.015),stitch(b,high[s+1],.015)],.017,'gold',5)
    # A sewn lozenge between two wider couched lines. Embroidery, not team colour.
    for t,w,m,d in [(3.187,.874,'silkroad',.016),(3.187,.509,'honey',.023)]:
        k.panel([stitch(i+2+q*w,t+r*w*.683,d) for q,r in [(0,-1),(1,0),(0,1),(-1,0)]],m)
    fillet(k,[stitch(i,j,.023) for j in (.05,1.,2.,3.,4.,5.,5.87)],.023,'gold',5)
    x,y,z=seam(i,0)
    # The middle of the short tie dives into the rolled eave.
    p=(x*1.044,CY+(y-CY)*1.044,z-.172)
    fillet(k,[(x,y,z-.009),p,(p[0],p[1],z-.301)],.024,'honey')
    lathe(k,*p[:2],[(z-.463,.055,'silkroad'),(z-.354,.033,'wine'),
                     (z-.288,.053,'gold'),(z-.262,.019,'gold')],8)


def circlet(k):
    # Hollow bronze oculus, never a second roof closing the smoke vent.
    ring=[polar(0,CY,.493,4.493,tau*i/36) for i in range(37)]
    fillet(k,ring,.031,'gold',8)
    for i in range(12):
        a=tau*i/12
        x,y,z=polar(0,CY,.477,4.473,a)
        f=point((x,y,z),(sin(a),-cos(a)))
        pts=[f(u,v,d) for u,v,d in [(-.064,0,0),(-.091,.124,.066),
                                     (0,.3,.096),(.091,.124,.066),(.064,0,0)]]
        for j in range(len(pts)):
            k.sheet([pts[j-1],pts[j],f(0,.128,.116)],'gold' if j%2 else 'bronze')
        jewel(k,f,0,.128,.119,.033,.063,'turquoise')
    # Cords stretch from the vent to a suspended travel standard.
    for s in (-1,1):
        fillet(k,[(.349*s,CY,4.512),(.255*s,CY,4.762),(0,CY,5.214)],.022,'gold')
    lathe(k,0,CY,[(4.726,.071,'gold'),(5.357,.042,'tar'),(5.398,.092,'gold'),
                  (5.492,.047,'gold'),(5.599,.008,'gold')],10)
    for j in range(10):
        def tip(q,v):
            return (.03+q*1.014, CY+.072*sin(8*q)+.172*q,
                    5.357-.111*q+.047*sin(7*q)-v*(.328-.227*q))
        a,b=j/10,(j+1)/10
        for lo,hi,m in [(0,.129,'honey'),(.129,.869,'team'),(.869,1,'honey')]:
            k.sheet([tip(a,lo),tip(b,lo),tip(b,hi),tip(a,hi)],m)


def carve(k):
    start=len(k.verts)
    for i in range(0,72,4):
        cloth(k,i)
    circlet(k)
    tug(k,-1.511,1.992,4.649)
    a=.386
    k.verts[start:]=[(x*cos(a)-y*sin(a),y*cos(a)+x*sin(a),z) for x,y,z in k.verts[start:]]
