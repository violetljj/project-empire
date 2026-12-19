"""Ordu • a felt citadel in an oval wagon enclosure, tied down for winter.

The gallery is carried by an open timber lattice, never by a pair of
overscaled log cylinders. Three windswept tufts mark the command ger.
"""
from math import cos, sin, tau
from bastion_standards import standard
from keep_stone import courses, roundel, rake
from steppe_nomad import _fly, _tug


def enclosure(k):
    """Cut arrowslit-thin seams between seventy split logs, tied by two wales."""
    n = 82
    def on(i, d, h):
        a=tau*i/n
        return ((2.291+d)*sin(a), (.038-(2.215+d)*cos(a)), h)

    for j in range(4, n-3):
        rb = 1.09+.075*sin(j*3.11)+.042*sin(j*.94)+.291*(j%5==0)
        c = .484 if j%5 else .502
        def ring(d, z):
            return [on(j-c,d,z),on(j+c,d,z),on(j+c,d-.128,z),on(j-c,d-.128,z)]
        bottom = ring(.057,.126)
        shoulder = ring(.014,rb)
        k.join(bottom, shoulder, ('oak','cut','tar','oak','oak')[j%5])
        point=on(j,-.021,rb+.153+.047*sin(13.2*j))
        for i in range(4):
            k.panel([shoulder[i-1], shoulder[i], point], 'cut' if i==1 else 'oak')
        # Backing bank and inner guard path. A backing plank closes the hairline joints.
        k.panel([on(j-.5,-.071,.115),on(j+.5,-.071,.115),
                 on(j+.5,-.081,.944),on(j-.5,-.081,.944)], 'tar')
        lo, hi=j-.5,j+.5
        for d,z,e,h,mat in [(.153,.026,.115,.198,'sill'),(.115,.198,-.123,.385,'loam'),
                            (-.123,.385,-.352,.385,'oak'),(-.352,.385,-.382,.029,'tar')]:
            k.panel([on(lo,d,z), on(hi,d,z), on(hi,e,h), on(lo,e,h)],mat)
    for j in range(4, n-3, 3):
        a,b=j-.5,j+2.5
        for z in (.361,.879):
            k.beam(on(a,.081,z),on(b,.081,z),.077,.073,'tar')
        if j % 2:
            k.beam(on(j,.121,.058),on(j,.078,1.028),.083,.093,'oak')
            for z in (.363,.876):
                k.beam(on(j-.442,.137,z-.053),on(j+.417,.137,z+.04),.033,.034,'honey')
    for j in (9, 29, 54, 70):
        a=tau*j/n
        anchor=on(j,.159,1.11)
        standard(k,'steppe_nomad',anchor,.427,.653,(cos(a),sin(a)))


def yoke(k):
    """Overhead bow carries the fly. The raised gate leaves the stairs visible."""
    for s in (-1,1):
        for u in (.519,.758):
            x = s*u
            k.box((x,-2.121,.728),(.139,.161,1.396),'tar' if u<.6 else 'oak')
            for z in (.247,1.025,1.361):
                k.box((x,-2.121,z),(.154,.179,.061),'honey')
        k.box((s*.652,-2.146,.628),(.212,.103,1.139),'oak')
        k.beam((s*.914,-2.283,.071),(s*.562,-2.17,1.413),.127,.129,'cut',True)
        k.beam((s*.524,-2.136,.989),(s*.245,-2.128,1.289),.074,.075,'oak')
        k.beam((s*.564,-2.119,.119),(s*.749,-1.518,1.089),.089,.106,'oak')
        k.beam((s*.744,-1.503,.029),(s*.744,-1.503,1.819),.093,.097,'oak')
        for j in range(4):
            k.box((s*.659,-1.77,.226+j*.223),(.161,.674,.219),'oak' if j%2 else 'tar')
        k.beam((s*.749,-1.503,1.654),(s*.712,-2.292,1.438),.081,.082,'cut')
    k.box((0,-2.112,1.249),(1.702,.189,.122),'tar')
    k.box((0,-2.131,1.358),(1.904,.229,.098),'cut')

    def pt(u,v,d=0.):
        return (u*(1.002-.216*v), -2.428+.943*v,
                1.477+.271*u*u+.098*v-.368*v*(1.-v)-d)

    for j in range(8):
        a,b=j*.25-1,j*.25-.75
        for t in range(3):
            c,d=t/3,(t+1)/3
            k.sheet([pt(a,c),pt(b,c),pt(b,d),pt(a,d)],'linen')
        k.sheet([pt(a,0),pt(a,0,.097),pt(b,0,.097),pt(b,0)],'oxblood')
        k.beam(pt(a,0,.075),pt(b,0,.075),.035,.035,'honey')
    for s in (-1,1):
        k.beam(pt(s,0),pt(s,1),.052,.055,'oak')
        k.beam((s*.688,-2.119,1.369),pt(s,0),.071,.079,'tar')
    for j in range(-3,4):
        k.box((j*.132,-2.014,.054),(.123,.648,.041),'cut' if j%3==1 else 'oak')


