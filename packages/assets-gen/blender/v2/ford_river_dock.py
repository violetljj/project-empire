"""Hearthford: from a skiff stake to the paired berths of the royal quay."""
from math import cos, sin, pi, tau

from ford_river_kit import cask, lathe, roof, rope, sheaf
from ford_river_detail import ivy


def barge(k,x,y,length,yaw,cargo=False,royal=False,underway=False):
    """Carvel floor, three stepped strakes, open inside. Waterline is -.30."""
    def p(u,v,h):
        a,b=length*u/2,v*(.369 if underway else .405 if cargo else .312)
        return x+cos(yaw)*a-sin(yaw)*b,y+sin(yaw)*a+cos(yaw)*b,h
    def rail(u,side,rise=0):
        return p(u,side*(1-.93*abs(u)**2.7),-.067+rise+.156*abs(u)**3)
    for i in range(10):
        a,b=-1+.2*i,-.8+.2*i
        def foot(u,s):
            return p(u,s*(.67-.622*abs(u)**2.4),-.309+.055*u*u)
        k.panel([foot(a,-1),foot(b,-1),foot(b,1),foot(a,1)],'oak' if i%3 else 'cut')
        for side in (-1,1):
            def plank(u,t):
                return p(u,side*(.66+.34*t)*(1-.93*abs(u)**2.7),-.355+.288*t+(.05+.106*t)*abs(u)**3)
            for row in range(3):
                low,high=row/3,(row+1)/3
                face=[plank(a,low),plank(b,low),plank(b,high),plank(a,high)]
                k.panel(face if side<0 else face[::-1],('tar','oak','indigo' if royal else 'cut')[row])
                k.panel(face[::-1] if side<0 else face,'oak')
            k.beam(rail(a,side),rail(b,side),.061,.049,'gold' if royal else 'cut')
            k.beam(rail(a,side,-.062),rail(b,side,-.062),.039,.037,'tar')
            if i%2:
                k.beam(foot(a,side),rail(a,side*.91),.039,.038,'cut')
        if i in ((5,8) if underway else (2,5,8)):
            k.beam(rail(a,-.94,-.035),rail(a,.94,-.035),.154,.041,'cut')
    for side in (-1,1):
        k.beam(p(side*.967,0,-.295),p(side*1.055,0,.172),.068,.065,'tar')
        k.beam(p(side*1.04,0,.114),p(side*1.056,0,.153),.087,.083,'gold' if royal else 'cut')
    if cargo:
        for s in (-1,1):
            u,v,_=p(.347,s*.33,0)
            sheaf(k,u,v,-.219,.793,'reed' if s<0 else 'linen')
        u,v,_=p(.018 if underway else -.37,-.24,0)
        cask(k,u,v,-.085 if underway else -.23,.834)
    else:
        for s in (-1,1):
            k.beam(p(-.74,s*.312,-.039),p(.54,s*.39,-.052),.024,.028,'oak')
            k.beam(p(.54,s*.39,-.052),p(.791,s*.397,-.049),.073,.028,'cut')
    return p(-1.035,0,.105),p(1.035,0,.105)


def post(k,x,y,h=.334):
    k.beam((x,y,-.576),(x,y,h),.112,.112,'tar',True)
    k.box((x,y,h-.088),(.134,.131,.064),'reed')
    k.box((x,y,h),(.115,.114,.023),'cut')


def jetty(k,x,w,d,n):
    for t in (-.15,-d+.141):
        k.box((x,t,-.068),(w,.103,.159),'tar')
    for i in range(n):
        u=x+w*((i+.5)/n-.5)
        k.box((u,.116-d*.5,.056+.004*cos(i*77)),
              (w/n-.007,d+.242+.04*sin(i*9),.094),('oak','cut','cut','oak','cut')[i%5])
    for i in range(4):
        u=x+(w-.25)*(i/3-.5)
        for v in (.065,-d+.111):
            post(k,u,v,.342+.044*sin(i))
        k.beam((u,-d+.111,-.264),(u+.397*(-1 if i%2 else 1),-d+.111,-.023),.064,.076,'oak')


def load(k,x,y,z):
    k.box((x,y,z+.177),(.389,.343,.351),'oak')
    for s in (-1,1):
        k.box((x+s*.162,y,z+.18),(.044,.37,.38),'cut')
    k.beam((x-.163,y-.183,z+.03),(x+.162,y-.183,z+.336),.05,.043,'cut')


