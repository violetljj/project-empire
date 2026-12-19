"""The Hall of the Red Straits. Four half-vaults embrace a single great dome.

The monumental south arch takes the place of the front half-vault's lower
wall. Behind it, a gold palmette catches torchlight above the bronze doors.
"""
from math import cos, pi, sin, tau

from fortress_relief import standard
from keep_stone import courses, oblong, rake, roundel
from summit_mirrors import arcade, doors, light, shell


def _canopy(k):
    y=.131
    ring=roundel(0.,y,20)
    courses(k,ring,[(4.347,2.001,None),(4.516,2.093,'snow'),(4.777,1.969,'terra'),
                    (4.858,1.943,'gold'),(5.668,1.943,'snow'),(5.759,2.016,'brick'),
                    (5.849,2.124,'snow'),(5.956,2.165,'gold')],top=True)
    # Slim gold mullions tie the dark clerestory to the roof ribs.
    for i in range(20):
        a=tau*i/20
        x=sin(a)*1.919
        v=y-cos(a)*1.919
        light(k,x,v,4.886,.473,.759,(sin(a),-cos(a)),'brick','shade')
        k.panel([(x+sin(a)*.032+cos(a)*u,v-cos(a)*.032+sin(a)*u,z)
                 for u,z in ((-.017,4.886),(.017,4.886),(.017,5.516),(-.017,5.516))],'gold')
    shell(k,0.,y,[(5.942,2.201),(6.303,2.146),(6.721,1.936),(7.084,1.612),
                  (7.334,1.218),(7.557,.661),(7.625,.216)],
          24,'terra','gold',ribs=12,lip=.026)
    # Double pendant of a goldsmith, never a figure standing on the roof.
    courses(k,roundel(0.,y,10),[(7.581,.383,None),(7.697,.317,'gold'),
                                 (7.716,.099,'wine'),(7.902,.197,'gold'),
                                 (8.228,.012,'gold')],top=True)


def _exedra(k,x,y,axis,r,front=False):
    """Lay the circular plan against the square hall. The unseen radial
    edges terminate inside the masonry; only the curved wall needs meshing.
    """
    a,b=axis
    def point(r,t,z):
        u,v=r*cos(t),r*sin(t)
        return x+a*u-b*v,y+b*u+a*v,z
    n=9
    def arc(r,z):
        return [point(r,pi*(i/n-.5),z) for i in range(n+1)]
    def courses_arc(spec):
        lower=None
        for z,radius,m in spec:
            upper=arc(radius,z)
            if lower:
                for i in range(n):
                    k.panel([lower[i],lower[i+1],upper[i+1],upper[i]],m)
            lower=upper
        k.panel(lower,m)

    if not front:
        courses_arc([(.548,r+.129,None),(.861,r+.129,'quarry'),(.946,r+.035,'chalk'),
                     (1.073,r,'brick'),(2.841,r,'snow'),(2.951,r+.036,'brick'),
                     (3.117,r+.072,'snow'),(3.236,r+.111,'gold')])
        for i in (-3,-2,-1,0,1,2,3):
            t=pi*i/n
            u,v,z=point(r*cos(pi/(2*n)),t,1.249)
            q=(a*cos(t)-b*sin(t),b*cos(t)+a*sin(t))
            light(k,u,v,z,.396,1.333,q,'brick','shade')
            k.panel([(u+d*q[0]-w*q[1],v+d*q[1]+w*q[0],h)
                     for d,w,h in [(.036,0.,1.632),(.036,.085,1.916),
                                   (.036,0.,2.19),(.036,-.085,1.916)]],'amber')
    else:
        # Spring the outer wall directly from the round extrados of the barrel.
        low=arc(r,2.92)
        low=[(u,v,2.096+(1.058**2-u*u)**.5) for u,v,_ in low]
        rim=arc(r+.073,3.225)
        for i in range(n):
            k.panel([low[i],low[i+1],rim[i+1],rim[i]],'snow')
        k.panel(rim,'gold')
    courses_arc([(3.205,r+.104,None),(3.614,r+.019,'terra'),(3.962,r*.784,'terra'),
                 (4.247,r*.492,'terra'),(4.413,r*.118,'terra')])
    # Four meridians follow the tiles. Keep the silhouette of the main roof
    # dominant; the smaller vaults carry warm brick rather than gold.
    for i in (1,3,6,8):
        angle=pi*(i/n-.5)
        prev=None
        for z,radius in [(3.205,r+.104),(3.614,r+.019),(3.962,r*.784),
                         (4.247,r*.492),(4.413,r*.118)]:
            edge=[point(radius+.012,angle+t*.023,z+.011) for t in (-1,1)]
            if prev:
                k.panel(prev+edge[::-1],'brick')
            prev=edge


