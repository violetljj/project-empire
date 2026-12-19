"""A knight's conical pavilion and an imperial infirmary with a square, open front."""
from math import cos, sin, tau

from camp_kit import arms, chest, desk, roll, rug
from camp_standards import colour, fly, guy, rope, spans, tieback


def chapter(k):
    """A striped bell. Tension runs out from its brass shoulder to sixteen seams."""
    x,y=.021,.158
    def point(i,t):
        a=i*tau/16
        drape=sin(i*tau*.5)**2
        r=.042+.663*t-.017*drape*t
        return (x+sin(a)*r, y-.896*cos(a)*r,
                1.49-.642*t-.449*t*(1-t)-.029*drape*t)
    def wall(i,d):
        a=i*tau/16
        u,v,z=point(i,1.)
        z=z-.013
        belly=sin(tau*d*.5)*(1.-.051*cos(i*tau*.5))
        r=1.-.048*belly+.038*d-.034*sin(i*tau*.5)*belly
        return x+(u-x)*r,y+(v-y)*r,z+(.044-z)*d

    for i in range(-8,8):
        dye=('linen','linen','team','linen','wine','linen','team','linen')[i if i>=0 else -1-i]
        for a,b in spans((i,i+.5,i+1)):
            for u,v in spans((0.,.198,.497,.77,.819,.936,1.)):
                m='gold' if u==.77 else 'wine' if u==.936 else dye
                k.sheet([point(a,u),point(a,v),point(b,v),point(b,u)],m)
            # The tips of the separate scallops follow the radial seam.
            def tail(j,t):
                u,v,h=point(j,1.)
                return (x+(u-x)*(1.+.019*t), y+(v-y)*(1.+.019*t),
                        h-t*(.089+.063*sin(j*tau*.5)**2))
            for t,s,tone in [(0.,.819,'wine'),(.819,1.,'honey')]:
                k.sheet([tail(a,t),tail(a,s),tail(b,s),tail(b,t)],tone)
            if not -2<=i<2:
                for p,q in spans((0.,.28,.716,.847,.934,1.)):
                    tone='madder' if p==.847 else 'felt' if i%2 else 'linen'
                    k.sheet([wall(a,p),wall(a,q),wall(b,q),wall(b,p)],tone)
        if not i%2:
            for a,b in spans((.0,.198,.497,.77,1.)):
                k.beam(point(i,a),point(i,b),.014+.002*a,.013,'honey')
        if i in (-6,-2,2,6):
            top=point(i,1.)
            toe=wall(i,1.)
            k.beam(toe,top,.046,.047,'tar')
            guy(k,top,x+(-.875 if i<0 else .875),-.411 if abs(i)==2 else .896)
        elif abs(i) in (4,8):
            guy(k,point(i,1.),x+.923*sin(i*tau/16),y-.789*cos(i*tau/16))

    for s in (-1,1):
        tieback(k,point(s*2,1.),(x+s*.019,y-.61,.815),.086,'linen','wine')
    k.drum((x,y,.029),.045,.032,1.866,9,'oak')
    k.drum((x,y,1.456),.107,.062,.086,10,'gold')
    k.drum((x,y,1.539),.063,.042,.069,9,'wine')
    k.drum((x,y,1.862),.049,0.,.119,7,'gold')
    fly(k,'west_europe',x,y,1.85,.706,.298,fork=True)
    rug(k,x,-.212,.842,.798)
    desk(k,.04,-.213,-.026)
    arms(k,'west_europe',-.568,-.608,-.364,height=.906,r=.201)
    chest(k,.554,-.657,medical=True,yaw=.283)


def _couch(k,x,y):
    """Raised stretcher with canvas sag, two separate poles and a rolled headrest."""
    for s in (-1,1):
        k.box((x,y+s*.166,.202),(.949,.035,.037),'cut')
        for t in (-1,1):
            k.box((x+s*.339,y+t*.159,.116),(.051,.057,.184),'oak')
    for a,b in spans((-.171,-.124,0.,.124,.171)):
        def sag(u,t):
            return x+t*.395,y+u,.183+.962*u*u
        k.sheet([sag(a,-1),sag(a,1),sag(b,1),sag(b,-1)],'linen' if a!=0. else 'felt')
    roll(k,x+.274,y,.188,.275,.067,'smoke',tau*.25)


