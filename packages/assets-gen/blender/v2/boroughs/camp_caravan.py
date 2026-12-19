"""A black double-peak fly and a guild baggage train opened out under canvas."""
from math import cos, pi, sin

from camp_kit import arms, chest, kettle, roll, rug
from camp_standards import colour, fly, guy, rope, spans, tieback
from siege_fittings import carriage


def _blackfly(k):
    """Two high saddles share one valley. The long slope goes to the ground."""
    us=(-1.,-.889,-.761,-.649,-.547,-.437,-.208,0.,.208,.437,.547,.649,.761,.889,1.)
    vs=(-1.,-.861,-.724,-.49,-.245,0.,.18,.424,.647,.743,.819,.94,1.)
    def point(u,t):
        d=abs(t)
        h=1.38-.234*(1.-(u/.547)**2) if abs(u)<=.547 else 1.38-.591*((abs(u)-.547)/.453)**.765
        cord=.835-.242*abs(u)**1.73 if t<0 else .127+.115*abs(u)
        return (.756*u+.037*t, .128+t*(.606 if t<0 else .724),
                h*(1.-d)+cord*d-.532*d*(1.-d))
    for a,b in spans(us):
        for t,v in spans(vs):
            d=abs(a+b)
            tone='indigo' if d<1.52 else 'smoke'
            if .889<d<1.13 or d<.233:
                tone='felt'
            if t in (-1.,.647,.94):
                tone='honey'
            elif t in (-.861,.743):
                tone='team'
            k.sheet([point(a,t),point(b,t),point(b,v),point(a,v)],tone)
        for t in (-1.,0.,1.):
            k.beam(point(a,t),point(b,t),.021+.003*b,.023,'cut')
        if a<0.:
            continue
        def rear(u,d):
            x,y,z=point(u,1.)
            return x,y,z*(1.-d)+.033*d
        for s in (-1,1):
            k.sheet([rear(a*s,0.),rear(b*s,0.),rear(b*s,1.),rear(a*s,1.)],'madder')
    for s in (-1,1):
        x,y,z=point(s*.547,0.)
        k.beam((x+.012*s,y,.016),(x,y,z+.037),.059,.061,'tar')
        k.drum((x,y,z+.023),.064,.041,.099,8,'gold')
        for t in (-1.,0.,1.):
            u,v,h=point(s,t)
            k.beam((u*.97,v,.019),(u,v,h+.083),.041,.048,'cut')
            guy(k,(u,v,h-.023),s*.932,v+(.069 if t>=0. else -.086))
        for a,b in spans(vs):
            k.beam(point(.547*s,a),point(.547*s,b),.018+.003*a,.017+.002*a,'reed')
            def flap(t,d):
                u,v,h=point(s,t)
                # Keep the swept hem below the 0.593-high front corner.
                return u+.016*sin(19*t+2*d),v,h*(1.-d)+(.079+.469*max(-t,0.)**2)*d
            for m,n in spans((0.,.248,.723,.881,1.)):
                k.sheet([flap(a,m),flap(b,m),flap(b,n),flap(a,n)],
                        'madder' if m==.723 else 'felt' if m==.881 else 'smoke')
        u,v,h=point(.547*s,-1.)
        k.beam((u,v,.018),(u,v,h+.034),.044,.041,'oak')
        tieback(k,(u,v,h-.015),(.127*s,v,.812),.091,'madder','honey')
    u,v,h=point(-.547,0.)
    k.drum((u,v,h+.112),.029,.023,.431,7,'oak')
    k.drum((u,v,h+.522),.045,0.,.087,7,'gold')
    fly(k,'desert_oasis',u,v,h+.492,.695,.351,yaw=-.316,fork=True)


def dune(k):
    _blackfly(k)
    rug(k,-.017,-.167,1.16,.916,'madder','honey')
    roll(k,-.179,.172,.046,.49,.089,'indigo')
    chest(k,.174,-.073,medical=True)
    kettle(k,.541,-.717)
    arms(k,'desert_oasis',-.554,-.704,-.127,height=.84,r=.174)
    k.pot(-.21,-.673,.044,.104,.175,'turquoise')
    k.pot(-.042,-.739,.044,.087,.232,'clay')


