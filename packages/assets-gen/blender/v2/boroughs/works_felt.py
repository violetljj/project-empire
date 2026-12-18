"""Carpenters of the migration and of the fjord. Front is -Y."""
from math import cos, pi, sin, tau
from works import wheel, logs, planks, winch, boulder


def _spar(k, a, b, w, mat='oak'):
    k.beam(a, b, w, w, mat)


def _bend(k, path, w, mat='oak'):
    for a, b in zip(path, path[1:]):
        _spar(k, a, b, w, mat)


def _lash(k, a, b, t, w, mat='straw'):
    def p(u):
        return tuple(x+(y-x)*u for x, y in zip(a, b))
    for i in (-1, 0, 1):
        u = t+i*.025
        _spar(k, p(u-.011), p(u+.011), w*(1.+.056*(i == 0)), mat)


def _tab(k, at, w=.182, h=.268):
    """Small split-ended sleeve, sewn around a transverse peg."""
    x, y, z = at
    _spar(k, (x-w*.68,y,z), (x+w*.68,y,z), .034, 'cut')
    def point(i, t):
        return x+w*(i*.25-.5-.13*t), y-.029*t+.012*sin(3*i+t), z-h*t
    for i in range(4):
        end = (.91, 1., .678, .973, .944)
        k.sheet([point(i,0), point(i,.174), point(i+1,.174), point(i+1,0)], 'linen')
        k.sheet([point(i,.174), point(i,end[i]), point(i+1,end[i+1]), point(i+1,.174)], 'team')


def _saw(k, x, y, z, w):
    """A toothed draw saw in a buck frame; blade datum is the bottom of the spine."""
    k.box((x,y,z+.042), (w,.028,.084), 'quarry')
    k.box((x,y,z+.091), (w,.042,.024), 'iron')
    n = int(16*w)
    for i in range(n):
        a, b = x-w*.5+i*w/n, x-w*.5+(i+1)*w/n
        k.sheet([(a,y,z), (a+.011,y,z-.043), (b,y,z)], 'iron')
    for u in (x-w*.5,x+w*.5):
        _spar(k, (u,y,z-.054), (u,y,z+.195), .048, 'cut')
        k.box((u,y-.021,z+.043), (.038,.047,.037), 'gold')


def _shavings(k, x, y):
    for i in range(6):
        a, b = x+.123*cos(i*4), y+.084*sin(i*4)
        k.beam((a,b,.049), (a+.078*sin(i*3),b+.073*cos(i*3),.056), .022,.013,'cut')
    for i in range(2):
        a, b = x+i*.071, y+.092*i
        def curl(j, shift):
            return a+.047*cos(j*.822), b+j*.004+shift, .091+.043*sin(j*.822)
        for j in range(9):
            k.sheet([curl(j,0),curl(j+1,0),curl(j+1,.018),curl(j,.018)],'reed')


def _gore(k, p, trim):
    """Twisted tent cloth with a woven sawtooth selvage; u spans the ridge."""
    for i in range(8):
        a, b = i*.25-1, i*.25-.75
        for v, t, mat in [(-1,-.52,'linen'),(-.52,0,'felt'),(0,.39,'felt'),(.39,.78,'felt'),
                          (.78,.812,trim),(.812,.915,'linen'),(.915,.968,trim),(.968,1,'felt')]:
            k.sheet([p(a,v),p(a,t),p(b,t),p(b,v)],mat)
        mid = (a+b)*.5
        k.sheet([p(a,.865,.009),p(mid,.812,.009),p(b,.865,.009),p(mid,.915,.009)],trim)
        k.sheet([p(a,1),p(a,1,-.036),p(b,1,-.055),p(b,1)],'linen')
    for s in [-1.,1.]:
        _bend(k,[p(s,v,.013) for v in (-1,-.52,0,.39,.78,1)],.028,trim)
    for u in [-.74,0,.74]:
        k.drum(p(u,0,-.008),.028,.024,.042,6,'gold')


