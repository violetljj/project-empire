"""Wind-bent felt around a smoke eye, and a striped sail between crossed oars."""
from math import cos, sin, tau

from bastion_standards import standard
from camp_kit import arms, chest, kettle, roll, rug, shield
from camp_standards import fly, guy, rope, spans
from steppe_nomad import _saddle


def _eye(k,x,y):
    """The smoke hole remains open even through the two crossed crown spars."""
    def ring(r,h):
        return [(x+r*sin(i*tau/16),y-r*cos(i*tau/16),h) for i in range(16)]
    prev=ring(.208,1.062)
    for r,h,m in ((.208,1.144,'cut'),(.139,1.154,'madder'),
                  (.139,1.079,'tar'),(.208,1.062,'oak')):
        layer=ring(r,h)
        k.join(prev,layer,m)
        prev=layer
    for s in (-1,1):
        k.box((x+.056*s,y,1.114),(.021,.302,.029),'oak')
        k.box((x,y+.056*s,1.126),(.309,.021,.028),'cut')
        k.beam((x+s*.294,y+.124,.017),(x+s*.132,y+.066,1.114),.045,.046,'oak')


def _ger(k):
    x,y=-.058,.151
    def at(i,r,h):
        t=i*tau/16
        return x+r*sin(t),y-r*.912*cos(t),h
    def roof(i,t):
        r=.176+.564*t
        z=1.104-.437*t-.197*t*(1-t)-.019*t*sin(i*tau*.5)**2
        return at(i,r,z)
    def skirt(i,t):
        return at(i,.709+.017*t+.014*sin(i*tau*.75)*sin(t*tau*.5),.036+.639*t)
    _eye(k,x,y)
    for i in range(-8,8):
        for a,b in spans((i,i+.5,i+1)):
            for u,v in spans((0.,.232,.613,.69,.892,.959,1.)):
                tone='felt' if i%2 else 'linen'
                if u in (.613,.892):
                    tone='madder'
                if u==.69:
                    tone='team'
                k.sheet([roof(a,u),roof(a,v),roof(b,v),roof(b,u)],tone)
        for t,v in spans((0.,.232,.613,1.)):
            k.beam(roof(i,t),roof(i,v),.026-.006*t,.022+.002*t,'cut' if i%2 else 'tar')
        k.beam(roof(i,1.),roof(i+1,1.),.032,.051-.004*(i%2),'oak')
        if -2<=i<2:
            continue
        for u,v in spans((0.,.085,.18,.613,.693,.932,1.)):
            m='madder' if u in (.085,.613) else 'linen' if i%3 else 'felt'
            k.sheet([skirt(i,u),skirt(i,v),skirt(i+1,v),skirt(i+1,u)],m)
        for a,b in ((.21,.589),(.589,.21)):
            k.beam(skirt(i,a),skirt(i+1,b),.016,.023,'cut')
        k.beam(skirt(i,.944),skirt(i+1,.944),.026,.031,'tar')
        if not i%2:
            k.beam(skirt(i,.0),roof(i,1.),.035,.046,'oak')
    for s in (-1,1):
        guy(k,roof(4*s,1.),x+s*.87,.159)
        guy(k,roof(6*s,1.),x+s*.722,.85)
        a,b,h=roof(2*s,1.)
        k.beam((a,b,.017),(a,b,h+.074),.073,.069,'madder')
        k.box((a,b,h-.092),(.098,.087,.053),'gold')
        rope(k,(a,b,h),(a,b-.229,.626),.009,.04,'cut')
    # Folded canvas over the entrance instead of a wooden house doorway.
    k.cloth((x,-.495,.668),1.07,.329,.042,.094,'madder','honey')
    roll(k,x,-.342,.574,.85,.054,'felt')
    rug(k,x,-.218,.851,.716,'madder','indigo')
    roll(k,-.142,-.026,.048,.478,.094,'linen')


def _horsehair(k,x,y):
    """A forked tug fitted with a brass collar around three dark locks."""
    for s in (-1,1):
        p=(x+.116*s,y,1.689)
        k.beam((x,y,1.409),p,.032+.004*s,.029,'cut')
        k.beam(p,(p[0]+s*.027,y,1.796+.04*s),.027,.026,'cut')
    k.drum((x,y,1.411),.049,.038,.089,7,'gold')
    k.drum((x+.139,y,1.714),.042,.039,.105,7,'gold')
    for j,m in enumerate(('tar','bluecloth','shade')):
        def lock(t,d):
            return (x+.133+t*(.637-.05*j), y-.011*j+.041*sin(t*7.71+j*.459)*t,
                    1.801-.028*j+.037*sin(t*8.1)*t-.114*j*t-.049*(1.-t)*d)
        for a,b in spans((0.,.259,.499,.746,1.)):
            pts=[lock(a,0.),lock(a,1.),lock(b,1.)]
            if b<1.:
                pts.append(lock(b,0.))
            k.sheet(pts,m)


