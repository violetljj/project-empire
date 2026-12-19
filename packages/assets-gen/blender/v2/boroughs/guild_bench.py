"""Working tools and a small, openwork sign carried by all eight guilds."""
from math import cos, sin, tau

from siege_fittings import turn


def dividers(k,x,y,top,w,angle=0.):
    """A large brass pair of dividers and bowed scale. Hang just off a workshop wall.

    The head and tips are set in front of the arc. No painted signboard: the air
    between the two legs remains open, even when the shop is seen in silhouette.
    """
    start=len(k.verts)
    k.box((0.,-.043,-.053),(.15,.257,.117),'tar')
    k.beam((0.,.018,-.238),(0.,-.142,-.053),.076,.071,'cut')
    for s in (-1,1):
        k.beam((s*.043,-.149,-.163),(s*.393,-.149,-.844),.081,.103,'gold')
        k.beam((s*.339,-.149,-.731),(s*.458,-.149,-1.001),.054,.047,'sill')
        k.box((s*.456,-.112,-.654),(.091,.107,.166),'cut')
    for i in range(8):
        def p(j):
            t=j*.25-1
            return .517*t,-.096,-.577-.091*t*t
        k.beam(p(i),p(i+1),.062,.076,'gold')
    for y0,r,d,m in [(-.021,.128,.158,'iron'),(-.146,.121,.096,'gold'),
                     (-.231,.068,.039,'tar'),(-.262,.041,.031,'gold')]:
        ring=[(r*cos(i*tau/10),y0,-.174+r*sin(i*tau/10)) for i in range(10)]
        k.extrude(ring,(0.,-d,0.),m)
    for i in range(start,len(k.verts)):
        a,b,c=k.verts[i]
        k.verts[i]=w*a,w*b,top+w*c
    turn(k,start,x,y,angle)


def bench(k,x,y,w=.877,d=.367,h=.477,*,z=.023,angle=0.,tool=True):
    """A pair of splayed trestles pegged through the long stretcher."""
    start=len(k.verts)
    for s in (-1,1):
        u=s*w*.36
        for v in (-1,1):
            k.beam((u,v*d*.419,z+.008),(u,v*d*.246,z+h-.053),.067,.075,'oak')
        k.box((u,0.,z+h*.391),(.079,d*.88,.063),'tar')
        k.box((u,0.,z+h-.087),(.096,d*.944,.091),'cut')
    k.box((0.,0.,z+h*.422),(w*.885,.057,.071),'cut')
    for i in range(3):
        k.box((0.,(i-1)*d*.335,z+h-.034),(w-.011*(i%2),d*.319,.068),
              'oak' if i==2 else 'cut')
    if tool:
        mallet(k,-.143*w,-.026,z+h)
        k.box((w*.17,d*.22,z+h+.016),(.284,.041,.043),'iron')
        k.box((w*.253,d*.22,z+h+.023),(.157,.067,.061),'oak')
    turn(k,start,x,y,angle)
    return z+h


def mallet(k,x,y,z):
    k.beam((x-.147,y+.047,z+.026),(x+.128,y-.053,z+.036),.041,.046,'tar')
    k.beam((x-.138,y-.043,z+.04),(x-.071,y+.119,z+.04),.092,.089,'cut',True)


def pin(k,x,y,z,r,h,mat='gold',n=7):
    """Short axle, pin or flat boss, looking out at the street."""
    a=[(x+r*cos(i*tau/n),y+h*.5,z+r*sin(i*tau/n)) for i in range(n)]
    k.extrude(a,(0.,-h,0.),mat)


def slats(k,x,y,z,w,d,h,mat='oak'):
    """Long shutter or large hatch, with a real perimeter frame and braces."""
    k.box((x,y,z+h*.5),(w,d,h),'shade')
    for i in range(6):
        k.box((x+w*(i-2.5)/6,y-d*.417,z+h*.511),
              (w*.154,d*.469,h*.932),mat if i%3 else 'cut')
    for s in (-1,1):
        k.box((x+w*.497*s,y-.53*d,z+.5*h),(.071,.09,h+.047),'tar')
        k.box((x,y-.542*d,z+h*(.5+s*.455)),(w+.146,.091,.073),'oak')
    k.beam((x-w*.416,y-.716*d,z+.064),(x+w*.381,y-.716*d,z+h-.056),
           .043,.073,'tar')
