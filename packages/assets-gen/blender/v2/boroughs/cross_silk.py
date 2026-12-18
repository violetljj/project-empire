"""Travelling brocade fair & the arcades over the dye street.
The two ribbons on the ground support everything; no slab under the passage.
"""
from math import cos, pi, sin, tau

from byzantine_med import _arch, _cupola, _turn
from works import wheel
from botany import festoon


def _hem(u):
    y = -.991-.141*u-.138*min(1.,u/1.501)**2
    z = 2.811-.306*(u/1.119)**2 if u<=1.119 else 2.505-.719*((u-1.119)/.963)**.78
    return y,z


def _swag(k, a, b, y, z, fall, colour, border):
    # A bias-cut drape tucked into both rings. Extra depth on the top roll
    # casts a shadow between folds even when the painterly textures mip out.
    def point(t, p):
        wave = 4*t*(1-t)
        x = a+(b-a)*t
        q,h = _hem(abs(x)) if y is None else (y,z)
        return x,q-wave*(.048+.031*cos(p*9)),h-.034*p-fall*wave*(.43+.57*p)
    for i in range(7):
        u,v = i/7,(i+1)/7
        for p,q,mat in [(0,.16,border),(.16,.56,'herb' if colour=='wine' else colour),(.56,.856,colour),(.856,1,border)]:
            k.sheet([point(u,p),point(u,q),point(v,q),point(v,p)],mat)


def _tapestry(k,x,y,z,w,h,colour):
    # A woven runner with a fringed end, mounted above the bolts for sale.
    k.box((x,y,z-.5*h),(w,.029,h),colour)
    for i,mat in enumerate(('honey','linen','bluecloth','madder','gold')):
        d = w*(.47-i*.098)
        e = h*(.45-i*.09)
        v = y-.023-i*.007
        k.panel([(x-d,v,z-h*.5),(x,v,z-h*.5-e),(x+d,v,z-h*.5),(x,v,z-h*.5+e)],mat)
    for i in range(5):
        u = x+(i-2)*.2*w
        k.sheet([(u-w*.084,y-.017,z-h),(u,y-.028,z-h-.067+i%2*.024),
                 (u+w*.084,y-.017,z-h)],'linen')


def _counter(k,x,y,z,s,mobile):
    # A clear pitch behind the counter, with the stock piled to one side.
    k.box((x,y,z+.116),(.766,.171,.232),'oak')
    k.box((x,y,z+.242),(.784,.19,.032),'cut')
    for i in range(4):
        k.box((x+s*.194+.014*cos(i*7),y,z+.29+.064*i),(.284-i*.018,.163,.061),
              ['madder','felt','honey','indigo'][i])
    _tapestry(k,x-s*.237,y+.056,z+.894,.238,.629,'team')
    for i in range(7):
        def valance(j,t):
            q = j/7
            return (x+(q-.5)*.904, y+.29-.426*t, z+1.152-.216*t-.11*t*(1-t)-.046*sin(q*pi))
        a,b = valance(i,1),valance(i+1,1)
        mat = ('felt' if mobile else 'herb') if i%3 != 1 else ('madder' if mobile else 'honey')
        for u,v in [(0,.49),(.49,1)]:
            k.sheet([valance(i,u),valance(i,v),valance(i+1,v),valance(i+1,u)],mat)
        k.sheet([a,(a[0]+.019,a[1]-.017,a[2]-.083),(b[0]-.019,b[1]-.017,b[2]-.083),b],
                'madder' if mobile else 'wine')
    k.box((x,y-.128,z+.911),(.94,.04,.042),'cut')
    for d in (-1,1):
        k.beam((x+d*.406,y-.128,z+.913),(x+d*.388,y+.175,z+1.107),.031,.037,'cut')


