"""Horn-bow pavilion, travelling wicker stores and the keelwrights of the fjord."""
from math import cos, pi, sin, tau
from works import spindle, wheel, boulder


def _rod(k, a, b, w, mat='oak'):
    k.beam(a,b,w,w,mat)


def _curve(k, points, w, m='oak'):
    for a,b in zip(points,points[1:]):
        _rod(k,a,b,w,m)


def _badge(k,x,y,z,w,h):
    """An owner's split cloth hangs from a peg; leave the main roof unpainted."""
    _rod(k,(x-.61*w,y,z),(x+.61*w,y,z),.034,'cut')
    def p(i,t):
        return x+w*(.25*i-.5+.127*t*t), y-.061*t+.025*t*cos(2*i+t), z-t*h
    for i in range(4):
        v = [1,.879,.645,.943,.989]
        k.sheet([p(i,0),p(i,.09),p(i+1,.09),p(i+1,0)],'linen')
        k.sheet([p(i,.09),p(i,v[i]),p(i+1,v[i+1]),p(i+1,.09)],'team')


def _standard(k,x,y,z,m):
    _rod(k,(x,y,.041),(x,y,z+.221),.069,'oak')
    _badge(k,x,y-.027,z,.344,.672)
    k.drum((x,y,z+.119),.062,.074,.057,7,'gold')
    k.drum((x,y,z+.174),.063,0,.178,7,'iron')
    k.drum((x,y,z-.114),.052,.049,.096,8,m)
    for s in [-1,1]:
        _rod(k,(x+s*.18,y-.021,z),(x,y,z+.144),.023,'gold')


