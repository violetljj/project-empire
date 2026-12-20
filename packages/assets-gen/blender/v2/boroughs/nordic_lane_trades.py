"""Quay work: split logs, hides on the stretch, and a boat turned fish counter."""
from math import cos, sin, tau

from nordic_viking_keel import timber, fish


def firewood(k,x,y,z):
    for j,count in enumerate([4,3,2]):
        for i in range(count):
            a=x+.104*(i-(count-1)*.5)
            height=z+.055+.091*j
            face=y-.144+.023*((i*7+j)%3)
            disc=[(a+.054*cos(tau*t/6),face,height+.053*sin(tau*t/6)) for t in range(6)]
            k.panel(disc,'cut' if (i+j)%3 else 'reed')
            rear=[(u,y+.127,h) for u,_,h in disc]
            k.join(rear,disc,'oak')
            k.panel(rear[::-1],'cut')


def hide(k,x,y,z,w,h):
    """Pin a ragged winter pelt by the legs; let its belly sag forward."""
    points=[(-.26,1),(-.12,.81),(.12,.81),(.26,1),(.5,.91),(.31,.61),
            (.37,.39),(.48,.16),(.29,.06),(.16,.17),(0,0),(-.18,.17),
            (-.36,.06),(-.47,.16),(-.33,.41),(-.32,.65),(-.5,.91)]
    def p(a,b,drop=0):
        return x+w*a,y-drop,z+h*b
    for i,(a,b) in enumerate(points):
        c,d=points[i-1]
        k.sheet([p(0,.48,.097),p(a*.69,.13+.7*b,.05),p(c*.69,.13+.7*d,.05)],'chestnut')
        k.sheet([p(a,b),p(c,d),p(c*.69,.13+.7*d,.05),p(a*.69,.13+.7*b,.05)],'felt')
        if abs(a)>.28:
            timber(k,p(a,b),p(.59 if a>0 else -.59,b),.013,'linen')
    for a in [-.59,.59]:
        timber(k,p(a,-z/h+.048),p(a,1.138),.044,'cut')
    timber(k,p(-.66,1.07),p(.66,1.07),.044,'oak')
    timber(k,p(-.31,1.07),p(-.26,1),.018,'linen')
    timber(k,p(.31,1.07),p(.26,1),.018,'linen')


def skiff(k,x,y,width):
    """A clinker-built half hull rests on trestles. The gunwales turn up at both ends."""
    def line(a,side,t):
        r=abs(a)
        return (x+a*width*.5,y+side*(.138+.087*t)*(1-.91*r**3),
                .183+.224*t+.136*r**4)
    for side in [-1,1]:
        u=x+side*width*.235
        for v in [-.126,.126]:
            timber(k,(u,y+v*1.35,.034),(u,y-v*.47,.28),.064,'oak')
        for i in range(6):
            a,b=i/3-1,(i+1)/3-1
            for j,mat in enumerate(['tar','oxblood','oak']):
                k.sheet([line(a,side,j/3),line(b,side,j/3),
                         line(b,side,(j+1)/3),line(a,side,(j+1)/3)],mat)
            timber(k,line(a,side,1),line(b,side,1),.042,'cut')
        timber(k,line(side,-1,0),line(side,1,1),.05,'tar')
    for i in range(6):
        a,b=i/3-1,(i+1)/3-1
        k.sheet([line(a,-1,.84),line(b,-1,.84),line(b,1,.84),line(a,1,.84)],'snow')
    for i in range(5):
        u=x+(i-2)*width*.129
        start=len(k.verts)
        fish(k,u,0,0,.577+.034*(i%2))
        for j in range(start,len(k.verts)):
            a,b,c=k.verts[j]
            k.verts[j]=(a,y+.156+c,.421-b)


def horn(k,x,y,z):
    for side in [-1,1]:
        def p(a,b):
            return (x+side*a,y-.051*a,z+b)
        for a,b,c,d in [(0,0,.154,.036),(.154,.036,.244,.165),
                        (.097,.016,.084,.108),(.193,.101,.311,.122)]:
            timber(k,p(a,b),p(c,d),.024,'fossil')
    k.drum((x,y,z-.068),.028,.064,.096,5,'fossil')