def _cart(k):
    """Axle under the back of the saw bed; a pair of curled drag shoes at the nose."""
    k.box((0,.354,.31),(1.588,.079,.077),'tar')
    for side in [-1,1]:
        x = .553*side
        wheel(k,(side*.749,.354,.31),.271,.084,axis='x')
        k.box((x,.19,.329),(.102,1.128,.128),'oak')
        _bend(k,[(x,-.177,.382),(x,-.434,.182),(x,-.593,.086),(x,-.763,.086),
                 (x,-.884,.15),(x,-.922,.278)],.095)
        _spar(k,(x,-.786,.104),(x,-.862,.144),.108,'madder')
        _spar(k,(x,-.916,.246),(x,-.936,.323),.099,'cut')
        for y in [-.358,.698]:
            foot, peak = (x,y,.317), (x,.223,1.557)
            _spar(k,foot,peak,.089)
            _lash(k,foot,peak,.124,.108,'madder')
            _lash(k,foot,peak,.478,.108,'oxblood')
        k.box((x,.133,.837),(.072,.572,.062),'cut')
        _spar(k,(x,-.29,.428),(x,-.43,.236),.091,'oxblood')
    k.box((0,-.901,.229),(1.13,.073,.069),'oak')
    for i in range(8):
        k.box((0,-.296+.132*i,.407),(1.335,.128,.063),'cut' if i%3 else 'oak')
    _spar(k,(-.807,.223,1.528),(.807,.223,1.528),.09,'cut')
    for side in [-1,1]:
        k.box((.724*side,.223,1.528),(.072,.117,.117),'madder')
        _bend(k,[(side*x,.223,z) for x,z in [(.772,1.54),(.834,1.615),(.834,1.68),
                                             (.779,1.728)]],.053,'cut')
    k.arch((0,-.917,.228),.05,.022,.047,'iron',n=5)
    k.box((-.597,.139,.689),(.056,.523,.083),'tar')
    for y in [.091,.174,.245]:
        _spar(k,(-.63,y,.688),(-.656,y-.053,.538),.023,'gold')
        k.box((-.661,y-.053,.496),(.042,.056,.109),'oxblood')
    def fly(u,v,h=0):
        t = abs(v)
        return (.66*u, .223-v*(.395 if v>0 else .315),
                1.573-.603*t-.066*(1-u*u)-.073*sin(pi*t)+h)
    _gore(k,fly,'madder')
    for v in [-1,1]:
        _bend(k,[fly(u,v,-.022) for u in (-1,-.5,0,.5,1)],.042,'cut')
        for x in [-.554,.554]:
            _spar(k,(x,.213,.872),fly(x/.66,v,-.029),.042)
    _spar(k,(-.658,.597,.431),(.658,.597,.431),.073,'cut')
    for x in [-.451,.451]:
        k.box((x,-.291,.585),(.088,.113,.331),'tar')
    _saw(k,0,-.349,.606,.908)
    logs(k,(0,-.196,.439),.839,.079,1)
    planks(k,(.029,.26,.439),.824,.305,4)
    planks(k,(-.02,-.684,.04),.781,.25,3)
    logs(k,(-.839,-.273,.04),.627,.096,1,'y')
    _shavings(k,.759,-.706)
    _tab(k,(-.555,-.192,.925),.174,.24)


