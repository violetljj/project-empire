"""Merchandise at the wind fair. The caravan comes with its own display rails."""
from math import cos, sin, tau


def _basket(k, x,y,z,r,colors):
    k.drum((x,y,z),r*.67,r,.96*r,8,'reed')
    k.drum((x,y,z+r*.79),r*1.04,r*1.04,r*.19,8,'cut')
    k.drum((x,y,z+r*.98),r*.87,r*.87,.014,8,'shade')
    for i in range(6):
        dx,dy=.592*r*cos(tau*i/6),.592*r*sin(tau*i/6)
        k.dome((x+dx,y+dy,z+1.01*r),.313*r,.36*r,5,colors[i%2],rings=1)
    k.dome((x,y,z+r*1.07),.554*r,.415*r,6,colors[0],rings=2)


def _bridle(k,x,y,z,west=False):
    def pt(u,v,h):
        return (x-v,y+u,z+h) if west else (x+u,y-v,z+h)
    for i in range(10):
        def spot(t,r):
            return pt(r*cos(tau*t/10),0,r*sin(tau*t/10)*1.19)
        k.sheet([spot(i,.129),spot(i+1,.129),spot(i+1,.098),spot(i,.098)],
                'gold' if i in (0,5,7) else 'cut')
    k.beam(pt(-.043,0,.132),pt(-.043,0,.271),.023,.019,'oak')
    for t in [-.039,.046]:
        k.beam(pt(t,0,-.134),pt(t+.041,0,-.255),.017,.019,'oxblood')


def saddle_cloth(k,pt,mat):
    # Let the skirt of the saddle pad bow out over the oak rails.
    for side in [-1,1]:
        def corner(u,v):
            return pt(.333*u,side*(.169+.068*sin(v*2.31)),.573-.302*v+.036*u*u)
        for i in range(4):
            a,b=.5*i-1,.5*i-.5
            for p,q,m in [(0,.705,mat),(.705,.832,'straw'),(.832,1,mat)]:
                k.sheet([corner(a,p),corner(b,p),corner(b,q),corner(a,q)],m)
            if side<0:
                k.sheet([corner(a,1),corner(a+.132,1),corner(a+.09,1.171)],'linen')


def display(k):
    # Left-rear lee: a side-facing kelim hangs from a slanted rail.
    def pt(u,v):
        return -1.358+.16*u-.024*sin(4*tau*u),.205+.787*u,1.056-.582*v-.074*u
    k.beam(pt(0,0),pt(1,0),.047,.044,'cut')
    for u in [0,1]:
        x,y,z=pt(u,0)
        k.beam((x,y,.052),(x,y,z+.039),.045,.045,'oak')
    for j in range(6):
        a,b=j/6,(j+1)/6
        for p,q,m in [(0,.144,'wine'),(.144,.212,'linen'),(.212,.778,'indigo'),
                      (.778,.862,'honey'),(.862,1,'wine')]:
            k.sheet([pt(a,p),pt(a,q),pt(b,q),pt(b,p)],m)
        k.sheet([pt(a,1),pt(a,1.103),pt(a+.078,1.103),pt(a+.078,1)],'linen')
        u=(a+b)*.5
        k.sheet([(-1.387+.16*t,.205+.787*t,1.056-.582*d-.074*t)
                 for t,d in [(a,.48),(u,.303),(b,.48),(u,.689)]],'madder' if j%2 else 'linen')
    k.crate(-1.081,.864,.052,.417,.416,.276)
    for j,m in enumerate(['wine','linen','honey']):
        k.box((-1.109,.871,.34+j*.043),(.334,.351-j*.021,.042),m)
    k.pot(-1.227,.409,.049,.142,.389,'clay')
    k.pot(-1.377,.528,.049,.082,.226,'copper')
    _basket(k,-1.033,1.212,.051,.164,['linen','spice'])
    _bridle(k,-1.063,-1.106,.779)
    _bridle(k,-1.279,-.715,.774,True)
    k.beam((-1.241,-1.039,1.046),(-1.271,.63,1.074),.039,.042,'cut')
    # Cut edge of a sheepskin on the street-facing coffer.
    for i in range(5):
        a=-1.102+i*.059
        z=.114+.078*(i%3)/2
        k.sheet([(a,-1.129,.28),(a+.059,-1.129,.278),(a+.059,-1.404,.279),(a,-1.404,.283)],'linen')
        k.sheet([(a,-1.404,.283),(a+.059,-1.404,.279),(a+.048,-1.419,z),(a,-1.419,z+.023)],'felt')
    k.pot(-.759,-1.257,.269,.084,.157,'jade')
    _basket(k,-.487,-1.213,.052,.157,['straw','madder'])
    _basket(k,1.046,-1.176,.052,.153,['spice','honey'])
    k.pot(1.271,-.715,.053,.128,.307,'indigo')
    k.pot(1.206,-.932,.05,.095,.201,'fossil')
    k.box((.805,-.926,.05),(.926,.972,.012),'wine')
    for u in [.392,1.219]:
        k.box((u,-.926,.057),(.039,.97,.006),'straw')