def _tower(k,s):
    """High twin belvederes, open on four sides."""
    x,y=s*2.334,2.151
    foot=oblong(x,y,.637,.637,.114)
    courses(k,foot,[(.583,.134,None),(.863,.134,'quarry'),(1.039,.029,'snow'),
                    (1.148,.0,'brick'),(2.879,.0,'snow'),(3.019,.049,'brick'),
                    (3.151,.083,'snow')],top=True)
    ring=roundel(x,y,8)
    courses(k,ring,[(3.12,.692,None),(3.34,.601,'terra'),(4.168,.601,'snow'),
                    (4.249,.645,'brick'),(4.324,.68,'snow')],top=True)
    for i in range(8):
        a=tau*i/8
        u,v=sin(a),-cos(a)
        light(k,x+.555*u,y+.555*v,3.426,.291,.671,(u,v),'brick')
    for i in (-1,1):
        for j in (-1,1):
            k.box((x+i*.345,y+j*.345,4.724),(.157,.168,.842),'snow')
            k.box((x+i*.345,y+j*.345,5.062),(.244,.237,.151),'chalk')
        light(k,x+s*.637,y+i*.243,1.394,.342,1.107,(s,0.),'brick')
    courses(k,ring,[(5.097,.599,'brick'),(5.234,.692,'brick'),
                    (5.298,.702,'gold')],bottom=True,top=True)
    # Paired suspended bells flank the dome, with air around the bronze.
    courses(k,roundel(x,y,8),[(4.463,.266,None),(4.545,.218,'gold'),
                               (4.781,.163,'cut'),(4.861,.047,'gold'),
                               (5.144,.041,'tar')],bottom=True)
    k.dome((x,y,5.274),.693,.609,12,'terra',rings=4)
    k.drum((x,y,5.848),.09,.019,.298,6,'gold')
    standard(k,'byzantine_med',(x,y+.748,2.868),.748,1.471,(-1.,0.))


def _palmette(k):
    """A fan of tesserae, inset into the semicircle over the door."""
    def point(r,a,d):
        return r*cos(a),-1.62-d,2.093+r*sin(a)
    k.panel([point(.769,i*pi/16,.017) for i in range(17)],'wine')
    for i in range(9):
        a=(i+.5)*pi/9
        k.panel([point(.119,a,.032),point(.456,a-.102,.032),
                 point(.687,a,.032),point(.456,a+.102,.032)],'gold')
    k.panel([point(.177,i*pi/8,.048) for i in range(9)],'amber')


def _gate(k):
    """A deep arched barrel. The painted rim and tiled roof are separate."""
    y=-2.893
    def p(i,r,d):
        a=pi*i/14
        return r*cos(a),y+d,2.128+r*sin(a)
    for i in range(14):
        k.panel([p(i,.839,0),p(i,1.062,0),p(i+1,1.062,0),p(i+1,.839,0)],
                'brick' if i%2 else 'snow')
        k.panel([p(i,.839,0),p(i+1,.839,0),p(i+1,.839,1.397),p(i,.839,1.397)],'quarry')
        k.panel([p(i,1.062,0),p(i,1.062,1.397),p(i+1,1.062,1.397),p(i+1,1.062,0)],'terra')
        k.panel([p(i,.866,-.015),p(i,.912,-.015),p(i+1,.912,-.015),p(i+1,.866,-.015)],'gold')
    for s in (-1,1):
        x=s*.967
        k.box((x,-2.18,1.365),(.264,1.376,1.536),'snow')
        k.box((x,-2.18,.823),(.371,1.477,.428),'quarry')
        k.box((x,-2.18,2.096),(.356,1.52,.177),'chalk')
        k.box((x,-2.18,1.971),(.327,1.472,.083),'brick')
        k.box((x,-2.893,1.492),(.128,.159,.944),'brick')
        k.drum((s*.774,-1.873,.62),.087,.082,1.422,8,'chalk')
        k.drum((s*.774,-1.873,1.974),.084,.134,.114,8,'gold')
    _palmette(k)
    doors(k,0.,-1.621,.623,1.518,1.503)
    k.box((0.,-1.693,.686),(1.592,.241,.134),'chalk')
    k.box((0.,-1.633,2.089),(1.667,.12,.078),'gold')