def _cart(k,s):
    x,y = 1.501*s,.098*s
    k.box((x,y,.477),(.833,2.286,.104),'tar')
    k.box((x,y,.531),(.873,2.317,.041),'cut')
    for d in [-1,1]:
        k.box((x,y+d*.789,.327),(.886,.136,.209),'oak')
        for side in [-1,1]:
            wheel(k,(x+side*.425,y+d*.789,.275),.242,.054,10,'cut','oak','x')
        # Roll the display around both returns. Keep the two pitches at the
        # front unobstructed by hanging the broad pieces from the rear rail.
        u = x+d*.399
        k.box((u,y,.595),(.058,2.24,.09),'oak')
        k.box((u,y,.911),(.038,1.472,.038),'cut')
        for j in [-1,1]:
            k.box((u,y+j*1.068,1.101),(.059,.066,1.116),'oak')
        start = len(k.verts)
        _tapestry(k,0,0,1.566,.525,.884,'madder' if d*s < 0 else 'bluecloth')
        _turn(k,start,d,u+d*.037,y+.497)
    k.sheet([(x-.392,y+.894,.56),(x+.392,y+.894,.56),
             (x+.389,y+.894,1.72),(x-.393,y+.894,1.736)],'felt')
    k.box((x,y+.891,1.419),(.815,.124,.053),'cut')
    for d in [-1,1]:
        k.beam((x+d*.37,y+.962,.607),(x-d*.37,y+.962,1.392),.039,.042,'cut')
        k.beam((x+d*.37,y-.791,1.687),(x+d*.399,y-1.068,1.639),.045,.052,'cut')
    start = len(k.verts)
    _tapestry(k,0,0,1.512,.355,.729,'wine')
    _turn(k,start,1,0,0)
    _turn(k,start,1,x,y+1.024)
    k.box((x,y+.591,.667),(.536,.448,.241),'oak')
    for i in range(4):
        k.box((x-.056+.083*sin(i*2),y+.591,.839+i*.104),
              (.406,.384-.018*i,.102),['wine','linen','indigo','honey'][i])
    _counter(k,x,y-1.075,.55,s,True)
    if s < 0:
        wheel(k,(x-.052,y-1.225,.32),.283,.054,12,'cut','oak')
    else:
        k.box((x,y-1.205,.303),(.482,.16,.096),'cut')
        k.box((x,y-1.322,.154),(.53,.117,.102),'oak')
        for d in [-1,1]:
            k.beam((x+d*.161,y-1.357,.054),(x+d*.161,y-1.082,.497),.056,.058,'tar')
    # Pole seated on the wagon tongue, with two little gold lashings.
    k.beam((x,y,.035),(x,y,4.276),.079,.079,'oak')
    for h in [1.674,4.104]:
        k.drum((x,y,h),.078,.074,.078,7,'gold')
    k.drum((x,y,4.205),.058,.094,.096,7,'cut')
    k.drum((x,y,4.301),.094,.029,.088,7,'gold')


def _plume(k,s):
    # Two opposite horse-tail standards: pale and dark. The straying tips
    # lift off the silhouette instead of forming a solid feather or a cone.
    for j in range(5):
        def point(t,edge):
            a = pi*(.94-.88*t)
            x = s*(1.501+(.387+.021*j)*(1-cos(1.66*t))+.066*t+.073*sin(t*pi)+.054*sin(t*tau+j)*t)
            z = 4.356+(.291+.022*j)*sin(t*pi*1.15)-(.237+.012*j+.131*sin(4*j))*t*t
            w = (.018+.072*sin(t*pi))*(1-t**2)*edge
            return x+w*cos(a), .098*s-.007*j+t*(.21+.095*sin(t*6+j))+.7*w, z+w*sin(a)
        mat = (['linen','felt','honey'] if s<0 else ['tar','oak','shade'])[j%3]
        for i in range(6):
            u,v = i/6,(i+1)/6
            k.sheet([point(u,-1),point(u,1),point(v,1)]+([point(v,-1)] if i!=5 else []),mat)


def _wing(k,s):
    # The red stair pattern is woven into the sloping panel topology, not
    # projected onto it. Two humps share a low saddle at the middle seam.
    cuts = (0,.212,.291,.494,.562,.745,.823,1.038,1.119,1.283,1.501,1.655,1.744,2.082)
    steps = (.043,.043,.153,.153,.293,.293,.418,.418,.532,.532,.382,.244,.244,.053)
    def pole(u,v,face):
        q = min(1.,u/1.501)
        x = u*s
        depth,eave = _hem(u)
        high = 3.166+.943*q**2 if u<=1.501 else 4.109-2.129*((u-1.501)/.581)**.71
        z = eave+(high-eave)*v*(.645+.355*v)+.101*v*(1-v)*sin(15*x)
        y = -face*depth*(1-v)+.098*s*q*v
        return x,y,z
    for face in [-1,1]:
        def seam(i,j):
            b = steps[i]
            return pole(cuts[i],(0,b,b+.095,.665,.852,1)[j],face)
        for i in range(len(cuts)-1):
            for j,mat in enumerate(['linen','madder','felt','linen','felt']):
                k.sheet([seam(i,j),seam(i+1,j),seam(i+1,j+1),seam(i,j+1)],mat)
            k.beam(seam(i,0),seam(i+1,0),.043,.039,'gold')
        for i in [0,8,13]:
            a,b = seam(i,0),seam(i,5)
            if i != 0:
                k.beam((s*(1.105 if i==8 else 1.904),.098*s+face*1.068,1.57),a,.057,.057,'oak')
                k.beam(a,(s*1.501,s*.098,4.145),.017,.017,'cut')
            if i==0 and s<0:
                continue
            k.beam(a,b,.022,.022,'honey')
    _swag(k,0,s*1.119,None,None,.269,'madder','honey')
    _swag(k,s*1.119,s*2.082,None,None,.204,'madder','honey')


