"""The wind fair, felt hearths and a council that travels on high wheels."""
from math import cos, sin, tau, hypot
from steppe_nomad_goods import display, saddle_cloth
from steppe_nomad_workyards import fullery, saddlery


def _span(k, a, b, w, mat):
    k.beam(a, b, w, w, mat)


def _fly(k, peak, edges, inner=(), braid='madder', simple=False):
    """Cut gores between a mast and tensioned corners; meet along shared valleys."""
    x, y, z = peak
    for i, a in enumerate(edges):
        b = edges[(i+1) % len(edges)]
        length = hypot(b[0]-a[0], b[1]-a[1])
        steps = max(2, int(length*(2.5 if simple else 4)+.5))

        def cloth(t, u, lift=0.):
            # The crowned part falls steeply; warp tension flattens the hem.
            ex, ey, ez = (v+(w-v)*u for v, w in zip(a, b))
            ez -= 4*u*(1-u)*min(.157, length*.102)
            wrinkle = sin(tau*u*steps*.25)*.053*t*4*u*(1-u)*(1-t)
            return (x+t*(ex-x), y+t*(ey-y),
                    z+(ez-z)*t*(1.82-.82*t)+lift+wrinkle)

        for j in range(steps):
            u, v = j/steps, (j+1)/steps
            k.sheet([peak, cloth(.3, u), cloth(.3, v)], 'felt')
            for p, q, mat in ((.3, .73, 'felt'), (.73, .8, 'linen'),
                              (.8, .93, braid if i not in inner else 'felt'), (.93, 1, 'felt')):
                k.sheet([cloth(p,u), cloth(q,u), cloth(q,v), cloth(p,v)], mat)
            if i not in inner:
                # Broken rows of woven lozenges, not a hard painted stripe.
                mid = (u+v)*.5
                k.panel([cloth(.812, mid,.016), cloth(.87,u,.016),
                         cloth(.918,mid,.016), cloth(.87,v,.016)], 'felt')
                h = .042+.015*((j+1) % 3)
                k.sheet([cloth(1,u), cloth(1,u,-h), cloth(1,v,-h), cloth(1,v)], 'linen')
        for p,q in ((0.,.3),(.3,.73),(.73,1.)):
            _span(k, cloth(p,0,.006), cloth(q,0,.006), .017, 'cut')
    k.drum((x,y,z-.04), .047, .033, .108, 7, 'cut')
    k.drum((x,y,z+.06), .041, .026, .042, 7, 'gold')


def _guy(k, top, pad=.048, stake=True):
    a,b,z = top
    foot = (a*1.055, b*1.046, pad)
    _span(k, foot, (a,b,z+.043), .061, 'oak')
    if stake:
        u, v = a*1.126, b*1.16
        _span(k, (a,b,z-.018), (u,v,pad+.09), .021, 'cut')
        _span(k, (u,v,pad), (u,v,pad+.17), .051, 'tar')
    k.drum((a,b,z-.12), .048, .052, .056, 6, 'honey')


def _tug(k, x, y, z, s=1.):
    """A forked horsehair standard with two unequal, wind-combed locks."""
    def pt(u,v,w):
        return x+s*u, y+s*v, z+s*w
    for a,b in [((0,0,-.12),(0,0,.26)), ((0,0,.18),(-.16,0,.34)),
                ((-.16,0,.34),(-.18,0,.46)), ((0,0,.2),(.18,0,.39)),
                ((.18,0,.39),(.19,0,.55)), ((-.115,0,.31),(-.067,0,.423))]:
        _span(k,pt(*a),pt(*b),.036*s,'cut')
    for a in [.08,.155,.195]:
        k.drum(pt(0,0,a),.058*s,.049*s,.048*s,8,'gold')
    for i, mat in enumerate(('tar','bluecloth','shade')):
        tail = [(.19,.49),(.36,.56),(.62,.49),(.78,.5),(.99-i*.08,.56-i*.076)]
        for j, ((u,h),(v,l)) in enumerate(zip(tail,tail[1:])):
            d, e = .068*(1-j/5), .068*(1-(j+1)/5)
            w = -.029*i+.019*j
            k.sheet([pt(u,w,h-i*.056), pt(u,w,h-d-i*.056),
                     pt(v,w+.019,l-e-i*.056), pt(v,w+.019,l-i*.056)], mat)