def _grille(k,x,y,z,r,h,side):
    """A bronze lozenge grille in the low galleries."""
    a,b=side
    for sign in (-1,1):
        d=.043+.006*sign
        for i in range(3):
            for j in range(2):
                u=(j-1)*.94
                v=(i+(.5 if sign<0 else 0.))*.264
                k.panel([(x+a*d-b*w*r,y+b*d+a*w*r,z+h*(v+lift)+t)
                         for w,lift,t in [(u,0.,-.021),(u+.94,sign*.132,-.021),
                                         (u+.94,sign*.132,.021),(u,0.,.021)]],'gold')
    for u in (-.96,0.,.96):
        height=h*(.973-.215*abs(u))
        k.panel([(x+a*.057-b*(u*r+w),y+b*.057+a*(u*r+w),z+v*height)
                 for w,v in [(-.016,0.),(.016,0.),(.016,1.),(-.016,1.)]],'cut')


def _porch(k,s):
    x=2.517*s
    k.box((x,-1.919,1.448),(.748,1.355,1.716),'snow')
    k.box((x,-1.931,.799),(.849,1.43,.402),'quarry')
    k.box((x,-1.943,2.283),(.879,1.451,.214),'brick')
    light(k,2.893*s,-1.948,1.107,.724,.982,(s,0.),'brick')
    _grille(k,2.893*s,-1.948,1.108,.278,.891,(s,0.))
    k.box((1.702*s,-1.362,1.463),(1.272,.594,1.702),'snow')
    light(k,1.623*s,-1.659,.649,.795,1.446,stone='brick')
    _grille(k,1.623*s,-1.659,.655,.303,1.293,(0.,-1.))
    arcade(k,1.625*s,-2.321,1.586,.504,.55,.114,.487,2.332,n=8)
    k.box((1.967*s,-1.874,2.399),(1.942,1.63,.144),'snow')
    k.roof((1.967*s,-1.877,2.452),2.067,1.751,.496,'terra','brick',hip=.691)
    # A slim band of three-colour tesserae finishes each arcade.
    for i in range(13):
        u=s*(1.175+.132*i)
        k.panel([(u+w,-2.704,2.401+h) for w,h in [(-.063,0.),(.0,-.061),(.063,0.),(.0,.061)]],
                'gold' if i%2 else 'wine')
    standard(k,'byzantine_med',(x,-2.756,2.393),.793,1.481)


def _pendentive(k,s):
    """Corner supports read as little steps in the roofline. The front
    towers face the street; the back pair braces the two belfries.
    """
    x=s*1.596
    for sign in (-1,1):
        y=.131+sign*1.527
        ring=roundel(x,y,8)
        courses(k,ring,[(2.598,.403,None),(3.005,.403,'snow'),
                        (3.147,.445,'brick'),(3.239,.482,'chalk'),
                        (3.432,.381,'terra'),(4.266,.381,'snow'),
                        (4.357,.429,'brick'),(4.448,.439,'gold')],top=True)
        for i in range(3):
            u,v=s*sin(i*pi/4),sign*cos(i*pi/4)
            light(k,x+u*.352,y+v*.352,3.54,.242,.625,(u,v),'brick')
        k.dome((x,y,4.436),.433,.392,10,'terra',rings=3)
        k.drum((x,y,4.789),.092,.018,.226,6,'gold')


def straits(k):
    terrace=oblong(0.,.248,3.227,2.931,.293)
    courses(k,terrace,[(.016,.176,None),(.152,.176,'sill'),(.223,.112,'stone'),
                       (.498,.0,'snow'),(.625,.069,'quarry')],top=True)
    rake(k,0.,-3.472,2.556,.829,.583,7,'snow','quarry')
    frame=oblong(0.,.131,1.765,1.661,.138)
    courses(k,frame,[(.557,.066,None),(1.022,.066,'quarry'),(1.104,.0,'brick'),
                     (3.05,.0,'snow'),(3.173,.057,'brick'),(3.261,.096,'chalk'),
                     (4.201,.057,'snow'),(4.338,.109,'brick'),(4.493,.133,'snow')],top=True)
    for s in (-1,1):
        _exedra(k,s*1.736,.131,(s,0.),1.398)
        _tower(k,s)
        _porch(k,s)
        _pendentive(k,s)
    _exedra(k,0.,1.762,(0.,1.),1.362)
    _exedra(k,0.,-1.517,(0.,-1.),1.049,True)
    _gate(k)
    _canopy(k)