def saddle(k):
    _ger(k)
    # Horsehair standard lifts the silhouette well clear of the low felt roof.
    x,y=-.609,-.572
    k.beam((x,y,.019),(x,y,1.446),.052,.051,'tar')
    k.box((x,y,1.159),(.429,.052,.061),'cut')
    standard(k,'steppe_nomad',(x,y-.081,1.149),.371,.566)
    _horsehair(k,x,y)
    _saddle(k,.176,-.708,.042,s=.674,blanket='bluecloth')
    arms(k,'steppe_nomad',.651,-.495,.193,count=3,height=.811)
    k.pot(-.699,-.773,.039,.094,.21,'clay')
    k.pot(-.486,-.793,.038,.074,.131,'iron')


def _prow(k,x,y,z,s):
    """The last reach of a crossed pole is cut into a notched beast's head."""
    outline=[(-.062,-.026),(.041,-.078),(.132,-.028),(.069,-.012),
             (.116,.014),(.144,.091),(.044,.104),(-.007,.152),(-.03,.071)]
    pts=[(x+s*u,y+.031,z+h) for u,h in outline]
    k.extrude(pts[::s],(0.,-.062,0.),'oak')
    for t in (-1,1):
        k.box((x+s*.06,y+t*.034,z+.061),(.034,.022,.029),'gold')


def _sail(k):
    x,y=-.075,.154
    for end in (-1,1):
        v=y+end*.61
        for s in (-1,1):
            a=(x+s*.665,v+s*.021,.029)
            b=(x-s*.151,v+s*.021,1.452)
            k.beam(a,b,.064,.074,'tar',True)
            _prow(k,*b,-s)
            k.box((x+s*.622,v,.11),(.104,.116,.127),'oak')
        k.box((x,v,1.211),(.164,.126,.084),'reed')
    k.beam((x,y-.735,1.222),(x,y+.715,1.222),.083,.077,'cut',True)
    for s in (-1,1):
        def point(d,t):
            sag=(1.-d*d)
            span=.649*t-.069*sin(t*tau*.5)*sag
            return (x+s*span,y+.611*d,
                    1.244-1.142*t-.114*sag*(.707-t*.419)+.015*sin(19*d)*t)
        for i in range(8):
            a,b=i*.25-1.,i*.25-.75
            m=('felt','madder','felt','team','team','felt','madder','felt')[i]
            for t,u in spans((0.,.11,.345,.611,.903,1.)):
                k.sheet([point(a,t),point(a,u),point(b,u),point(b,t)],m if t!=.903 else 'indigo')
            for t,u in spans((0.,.345,.611,1.)):
                k.beam(point(a,t),point(a,u),.015+t*.004,.012+.002*t,'cut')
        for d in (-.57,.54):
            a,b,h=point(d,.964)
            guy(k,(a,b,h),x+.847*s,b+.067*d)
        k.box((x+s*.631,y,.113),(.061,1.29,.075),'cut')
        # Two narrowing cloth wedges frame the dark triangular entry.
        def endcap(t,b):
            a,v,h=point(-1.,t)
            width=.643*t*(1.-.785*sin(t*2.49)**2)
            return a-s*width*b,v+.018*sin(t*11.3+b*2.45),h
        for t,u in spans((0.,.184,.379,.528,.749,.944,1.)):
            for a,b in spans((0.,.36,.69,.875,1.)):
                patch=[endcap(t,a),endcap(u,a),endcap(u,b)]
                if t:
                    patch.append(endcap(t,b))
                k.sheet(patch,'felt' if a<.875 else 'indigo')
    k.sheet([(x-.662,y+.58,.047),(x+.662,y+.58,.047),(x,y+.58,1.226)],'felt')
    # The shield rail is on the windward side, propped against both A-frames.
    for s in (-1,1):
        k.beam((x-.567,y+s*.54,.109),(x-.659,y+s*.54,.334),.058,.057,'oak')
    k.box((x-.655,y,.317),(.053,1.19,.067),'tar')
    for j in (-1,0,1):
        shield(k,'nordic_viking',x-.698,y+j*.375,.304,.17,-tau*.25,
               'team' if not j else 'madder' if j<0 else 'smoke')
    rug(k,x,.007,.847,1.069,'indigo','reed')
    chest(k,x+.107,.218,yaw=-.213)


def longship(k):
    _sail(k)
    kettle(k,-.431,-.693)
    arms(k,'nordic_viking',.495,-.627,-.159,height=.877,count=2)
    # An iron axe with a long lower beard shares the lance rack.
    k.beam((.432,-.551,.076),(.259,-.609,.823),.041,.043,'cut')
    k.box((.274,-.604,.764),(.082,.073,.109),'iron')
    blade=[(.269,.799),(.113,.847),(.107,.757),(.149,.617),(.18,.693),(.269,.726)]
    k.extrude([(u,-.604,h) for u,h in blade],(0.,-.033,0.),'iron')
    k.beam((.104,-.619,.752),(.152,-.619,.618),.034,.019,'quarry')
    x,y=.829,-.429
    k.beam((x,y,.017),(x,y,1.703),.037,.034,'oak')
    k.drum((x,y,1.684),.049,0.,.133,7,'gold')
    fly(k,'nordic_viking',x,y,1.612,.559,.355,yaw=2.651,fork=True)