def _rug(k, x,y,z,w,h,mat):
    """A fringed hanging rug; centre raised a little over the rail."""
    _span(k,(x-w*.66,y,z),(x+w*.66,y,z),.037,'cut')
    def at(t,d):
        return (x+w*t, y-.03-h*.04*sin(d*2.4)+.018*cos(11*t), z-h*d-.04*t*t)
    for i in range(5):
        a,b = i/5-.5,(i+1)/5-.5
        for p,q,m in [(0,.13,'linen'),(.13,.81,mat),(.81,.91,'honey'),(.91,1,mat)]:
            k.sheet([at(a,p),at(a,q),at(b,q),at(b,p)], m)
        k.sheet([at(a,1), at(a,1.09), at(a+.07,1.09),at(a+.07,1)],'linen')


def _roll(k,x,y,z,r,mat):
    def end(a, d):
        return [(x+cos(j*tau/8)*a,y+d,z+r+sin(j*tau/8)*a) for j in range(8)]
    k.extrude(end(r,.22),(0,-.44,0),mat)
    k.panel(end(.72*r,-.222),'straw')
    k.panel(end(.44*r,-.225),mat)
    k.panel(end(.21*r,-.228),'shade')
    for t in [-.127,.118]:
        k.join(end(1.03*r,t),end(1.03*r,t-.029),'oak')


def _saddle(k,x,y,z,s=1.,across=False,blanket=None):
    # Forked legs, oiled hide draped over the cross rail and hanging stirrups.
    def pt(u,v,w):
        return (x+v*s,y-u*s,z+w*s) if across else (x+u*s,y+v*s,z+w*s)
    for side in [-1,1]:
        for t in [-1,1]:
            _span(k,pt(side*.21,t*.18,0),pt(side*.21,0,.61),.05*s,'oak')
    _span(k,pt(-.34,0,.59),pt(.34,0,.59),.074*s,'cut')
    if blanket:
        saddle_cloth(k,pt,blanket)
    for side in [-1,1]:
        for a,b in [(-.29,-.18),(-.18,.13),(.13,.27)]:
            def edge(t,v):
                return pt(t,side*v*.21,.645+1.02*t*t-v*v*.207)
            for p,q in [(0,.6),(.6,1)]:
                k.sheet([edge(a,p),edge(b,p),edge(b,q),edge(a,q)], 'oxblood' if p else 'oak')
        _span(k,pt(0,side*.19,.51),pt(.03,side*.21,.18),.029*s,'tar')
        _span(k,pt(-.04,side*.21,.18),pt(.107,side*.21,.18),.033*s,'gold')
        if side<0 and (not across or blanket):
            start=len(k.verts)
            k.arch((.03,-.211,.18),.055,.017,.031,'gold',n=5)
            for j in range(start,len(k.verts)):
                k.verts[j]=pt(*k.verts[j])


def _fair(k):
    # Three masts share two valleys. The central opening is a clear aisle.
    a,b,c,d = (-1.24,-1.04,1.13),(-.31,-1.10,1.22),(.37,-1.08,1.29),(1.23,-1.06,1.11)
    e,f,g,h = (1.22,.83,1.14),(.46,1.16,1.25),(-.89,1.21,1.08),(-1.27,.63,1.17)
    _fly(k,(-.13,.36,2.20),[b,c,f,g,h],(1,4))
    _fly(k,(-.88,-.48,1.71),[a,b,h],(1,))
    _fly(k,(.84,-.24,1.98),[c,d,e,f],(3,))
    for corner in [a,b,c,d,e,f,g,h]:
        _guy(k, corner, stake=corner not in [b,c])
    for x,y,z in [(-.13,.36,2.20),(-.88,-.48,1.71),(.84,-.24,1.98)]:
        _span(k,(x,y,.048),(x,y,z),.072,'oak')
    _tug(k,-.13,.36,2.20)
    for v,w in [(e,f),(f,g),(g,h)]:
        k.sheet([v,w,(w[0],w[1],.16),(v[0],v[1],.13)],'linen')
        _span(k,(v[0],v[1],.21),(w[0],w[1],.97),.039,'cut')
        _span(k,(v[0],v[1],.97),(w[0],w[1],.21),.039,'cut')
    _span(k,(-1.28,-1.04,1.01),(-.31,-1.1,1.07),.052,'cut')
    _span(k,(.37,-1.08,1.08),(1.24,-1.06,1.01),.052,'cut')
    _rug(k,1.028,-1.08,1.033,.33,.59,'team')
    _rug(k,-.9,.19,1.02,.47,.62,'wine')
    for x in [-1.13,-.67]:
        _span(k,(x,.19,.051),(x,.19,1.08),.036,'oak')
    _saddle(k,-.787,-.786,.054,1.10,blanket='bluecloth')
    _saddle(k,-1.16,-.14,.056,.877,True,'wine')
    display(k)
    k.crate(-.91,-1.242,.049,.49,.286,.224)
    k.crate(.77,-.61,.052,.61,.49,.255)
    for x,z,mat in [(.48,.053,'bluecloth'),(.715,.053,'madder'),(.60,.266,'smoke')]:
        _roll(k,x,-1.16,z,.112,mat)
    for i,mat in enumerate(('felt','honey','bluecloth','wine')):
        k.box((.81,-.61,.331+i*.052),(.46-.019*i,.325,.05),mat)
    for i in range(3):
        k.pot(1.11,.12+i*.27,.049,.13,.23+i*.052,'clay' if i else 'smoke')
    k.box((0,-.681,.056),(.457,1.354,.015),'indigo')
    for side in [-1,1]:
        k.box((side*.18,-.681,.067),(.036,1.346,.008),'honey')
    for j in range(3):
        k.box((0,-1.27+j*.054,.067),(.329,.023,.008),'madder' if j==1 else 'linen')