def stand(k, x, y, deck, direction):
    """Open, braced observation deck. Two levels of spaced split birch poles."""
    for sx in (-1,1):
        for sy in (-1,1):
            a, b = x+.365*sx, y+.371*sy
            k.drum((a,b,.018),.108,.092,.229,6,'stone')
            k.beam((a,b,.183),(x+.257*sx,y+.247*sy,deck+.111),.108,.109,'tar',True)
            k.beam((x+.281*sx,y+.283*sy,deck-.517),
                   (x+.434*sx,y+.427*sy,deck-.022),.073,.076,'oak')
            for z in (1.276,deck-.199):
                k.box((x+.301*sx,y+.302*sy,z),(.151,.152,.097),'cut')
    for s in (-1,1):
        for j, (low,high) in enumerate(((.185,1.253),(1.253,deck-.107))):
            for t in (-1,1):
                r=.359-.049*j
                k.beam((x+s*r,y+t*r,low),(x+s*(r-.05),y-t*(r-.05),high),.064,.071,'oak')
                k.beam((x+t*r,y+s*r,low),(x-t*(r-.05),y+s*(r-.05),high),.061,.071,'cut')
            k.box((x+s*r,y,high),(.084,.793,.093),'tar')
            k.box((x,y+s*r,high),(.793,.084,.093),'tar')
    k.box((x,y,deck),(.937,.947,.112),'tar')
    k.box((x,y,deck+.175),(.859,.871,.252),'oak')
    for h, mat in ((.09,'cut'),(.301,'indigo'),(.347,'honey')):
        k.box((x,y,deck+h),(.914,.916,.053),mat)
    for i in range(8):
        a=tau*(i+.5)/8
        c,s=cos(a),sin(a)
        k.beam((x+c*.419,y+s*.419,deck+.202),
               (x+c*.475,y+s*.475,deck+.822),.062,.064,'tar')
    hem = [(x+.593*cos((j+.5)*tau/8), y+.593*sin((j+.5)*tau/8),
            deck+.796+.056*(j%2)) for j in range(8)]
    _fly(k,(x, y, deck+1.389),hem,braid='madder',simple=True)
    _tug(k,x,y,deck+1.413,.563)
    if direction < 0:
        standard(k,'steppe_nomad',(x-.482,y,deck+.289),.486,1.061,(0.,-1.))
    else:
        standard(k,'steppe_nomad',(x+.482,y,deck+.289),.473,.894,(0.,1.))
    standard(k,'steppe_nomad',(x,y-.493,deck+.299),.487,1.13)