def crane(k,x,y,z):
    """Swinging jib; the rope passes over the outer sheave to the slung cask."""
    def p(t,h,offset=0):
        return x-.842*t+.536*offset,y-.536*t-.842*offset,z+h
    lathe(k,x,y,z,[(.396,0),(.396,.109),(.289,.119),(.279,.179),(.037,.181)],
          ('stone','chalk','tar','oak'),10)
    k.beam(p(0,.112),p(0,1.814),.176,.187,'oak',True)
    for h in (.205,.837,1.498,1.725):
        k.beam(p(0,h),p(0,h+.062),.207,.203,'tar')
    for s in (-1,1):
        t=s*.092
        k.beam(p(-.218,1.516,t),p(1.268,1.791,t),.072,.123,'oak')
        k.beam(p(.019,.553,t),p(.962,1.75,t),.076,.089,'cut')
        k.beam(p(.047,1.496,t),p(.466,1.117,t),.053,.062,'tar')
    k.beam(p(1.132,1.75,-.161),p(1.132,1.75,.161),.144,.114,'gold')
    k.beam(p(.155,.947,-.217),p(.155,.947,.271),.165,.136,'tar',True)
    k.beam(p(.155,.947,.248),p(.325,.816,.248),.042,.038,'gold')
    k.beam(p(.186,.941),p(1.132,1.817),.029,.031,'reed')
    k.beam(p(1.148,1.773),p(1.148,1.04),.034,.034,'tar')
    k.beam(p(1.148,1.089),p(1.148,.968),.077,.079,'gold')
    u,v,h=p(1.148,.462)
    cask(k,u,v,h,1.035,'cut')
    for i in range(5):
        a=tau*i/5
        u,v,h=p(1.148,.436)
        q=(u+.183*cos(a),v+.183*sin(a),h+.197)
        k.beam(p(1.148,1.05),q,.024,.024,'tar')
        k.beam(q,(u+.117*cos(a),v+.117*sin(a),h+.008),.024,.024,'tar')


def shelter(k,x,y,z,elm):
    """The ferry opens on to two bays of the White Elm walk in the eastern fork."""
    w=2.16 if elm else 1.403
    mat='chalk' if elm else 'oak'
    bays=2 if elm else 1
    for s in (-1,1):
        v=y+s*.384
        for i in range(bays+1):
            u=x+w*(i/bays-.5)
            k.box((u,v,z+.108),(.198,.194,.216),'stone')
            k.beam((u,v,z+.193),(u,v,z+1.303),.114,.118,mat,True)
            k.box((u,v,z+.836),(.166,.169,.078),'gold' if elm else 'cut')
            k.beam((u,v,z+1.035),(u,y,z+1.286),.061,.074,mat)
            if i==bays:
                continue
            r=w/(2*bays)
            def arch(i):
                a=pi*i/8
                return u+r*(1-cos(a)),v,z+.817+.424*sin(a)
            for j in range(8):
                k.beam(arch(j),arch(j+1),.108,.107,mat)
            k.box((u+r,v,z+1.309),(2*r,.11,.117),'gold' if elm else 'tar')
    roof(k,x,y,z+1.712,w*.5+.221,.633,.398,'jade' if elm else 'moss_tile',sections=4,courses=3)
    if elm:
        for s in (-1,1):
            for i in range(4):
                def edge(j):
                    t=j*.5-1
                    return x+(w/2+.221)*t,y+s*.637,z+1.302+.083*t*t
                k.beam(edge(i),edge(i+1),.049,.057,'gold')


def dyers(k):
    """Fresh woad and faded bolt ends, drying above a coopered vat."""
    for x in (.193,1.905):
        k.beam((x,-.063,.096),(x,-.033,1.368),.063,.06,'oak')
        k.beam((x,-.411,.092),(x,-.047,.616),.052,.053,'cut')
    k.beam((.092,-.033,1.285),(2.015,-.033,1.285),.063,.054,'cut')
    for j,mat in enumerate(('bluecloth','slate','indigo','linen','bluecloth')):
        def fold(i,b):
            t=i/6
            return (.24+j*.326+t*.308+.046*b*sin(j),
                    -.076-b*.111-.033*sin(t*9+j),
                    1.324-b*(.594+.067*sin(j*8)+.037*sin(t*8+j)))
        for i in range(6):
            for a,b in ((0,.905),(.905,.94),(.94,1)):
                pts=[fold(i,a),fold(i,b),fold(i+1,b),fold(i+1,a)]
                for face in (pts,pts[::-1]):
                    k.panel(face,'linen' if b==.94 and j%2==0 else mat)
    lathe(k,.498,-.413,.106,[(.195,0),(.242,.245),(.251,.258),(.25,.28),
                             (.231,.28),(.223,.224),(.006,.224)],
          ('oak','tar','tar','cut','tar','indigo'),12)


def coil(k,x,y,z):
    """Ground tackle: the free end trails away from the top turn."""
    def loop(i):
        a=tau*i/9
        r=.089+.002*i
        return x+r*cos(a),y+.83*r*sin(a),z+.016+.001*i
    for i in range(21):
        k.beam(loop(i),loop(i+1),.033,.034,'reed')
    k.beam(loop(21),(x-.211,y+.022,z+.021),.033,.034,'cut')