def _hood(k,x,y,z):
    """A wagon hood over five bent iron bows. The end hoop is a true opening."""
    def arc(i,d):
        a=i*pi/12
        sag=sin(2*pi*d)**2
        r=.417-.035*sag
        return x+r*cos(a),y+.556*d,z+.419+.481*sin(a)-.057*sag
    for j in range(-8,8):
        a,b=j*.125,(j+1)*.125
        for i in range(12):
            tone='smoke' if (j//4)%2 else 'linen'
            if i in (0,11):
                tone='team'
            elif i in (1,10):
                tone='honey'
            elif j in (-2,-1,0,1):
                tone='indigo'
            k.sheet([arc(i,a),arc(i+1,a),arc(i+1,b),arc(i,b)],tone)
        for s,i in [(-1,12),(1,0)]:
            def side(t):
                u,v,h=arc(i,t)
                return u,v,h-.339
            k.sheet([side(a),side(b),arc(i,b),arc(i,a)],'felt')
    for d in (-1.,-.5,0.,.5,1.):
        for j in range(12):
            k.beam(arc(j,d),arc(j+1,d),.036+.002*(j%2),.044,'iron')
        for s in (-1,1):
            p=x+s*.417
            k.box((p,y+d*.556,z+.213),(.049,.048,.469),'oak')
            k.box((p,y+d*.556,z+.405),(.068,.077,.091),'gold')
    for s in (-1,1):
        k.box((x+s*.402,y,z+.083),(.073,1.182,.236),'tar')
        k.box((x+s*.402,y,z+.196),(.085,1.181,.051),'cut')
        tieback(k,arc(12 if s<0 else 0,-1.),(x+.117*s,y-.556,z+.596),z+.047,'smoke','honey')
        k.beam((x+s*.193,y-.524,z+.716),arc(6-2*s,-1.),.041,.028,'tar')
    roll(k,x,y-.525,z+.642,.663,.078,'felt')
    # Canvas closes only the back; spare hoops, chests and blankets ride inside.
    k.sheet([(x-.39,y+.536,z),(x+.39,y+.536,z)]+
            [(u,v-.02,h) for u,v,h in (arc(i,1.) for i in range(13))],'felt')
    for s in (-1,1):
        k.beam((x+s*.395,y+.562,z+.067),(x,y+.571,z+.784),.039,.031,'tar')
    k.box((x,y+.549,z+.141),(.814,.067,.327),'oak')
    chest(k,x,y+.071,z+.012,medical=True)
    roll(k,x,y-.174,z+.021,.508,.106,'wine')


def _wing(k,x,y,z):
    """An extra length of oiled cloth pulls out to shade the west wheels."""
    def panel(t,d):
        return (x-.409-.674*d,y+t*.484,
                z+.471-.129*d-.314*d*(1-d)-.084*(1.-t*t))
    for j in range(8):
        a,b=j*.25-1.,j*.25-.75
        for d,e in spans((0.,.189,.491,.776,.944,1.)):
            mat='team' if d==.776 else 'honey' if d==.944 else 'smoke' if j%3 else 'indigo'
            k.sheet([panel(a,d),panel(a,e),panel(b,e),panel(b,d)],mat)
        k.beam(panel(a,1.),panel(b,1.),.032,.031+.003*a,'cut')
    for s in (-1,1):
        u,v,h=panel(s,1.)
        k.beam((u,v,.018),(u,v,h+.04),.052,.054,'tar')
        guy(k,(u,v,h),-.934,v+.122*s)
        rope(k,panel(s,0.),panel(s,1.),.081,.017,'honey')
    roll(k,-.457,.221,.032,.434,.121,'madder',yaw=1.55)
    roll(k,-.671,.264,.038,.457,.09,'linen',yaw=1.55)


def wagon(k):
    x,y=.28,.162
    z=carriage(k,x,y,.953,.796,.208,wood='tar')
    k.box((x,y,z-.023),(.903,1.135,.055),'oak')
    _hood(k,x,y,z)
    _wing(k,x,y,z)
    for s in (-1,1):
        k.beam((x+.264*s,-.872,.042),(x+.264*s,-.366,z),.061,.071,'tar')
    for i in range(4):
        k.box((x,-.815+.116*i,.109+i*.082),(.562,.123,.052),'cut')
    arms(k,'ironforge_guild',-.406,-.619,-.316,count=3,r=.169,height=.883)
    colour(k,'ironforge_guild',.761,-.491,1.43,.341,.522,yaw=-.27)