def _lodge(k,x,y,z,r,wall,rise,band,eye=.18,n=16,clerestory=False):
    """A lattice drum built for dismantling. Felt wraps stop below the smoke hole."""
    def point(i,rad,h):
        angle = tau*i/n
        return x+rad*cos(angle),y+rad*sin(angle),z+h

    def hoop(rad,h):
        return [point(i,rad,h) for i in range(n)]
    k.join(hoop(.945*r,0),hoop(.956*r,wall),'felt')
    for t,s,mat in [(0,.082,'tar'),(.154,.209,band),(.67,.73,'oak'),(.898,1,'cut')]:
        k.join(hoop(.963*r,t*wall),hoop(.963*r,s*wall),mat)
    for i in range(n):
        if not clerestory:
            _span(k, point(i,.972*r,wall*.71),point(i+1,.972*r,wall*.92),.028,'oak')
        if i%2==0:
            _span(k,point(i,.961*r,.03),point(i,.972*r,wall),.036,'cut')
    prev = hoop(r*eye,wall+rise)
    for t,mat in [(.29,'felt'),(.69,'felt'),(.76,'linen'),(.877,band),(.963,'felt'),(1,'oak')]:
        q=hoop(r*(eye+t*(1-eye)),wall+rise*(1-t)*(1-.285*t))
        k.join(q,prev,mat)
        prev=q
    k.join(hoop(r,wall-.06),prev,band)
    k.join(hoop(.939*r,wall-.06),hoop(r,wall-.06),'shade')
    for i in range(0,n,2):
        a = point(i,r*eye,wall+rise+.015)
        b = point(i,r*(eye+(1-eye)*.5),wall+.428*rise+.016)
        c = point(i,r,wall+.014)
        for u,v in [(a,b),(b,c)]:
            _span(k,u,v,.024,'cut')
        if i != n*3//4:
            _span(k, c, point(i,r*.958,wall*.205),.021,'oak')
    ztop = z+wall+rise
    k.drum((x,y,ztop-.019),r*eye*1.15,r*eye,.069,n,'cut')
    k.drum((x,y,ztop+.05),r*eye*.74,r*eye*.74,.007,n,'shade')
    if clerestory:
        return
    k.door(x,y-r*.956,z+.011,.68*r,wall*.86)
    for side in [-1,1]:
        _span(k,(x+side*r*.35,y-r*.975,z),(x+side*r*.35,y-r*.97,z+wall*.87),.057,'oxblood')


def _wheel(k,x,y,r):
    def ring(dx,rad):
        return [(x+dx,y+rad*cos(i*tau/12),.053+r+rad*sin(i*tau/12)) for i in range(12)]
    k.join(ring(-.041,r),ring(.041,r),'iron')
    k.join(ring(.041,r*.79),ring(-.041,r*.79),'cut')
    for sign in [-1,1]:
        inside, outside = ring(sign*.041,r*.79),ring(sign*.041,r)
        if sign<0:
            inside,outside=outside,inside
        k.join(outside,inside,'oak')
    for i in range(4):
        a=tau*i/8
        _span(k,(x,y+r*.85*cos(a),.053+r+r*.85*sin(a)),
              (x,y-r*.85*cos(a),.053+r-r*.85*sin(a)),.037,'cut')
    _span(k,(x-.088,y,r+.053),(x+.088,y,r+.053),.101,'tar')


