"""The felt head, souk arch, reed comb and Roman wooden gate."""
from math import pi, sin, cos

from works import spindle


def felt(k):
    """A shallow tent of sewn hide, with a pair of small horsehair ties."""
    def point(u,t):
        return (u*(.388+.074*abs(t)), t*.253,
                1.251+.189*(1.-abs(t))**1.72+.044*u*u)
    for i in range(4):
        a,b=i*.5-1,i*.5-.5
        k.beam(point(a,0.),point(b,0.),.042,.048,'tar')
        for s in (-1,1):
            for p,q,m in ((0.,.517,'felt'),(.517,.78,'linen'),(.78,.948,'madder'),(.948,1.,'felt')):
                k.sheet([point(a,s*p),point(b,s*p),point(b,s*q),point(a,s*q)],m)
            k.beam(point(a,s),point(b,s),.022,.027,'reed')
    for s in (-1,1):
        k.drum((.407*s,0.,1.227),.045,.039,.287,5,'tar')
        k.drum((.407*s,0.,1.493),.059,.021,.073,5,'gold')
        for t in (-1,1):
            k.drum((.421*s,.22*t,1.026),.047,.019,.112,5,'oxblood')
            k.drum((.421*s,.22*t,1.098),.028,.047,.048,5,'reed')
            k.beam((.407*s,0.,1.488),point(s,t),.028,.026,'oak')


def sun(k):
    # A stepped board below three lapped courses of bound cane.
    k.box((0.,0.,1.277),(.944,.422,.07),'madder')
    k.box((0.,0.,1.318),(.829,.376,.071),'reed')
    k.box((0.,0.,1.366),(.702,.298,.067),'straw')
    k.box((0.,0.,1.428),(.591,.22,.076),'reed')
    k.box((0.,0.,1.474),(.475,.14,.069),'cut')
    for s in (-1,1):
        k.box((.186*s,0.,1.487),(.047,.161,.076),'tar')
        k.beam((.186*s,-.208,1.304),(.186*s,0.,1.496),.028,.03,'tar')
        k.beam((.186*s,.208,1.304),(.186*s,0.,1.496),.029,.031,'tar')
        for j in range(7):
            k.box(((j-3)*.123,.208*s,1.278),(.072,.033,.057),'gold' if j%2 else 'turquoise')
        spindle(k,(0.,.193*s,1.149),.053,.049,'gold','y','gold',8)


def arch(k, stock, roman):
    """The underside of the curved lintel is open all the way through.
    In the souk variant a taller pointed opening carries the shade.
    """
    for s in (-1,1):
        k.box((s*.423,0.,1.135),(.136,.316,.261),'oak')
        k.box((s*.427,0.,1.231),(.127,.401,.079),stock.clasp)
    def p(i,d):
        a=i*pi/10
        rise=.178*sin(a) if roman else .224*(1.-abs(cos(a)))**.608
        return (.35*cos(a),d,1.011+rise)
    def trim(i,d):
        u,v,z=p(i,d)
        return u*1.135,v,z+.057*sin(i*pi/10)
    def lip(i,d):
        # Project just inside the soffit so the cut end grain stays visible.
        u,v,z=p(i,d)
        return u*.987,v,z-.005
    for i in range(10):
        a,b=p(i,-.154),p(i+1,-.154)
        k.extrude([a,b,(b[0],b[1],1.298),(a[0],a[1],1.298)],(0.,.308,0.),'tar')
        for s in (-1,1):
            k.extrude([lip(i,.139*s),trim(i,.139*s),trim(i+1,.139*s),
                       lip(i+1,.139*s)][::-s],(0.,.046*s,0.),'cut' if i%2 else 'oak')
    k.box((0.,0.,1.325),(.989,.389,.085),'oak')
    for s in (-1,1):
        k.box((s*.351,0.,1.327),(.097,.438,.114),'team')
        k.box((0.,.191*s,1.327),(.461,.031,.086),'team')
    if roman:
        # Barrel tiles over a shallow timber barrel vault.
        k.box((0.,0.,1.372),(.894,.477,.031),'tar')
        def shell(i,u):
            return (u,-.243*cos(i*pi/8),1.358+.151*sin(i*pi/8))
        for i in range(8):
            k.sheet([shell(i,-.461),shell(i,.461),shell(i+1,.461),shell(i+1,-.461)],'terra')
        for u in (-.455,-.143,.143,.455):
            tone='copper' if abs(u)<.3 else 'oak'
            def seam(i):
                _,y,z=shell(i,0.)
                return [(u+dx,y*(1.+h),1.358+(z-1.358)*(1.+h)) for dx,h in
                        ((-.018,-.01),(-.017,.078),(.017,.078),(.018,-.01))]
            for i in range(8):
                a,b=seam(i),seam(i+1)
                for j in range(3):
                    k.panel([a[j],a[j+1],b[j+1],b[j]],tone)
        for s in (-1,1):
            k.panel([shell(i,.449*s) for i in range(9)][::-s],'oak')
    else:
        # Indigo edging over a shallow roll of linen, not a rigid slab.
        def hood(u,t):
            return (.477*u,.253*t,1.359+.161*(1.-abs(t))+.044*u*u)
        for i in range(7):
            a,b=2*i/7-1,2*(i+1)/7-1
            for s in (-1,1):
                k.sheet([hood(a,0.),hood(b,0.),hood(b,s),hood(a,s)],
                        'indigo' if i in (1,5) else 'linen')
                p,q=hood(a,s),hood(b,s)
                k.sheet([p,q,(*q[:2],q[2]-.049),(*p[:2],p[2]-.049)],'turquoise')
        for s in (-1,1):
            k.box((.411*s,0.,1.368),(.083,.491,.101),'tar')
            k.beam(hood(-1,s),hood(1,s),.029,.039,'tar')
            k.beam(hood(s,0.),hood(s,-1),.031,.033,'cut')
            k.beam(hood(s,0.),hood(s,1),.033,.033,'cut')