def skirt(k,x,y):
    """Deep felt mantle; curved darts under tension meet a linen gutter."""
    n=20
    def p(i, t, lift=0.):
        a = (i-.5)*tau/n
        r = .521+.892*t+.039*sin(2*a)*t
        h = 3.617-.985*t-.196*sin(2.906*t)+.034*sin(5*a)*t
        return x+r*sin(a), y-r*cos(a), h+lift

    def hoop(t):
        return [p(j,t) for j in range(n)]

    prev=hoop(0.)
    for t,mat in ((.141,'bluecloth'),(.187,'honey'),(.347,'felt'),(.654,'felt'),(.814,'felt'),
                  (.846,'linen'),(.948,'madder'),(.972,'linen'),(1.,'felt')):
        upper=hoop(t)
        k.join(upper,prev,mat)
        prev=upper
    for i in range(n):
        # Segmented folds at the hem, and lozenge patches sewn into the band.
        k.sheet([p(i,1.),p(i,1.,-.128),p(i+1,1.,-.128),p(i+1,1.)],'oxblood')
        k.panel([p(i,.896,.028),p(i+.5,.944,.029),
                 p(i+1,.896,.029),p(i+.5,.849,.031)],'linen')
        if i%2:
            continue
        for a,b in zip((0.,.187,.347,.654),(.187,.347,.654,1.)):
            k.beam(p(i,a,.018),p(i,b,.018),.031,.034,'cut')
        a=(i-.5)*tau/n
        # Guy ropes are tied to the ring beam, not hanging in empty space.
        low=(x+1.318*sin(a),y-1.318*cos(a),1.261)
        k.beam(low,p(i,1.),.031,.029,'cut')
    k.panel([p(i,1.,-.129) for i in range(n)][::-1],'shade')


def command(k):
    x,y=0.,.397
    ring=roundel(x,y,20)
    courses(k,ring,[(.024,1.406,None),(.271,1.38,'loam'),(.781,1.13,'stone'),
                    (.901,1.178,'sill'),(1.01,1.349,'tar'),(1.102,1.349,'oak'),
                    (1.147,1.375,'cut')],top=True)
    # Axle-sized braces and a stockade balcony between dais and ger.
    for j in range(20):
        a=(j+.5)*tau/20
        c,s=cos(a),sin(a)
        k.beam((x+c*1.246,y+s*1.246,.413),(x+c*1.302,y+s*1.302,1.101),.106,.114,'tar')
        if j in (13,14,15,16):
            continue
        k.beam((x+c*1.273,y+s*1.273,1.123),(x+c*1.273,y+s*1.273,1.554),.078,.08,'cut')
        b=(j+1.5)*tau/20
        k.beam((x+c*1.273,y+s*1.273,1.507),
               (x+cos(b)*1.273,y+sin(b)*1.273,1.507),.064,.062,'oak')
    courses(k,ring,[(1.139,1.132,None),(1.267,1.156,'tar'),(1.559,1.157,'felt'),
                    (1.652,1.158,'indigo'),(2.134,1.173,'felt'),(2.23,1.171,'cut'),
                    (2.521,1.182,'shade'),(2.608,1.215,'oak')])
    for j in range(16):
        a,b=(j-.5)*tau/16,(j+.5)*tau/16
        def at(u,z):
            return x+1.196*sin(u),y-1.196*cos(u),z
        k.beam(at(a,1.155),at(a,2.589),.059,.067,'oak')
        if j:
            k.beam(at(a,2.203),at(b,2.539),.036,.037,'cut')
            k.beam(at(b,2.203),at(a,2.539),.036,.037,'cut')
    k.box((0,-.797,1.672),(.719,.127,1.052),'oxblood')
    k.door(0.,-.867,1.159,.549,.882)
    k.cloth((0,-.958,2.314),1.039,.562,.156,.047,'madder','honey')
    for s in (-1,1):
        k.box((s*.422,-1.117,1.684),(.061,.064,1.119),'tar')
        k.beam((s*.417,-1.117,2.153),(s*.418,-.703,2.294),.063,.062,'cut')
    rake(k,0.,-1.834,.692,.954,1.095,9,'oak','cut')
    skirt(k,x,y)
    # Open smoke crown, capped by a second wind hood and a tall horse-tail.
    k.drum((x,y,3.543),.581,.548,.144,16,'cut')
    k.drum((x,y,3.685),.427,.412,.023,12,'shade')
    for j in range(8):
        a=j*tau/8
        k.beam((x+.477*cos(a),y+.477*sin(a),3.664),
               (x+.366*cos(a),y+.366*sin(a),3.954),.057,.063,'oak')
    k.drum((x,y,3.881),.639,.639,.091,16,'indigo')
    k.drum((x,y,3.972),.644,.124,.297,16,'felt')
    k.drum((x,y,4.229),.123,.073,.184,8,'gold')
    _tug(k,x,y,4.395,1.367)


def ordu(k):
    enclosure(k)
    yoke(k)
    command(k)
    stand(k,-1.697,-.746,2.287,-1)
    stand(k,1.701,-.669,2.581,1)