def _disk(k,x,y,z,r,target=False,side=0,ink=None):
    """Concentric rawhide targets or painted quartered shields, with a raised boss."""
    n = 8 if ink else 12
    def ring(t,d):
        xy = [(r*t*cos(i*tau/n),r*t*sin(i*tau/n)) for i in range(n)]
        return [(x+side*r*d,y+side*u,z+v) if side else (x+u,y-r*d,z+v) for u,v in xy]
    base,prev = ring(1,-.13),ring(1,.076)
    k.panel(base[::-1],'tar')
    k.join(base,prev,'oak')
    layers = [(.846,.108,'cut'),(.681,.108,'straw'),(.556,.109,'madder'),
              (.311,.117,'linen'),(.162,.13,'oxblood')] if target else [
              (.831,.123,'cut'),(.199,.234,None)] if ink else [
              (.907,.121,'cut'),(.857,.11,'iron'),(.253,.16,None),(.176,.295,'iron')]
    for radius,d,m in layers:
        nxt = ring(radius,d)
        for i in range(n):
            colour = 'linen' if (i-1)%(n//2)<n//4 else ink or 'indigo'
            k.panel([prev[i-1],prev[i],nxt[i],nxt[i-1]],m or colour)
        prev=nxt
    k.panel(prev,'straw' if target else 'gold')


def _sack(k,x,y,z,r):
    k.drum((x,y,z),.72*r,r,.98*r,8,'linen')
    k.drum((x,y,z+.98*r),r,.36*r,.74*r,8,'felt')
    k.drum((x,y,z+1.7*r),.38*r,.33*r,.176*r,7,'oak')
    k.drum((x,y,z+1.865*r),.28*r,.578*r,.264*r,7,'linen')


def _antler(k,x,y,z,scale):
    for s in [-1,1]:
        def point(u,h):
            return x+scale*s*u,y-scale*.19*h,z+scale*h
        for limb,width in [([(0,0),(.141,.137),(.258,.321),(.247,.541),(.178,.704)],.096),
                           ([(.154,.153),(.321,.228),(.412,.381)],.061),
                           ([(.256,.343),(.137,.43),(.111,.523)],.052)]:
            for i,((a,b),(c,d)) in enumerate(zip(limb,limb[1:])):
                _rod(k,point(a,b),point(c,d),scale*(width-i*.022),'cut' if i else 'oak')
    k.drum((x,y,z-.064),.109*scale,.122*scale,.133,8,'oxblood')
    k.drum((x,y,z+.042),.122*scale,.123*scale,.032,8,'gold')


def _bowhall(k):
    """Stagger the three antler crowns across the camp: flank, summit and gate."""
    ridge = [(-.319,-.884,2.126),(.034,.215,2.593),(-.227,1.059,1.945)]
    bows = [[(-1.131,-.623,1.355),(-1.209,.368,1.867),(-1.112,1.116,1.332)],
            [(.909,-.842,1.765),(1.106,.129,1.466),(.971,1.011,1.235)]]
    hems = [[(-1.688,-.761,.72),(-1.726,.317,.923),(-1.616,1.238,.697)],
            [(1.529,-.769,.836),(1.62,.144,.744),(1.526,1.137,.645)]]
    def fly(s,v,t,h=0):
        j = int(v>=1)
        u = v-j
        def between(knots):
            return [a+(b-a)*u for a,b in zip(knots[j],knots[j+1])]
        hip = between(bows[int(s==1)])
        if t<=.54:
            a,b,f = between(ridge),hip,t/.54
        else:
            a,b,f = hip,between(hems[int(s==1)]),(t-.54)/.46
        x,y,z = [p+(q-p)*f for p,q in zip(a,b)]
        dip = (.119+.057*cos(3*pi*t))*u*(1-u)*4+.216*f*(1-f)
        return x,y,z+h-dip+.042*sin(3*pi*v)**2*t
    knots = [0,.263,.54,.776,.925,1]
    for s in [-1,1]:
        for i in range(12):
            a,b = i/6,(i+1)/6
            for u,v in zip(knots,knots[1:]):
                k.sheet([fly(s,a,u),fly(s,b,u),fly(s,b,v),fly(s,a,v)],'felt' if u<.92 else 'madder')
            mid = (a+b)*.5
            k.sheet([fly(s,a,.929,.014),fly(s,mid,.995,.014),fly(s,b,.929,.014)],'linen')
            c,d = .059+.553*abs(a-round(a)),.059+.553*abs(b-round(b))
            k.sheet([fly(s,a,c,.022),fly(s,b,d,.022),fly(s,b,d+.067,.022),fly(s,a,c+.067,.022)],'madder')
            k.sheet([fly(s,a,1),fly(s,b,1),fly(s,b,1,-.091),fly(s,a,1,-.084)],'oxblood')
        _curve(k,[fly(s,i/6,.54,.019) for i in range(13)],.037,'oxblood')
        for j in [0,1,2]:
            rib = [fly(s,j,t,.017) for t in knots]
            _curve(k,rib,.075,'oak')
            _curve(k,[fly(s,j,t,.059) for t in knots],.023,'cut')
            x,y,z = rib[-1]
            u,v = x+s*.038,y+.061*(j-1)
            _rod(k,(u,v,.066),(x,y,z+.042),.113,'oxblood')
            boulder(k,(u,v,.037),.114,'sill')
            k.drum((x,y,z-.119),.081,.093,.081,7,'madder')
            if j!=1:
                stake = (s*1.909,v-.067,.181)
                _rod(k,stake,rib[-2],.032,'reed')
                k.drum((stake[0],stake[1],.038),.056,.039,.228,6,'oak')
            if j==2:
                for a,b in zip(rib,rib[1:]):
                    k.sheet([(-.221,1.199,.133),a,b],'linen')
                k.sheet([(-.221,1.199,.133),rib[-1],(u,v,.136)],'felt')
        for j in range(5):
            h = .307+.022*sin(j)
            k.box((s*1.464,-.521+.352*j,.037+h*.5),(.221,.339,h),'quarry' if j%3 else 'stone')
        _rod(k,(s*1.464,-.674,.347),(s*1.464,.985,.362),.082)
        for j in range(2):
            _rod(k,(s*1.463,-.613+.811*j,.35),fly(s,j+1,.89),.046,'tar')
    _curve(k,[fly(1,i/6,0,.017) for i in range(13)],.064,'madder')
    for (x,y,z),scale in [(bows[0][1],.928),(ridge[1],1.277),(bows[1][0],1.011)]:
        _antler(k,x,y,z+.044,scale)
        _rod(k,(x+.103,y+.061,.174),(x,y,z),.093,'oak')
        for a in [-.312,-.251]:
            k.drum((x+.012,y+.009,z+a),.076,.077,.043,7,'gold')
    _rod(k,(-.22,1.218,.158),ridge[2],.096)
    for z in [.311,.896]:
        _rod(k,(-1.084,1.156,z),(.951,1.156,z),.079,'oxblood')
    _rod(k,(-.22,1.116,1.227),(-.22,1.263,1.227),.052,'oak')
    _badge(k,-.22,1.261,1.227,.276,.44)
    def pennant(t,v):
        return .034+1.282*t, .215+t*.517, 2.688-t*.297+.114*sin(t*tau)-v*(.164-.097*t)
    for i in range(6):
        a,b = i/6,(i+1)/6
        k.sheet([pennant(a,0),pennant(a,1),pennant(b,1),pennant(b,0)],'madder')
    k.box((-.036,.074,.121),(2.887,1.992,.165),'sill')
    for i in range(3):
        h = .054*(3-i)
        k.box((-.351,-.995-.159*i,.039+h/2),(1.727,.161,h),'quarry')
    for i in range(3):
        x = -.931+.586*i
        for s in [-1,1]:
            _rod(k,(x+s*.213,-.729,.201),(x,-.559,.977),.057,'cut')
        _rod(k,(x,-.192,.201),(x,-.601,.914),.065)
        _disk(k,x,-.669,.899,.261,True)
    for x in [.637,1.592]:
        _rod(k,(x,-1.203,.045),(x,-.979,1.121),.074,'tar')
        _rod(k,(x,-.736,.058),(x,-1.114,.493),.063)
    for y,z in [(-1.178,.144),(-1.056,.746)]:
        _rod(k,(.605,y,z),(1.634,y,z),.076,'cut')
    for i in range(4):
        x = .763+i*.218
        path = [(x+a,-1.242+.213*t,.128+t) for a,t in
                [(-.03,0),(.067,.139),(.089,.311),(.036,.488),(.086,.723),(.027,.919),(-.045,1.026)]]
        _curve(k,path,.033,'cut')
        _rod(k,path[0],path[-1],.012,'linen')
        _rod(k,path[2],path[3],.039,'oxblood')
    k.drum((-1.765,-.318,.037),.133,.149,.55,8,'tar')
    for i in range(4):
        a = -1.859+.039*i
        _rod(k,(a,-.366,.488),(a,-.531+.142*i,1.053+.131*i),.028,'cut')
        k.drum((a,-.531+.142*i,1.044+.131*i),.051,0,.186,5,'iron')
    # A tied saddle rests across the left rail, directly outside the steps.
    for x in [-1.873,-1.329]:
        _rod(k,(x,-1.126,.041),(x,-1.126,.698),.077)
    _rod(k,(-1.935,-1.126,.603),(-1.248,-1.126,.603),.079,'cut')
    for i,m in enumerate(['oxblood','linen','wine','wine','linen','oxblood']):
        x = -1.81+i*.072
        for a,b in [((-.944,.305),(-1.093,.647)),((-1.093,.647),(-1.198,.641)),((-1.198,.641),(-1.298,.199))]:
            k.sheet([(x,*a),(x+.072,*a),(x+.072,*b),(x,*b)],m)
    spindle(k,(-1.584,-1.136,.701),.076,.386,'tar','x','cut')
    _standard(k,1.765,-.381,2.697,'madder')


def _wyrm(k,x,y,z,scale):
    """Painted cheek, split jaw and a paired crest cut from the prow tree."""
    def p(u,v,h):
        return x+scale*(.96*u-.28*v), y-scale*(.28*u+.96*v), z+scale*h
    def carving(points,w,m):
        k.extrude([p(w*.5,v,h) for v,h in points],(-.96*scale*w,.28*scale*w,0),m)
    carving([(-.113,-.079),(.128,-.051),(.202,.314),(-.053,.477),(-.15,.255)],.195,'oak')
    carving([(-.131,.375),(.167,.263),(.236,.471),(.068,.557)],.229,'cut')
    carving([(.136,.269),(.451,.285),(.468,.418),(.212,.498)],.182,'oak')
    carving([(.417,.263),(.518,.277),(.503,.418),(.396,.404)],.21,'cut')
    carving([(.117,.153),(.405,.123),(.452,.196),(.154,.262)],.148,'cut')
    for v,h in [(.273,.295),(.426,.291)]:
        carving([(v,.203),(v+.043,h),(v-.034,h)],.102,'fossil')
    for s in [-1,1]:
        _rod(k,p(s*.063,-.023,.421),p(s*.122,-.218,.668),.074*scale)
        _rod(k,p(s*.122,-.218,.668),p(s*.171,-.192,.779),.048*scale,'cut')
        _curve(k,[p(s*.108,v,h) for v,h in [(.077,.005),(-.014,.215),(.13,.312)]],.024*scale,'cut')
        def eye(u,r):
            return [p(s*u,.117+r*cos(i*pi/4),.414-s*r*sin(i*pi/4)) for i in range(8)]
        iris,pupil = eye(.124,.037),eye(.133,.016)
        k.join(eye(.111,.061),iris,'shade')
        k.join(iris,pupil,'gold')
        k.panel(pupil,'tar')


def _nave(k,x,front,aft,peak,secondary):
    """The central keel draws out into a long stem. The west aisle stops at the stair."""
    outside = -1 if secondary else 1
    def skin(s,u,t,h=0):
        pro,stern = (1-u)**3,u**3
        span = abs(-.422-x) if s!=outside else (.471 if secondary else 1.066)*(1-.132*(2*u-1)**2)
        width = span*(.553*t+.447*sin(pi*t*.5))
        rake = (.163*stern-.245*pro)*max(0.,1-1.7*t)**2
        z = peak+.239*pro+.129*stern-(peak-.694)*(.43*t+.57*t*t)
        z += .658*t*t*min(1.,max(0.,5*u-2.91)) if not secondary and s<0 else 0.
        return x+s*width,front+(aft-front)*u+rake,z+h
    for s in [-1,1]:
        for i in range(8):
            l,r = i/8,(i+1)/8
            for j in range(5):
                a,b = j*.2,(j+1)*.2
                k.sheet([skin(s,l,a,.021),skin(s,r,a,.021),skin(s,r,b),skin(s,l,b)],'oak' if j==2 else 'tar')
                if j in (0,1) and i not in (0,7):
                    p,q = b-.06+.056*sin(i*4+j),b-.074+.068*sin(i*4+2*j)
                    k.sheet([skin(s,l,a,.033),skin(s,r,a,.033),skin(s,r,p,.019),skin(s,l,q,.019)],
                            'sage' if i in (1,4) else 'turf')
        for u in ([0,.341,.69,1] if secondary else [0,.213,.478,.758,1]):
            rib = [skin(s,u,i*.2,.043) for i in range(6)]
            _curve(k,rib,.117 if u in (0,1) else .095,'oak')
            if u==0:
                _curve(k,[(a,b-.065,c) for a,b,c in rib],.031,'cut')
            a,b,c = rib[-1]
            _rod(k,(a,b,.207),rib[-1],.121,'tar')
            if s==outside:
                _rod(k,(a,b,c-.107),(a,b,c-.038),.134,'cut')
                if u not in (0,1):
                    _rod(k,rib[2],skin(s,u,.464,.043),.111,'cut')
                if secondary and u<1:
                    k.box((a-.028,b,.168),(.182,.184,.233),'quarry')
            if u in (0,1):
                for j,(p,q) in enumerate(zip(rib,rib[1:])):
                    lo,hi = (p[0],b,p[2]),(q[0],b,q[2])
                    k.sheet([lo,hi,(q[0],b,.147),(p[0],b,.147)],'oak')
                    if j<3:
                        k.sheet([lo,p,q]+([hi] if j<2 else []),'tar')
        if s==outside:
            for i in range(4):
                (a,b,_),(c,d,_) = skin(s,i*.25,1),skin(s,(i+1)*.25,1)
                k.beam((a,b,.536),(c,d,.536),.091,.731,'tar')
                _rod(k,(a+s*.049,b,.245),(c+s*.049,d,.71),.061,'cut')
                _rod(k,(a+s*.057,b,.321),(c+s*.057,d,.321),.076)
            for u,ink in zip((.193,.813) if secondary else (.491,.824),('smoke','oxblood')):
                a,b,_ = skin(s,u,1)
                _disk(k,a+s*.081,b,.577,.202 if secondary else .239,side=s,ink=ink)
    _curve(k,[skin(1,i/8,0,.049) for i in range(9)],.114,'cut')
    _wyrm(k,*skin(1,0,0,.049),.885 if secondary else 1.113)
    _rod(k,(x,aft,.218),(x,aft,peak+.13),.112,'tar')
    if secondary:
        for s in [-1,1]:
            _rod(k,(x,aft,peak+.047),(x+s*.127,aft+.09,peak+.377),.059,'cut')
    else:
        stern = [(0,0),(.131,.077),(.232,.226),(.189,.41),(.061,.463),(-.071,.362),(-.033,.243),(.039,.239)]
        for i,((p,q),(r,t)) in enumerate(zip(stern,stern[1:])):
            _rod(k,(x,aft+p+.117,peak+q+.169),(x,aft+r+.117,peak+t+.169),.129-.013*i,'oak')
    for s in [-1,1]:
        _rod(k,(x,front-.061,peak-.383),(x+.208*s,front-.061,peak-.108),.048,'gold')
        _rod(k,(x,front-.061,peak+.049),(x+.208*s,front-.061,peak-.108),.048,'gold')
    start = len(k.verts)
    k.window(x+.278,aft+.016,.811,.222,.304,'cut')
    k.verts[start:] = [(2*(x+.278)-a,2*(aft+.016)-b,c) for a,b,c in k.verts[start:]]


def _shiphall(k):
    _nave(k,-.879,-1.079,.682,1.733,True)
    _nave(k,.108,-1.332,1.727,2.247,False)
    for plan in [[(-.451,-1.439),(.969,-1.439),(1.216,-.772),(1.223,.638),(.994,1.812),(-.451,1.812)],
                 [(-1.275,-1.171),(-.418,-1.171),(-.418,.765),(-1.27,.765),(-1.407,.339),(-1.397,-.708)]]:
        k.extrude([(u,v,.038) for u,v in plan],(0,0,.201),'sill')
    for j,h in enumerate((.204,.136,.068)):
        k.box((.108,-1.504-.168*j,.038+h*.5),(.923+.121*j,.171,h),'quarry')
    x = .108
    k.panel([(x-.361,-1.385,.186),(x+.361,-1.385,.186)]+[
        (x+.361*cos(i*pi/8),-1.385,1.102+.361*sin(i*pi/8)) for i in range(9)],'shade')
    k.arch((x,-1.411,1.102),.362,.081,.156,'cut',8)
    for s in [-1,1]:
        a = x+.402*s
        k.box((a,-1.411,.663),(.094,.169,.884),'oak')
        k.box((a,-1.501,.605),(.022,.026,.741),'cut')
        _rod(k,(a,-1.472,1.463),(x+s*.039,-1.472,1.71),.077)
        _rod(k,(a,-1.472,1.447),(a,-1.396,1.12),.069,'cut')
        for d in [.683,1.132]:
            u,v = x+s*d,-1.576 if s==1 else -1.322
            for sign in [-1,1]:
                _rod(k,(u+sign*.117,v-.058,.044),(u,v+.064,.705),.044,'cut')
            _disk(k,u,v,.531,.212)
    _disk(k,-1.416,-.214,.553,.217,side=-1)
    for j,h in enumerate((.129,.234,.339,.444)):
        k.box((-1.307+j*.245,1.107,.039+.5*h),(.251,.676,h),'sill' if j==0 else 'quarry')
    for a,h in [(-1.38,.543),(-.497,.919)]:
        _rod(k,(a,1.418,.093),(a,1.418,h),.078,'tar')
    _rod(k,(-1.38,1.418,.543),(-.497,1.418,.919),.069,'cut')
    k.box((-.399,1.168,.846),(.071,.713,.825),'shade')
    for v,h in [(.805,1.029),(1.567,1.428)]:
        _rod(k,(-.472,v,.189),(-.472,v,h),.097,'cut')
    _rod(k,(-.468,.803,1.031),(-.468,1.56,1.419),.077)
    for j,a in enumerate((-.65,-.776,-.902,-1.028)):
        _rod(k,(a,1.519,.047),(a+.112,1.409,1.471+.106*j),.042,'cut')
        k.drum((a+.11,1.409,1.46+.106*j),.059,0,.239,5,'iron')
    _standard(k,1.223,-.334,2.636,'indigo')


def _bin(k,x,r,h,open_top):
    """Bent willow ribs, straw courses and two dark belts over a belly of grain."""
    profile = [(.63,0),(.887,.168),(.921,.207),(.985,.432),(1,.51),(.974,.666),
               (.948,.702),(.833,.816),(.63,.894),(.433,.939)]
    def p(i,j,pad=0):
        t = i*tau/16
        a,b = profile[j]
        return x+(r*a+pad)*cos(t), .128+(r*a+pad)*sin(t), .442+h*b
    for j,m in enumerate(['cut','tar','reed','honey','reed','oak','straw','reed','straw']):
        k.join([p(i,j) for i in range(16)],[p(i,j+1) for i in range(16)],m)
        for i in range(0,16,2):
            k.panel([p(i,j,.004),p(i+.207,j,.004),p(i+.207,j+1,.004),p(i,j+1,.004)],
                    'cut' if j not in (1,5) else 'gold')
    z = .442+h*.939
    k.drum((x,.128,z-.004),r*.454,r*.454,.042,12,'cut')
    if open_top:
        k.dome((x,.128,z+.035),r*.404,.079,10,'straw',3)
        _rod(k,(x-.066,.128,z+.052),(x-.211,.167,z+.218),.034,'oak')
    else:
        k.drum((x,.128,z+.036),r*.484,.059,.092,11,'reed')
        k.drum((x,.128,z+.108),.066,.059,.057,8,'oak')


def _grainwagon(k):
    for x in [-.528,.499]:
        spindle(k,(x,.13,.268),.054,1.169,'tar','y')
        for y in [-.366,.622]:
            wheel(k,(x,y,.268),.231,.081,n=12)
    for y in [-.206,.466]:
        k.box((0,y,.326),(1.628,.116,.103),'tar')
        _curve(k,[(-.933,y,.75),(-.727,y,.443),(.721,y,.443),(.914,y,.735)],.084)
    for i in range(6):
        k.box((0,-.22+i*.14,.411),(1.633,.137,.066),'oak' if i%2 else 'cut')
    for s in [-1,1]:
        y = .128+s*.437
        _curve(k,[(-.912,y,.774),(-.685,y,.566),(0,y,.523),(.62,y,.565),(.907,y,.78)],.066,'cut')
        for u in [-.717,-.357,.011,.324,.683]:
            _rod(k,(u,.128+s*.343,.384),(u*1.199,y,.757),.059)
        _rod(k,(-.863,y,.744),(.859,y,.744),.059,'oak')
        _rod(k,(-.628,.133+s*.252,.285),(-.96,.122+s*.186,.213),.044,'cut')
        for j in range(4):
            u = -.746+j*.372
            _rod(k,(u,y+s*.031,.562),(u+.149,y+s*.031,.741),.023,'reed')
            _rod(k,(u+.149,y+s*.031,.741),(u+.319,y+s*.031,.562),.023,'reed')
        _rod(k,(-.948,.114+s*.248,.194),(-.948,.114+s*.248,.289),.053,'tar')
    _rod(k,(-.948,-.166,.216),(-.948,.44,.216),.06,'oak')
    _bin(k,-.417,.376,.914,True)
    _bin(k,.386,.403,1.097,False)
    _sack(k,-.146,-.688,.039,.171)
    _sack(k,.153,-.667,.039,.142)
    k.pot(.66,-.688,.038,.171,.271,'cut')
    k.dome((.66,-.688,.309),.093,.046,7,'straw',2)
    _badge(k,-.081,-.346,.728,.274,.217)


def _reedloft(k):
    """Lift grain by the gable hoist. Dry seed corn in a draught under the west eave."""
    x = .082
    for u in [-.432,.595]:
        for y in [-.249,.273,.762]:
            k.drum((u,y,.039),.097,.076,.114,6,'sill')
            _rod(k,(u,y,.117),(u,y,.696),.094,'tar')
            for s in [-1,1]:
                _rod(k,(u,y,.322),(u,y+.196*s,.578),.052)
        k.box((u,.226,.555),(.116,1.337,.106),'cut')
        for j in range(5):
            k.box((u,.221,.666+.106*j),(.077,1.036,.098),'oak' if j%3 else 'tar')
        for y in [-.291,.235,.753]:
            _rod(k,(u,y,.579),(u,y,1.267),.091,'cut')
    k.box((x,.229,.609),(1.318,1.261,.077),'oak')
    for s in [-1,1]:
        y = .226+s*.518
        for j in range(7):
            u = x+.151*(j-3)
            k.box((u,y,.923),(.143,.069,.61),'oak' if j%4 else 'tar')
        k.extrude([(x-.555,y+.034,1.207),(x+.555,y+.034,1.207),(x,y+.034,1.887)],
                  (0,-.07,0),'tar')
        k.box((x,y,1.194),(1.374,.115,.072),'cut')
        for side in [-1,1]:
            _rod(k,(x+.637*side,y,1.143),(x-.161*side,y,2.006),.083,'oak')
            _rod(k,(x+.467*side,y,.675),(x+.027*side,y,1.136),.057,'cut')
    def straw(s,u,t,h=0):
        return x+s*t*.701,.19+.691*u,1.873-.698*t+.048*u*u+.034*sin(t*pi)+h
    for s in [-1,1]:
        for u,v in [(-1,0),(0,1)]:
            k.sheet([straw(s,u,0),straw(s,v,0),straw(s,v,1),straw(s,u,1)],'tar')
        for i in range(11):
            a,b = 2*i/11-1,2*(i+1)/11-1
            for j in range(4):
                m,n = j/4,(j+1)/4+.034+.026*sin(7*i+j)
                one,two = straw(s,a,n,.018),straw(s,b,n,.018)
                k.sheet([straw(s,a,m,.068),one,two,straw(s,b,m,.068)],'reed' if (i+3*j)%9 else 'straw')
                k.sheet([one,straw(s,a,n,-.043),straw(s,b,n,-.043),two],'cut')
        for u in [-.862,-.197,.466,.891]:
            _curve(k,[straw(s,u,j*.25,.079) for j in range(5)],.024,'straw')
    spindle(k,(x,.19,1.928),.088,1.472,'reed','y')
    for y in [-.466,.067,.614,.806]:
        spindle(k,(x,y,1.928),.098,.031,'oak','y',n=8)
    for u in [-.343,.109]:
        k.box((u,-.372,.892),(.061,.083,.528),'cut')
    k.door(-.104,-.373,.651,.326,.493)
    _badge(k,.384,-.332,1.121,.212,.321)
    # The overhanging jib is braced to the loft and held in the ridge truss.
    _rod(k,(-.166,.024,1.405),(-.166,-.852,1.405),.086,'oak')
    _rod(k,(-.166,-.351,1.086),(-.166,-.708,1.402),.066,'cut')
    spindle(k,(-.166,-.772,1.386),.106,.132,'oak','x','cut',8)
    _rod(k,(-.166,-.858,1.391),(-.166,-.858,.646),.022,'reed')
    for s in [-1,1]:
        _rod(k,(-.166,-.858,.646),(-.166+.153*s,-.803,.397),.027,'oak')
        _rod(k,(.407+s*.156,-.794,.055),(.407+s*.156,-.361,.701),.051)
    _sack(k,-.166,-.796,.233,.165)
    for j in range(5):
        _rod(k,(.222,-.744+j*.079,.116+j*.117),(.595,-.744+j*.079,.116+j*.117),.037,'cut')
    for y in [-.524,.687]:
        _rod(k,(-.792,y,.041),(-.827,y,.91),.048)
    _rod(k,(-.827,-.584,.814),(-.827,.793,.814),.062,'cut')
    for j in range(5):
        v = -.374+j*.221
        t = .328+.042*sin(j)
        k.drum((-.847,v,t),.102,.038,.704-t,6,'reed')
        k.drum((-.847,v,.684),.035,.069,.14,6,'straw')
        k.drum((-.847,v,.649),.061,.059,.049,6,'tar')
        for i in range(3):
            a = v+(i-1)*.061
            k.sheet([(-.893,v,.645),(-.936,a-.025,t),(-.943,a+.016,t-.051)],'straw')
    _sack(k,.249,.24,.041,.189)


def build(k, style, role):
    bows, bins = {'steppe_nomad': (_bowhall,_grainwagon),
                  'nordic_viking': (_shiphall,_reedloft)}[style]
    (bows if role=='barracks' else bins)(k)