def _chassis(k,deck,y,z,r,wall,wheel,small=False):
    """Full through-axles and a pair of draw shafts flank the boarding stair."""
    hub=.053+wheel
    offset=r*.626
    beam=.073 if small else .137
    for v in [y-offset,y+offset]:
        k.box((0,v,hub),(2*deck+.122,beam*1.26,beam),'tar')
        for sign in [-1,1]:
            _wheel(k,sign*(deck+.051),v,wheel)
            # The curved felt shell is lashed down to each axle saddle.
            _span(k,(sign*(deck-.041),v,z),(sign*r*.737,v,z+wall*.819),
                  beam*.45,'oak')
    for sign in [-1,1]:
        x=sign*(deck-.054)
        low=max(.035+.5*beam,z-1.4*beam)
        k.box((x,y,low),(1.24*beam,1.98*r,beam),'tar')
        for t in [-1,1]:
            _span(k,(x,y+t*offset,hub),(x,y,low),beam*.85,'cut')
            k.box((x,y+t*offset,hub),(beam*1.44,beam*1.62,beam*1.38),'oak')
        start=(sign*deck*.697,y-offset,hub)
        tip=(sign*(.441 if small else .803),-.94 if small else -1.737,max(.131,hub*.65))
        _span(k,start,tip,.065 if small else .098,'cut')
        k.drum((tip[0],tip[1],tip[2]-.063),.049 if small else .072,
               .047 if small else .066,.125,6,'iron')


def _step(k,x,y,width,count,rise):
    for i in range(count):
        z=(count-i)*rise
        k.box((x,y-.118*i,.039+z*.5),(width,.126,z),'oak')
        k.box((x,y-.118*i,.041+z),(width+.032,.144,.022),'cut')


def _hearth(k, x,y):
    k.drum((x,y,.048),.159,.145,.092,8,'stone')
    k.drum((x,y,.141),.098,.08,.036,8,'amber')
    for sign in [-1,1]:
        _span(k,(x+sign*.157,y,.061),(x,y,.542),.027,'tar')
    _span(k,(x,y,.534),(x,y,.379),.013,'iron')
    k.pot(x,y,.201,.108,.191,'iron')


def _house(k,variant):
    if variant=='v2':
        fullery(k)
        _roll(k,-.808,.38,.048,.116,'smoke')
        _roll(k,-.816,.392,.278,.087,'linen')
        _span(k,(.402,-.512,1.165),(.402,-.209,1.176),.033,'oak')
        _rug(k,.602,-.512,1.165,.317,.513,'team')
        return
    if variant=='v3':
        _lodge(k,.371,.412,.044,.535,.598,.449,'smoke',n=12)
        _saddle(k,-.544,-.622,.049,.79,blanket='wine')
        saddlery(k)
        _span(k,(-.539,-.536,1.21),(-.539,-.536,1.941),.039,'oak')
        for a,b in [(-.536,-.36),(-.36,-.187)]:
            def hem(u,z):
                return u,-.519+.031*sin(17*u),z+.042*sin(u*11)
            k.sheet([hem(a,1.69),hem(b,1.69),hem(b,1.884),hem(a,1.884)],'team')
        return
    level = ['tier1','','tier3'].index(variant)
    r = [.587,.691,.711][level]
    z = [.032,.072,.237][level]
    wall = [.618,.75,.788][level]
    x = [.153,.069,0][level]
    y = [.214,.194,.174][level]
    top = z+wall+[.494,.595,.666][level]
    _lodge(k,x,y,z,r,wall,top-wall-z,['madder','bluecloth','oxblood'][level],n=12 if not level else 16)
    if level<2:
        _hearth(k,-.695,-.583)
        _saddle(k,-.784,.18,.052,.652 if level else .795,True)
        k.pot(.719,-.39,.052,.135,.252)
        k.cloth((x,y-r-.144,z+wall+.05),.712,.391,.104,.044,'felt','madder')
        for side in [-1,1]:
            _guy(k,(x+side*.355,y-r-.339,z+wall-.047),stake=False)
        _rug(k,x+.439,y-r-.329,z+wall-.078,.22,.365,'team')
        _span(k,(x-.138,y,top-.078),(x-.138,y,top+.297),.034,'oak')
        _span(k,(x-.138,y,top+.297),(x+.177,y,top+.297),.025,'cut')
        k.sheet([(x-.14,y,top+.297),(x+.17,y,top+.297),(x+.21,y-.04,top+.177),
                 (x-.14,y,top+.124)],'wine' if not level else 'smoke')
        if level:
            k.drum((x,y,.033),r*.985,r*.961,.048,16,'tar')
            # A travelling harness repairer keeps a second fly above the stand.
            _fly(k,(-.627,.235,1.168),
                 [(-.926,-.186,.756),(-.461,-.179,.987),(-.472,.612,.964),
                  (-.926,.61,.704)],(1,),'bluecloth',True)
            for yy,zz in [(-.186,.756),(.61,.704)]:
                _span(k,(-.926,yy,.045),(-.926,yy,zz+.05),.047,'cut')
            _step(k,x,-.89,.41,1,.044)
            k.crate(.695,-.724,.049,.31,.245,.237)
        else:
            _roll(k,-.464,-.158,.048,.11,'indigo')
            # A strip of patchwork hangs from a low windbreak.
            for i in range(4):
                _span(k,(-.873+i*.236,.688,.046),(-.844+i*.232,.688,.532+i*.017),.041,'oak')
            for h in [.182,.381]:
                _span(k,(-.89,.668,h),(-.081,.668,h+.024),.047,'cut')
            _rug(k,-.652,.657,.408,.321,.274,'wine')
            for j in range(4):
                k.box((x,-.424-j*.105,.059),(.407,.098,.021),'oak' if j%2 else 'cut')
    else:
        k.box((0,.144,.182),(1.59,1.585,.108),'tar')
        _chassis(k,.795,y,z,r,wall,.197,True)
        _fly(k,(.038,-.54,1.374),[(-.583,-.857,.914),(.588,-.857,.914),
                                 (.476,-.249,1.092),(-.47,-.249,1.092)],(2,),simple=True)
        for side in [-1,1]:
            _guy(k,(side*.58,-.862,.91),stake=False)
        _rug(k,.597,-.849,.904,.263,.465,'team')
        _step(k,0,-.674,.63,3,.061)
        _tug(k,0,.174,top,.785)
        k.crate(-.752,-.749,.053,.277,.224,.228)


