"""Wheelwright's stock for the open artillery shops. Local axles run east-west."""
from math import cos, sin, tau


def turn(k, start, x, y, angle):
    a, b = cos(angle), sin(angle)
    for i in range(start, len(k.verts)):
        u, v, z = k.verts[i]
        k.verts[i] = x+a*u-b*v, y+b*u+a*v, z


def axle(k, x, y, z, length, r, mat='iron', n=8):
    ring = [(x-length*.5, y+r*cos(i*tau/n), z+r*sin(i*tau/n)) for i in range(n)]
    k.extrude(ring, (length,0.,0.), mat)


def wheel(k, x, y, z, r, *, tyre='iron', spokes='cut', heavy=False):
    """Spokes bed into the inside of the felloe; the nave stands proud on both sides."""
    n = 16 if heavy else 12

    def loop(u, t):
        return [(x+r*u, y+r*t*cos(i*tau/n), z+r*t*sin(i*tau/n)) for i in range(n)]

    for a,b,c,d,mat in [(-.144,1.,.144,1.,tyre),
                        (.144,.763,-.144,.763,'tar'),
                        (-.144,.763,-.144,.951,'oak'),
                        (-.144,.951,-.144,1.,tyre),
                        (.144,1.,.144,.951,tyre),
                        (.144,.951,.144,.763,'oak')]:
        k.join(loop(a,b),loop(c,d),mat)
    for i in range(4 if heavy else 3):
        angle = (i+.27)*tau/(8 if heavy else 6)
        u, v = cos(angle)*.819*r, sin(angle)*.819*r
        k.beam((x,y+u,z+v),(x,y-u,z-v),r*(.18+i*.012),r*.127,spokes)
    axle(k,x,y,z,.471*r,.253*r,'oak')
    axle(k,x,y,z,.56*r,.169*r,'gold',6)
    if heavy:
        for j in range(8):
            h = j*tau/8
            axle(k,x,y+.845*r*cos(h),z+.845*r*sin(h),.321*r,.053*r,'gold',5)


def carriage(k, x, y, gauge, track, r=.244, *, wood='oak', tyre='iron', deck=True):
    """Returns the bed height. Gauge = between wheel centres; track = between axles."""
    z = .031+r
    for s in (-1,1):
        v = y+s*track/2
        axle(k,x,v,z,gauge+.66*r,.166*r,'tar')
        for j in (-1,1):
            wheel(k,x+j*gauge/2,v,z,r,tyre=tyre)
        px = x+s*(gauge/2-r*.566)
        k.box((px,y,z+r*.245),(.397*r,track+r, .48*r),wood)
        for j in (-1,1):
            k.box((px,y+j*track/2,z+r*.217),(.437*r,.246*r, .562*r),tyre)
    for t in (-1,1):
        k.box((x,y+t*track*.433,z+.316*r), (gauge-.41*r,.369*r,.31*r),'tar')
    if deck:
        for t in range(5):
            k.box((x,y+(t-2)*(track+.814*r)/5,z+r*.576),
                  (gauge-r*.505, (track+.801*r)/5-.009,.195*r),'cut' if t%2 else wood)
    return z+r*(.674 if deck else .485)


def coil(k, x, y, z, span=.32, radius=.109, line='reed'):
    """Hoisting drum and two edge stops, on a through-shaft supplied by the frame."""
    for s in (-1,1):
        axle(k,x+s*span*.5,y,z,.041,radius*1.29,'iron')
    axle(k,x,y,z,span,radius,line,10)
    for i in range(3):
        axle(k,x+(i-1)*span*.239,y,z,span*.149,radius*1.094,'cut')


def block(k, x, y, z, r=.105):
    """A sheave between cheek plates. The fall clears the cheeks, not the shaft."""
    axle(k,x,y,z,r*.81,r,'tar')
    for s in (-1,1):
        k.box((x+s*r*.511,y,z),(.28*r,1.32*r,2.78*r),'oak')
    axle(k,x,y,z,1.49*r,r*.302,'gold',6)


def skids(k, x, y, length, gap, *, wood='tar'):
    """Sleepered base for a shaft frame. Gaps leave room to pass lifting slings."""
    for s in (-1,1):
        k.box((x+s*gap/2,y,.108),(.181,length,.162),wood)
        k.box((x,y+s*(length*.5-.155),.083),(gap+.278,.16,.104),'oak')
        for j in (-1,1):
            k.box((x+s*gap/2,y+j*(length*.5-.155),.118),(.19,.077,.173),'iron')


def stack(k, x, y, length, *, cross=False):
    """A pair of cross-bearers and three long squared blanks, not loose cut logs."""
    start=len(k.verts)
    for s in (-1,1):
        k.box((0.,s*length*.345,.076),(.447,.086,.099),'tar')
        k.box((s*.086,0.,.187),(.151,length,.133),'cut')
    k.box((.014,.03,.317),(.173,length*.91,.142),'oak')
    for s in (-1,1):
        for j in (-1,1):
            k.beam((j*.177,s*length*.311,.12),(j*.091,s*length*.311,.391),
                   .038,.028,'reed')
        k.box((0.,s*length*.311,.391),(.192,.045,.023),'reed')
    turn(k,start,x,y,tau*.25 if cross else 0.)