def _fair(k):
    for s in (-1,1):
        _cart(k,s)
        _wing(k,s)
        _plume(k,s)
    k.drum((0,-.994,2.688),.024,.076,.11,6,'gold')
    k.drum((0,-.994,2.798),.076,.038,.063,6,'gold')



def _fresco(k,x,y,z,w,h,angle,glass):
    # Local tangent coordinate, measured just off a particular drum facet.
    def inset(outline,layer,mat):
        d = .0065*layer
        k.panel([(x+d*cos(angle)-u*w*sin(angle),y+d*sin(angle)+u*w*cos(angle),z+v*h)
                 for u,v in outline],mat)
    for i,mat in enumerate(['gold','plaster','shade' if glass else 'bluecloth']):
        a,b = .493-.031*i,.012+.046*i
        inset([(-a,b),(a,b),(a,.721),(a*.69,.903-b/2),(0,1.-b/2),
               (-a*.69,.903-b/2),(-a,.721)],i+1,mat)
    if glass:
        for i in [-1,0,1]:
            a = i*.212
            inset([(a-.026,.079),(a+.026,.079),(a+.026,.864),(a-.026,.864)],4,'gold')
        inset([(-.419,.665),(.419,.665),(.419,.702),(-.419,.702)],4,'gold')
    else:
        # Palmettes inlaid in stone, with alternating violet and porcelain
        # leaves. The tips are isolated from the gold frame by a dark key.
        inset([(-.024,.114),(.024,.114),(.018,.773),(-.018,.773)],4,'honey')
        for s in (-1,1):
            for i in range(3):
                rise = .167+i*.169
                u = (.33-.047*i)*s
                inset([(0,rise),(u*.823,rise+.052),(u,rise+.245),(.172*u,rise+.119)][::s],5,
                      ['gold','herb','porcelain'][i])
                inset([(.031*s,rise),(u,rise+.201),(.12*s,rise+.068)][::s],6,'honey')
        inset([(0,.622),(.088,.76),(0,.864),(-.088,.76)],6,'gold')


def _tower(k):
    x,y = -1.505,-.873
    for z,r,h in [(1.313,.473,.94),(2.367,.654,1.136)]:
        k.drum((x,y,z),r,r,h,8,'snow')
        for i in range(8):
            a = tau*(i+.5)/8
            d = r*cos(pi/8)
            _fresco(k,x+d*cos(a),y+d*sin(a),z+.038,r*.732,h-.103,a,z>2 and i%3==1)
    k.drum((x,y,2.236),.479,.682,.162,8,'chalk')
    k.drum((x,y,2.369),.686,.688,.054,8,'gold')
    k.drum((x,y,3.416),.656,.703,.081,16,'fossil')
    _cupola(k,x,y,3.491,.696,.782,flutes=10)