def _slide(k):
    """Cross-haul sled: a side stair serves a bowed sail and capstan bench."""
    for y in [.082,.673]:
        _bend(k,[(-.937,y,.274),(-.911,y,.177),(-.744,y,.085),(.736,y,.085),
                 (.884,y,.194)],.091)
        for x in [-.627,-.19,.217,.659]:
            _spar(k,(x,y,.098),(x,y,.393),.099,'tar')
        k.box((0,y,.349),(1.661,.104,.096),'cut')
    for j in range(6):
        k.box((0,-.071+.166*j,.411),(1.573,.162,.061),['oak','cut','cut'][j%3])
    def wing(u,v,h=0):
        x = .46-v*(1.264 if v>0 else .396)
        return (x, .322+u*(.552-.043*v),
                1.663-(.684 if v>0 else .244)*abs(v)-.178*sin(abs(v)*pi)-.084*(1-u*u)+h)
    for s in [-1,1]:
        for v in [-1,0,1]:
            a, b = wing(s,v,.074),wing(s,v,.0)
            c = (b[0]*.844,.315+s*.43,.352)
            _spar(k,c,a,.067,'cut')
            _lash(k,c,a,.805,.085,'oxblood')
        _bend(k,[wing(s,t,-.043) for t in (1,.78,.39,0,-.52,-1)],.054)
    _bend(k,[wing(u,0,-.047) for u in (-1.1,-1,-.5,0,.5,1,1.1)],.061)
    for x in (-.682,.698):
        _spar(k,(x,-.09,.485),(x,.335,.832),.056,'cut')
    _gore(k,wing,'indigo')
    for x in [-.87,-.604]:
        _spar(k,(x,-.663,.068),(x,-.141,.417),.068,'oak')
    for j in range(4):
        k.box((-.732,-.593+j*.131,.118+j*.088),(.344,.157,.055),'cut')
    _spar(k,(-.878,-.603,.113),(-.878,-.603,.547),.038)
    _spar(k,(-.878,-.603,.547),(-.739,-.09,.881),.044,'cut')
    for x in [-.413,.151,.551]:
        k.box((x,-.129,.578),(.079,.096,.379),'tar')
    wheel(k,(.551,-.215,.654),.259,.073,n=12,mat='oak',rim='cut',teeth=True)
    _spar(k,(.551,-.276,.655),(.423,-.28,.751),.045,'iron')
    _spar(k,(.423,-.28,.751),(.423,-.397,.751),.043,'cut')
    _spar(k,(.551,-.219,.654),(.551,.473,.654),.068,'tar')
    k.box((.551,.471,.54),(.081,.089,.29),'oak')
    winch(k,(.551,.152,.654),.09,.411,'y')
    _spar(k,(.417,-.293,.747),(.143,-.194,.646),.034,'oak')
    _saw(k,-.131,-.179,.581,.562)
    logs(k,(-.147,.18,.445),.579,.067,2)
    logs(k,(.187,-.747,.04),1.071,.097,2)
    planks(k,(.787,-.577,.04),.695,.2,4,'y')
    _shavings(k,-.202,-.47)
    _tab(k,(.459,-.276,1.648),.22,.332)