def bolt(k,x,y,z,mat):
    """A folded length of coloured wool, still bound for the crossing."""
    k.beam((x-.191,y,z+.083),(x+.191,y,z+.083),.262,.158,mat,True)
    for s in (-1,1):
        k.box((x+s*.119,y,z+.084),(.022,.275,.176),'reed')


def wharf(k,stage):
    if stage=='I':
        left,_=barge(k,.306,-.948,1.892,.161)
        post(k,-1.019,-.227,.414)
        rope(k,(-1.019,-.227,.33),left,.081)
        # The willow basket lies low enough for the thwart to shade it.
        lathe(k,.547,-.932,-.207,[(.102,0),(.153,.161),(.166,.163),
                                 (.166,.19),(.142,.19),(.132,.135),(.006,.135)],
              ('reed','cut','oak','cut','tar','shade'),10)
        k.beam((.409,-.953,-.043),(.536,-.932,.087),.019,.017,'cut')
        k.beam((.536,-.932,.087),(.686,-.909,-.043),.019,.017,'cut')
        return
    royal=stage=='IV-Spur'
    elm=stage=='IV-Elm'
    if royal:
        k.box((.03,-.498,-.214),(7.485,1.441,.588),'stone')
        for i in range(17):
            x=-3.49+i*.44
            k.box((x,-1.153,.059),(.434,.256,.13),'chalk' if i%3 else 'stone')
            if i%2==0:
                post(k,x,-1.297)
        shelter(k,-2.629,-.529,.078,False)
        crane(k,1.171,-.615,.079)
        for x in (-1.46,-1.067,-.661,1.94,2.357,2.779):
            load(k,x,-.138,.078)
        for x in (-.912,-.481,-.128,3.281):
            cask(k,x,-.657,.078,.89,'cut')
        for x in (-1.464,1.943,2.359):
            bolt(k,x,-.133,.457,'bluecloth' if x<2 else 'madder')
        bolt(k,-1.046,-.136,.457,'linen')
        bolt(k,2.158,-.133,.637,'linen')
        coil(k,-1.434,-.758,.083)
        coil(k,2.465,-.981,.083)
        load(k,-3.053,-.362,.081)
        load(k,-2.602,-.347,.081)
        cask(k,-2.411,-.793,.083,.85)
        for i in (0,1,6,7):
            a=-3.49+.88*i
            rope(k,(a,-1.297,.246),(a+.88,-1.297,.246),.107,n=4,w=.021)
        for u in (-3.338,-1.929):
            k.box((u,-.964,1.072),(.127,.16,.174),'tar')
            k.box((u,-.997,1.068),(.138,.171,.122),'gold')
        ivy(k,(-3.281,-1.157,1.564),(-3.351,-.997,.631),.313,7)
        for x,y,l,a,b in ((-1.723,-1.92,2.863,-3.49,-.85),(2.132,-1.962,2.619,.91,3.55)):
            left,right=barge(k,x,y,l,.034,True,True)
            rope(k,left,(a,-1.299,.237),.085)
            rope(k,right,(b,-1.299,.237),.061)
        return
    w=3.396 if stage=='II' else 4.314
    jetty(k,0,w,1.207,int(w/.187))
    if elm:
        shelter(k,-.495,-.398,.106,True)
        ivy(k,(-1.506,-1.018,1.549),(-1.638,-.91,.512),.352,6,3)
        ivy(k,(.587,-1.048,1.414),(.621,-.964,.996),.286,7,6)
        for i in range(2):
            u=-1.221+i*.406
            load(k,u,-.327,.108)
            bolt(k,u,-.328,.485,('sage','linen')[i])
        coil(k,-1.704,-.951,.104)
    elif stage!='II':
        crane(k,-.565,-.512,.106)
        dyers(k)
    if stage=='II':
        cask(k,-1.26,-.882,.106)
        load(k,-1.037,-.448,.106)
        load(k,-.593,-.449,.106)
        bolt(k,-.792,-.447,.487,'madder')
        coil(k,.202,-.837,.106)
        rope(k,(-1.573,-1.096,.231),(-.524,-1.096,.236),.081,n=5,w=.021)
    else:
        load(k,1.449,-.417,.106)
        bolt(k,1.449,-.417,.487,'linen' if elm else 'bluecloth')
        coil(k,1.737,-.823,.106)
    cask(k,1.166,-.83,.106,.812,'cut')
    sheaf(k,.877,-.771,.106,.847)
    left,right=barge(k,.76,-1.763,2.246,.022,stage!='II')
    rope(k,left,(-(w-.25)/6,-1.096,.225),.077)
    rope(k,right,((w-.25)/2,-1.096,.243),.072)