def _shop(k,s):
    x = s*1.505
    k.box((x,.512,1.219),(.858,1.755,2.376),'snow')
    k.box((x,.503,.165),(.917,1.857,.26),'sill')
    k.box((x,.458,1.845),(.898,1.802,.078),'brick')
    k.box((x,.383,2.454),(.941,2.014,.193),'lime')
    for u in [x-.377,x+.377]:
        k.box((u,-1.243,.676),(.133,.147,1.279),'snow')
        for h in [.132,1.221]:
            k.box((u,-1.243,h),(.194,.192,.172),'chalk')
    k.box((x,-.857,1.296),(.953,1.065,.125),'lime')
    k.box((x,-.834,.057),(.943,1.123,.053),'fossil')
    _counter(k,x,-1.304,.086,-s,False)
    for d in [-1,1]:
        for y in [.091,.887]:
            _fresco(k,x+d*.43,y,.382,.49,1.154,0 if d>0 else pi,True)
        k.box((x+d*.396,.492,.953),(.087,.108,1.357),'plaster')
        k.box((x+d*.396,-.824,.933),(.085,.077,.716),'plaster')
        k.box((x+d*.396,-.795,.296),(.076,.836,.423),'plaster')
    if s>0:
        k.box((x,-.837,1.82),(.913,1.008,.98),'snow')
        for u in [-.198,.198]:
            _fresco(k,x+u,-1.344,1.396,.357,.809,-pi/2,False)
        k.box((x,-.808,2.329),(1.026,1.139,.145),'chalk')
        k.box((x,-.778,2.401),(.942,1.173,.054),'brick')
    else:
        _tower(k)
    for y in [-.413,.903]:
        u = 1.171*s
        k.box((u,y,1.148),(.246,.334,2.214),'snow')
        for h in [.211,2.134]:
            k.box((u,y,h),(.298,.394,.207),'fossil')
        k.box((u,y,2.043),(.303,.342,.051),'brick')
    for d in [-1,1]:
        k.box((x+d*.307,-1.399,.201),(.05,.025,.23),'cut')
    k.box((x,1.402,1.086),(.451,.024,1.67),'oak')
    _fresco(k,x,1.416,.353,.439,1.432,pi/2,False)


def _loggia(k):
    # One deep, continuous soffit over the carts. The high arcade is light
    # by comparison, with a balustrade and five clear openings to the sky.
    _arch(k,0,.152,2.237,1.024,.109,.228,1.513,2.608,10)
    k.box((0,.316,2.572),(3.963,1.691,.138),'fossil')
    k.box((.185,.337,2.506),(3.42,1.623,.063),'brick')
    y = -.393
    for i in range(6):
        x = -1.145+.602*i
        k.drum((x,y,2.637),.072,.049,.681,8,'snow')
        k.drum((x,y,3.285),.065,.105,.088,7,'lime')
        k.box((x,y,3.385),(.195,.181,.045),'gold')
        k.box((x,y,2.709),(.152,.166,.136),'chalk')
        k.box((x,.947,3.201),(.121,.134,1.14),'plaster')
        if i<5:
            _arch(k,x+.301,y,3.402,.234,.067,.234,.158,3.734,6)
            for j in range(4):
                k.box((x+.127+j*.119,y,2.76),(.033,.042,.251),'chalk')
    for v in [y,.941]:
        k.box((.36,v,2.885),(3.101,.087,.06),'oxblood')
        k.box((.36,v,3.681),(3.264,.212,.088),'lime')
        k.box((.36,v,3.774),(3.28,.242,.064),'gold')
    k.roof((.358,.284,3.778),3.268,1.533,.174,'moss_tile','cut',hip=.697)
    for i in [-1,1]:
        _swag(k,i*.131,i*1.036,-.631,2.649,.317,'wine','gold')
        for j in range(3):
            u = 1.072+.057*j
            v = u+.064
            h = 1.873-.084*j
            k.sheet([(i*u,-.607,2.649),(i*u,-.652,h),(i*v,-.712,h-.061),
                     (i*v,-.638,2.649)],'herb' if j==1 else 'wine')
    for x in [-1.131,1.866]:
        for v in [y,.938]:
            k.drum((x,v,3.794),.092,.063,.127,6,'chalk')
            k.drum((x,v,3.92),.081,0,.163,6,'gold')


def _raceme(k, x, y, z, r):
    festoon(k, x, y, z, r, 'violet')


def _straits(k):
    for s in [-1,1]:
        _shop(k,s)
    _loggia(k)
    # A row of copper boxes holds wisteria over the upper loggia.
    for i in range(6):
        x = -.84+.466*i
        k.box((x,-.551,3.795),(.45,.168,.127),'copper')
        _raceme(k,x,-.613+.032*sin(i*4),3.882,.228+.028*cos(i*3))
    _raceme(k,1.62,-1.217,2.434,.312)
    _raceme(k,1.826,-.821,2.425,.244)
    _raceme(k,1.67,.973,3.836,.203)
    _raceme(k,-1.686,.392,2.657,.253)
    _raceme(k,.038,1.027,3.814,.193)


def build(k,style):
    if style=='steppe_nomad':
        _fair(k)
    else:
        _straits(k)
