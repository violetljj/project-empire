"""Four lamps: openwork star screens above a water court. Turquoise over ivory."""
from math import sin, cos, pi, tau
from gauge import point, polar, jewel, board, fillet, lathe

Y=.632
RINGS=[(5.149,1.943),(5.391,2.069),(5.778,2.126),(6.152,2.021),
       (6.516,1.739),(6.869,1.207),(7.197,.632),(7.541,.159)]


def lapis(k):
    # Each enamel leaf is composed of small cut facets rather than a planar
    # decal across the bulge. Ivory between narrow gold ribs remains exposed.
    for i in range(24):
        def skin(u,t,d):
            j=min(6,int(t))
            z,r=[a+(b-a)*(t-j) for a,b in zip(RINGS[j],RINGS[j+1])]
            a=tau*i/24
            b=a+pi/12
            return ((r+d)*((1-u)*cos(a)+u*cos(b)),
                    Y+(r+d)*((1-u)*sin(a)+u*sin(b)),z+d*t*.164)
        for u in (0,.48):
            fillet(k,[skin(u,v,.023) for v in range(8 if not u else 4)],.017 if u else .026,'gold')
        for side in (-1,1):
            profile=[(.084,.375),(1,.39),(2,.412),(3,.307),(4,.041)]
            def cell(row,x,h):
                def cut(t,w):
                    return skin(.5+side*x*w,t,.029)
                return tuple(a+(b-a)*h for a,b in zip(cut(*profile[row]),cut(*profile[row+1])))
            for j in range(4):
                for n in (0,.5):
                    k.panel([cell(j,n,0),cell(j,n+.5,0),cell(j,n+.5,1),cell(j,n,1)][::side],
                            'well' if not i%3 else 'smalt')
                fillet(k,[skin(.5+side*w,t,.033) for t,w in profile[j:j+2]],.016,'gold',5)
            for j in (4,5,6):
                a=.0 if j==4 else .27
                b=.0 if j==6 else .27
                p=[skin(.5,j,.014),skin(.5+side*a,j,.014),skin(.5+side*b,j+1,.014),skin(.5,j+1,.014)]
                if not a:
                    p.pop(0)
                if not b:
                    p.pop()
                k.panel(p[::side],'turquoise')
        for j in (1,2):
            for n in (0,1):
                offset=.25+.50*n
                p=[skin(offset+u,j+v,.051) for u,v in [(0.,.014),(.144,.407),(0.,.85),(-.144,.407)]]
                k.panel(p,'gold')
    for i in range(24):
        a=tau*i/24
        f=point(polar(0,Y,.211,7.521,a),(sin(a),-cos(a)))
        jewel(k,f,0,0,.009,.026,.121,'gold')


def balcony(k,x,y,h):
    z=h-1.646
    def p(a,r,t):
        return polar(x,y,r,z+t,a)
    for j in range(16):
        a=j*tau/16
        b=(j+1)*tau/16
        k.beam(p(a,.501,.013),p(a,.521,.332),.033,.033,'chalk')
        k.beam(p(a,.521,.319),p(b,.521,.319),.047,.046,'gold')
        k.beam(p(a,.511,.104),p(b,.519,.278),.024,.026,'well')
        k.beam(p(b,.511,.104),p(a,.519,.278),.024,.026,'well')
        # Muqarnas: descending facets, with a corbel at every other bracket.
        r=.564 if j%2 else .534
        tip=p((a+b)/2,.353,-.442 if j%2 else -.321)
        k.panel([p(a,r,-.013),p(b,r,-.013),p(b,.418,.061),p(a,.418,.061)],'chalk')
        k.panel([tip,p(b,r,-.013),p(a,r,-.013)],'well')
        k.sheet([tip,p(a,r,-.013),p(a,.295,-.02)],'gold')
        k.sheet([tip,p(b,r,-.013),p(b,.295,-.02)],'lime')
        if not j%2:
            fillet(k,[p(a,.393*cos(i*pi/10),.864+.46*sin(i*pi/10)) for i in range(5)],.017,'gold',5)
    for j in range(8):
        a=tau*(j+.5)/8
        p0=polar(x,y,.39,2.096,a)
        p1=polar(x,y,.324,z-.293,a)
        k.beam(p0,p1,.036,.038,'gold')
    # A triple tail finial, tapering at the outer two tips.
    for s in (-1,1):
        fillet(k,[(x,y,h-.211),(x+.102*s,y,h-.148),(x+.132*s,y,h-.004),
                  (x+.061*s,y,h+.067)],.022,'gold')


def lattice(k,f):
    # A pierced eight-point star occupies each recessed void between two piers.
    for n in range(8):
        path=[]
        for i in range(2):
            u=(n+i*3)*pi/4.
            path.append(f(.186*cos(u),.214*sin(u),.036))
        k.beam(path[0],path[1],.019,.019,'gold')
    for s in (-1,1):
        k.beam(f(s*.132,-.15,.024),f(s*.138,-.325,.024),.022,.024,'well')
    fillet(k,[f(.209*cos(pi*i/8),.082+.254*sin(pi*i/8),.034) for i in range(9)],.026,'well',5)


def carve(k):
    lapis(k)
    for s in (-1,1):
        balcony(k,s*2.664,-2.209,5.778)
        balcony(k,s*2.628,2.467,7.044)
        lathe(k,.893*s,-1.634,[(.53,.102,'granite'),(.712,.139,'chalk'),(.822,.078,'gold'),
                              (2.096,.069,'well'),(2.23,.104,'gold'),(2.335,.128,'plaster')])
    for j in range(16):
        a=tau*j/16
        f=point(polar(0,Y,1.918,4.436,a),(sin(a),-cos(a)))
        lattice(k,f)
        for u in (-.28,.28):
            board(k,f,u,.048,.004,.042,.878,.046,'gold')