def _derrick(k):
    """Three poles tied over a shaft. One return rope runs to a sheltered windlass."""
    x,y = -.306,-.149
    feet = [(-.818,.038),(-.183,-.799),(.209,.403)]
    for i,(u,v) in enumerate(feet):
        base = (u,v,.131)
        top = (x+.16*(x-u),y+.16*(y-v),1.861+.059*i)
        boulder(k,(u,v,.039),.161,'sill')
        _spar(k,base,top,.113,'cut' if i!=1 else 'oak')
        for t in [.098,.595]:
            _lash(k,base,top,t,.137,'reed')
        k.drum((top[0],top[1],top[2]-.013),.062,.061,.028,7,'oak')
    for i in range(5):
        k.drum((x,y,1.525+.039*i),.162-.007*i,.173-.01*i,.037,9,'cut' if i==1 else 'straw')
    wheel(k,(x,y,1.399),.122,.054,n=10,mat='tar',rim='iron')
    _spar(k,(x,y,1.656),(x,y,1.4),.047,'tar')
    _spar(k,(x+.081,y-.034,1.475),(.438,-.024,.511),.023,'straw')
    _spar(k,(x-.101,y,1.431),(x-.101,y,1.091),.028,'straw')
    x -= .101
    k.arch((x,y,1.039),.048,.026,.046,'iron',6)
    k.box((x,y,1.043),(.134,.042,.037),'iron')
    for z,lo,hi,h,m in [(.461,.13,.21,.183,'oak'),(.555,.175,.195,.041,'oxblood'),
                        (.632,.216,.222,.037,'iron'),(.668,.194,.193,.007,'shade')]:
        k.drum((x,y,z),lo,hi,h,10,m)
    for i in range(6):
        a = i*tau/6+.115
        u,v = cos(a),sin(a)
        rim = (x+.211*u,y+.211*v,.657)
        _spar(k,(x+.131*u,y+.131*v,.466),rim,.026,'cut')
        if i%2==0:
            _spar(k,rim,(x,y,1.053),.023,'iron')
    for i,m in enumerate(['iron','copper','quarry','sill']):
        boulder(k,(x+.101*cos(i*1.61),y+.092*sin(i*1.61),.664),.081+.012*(i%2),m)
    # Cut shaft, stone lip and displaced ore.
    k.drum((x,y,.038),.345,.331,.04,10,'shade')
    for i in range(10):
        a = i*tau/10
        boulder(k,(x+.352*cos(a),y+.312*sin(a),.037),.094+.015*(i%3),
                ('sill','iron','quarry','sill')[i%4])
    for i in range(6):
        boulder(k,(.292+.162*cos(2*i),-.719+.096*sin(2*i),.04+.044*(i//4)),
                .097-i*.007,'iron' if i%2 else 'sill')
    for u in [.081,.861]:
        for v,h in [(.078,.823),(.878,1.071)]:
            _spar(k,(u,v,.041),(u,v,h+.096),.066)
            k.drum((u,v,h-.044),.053,.053,.054,7,'straw')
        _spar(k,(u,.078,.785),(u,.878,1.043),.041,'cut')
    k.cloth((.471,.478,1.061),.802,.814,.242,.084,'linen','madder')
    _spar(k,(.082,.876,.653),(.867,.876,.653),.077,'cut')
    k.crate(.476,.671,.04)
    k.pot(.696,.378,.041,.146,.286,'reed')
    for u in [.173,.698]:
        k.box((u,.071,.309),(.077,.081,.531),'tar')
        _spar(k,(u,-.172,.063),(u,.071,.408),.051,'cut')
    winch(k,(.438,.072,.489),.095,.438)
    k.pot(.726,-.367,.038,.165,.327,'cut')
    k.drum((.726,-.367,.355),.089,.111,.047,8,'reed')
    _tab(k,(.847,.033,.839),.186,.33)


def _hull(k,x,y,z,length,d,turn=False):
    """Inverted clinker boat. The prow scroll is carved out of the tension post."""
    def at(a,b,h):
        return (x-b,y+a,h) if turn else (x+a,y+b,h)
    def skin(u,v,h=0.):
        return at(u*length*(.5-.026*v*v),v*.5*d*(1-.087*u*u),
                  z+.317*(1-v*v)+.115*u*u+h)
    for j in range(4):
        a,b = j*.5-1, j*.5-.5
        for s in [-1,1]:
            for i in range(4):
                p,q = s*i*.25,s*(i+1)*.25
                k.sheet([skin(a,p,.021),skin(a,q,.003),skin(b,q,.003),skin(b,p,.021)],
                        'coal' if i!=2 else 'slate')
                k.sheet([skin(a,q,.003),skin(a,q,.021),skin(b,q,.021),skin(b,q,.003)],'tar')
            _spar(k,skin(a,s),skin(b,s),.063)
        _spar(k,skin(a,0,.009),skin(b,0,.009),.071,'tar')
    for u in [-1,-.549,.488,1]:
        end = abs(u)==1
        _bend(k,[skin(u,j*.25,.043) for j in range(-4,5)],.068 if end else .025,
              'oak' if end else 'reed')
        if end:
            a,b,h = skin(u,0)
            _spar(k,(a,b,z-.178),(a,b,h+.133),.097)
            for s in [-1,1]:
                _spar(k,(a,b,z-.11),skin(u,s*.75),.056,'cut')
            k.drum((a,b,h+.054),.085,.082,.058,8,'reed')
            if u<0:
                arc = [(0,.06),(-.071,.181),(-.053,.297),(.04,.356),(.144,.321),
                       (.177,.221),(.12,.16),(.057,.169),(.042,.228),(.082,.242)]
                for i,((p,r),(q,t)) in enumerate(zip(arc,arc[1:])):
                    _spar(k,(a+p,b,h+r),(a+q,b,h+t),.096-.008*i,'cut' if i>5 else 'oak')
            else:
                for s in [-1,1]:
                    _spar(k,(a,b,h+.084),(a+.099*s,b,h+.284-.052*s),.069,'cut')
    for s in [-1,1]:
        _spar(k,skin(-.865,s*.87,-.093),skin(.865,s*.87,-.093),.088,'tar')


def _boatyard(k):
    _hull(k,0,.249,.906,1.646,1.193)
    for x in [-.689,.689]:
        for y in [-.226,.715]:
            boulder(k,(x,y,.04),.131,'sill')
            foot,top = (x*1.081,y,.099),(x,y,1.077)
            _spar(k,foot,top,.107)
            _lash(k,foot,top,.824,.124,'cut')
            _spar(k,(x*1.039,y,.595),(x*.557,y,1.017),.068,'cut')
        _spar(k,(x,-.225,.945),(x,.712,.945),.089)
        _spar(k,(x,.245,1.068),(x*1.206,.245,1.217),.082)
    for j in range(5):
        k.box((0,.72,.29+j*.139),(1.385,.057,.129),'tar' if j%2 else 'oak')
    # Two saw horses carry the fresh-cut board. Short offcuts spill down the slope.
    for x in [-.49,.325]:
        for s in [-1,1]:
            _spar(k,(x,-.145+s*.204,.064),(x,-.145-s*.086,.414),.079)
        k.box((x,-.145,.365),(.13,.505,.068),'tar')
    planks(k,(-.076,-.147,.398),1.343,.267,2)
    _saw(k,-.077,-.253,.508,.694)
    logs(k,(-.497,-.701,.041),.853,.107,2)
    planks(k,(.042,.426,.039),.986,.238,4)
    _shavings(k,.144,-.724)
    # A chopping block, sunlit end grain and the oblique axe helve.
    k.drum((.653,-.639,.04),.178,.145,.257,9,'oak')
    k.drum((.653,-.639,.297),.137,.137,.014,9,'cut')
    k.extrude([(.541,-.617,.304),(.71,-.617,.301),(.669,-.617,.455),
               (.586,-.617,.432)],(0,-.042,0),'iron')
    _spar(k,(.581,-.636,.389),(.878,-.666,.636),.048,'cut')
    for u in [-.266,.366,.544]:
        _spar(k,(u,.532,1.199),(u,.532,.818),.019,'reed')
        k.arch((u,.534,.765),.043,.024,.046,'cut',6)
    _spar(k,(.751,.154,.114),(.568,.153,.761),.042,'cut')
    k.box((.748,.152,.122),(.111,.054,.163),'iron')
    _tab(k,(.681,-.30,.883),.176,.26)


def _drydock(k):
    """The short hull faces the slipway. Its drive wheel hangs above the feed rail."""
    _hull(k,.34,.343,1.134,1.112,.955,True)
    for x in [-.033,.713]:
        for y in [-.117,.76]:
            k.drum((x,y,.04),.131,.109,.267,7,'sill')
            _spar(k,(x,y,.21),(x,y,1.362),.111)
            _spar(k,(x,y,.783),(x,y*.27+.26,1.171),.066,'cut')
        _spar(k,(x,-.256,1.146),(x,.833,1.146),.094,'cut')
        _spar(k,(x,-.791,.109),(x,-.142,.41),.099,'tar')
        k.box((x,-.678,.114),(.153,.145,.147),'oak')
    for j in range(7):
        k.box((.34,-.094+j*.129,.357),(.918,.123,.085),'oak' if j%2 else 'cut')
    for j in range(4):
        height = .09+.083*(3-j)
        k.box((-.219-.191*j,.335,.039+height*.5),(.195,.588,height),'quarry' if j==3 else 'sill')
        k.box((.347,.79,.468+j*.135),(.692,.058,.127),'oak' if j%2 else 'tar')
    _spar(k,(-.836,.61,.095),(-.836,.61,.489),.064)
    _spar(k,(-.836,.61,.489),(-.028,.61,.833),.071,'cut')
    for y in [-.154,.791]:
        k.box((.34,y,1.084),(.913,.123,.118),'tar')
    _spar(k,(.34,-.285,1.074),(.34,.822,1.074),.086,'iron')
    wheel(k,(.34,-.285,1.069),.263,.083,teeth=True)
    _spar(k,(.12,-.324,.941),(.022,-.273,.624),.047,'iron')
    _saw(k,.34,-.249,.602,.65)
    for j in range(4):
        k.box((.338,-.791+.197*j,.146+.091*j),(.741,.074,.058),'cut')
    start = len(k.verts)
    for x in [.114,.54]:
        logs(k,(x,0,0),.763,.093,1,'y')
    for i in range(start,len(k.verts)):
        x,y,z = k.verts[i]
        k.verts[i] = (x,-.536+y*cos(.433)-z*sin(.433),.294+y*sin(.433)+z*cos(.433))
    k.crate(.276,.322,.401,.349,.288,.227)
    planks(k,(-.541,-.498,.039),.562,.254,4)
    _shavings(k,-.552,-.751)
    _tab(k,(.721,-.218,.968),.209,.332)


def _bloomery(k):
    """A turf bank wraps the rock furnace. Recess the bright fire behind the sill."""
    cx, spring = -.067,.544
    k.drum((cx,.297,.04),.647,.614,.903,14,'stone')
    k.drum((cx,.238,.914),.661,.686,.086,14,'sill')
    # Uneven sod courses break over the brim; the outer mat hangs in lifting tongues.
    def sod(j,r,z):
        a = tau*j/19
        w = sin(5*a+.71)+.54*sin(8*a)
        radius = r*(1+.032*w)
        return cx+radius*cos(a),.232+radius*sin(a),z+w*r*r*.094
    for j in range(19):
        for (r,z),(s,h),m in [((.709,.875),(.695,.987),'leaf'),((.695,.987),(.603,1.099),'turf'),
                             ((.603,1.099),(.373,1.191),'sage')]:
            k.panel([sod(j,r,z),sod(j+1,r,z),sod(j+1,s,h),sod(j,s,h)],m if j%7 else 'sage')
        k.panel([sod(j,.373,1.191),sod(j+1,.373,1.191),(cx,.232,1.242)],'sage')
    # The crown grows out of staggered rough courses, not a square wall.
    for s in [-1,1]:
        for i in range(3):
            boulder(k,(cx+s*(.514+.011*i),-.343,.038+.163*i),
                    .164-.011*i,('sill','stone','quarry')[i])
        for j in range(3):
            boulder(k,(cx+.638*s,.027+.293*j,.04),.218-.021*j,'stone')
        k.box((cx+.502*s,-.212,.666),(.242,.36,.634),'stone')
    for i in range(11):
        def p(r,a):
            return cx+r*cos(a),-.184,spring+r*sin(a)
        a,b = pi*(i+.011)/11,pi*(i+.989)/11
        r = .377+.012*sin(i*5)
        t = .585+.021*cos(i*2)+.049*(i==5)
        k.extrude([p(r,a),p(t,a),p(t,b),p(r,b)],(0,-.337-.019*sin(i),0),
                  'fossil' if i==5 else ('quarry','sill','quarry','stone')[i%4])
    def recess(r,y,z,m):
        pts = [(cx-r,y,.215),(cx+r,y,.215)]
        k.panel(pts+[(cx+r*cos(i*pi/10),y,z+r*sin(i*pi/10)) for i in range(11)],m)
    recess(.405,-.377,spring,'shade')
    recess(.254,-.388,.343,'oxblood')
    for u,w,h,lean in [(-.071,.131,.225,.014),(.105,.123,.148,.035),(.022,.101,.313,.083)]:
        x,y = cx+u,-.422-u*.23
        k.sheet([(x-w,y,.295),(x+w,y,.295),(x+w*.968,y,.317+h*.51),(x+lean,y,.32+h)],'spice')
    for i in range(7):
        boulder(k,(cx+.036*(i-3),-.508+.021*cos(i),.326),.044+.022*sin(i*8),'amber' if i%3 else 'oxblood')
    k.box((cx,-.452,.144),(.842,.458,.207),'sill')
    for i in range(4):
        k.box((cx+(i-1.5)*.226,-.422,.253),(.219,.481,.091),'quarry')
    for j in range(5):
        _spar(k,(cx-.24+j*.128,-.634,.319),(cx-.24+j*.128,-.419,.315),.032,'iron')
    for s in [-1,1]:
        _spar(k,(cx+s*.264,-.576,.312),(cx+s*.293,-.574,.483),.042,'iron')
    _spar(k,(cx-.296,-.581,.438),(cx+.296,-.581,.438),.037,'iron')
    # Riveted stack and lifted rain cap.
    x,y = .148,.327
    k.drum((x,y,1.148),.188,.119,.485,10,'tar')
    for z,r in [(1.211,.19),(1.412,.164),(1.619,.143)]:
        k.drum((x,y,z),r,r-.009,.039,10,'iron')
    for i in range(4):
        a = tau*i/4
        k.box((x+.108*cos(a),y+.108*sin(a),1.697),(.029,.029,.136),'iron')
    k.drum((x,y,1.743),.203,.217,.032,10,'sill')
    k.drum((x,y,1.775),.217,.047,.106,10,'iron')
    for i in [1,4,6,9,10,13,16,17]:
        k.shrub(*sod(i,.643,1.006),.115+.046*cos(i*2),'linen' if i in (6,13) else '')
    # Bellied stump, horn of the anvil, bins of raw bog iron.
    x,y = -.648,-.757
    k.drum((x,y,.041),.165,.132,.226,8,'oak')
    k.drum((x,y,.207),.153,.148,.044,8,'tar')
    k.drum((x,y,.267),.147,.072,.108,7,'iron')
    k.box((x,y,.392),(.292,.153,.077),'iron')
    k.extrude([(x-.128,y+.053,.346),(x-.128,y+.053,.426),(x-.283,y+.053,.41)],
              (0,-.104,0),'iron')
    k.box((.517,-.781,.088),(.438,.274,.089),'tar')
    for s in [-1,1]:
        k.box((.517,-.781+s*.122,.143),(.437,.032,.124),'oak')
        k.box((.517+s*.206,-.781,.142),(.029,.232,.127),'cut')
        _spar(k,(.822+s*.036,-.481,.052),(.629+s*.036,-.308,.637),.033,'iron')
    for i in range(5):
        boulder(k,(.391+.064*i,-.813+.071*(i%2),.134),.068,'iron' if i%2 else 'sill')
    boulder(k,(.646,-.228,.255),.18,'quarry')
    _spar(k,(.533,-.313,.56),(.769,-.321,.51),.058,'oak')
    for i in range(5):
        boulder(k,(cx-.186+.091*i,-.571+.031*sin(i*2),.326),.048,
                'oxblood' if i%2==0 else 'spice')
    for j in range(3):
        _spar(k,(-.21+j*.22,.874,.072),(-.182+j*.22,.796,.846),.062,'tar')
    _tab(k,(.442,-.534,.834),.208,.286)


def build(k, style, role, variant):
    if style == 'steppe_nomad':
        fn = _derrick if role == 'mining_camp' else _slide if variant == 'v2' else _cart
    else:
        fn = _bloomery if role == 'mining_camp' else _drydock if variant == 'v2' else _boatyard
    fn(k)