def _council(k,variant):
    tier = ['dark','feudal','castle'].index(variant)
    r = [1.112,1.253,1.341][tier]
    y = [.448,.385,.364][tier]
    z,wall,rise = [(.207,1.128,.886),(.353,1.224,1.023),(.483,1.375,1.08)][tier]
    edge = [.192,.24,.365][tier]
    top = z+wall+rise
    colour = ['madder','bluecloth','wine'][tier]
    deck = r+.151
    k.box((0,y,z-.076),(2*deck,2*deck,.152),'oak')
    for side in [-1,1]:
        k.box((side*(deck-.059),y,z-.056),(.119,deck*2,.128),'cut')
    _chassis(k,deck,y,z,r,wall,[.209,.317,.384][tier])
    _lodge(k,0,y,z,r,wall,rise,colour,edge,20)
    if tier:
        # Raised speaking gallery over the compression ring, covered by a second sail.
        upper_r=r*edge*1.11
        h=.282 if tier==1 else .447
        k.drum((0,y,top+.006),upper_r*.82,upper_r*.82,h,12,'tar')
        for i in range(10):
            a=tau*i/10
            _span(k,(upper_r*.92*cos(a),y+upper_r*.92*sin(a),top),
                  (upper_r*cos(a),y+upper_r*sin(a),top+h),.051,'gold')
        _lodge(k,0,y,top+h-.11,upper_r*1.18,.115,.27 if tier==1 else .456,
               colour,.193,12,True)
        top+=h+(.27 if tier==1 else .456)
    _tug(k,0,y,top,1.035 if tier else .962)
    front = [-.63,-.758,-.892][tier]
    crest = z+wall
    a,b = (.957+tier*.17), 1.432+tier*.052
    _fly(k,(.084,front-.36,crest+.395),
         [(-a,-b,crest-.208),(a,-b,crest-.208),(.731,front+.16,crest+.077),
          (-.731,front+.16,crest+.077)],(2,),colour)
    for side in [-1,1]:
        _guy(k,(side*a,-b,crest-.208))
        _rug(k,side*(a-.112),-b-.022,crest-.394,.408,.692,'team' if side==-1 else colour)
        k.crate(side*(a+.16),-1.03,.051,.435,.36,.333)
        if tier:
            _saddle(k,side*1.675,-1.313,.049,.73)
        if tier==2:
            _span(k,(side*1.699,-.755,.045),(side*1.699,-.755,2.183),.073,'cut')
            _rug(k,side*1.699,-.77,2.016,.384,.896,colour)
    _step(k,0,y-deck-.08,.944+tier*.138,3+tier,(z-.05)/(3+tier))
    k.box((0,-1.719,.058),(.882,.481,.015),'madder')
    for side in [-1,1]:
        k.box((side*.354,-1.719,.068),(.041,.472,.012),'straw')


def build(k, role, variant):
    if role=='market':
        _fair(k)
    elif role=='house':
        _house(k,variant)
    else:
        _council(k,variant)