def _purple(k):
    x,y=-.059,.211
    pillars=[(x+a*.663,y+b*.536,.903) for a,b in ((-1,-1),(1,-1),(1,1),(-1,1))]
    def plane(i,t,f):
        a=pillars[i]
        b=pillars[(i+1)%4]
        end=[(1.-f)*m+f*n for m,n in zip(a,b)]
        u,v,h=end
        dx=.186*(u-x)/.663
        return (x+dx+(u-x-dx)*t, y+(v-y)*t,
                1.401+(h-1.401)*t-.322*t*(1-t)-.404*f*(1-f)*t)
    for i,p in enumerate(pillars):
        u,v,z=p
        k.box((u,v,.473),(.059,.059,.904),'tar')
        k.drum((u,v,z-.087),.052,.052,.227,7,'gold')
        k.drum((u,v,z+.135),.049,0.,.094,7,'gold')
        guy(k,p,u+(.198 if u>0 else -.184),v+(.179 if v>0 else -.22))
        for j in range(8):
            a,b=j/8,(j+1)/8
            for t,s in spans((0.,.253,.624,.724,.856,.911,1.)):
                mat='honey' if t==.856 else 'team' if t==.724 else 'wine'
                if j in (0,7) and t<.724:
                    mat='linen'
                piece=[plane(i,t,a),plane(i,s,a),plane(i,s,b)]
                if t or not i%2:
                    piece.append(plane(i,t,b))
                k.sheet(piece,mat)
            # A hanging row of round-ended lappets. The border isn't a rigid beam.
            def lappet(u,t):
                x0,y0,z0=plane(i,1.,u)
                return x0,y0,z0-(.108+.067*sin(u*tau*2)**2)*t
            for t,s,dye in ((0.,.766,'wine'),(.766,1.,'honey')):
                k.sheet([lappet(a,t),lappet(a,s),lappet(b,s),lappet(b,t)],dye)
            if i in (1,2):
                def drape(f,t):
                    x0,y0,z0=lappet(f,0.)
                    flutter=.021*sin(tau*f*3.25+1.38*t)
                    return (x0+flutter*(i==1),y0+flutter*(i==2),z0+(.052-z0)*t)
                for t,s in spans((0.,.23,.73,.851,.929,1.)):
                    k.sheet([drape(a,t),drape(a,s),drape(b,s),drape(b,t)],
                            'wine' if t==.851 else 'felt' if j%2 else 'linen')
        for t,s in spans((0.,.253,.624,1.)):
            k.beam(plane(i,t,0.),plane(i,s,0.),.023+.003*t,.022,'honey')
    for i in (0,1):
        s=i*2-1
        tieback(k,pillars[i],(x+s*.194,-.325,.858),.084,'linen','wine')
    for i in (0,3):
        q=pillars[i]
        tieback(k,q,(q[0],q[1]+(.386 if i==0 else -.386),.845),.106,'wine','gold')
    k.box((x,y,1.397),(.475,.065,.042),'oak')
    for s in (-1,1):
        k.beam((x+s*.186,y,.03),(x+s*.186,y,1.457),.049,.05,'tar')
        k.drum((x+s*.186,y,1.437),.052,.013,.136,7,'gold')
    rope(k,pillars[0],pillars[1],.101,.037,'cut')


def infirmary(k):
    _purple(k)
    rug(k,-.063,.103,1.197,.965,'indigo','honey')
    _couch(k,-.092,-.052)
    chest(k,.134,-.516,medical=True,yaw=-.046)
    arms(k,'byzantine_med',-.564,-.617,-.31,count=2,height=.942,r=.177)
    colour(k,'byzantine_med',.658,-.616,1.389,.442,.662,yaw=-.174)
    k.pot(.469,-.795,.044,.089,.163,'copper')
    k.pot(.615,-.789,.043,.074,.138,'clay')
