"""The Crescent's wind court and the Straits' octagonal shield guard.
South is -Y. Rotate complete bays, including their fittings, around the yard.
"""
from math import cos, sin, pi, tau

from book import cross, unit
from works import spindle, winch


def _place(k, start, x, y, a):
    c,s = cos(a),sin(a)
    for j in range(start,len(k.verts)):
        u,v,z = k.verts[j]
        k.verts[j] = x+c*u-s*v,y+s*u+c*v,z


def _aperture(k,x,y,z,w,h,mat='shade'):
    head = h-.35*w
    pts = [(x-w/2,y,z),(x+w/2,y,z)]
    pts.extend((x+w/2*cos(j*pi/5),y,z+head+.35*w*sin(j*pi/5)) for j in range(6))
    k.extrude(pts,(0,-.038,0),mat)


def _portal(k,x,y,z,r,h,t,d,top,brick=False,n=8):
    """Recessed spandrel, exposed soffit, contrasting crown and springers."""
    def p(j,s,extra=0,recess=0):
        a = pi*j/n
        return x+(r+extra)*cos(a),y+s*(d*.5-recess),z+(h+extra)*sin(a)
    for j in range(n):
        key = j in [0,n-1,(n-1)//2,n//2]
        mat = ('fossil' if key else 'clay') if brick else ('plaster' if key else 'lime')
        for s in [-1,1]:
            rim = [p(j,s),p(j,s,t),p(j+1,s,t),p(j+1,s)]
            k.panel(rim if s<0 else rim[::-1],mat)
            a,b = p(j,s,t-.008,.021),p(j+1,s,t-.008,.021)
            wall = [b,a,(*a[:2],top),(*b[:2],top)]
            k.panel(wall if s<0 else wall[::-1],'brick' if brick else 'sand')
        k.panel([p(j,-1),p(j+1,-1),p(j+1,1),p(j,1)],'chalk')
        k.panel([p(j,-1,t),p(j,1,t),p(j+1,1,t),p(j+1,-1,t)],mat)


def _shield(k,x,y,z,w,h,mat):
    # Fold two cheeks around a gilt spine. The foot is longer than the head.
    for side in [-1,1]:
        def point(i,outer):
            u,v = [(0,.51),(.34,.434),(.49,.27),(.47,.038),(.321,-.262),(0,-.549)][i]
            return x+side*w*u*outer,y-.078*(1-outer)*(0<i<5),z+h*v
        for i in range(5):
            k.sheet([point(i,0),point(i,1),point(i+1,1),point(i+1,0)]
                    if 0<i<4 else ([point(0,0),point(1,1),point(1,0)]
                                    if not i else [point(4,0),point(4,1),point(5,1)]),mat)
            def lip(j):
                u,v,b = point(j,1)
                return x+.906*(u-x),v-.011,z+.926*(b-z)
            k.sheet([point(i,1),point(i+1,1),lip(i+1),lip(i)],'oak')
    spindle(k,(x,y-.084,z+.044*h),w*.124,.058,'gold','y','iron',8)


def _weapons(k,x,y,short=False):
    for s in [-1,1]:
        k.box((x+s*.306,y,.38),(.059,.071,.688),'oak')
        k.box((x+s*.306,y,.087),(.099,.242,.1),'tar')
    for z in [.163,.624]:
        k.box((x,y,z),(.78,.062,.059),'cut')
    for i in range(5):
        u,h = x+(i-2)*.126, (.768+.063*(i%3)) if short else (.977+.119*(i%3))
        k.beam((u,y-.085,.048),(u,y-.044,h),.028,.029,'cut')
        k.drum((u,y-.044,h-.048),.026,.021,.061,5,'gold')
        k.drum((u,y-.044,h),.053,0,.18,5,'iron')


def _standard(k,x,y,h,moon):
    k.drum((x,y,.037),.048,.028,h,8,'oak')
    k.drum((x,y,h-.01),.071,.053,.104,7,'gold')
    k.drum((x,y,h+.09),.075,0,.213,7,'gold')
    k.box((x+.223,y,h-.097),(.637,.058,.059),'cut')
    k.box((x+.229,y,h-.113),(.609,.062,.024),'gold')
    def cloth(t,v):
        return x+.043+.424*t+.043*v,y-.097*sin(pi*t)-.048*v,h-.115-.095*sin(pi*t)-.89*v
    for i in range(6):
        a,b = i/6,(i+1)/6
        for u,v,mat in [(0,.11,'team'),(.11,.93,'indigo' if moon else 'wine')]:
            k.sheet([cloth(a,u),cloth(b,u),cloth(b,v),cloth(a,v)],mat)
        p = cloth((a+b)/2,1.07-.16*(i%2))
        k.sheet([cloth(a,.93),cloth(b,.93),p],'indigo' if moon else 'wine')
    def emblem(j,t):
        a = pi*(.21+1.58*j/14)
        r = .145-t*.056*sin(pi*j/14)-.006*t if moon else .124+t*(.02+.018*(j%2))
        u,v = .254+r*cos(a),h-.575+r*sin(a)
        t = (u-.069)/.424
        fall = (h-.115-.095*sin(pi*t)-v)/.89
        return x+u,cloth((u-.043-.043*fall)/.424,fall)[1]-.016,v
    for j in range(14):
        k.sheet([emblem(j,0),emblem(j+1,0),emblem(j+1,1),emblem(j,1)],'felt' if moon else 'gold')


def _crescent(k,side):
    # Curved, tapered sections normal to the tusk's centreline, wrapped
    # in two bronze collars where the thrust goes into the pier.
    last = None
    for j in range(13):
        t = j/12
        a = pi*t
        x = side*(1.335+.706*sin(a)-.295*t*t)
        y,z = -.658+.42*t-.67*t*t,1.649+1.649*(1-cos(a*.5))
        axis = unit((side*(.706*pi*cos(a)-.59*t),.42-1.34*t,1.649*pi*.5*sin(a*.5)))
        right = unit(cross(axis,(0,1,0)))
        up = cross(axis,right)
        r = (.24 if j<4 else .223)*(1.01-t)**.72
        ring = []
        for i in range(9):
            u = tau*i/9
            ring.append(tuple(p+r*(c*cos(u)+s*sin(u)) for p,c,s in zip((x,y,z),right,up)))
        if last is not None:
            k.join(last,ring,'gold' if j in [1,3] else 'sill' if j==2 else 'fossil')
        last = ring
    k.panel(last,'chalk')


def _oasis_bay(k,w,count):
    span = w/count
    for i in range(count):
        x = (i+.5)*span-w/2
        _portal(k,x,0,.917,span/2-.106,.405,.101,.226,1.797)
        for s in [-1,1]:
            _aperture(k,x+s*span*.145,-.069,1.45,.134,.211)
        if count==3 and i!=1:
            k.door(x,.133,.047,span-.189,.967)
    for i in (range(count+1) if count!=2 else [1]):
        x = span*i-w/2
        k.box((x,0,.898),(.208,.198,1.722),'sand')
        k.box((x,0,.195),(.269,.291,.315),'lime')
        k.box((x,0,.878),(.242,.24,.091),'chalk')
        k.beam((x,-.174,.114),(x,-.086,.868),.138,.122,'lime')
    k.box((0,0,1.755),(w+.229,.267,.099),'plaster')
    k.box((0,0,1.679),(w+.219,.231,.049),'clay')


def _crescent_court(k):
    # Leave the whole courtyard between the horns open to the sky.
    # The gate runs beside the awning rather than into the weapons rack.
    start = len(k.verts)
    _oasis_bay(k,2.82,3)
    _place(k,start,0,1.143,pi)
    k.box((0,.961,1.812),(2.956,.482,.112),'lime')
    for j in range(7):
        k.box(((j-3)*.464,1.097,1.946),(.217,.191,.195),'sand')
    k.box((0,1.334,.625),(.721,.097,1.176),'oak')
    k.door(0,1.274,.082,.61,1.121)
    for i in range(3):
        k.box((-.161,-.907+i*.17,.074+i*.033),(.616,.193,.074+.066*i),'quarry' if i!=1 else 'lime')
    k.extrude([(-.466,-.478,.037),(-.466,.351,.037),(-.466,.351,.061),
               (-.466,-.478,.244)],(.61,0,0),'lime')
    for s in [-1,1]:
        start = len(k.verts)
        _oasis_bay(k,.851,1)
        _place(k,start,s*.9845,-.657,0)
        start = len(k.verts)
        _oasis_bay(k,1.8,2)
        _place(k,start,s*1.41,.243,s*pi/2)
        _crescent(k,s)
        k.box((s*1.414,-.657,1.46),(.319,.348,.478),'lime')
        k.beam((s*1.694,-.64,.126),(s*1.414,-.64,1.379),.222,.168,'sand',True)
        k.box((s*1.688,-.64,.127),(.241,.29,.181),'lime')
        # The covered drill aisles each have an exposed inner arcade.
        start = len(k.verts)
        for y in [-.45,.45]:
            _portal(k,y,0,1.089,.368,.39,.077,.141,1.587,False,6)
        k.box((0,0,.59),(.166,.136,1.1),'sand')
        k.box((0,0,1.054),(.211,.192,.096),'chalk')
        k.box((0,0,1.565),(1.843,.162,.108),'cut')
        _place(k,start,s*.539,.243,s*pi/2)
        for j in range(4):
            y = -.559+.438*j
            k.beam((s*.491,y,1.626),(s*1.457,y,1.881),.087,.074,'oak')
            k.box((s*1.371,y,1.889),(.168,.158,.206),'lime')
        start = len(k.verts)
        k.cloth((0,0,1.869),1.318,.864,.231,.135,'linen','cut')
        _place(k,start,s*.982,.096,-s*pi/2)
    k.cloth((.827,-1.015,1.419),1.222,.748,.347,.126,'wine','team')
    for s in [-1,1]:
        x = .827+s*.611
        if s<0:
            k.drum((x,-1.337,.037),.044,.029,1.086,7,'oak')
        k.drum((x,-1.337,1.031),.055,.057,.087,7,'gold')
        k.beam((x,-1.337,1.079),(x,-.636,1.419),.031,.035,'cut')
        k.box((x,-1.337,.114),(.142,.149,.157),'quarry')
    k.box((.355,-.644,1.418),(.521,.063,.067),'oak')
    k.beam((.565,-.64,.924),(.223,-.64,1.408),.052,.044,'cut')
    _weapons(k,.839,-.942,True)
    for x in [-1.31,-.863]:
        spindle(k,(x,-1.108,.361),.192,.061,'oak','y','gold',12)
        spindle(k,(x,-1.144,.361),.15,.026,'wine','y','cut',10)
        spindle(k,(x,-1.171,.361),.045,.032,'iron','y','gold',7)
        k.beam((x,-1.078,.064),(x,-1.078,.506),.058,.059,'oak')
        k.box((x,-1.058,.082),(.114,.284,.091),'tar')
    start = len(k.verts)
    _weapons(k,0,0)
    _place(k,start,-1.782,.621,-pi/2)
    _standard(k,1.438,-1.337,3.237,True)


def _fort_wall(k,w,gate):
    if gate:
        _portal(k,0,0,.851,.313,.298,.101,.251,1.268,True,10)
        for x in [-.39,.39]:
            k.box((x,0,.614),(.158,.208,1.152),'brick')
            k.box((x,0,.819),(.193,.26,.086),'chalk')
        for i in range(7):
            k.box(((i-3)*.089,.126,.603),(.087,.082,1.128),'tar' if i%3 else 'oak')
        k.box((0,.073,.621),(.612,.049,.059),'iron')
        for i in range(3):
            k.box((0,-.283+i*.092,.074+i*.036),(.656,.173,.076+i*.072),'quarry' if not i else 'chalk')
        k.box((0,.012,1.439),(w,.19,.376),'brick')
    else:
        k.box((0,.013,.832),(w,.19,1.59),'brick')
        for i,z in enumerate([.141,.417,.676,.946,1.184]):
            k.box((0,.012,z),(w,.213,.089 if i else .189),'chalk' if i%2 else 'snow')
    for x in [-.146,.146]:
        _aperture(k,x,-.071,1.273,.124,.207)
        k.box((x,-.101,1.272),(.156,.076,.03),'fossil')
    k.box((0,0,1.507),(w,.229,.033),'oxblood')
    k.box((0,0,1.588),(w,.242,.113),'chalk')


def _guard_roof(k):
    # Eight terracotta gores converge on the green copper calotte.
    k.drum((0,0,1.628),1.102,.598,.419,8,'terra')
    for i in range(8):
        a = tau*i/8
        k.beam((1.134*cos(a),1.134*sin(a),1.629),(.59*cos(a),.59*sin(a),2.076),
               .067,.074,'clay',True)
    k.drum((0,0,2.017),.642,.66,.089,16,'chalk')
    k.drum((0,0,2.106),.66,.653,.048,16,'gold')
    k.dome((0,0,2.154),.632,.425,24,'copper',5)
    for i in range(12):
        a = tau*i/12
        def p(j,t):
            b = j*pi/10
            return (.637*cos(a)*cos(b)-t*sin(a),.637*sin(a)*cos(b)+t*cos(a),
                    2.154+.432*sin(b))
        for j in range(5):
            k.panel([p(j,-.013),p(j,.013),p(j+1,.013),p(j+1,-.013)],'gold')
    k.drum((0,0,2.565),.114,.056,.083,9,'gold')
    k.drum((0,0,2.638),.04,.089,.057,8,'gold')
    k.drum((0,0,2.695),.089,0,.113,8,'gold')


def _watch(k):
    # The high sounding loft at the west stair looks over the low target gallery.
    x,y = -.919,1.203
    k.box((x,y,1.024),(.647,.647,1.974),'brick')
    for z,w,h,mat in [(.142,.773,.212,'quarry'),(.382,.674,.078,'snow'),
                      (1.14,.681,.101,'chalk'),(1.945,.731,.083,'snow'),(2.038,.816,.117,'fossil')]:
        k.box((x,y,z),(w,w,h),mat)
    for i in range(4):
        start = len(k.verts)
        for z in [.629,1.386]:
            _aperture(k,0,-.305,z,.136,.331)
        k.box((.306,-.306,2.421),(.125,.125,.674),'snow')
        k.box((.306,-.306,2.693),(.161,.161,.091),'chalk')
        _portal(k,0,-.306,2.738,.244,.151,.061,.115,2.982,True,6)
        _place(k,start,x,y,i*pi/2)
    k.roof((x,y,2.967),.922,.922,.413,'terra','gold',hip=.42)
    k.drum((x,y,3.362),.044,.081,.086,8,'gold')
    k.drum((x,y,3.448),.081,0,.185,8,'gold')
    k.roof((.344,1.551,1.194),1.981,.783,.241,'terra','clay',hip=.228)
    for u in [-.572,.344,1.26]:
        for v in [1.273,1.849]:
            k.box((u,v,.459),(.143,.153,.844),'brick')
            k.box((u,v,.852),(.194,.188,.095),'chalk')
            if v>1.5:
                k.box((u,v,1.097),(.092,.095,.421),'oak')
    for u in [-.114,.802]:
        _portal(k,u,1.273,.87,.378,.241,.077,.137,1.246,False,6)
        k.box((u,1.726,.446),(.08,.109,.819),'oak')
        spindle(k,(u,1.66,.558),.258,.061,'cut','y','straw',10)
        spindle(k,(u,1.614,.558),.139,.033,'tar','y','wine',9)


def _octagon(k):
    base = len(k.verts)
    for i in range(8):
        a = i*pi/4
        start = len(k.verts)
        gate = i in (0,4)
        _fort_wall(k,.851,gate)
        if not gate and i!=6:
            _shield(k,0,-.108,.728,.405,.879,'gold' if i!=2 else 'team')
        if i==6:
            _weapons(k,0,-.199)
        _place(k,start,1.009*sin(a),-1.009*cos(a),a)
        start = len(k.verts)
        k.box((0,0,.835),(.163,.189,1.596),'brick')
        for z in [.402,.664,.934,1.184]:
            k.box((0,0,z),(.18,.212,.104),'fossil')
        k.box((0,0,.142),(.214,.238,.208),'quarry')
        k.box((0,0,1.631),(.176,.241,.237),'snow')
        a += pi/8
        _place(k,start,1.111*sin(a),-1.111*cos(a),a)
    start = len(k.verts)
    _guard_roof(k)
    _place(k,start,0,0,pi/8)
    _place(k,base,.076,-.531,0)
    _watch(k)
    _standard(k,.85,-1.589,2.814,False)


def _sack(k,x,y,z,r,open_top=False):
    k.drum((x,y,z),r*.71,r,.89*r,7,'felt')
    if open_top:
        k.drum((x,y,z+.89*r),r,r*.888,.59*r,7,'linen')
        k.dome((x,y,z+1.459*r),r*.77,r*.412,8,'straw',2)
    else:
        k.drum((x,y,z+.89*r),r,r*.236,.951*r,7,'linen')
        k.drum((x,y,z+1.841*r),r*.181,r*.34,.23*r,6,'cut')


def _hive(k,x,y,r,h):
    # Punched air holes in the oblique walls, staggered up the sunward face.
    profile = [(0,1.),(.092,1.02),(.231,.984),(.38,.956),(.509,.876),
               (.653,.778),(.792,.645),(.908,.453),(1.,.235)]
    n = 16
    for j,((z,a),(top,b)) in enumerate(zip(profile,profile[1:])):
        for i in range(n):
            def pt(u,v,inset=0):
                def axis(fn):
                    p,q = tau*(i-.5)/n,tau*(i+.5)/n
                    return (fn(p)*(1-u)+fn(q)*u)*(r*(a*(1-v)+b*v)-inset)
                return x+axis(cos),y+axis(sin),.036+h*(z*(1-v)+top*v)
            corners = [pt(0,0),pt(1,0),pt(1,1),pt(0,1)]
            mat = 'lime' if j==0 or (i+3*j)%17==0 else 'sand'
            if not 2<=j<=6 or (i+2*j)%4:
                k.panel(corners,mat)
                continue
            slit = [(.311,.29),(.695,.29),(.675,.619),(.338,.635)]
            mouth = [pt(u,v) for u,v in slit]
            inner = [pt(u,v,.024) for u,v in slit]
            k.join(corners,mouth,mat)
            k.join(mouth,inner,'loam')
            k.panel(inner,'shade')
    crown = .036+h
    k.drum((x,y,.036+.369*h),.976*r,.97*r,.027,16,'lime')
    k.drum((x,y,.036+.898*h),.498*r,.467*r,.029,16,'lime')
    k.drum((x,y,crown-.03),.309*r,.096*r,.136,10,'reed')
    for j in range(10):
        a = tau*j/10
        k.beam((x+.311*r*cos(a),y+.311*r*sin(a),crown-.049+j%3*.019),
               (x+.087*r*cos(a),y+.087*r*sin(a),crown+.132),.053,.045,'straw' if j%2 else 'reed')
    k.drum((x,y,crown+.057),.15*r,.154*r,.038,8,'oak')
    k.door(x,y-.976*r,.053,.233,.412)
    for s in [-1,1]:
        k.box((x+s*.137,y-.984*r,.273),(.042,.084,.467),'cut')
    k.box((x,y-r,.092),(.328,.172,.108),'quarry')


def _granaries(k):
    _hive(k,-.401,-.271,.479,1.324)
    _hive(k,.361,.388,.532,1.744)
    for side in [-1,1]:
        y = .386+.122*side
        k.beam((-.621,y,.056),(.145,y,1.74),.041,.046,'oak')
        k.beam((.129,y,1.698),(.325,y,1.698),.039,.042,'oak')
    for i in range(10):
        k.box((-.556+.0748*i,.387,.227+i*.165),(.038,.314,.037),'cut')
    # A shaded loading scale. Hoist a tied bag clear of the open measures.
    for x in [.406,.883]:
        for y in [-.823,-.178]:
            k.beam((x,y,.058),(x,-.501,1.044),.066,.064,'oak')
            k.box((x,y,.1),(.114,.119,.125),'quarry')
        k.box((x,-.501,1.065),(.091,.158,.253),'cut')
    winch(k,(.647,-.503,1.004),.083,.397)
    k.beam((.64,-.586,1.01),(.64,-.586,.721),.019,.019,'straw')
    _sack(k,.64,-.586,.42,.153)
    k.cloth((.65,-.489,1.244),.641,.384,.103,.083,'honey','team')
    for u in [.401,.897]:
        k.beam((u,-.68,1.137),(u,-.291,1.241),.039,.04,'cut')
    _sack(k,.153,-.774,.039,.144,True)
    _sack(k,.135,-.491,.039,.125)
    _sack(k,-.738,.165,.039,.153,True)


def _gallery_roof(k):
    # Red pantiles in a shallow barrel, divided by five dressed-stone ribs.
    z,r,h = 1.444,.584,.382
    section = [(r*cos(pi*j/12),.802,z+h*sin(pi*j/12)) for j in range(13)]
    k.extrude(section,(0,-1.552,0),'terra')
    for y in [-.747,-.387,.035,.451,.801]:
        k.arch((0,y,z),r-.022,.047,.054,'chalk',10,h-.023)
    for s in [-1,1]:
        k.box((s*.547,.022,z-.025),(.138,1.654,.08),'oxblood')
        start = len(k.verts)
        k.box((0,0,z-.002),(1.186,.139,.075),'chalk')
        _aperture(k,0,-.026,z+.026,.145,.205)
        k.arch((0,-.04,z+.142),.085,.044,.048,'brick',6,.099)
        _place(k,start,0,.026+s*.755,0 if s<0 else pi)


def _gallery(k):
    _gallery_roof(k)
    for x in [-.511,0,.511]:
        for y in [-.684,-.22,.247,.711]:
            if not x and -.5<y<.5:
                continue
            k.box((x,y,.121),(.169,.168,.169),'quarry')
            k.box((x,y,.595),(.123,.129,.814),'brick')
            k.box((x,y,.63),(.16,.158,.166),'chalk')
            k.box((x,y,1.028),(.163,.16,.092),'fossil')
    for s in [-1,1]:
        for x in [-.256,.256]:
            _portal(k,x,-.684 if s<0 else .711,1.065,.19,.219,.062,.131,1.391,True,6)
        start = len(k.verts)
        for y in [-.452,.014,.479]:
            _portal(k,y*s,0,1.065,.17,.228,.059,.128,1.387,True,6)
        _place(k,start,s*.511,0,s*pi/2)
        for i in range(6):
            k.box((s*.531,-.592+i*.244,1.382),(.159,.087,.111),'chalk')
    k.box((0,.019,.578),(1.056,1.462,.093),'tar')
    k.box((0,.019,.633),(1.121,1.408,.049),'cut')
    for i in range(4):
        for j in [-1,1]:
            _sack(k,j*.222,-.476+.323*i,.654,.134+.013*(i%2),i==2)
    # A pair of inclined bearers carry the cleated west ramp.
    for x in [-.913,-.681]:
        k.beam((x,-.813,.078),(x,.124,.633),.056,.064,'oak')
    for i in range(9):
        k.box((-.791,-.784+i*.107,.126+i*.063),(.345,.111,.045),'cut' if i%3 else 'oak')
    k.box((-.652,.114,.616),(.397,.148,.065),'oak')
    k.box((-.749,.112,.338),(.098,.123,.602),'brick')
    k.box((0,-.79,1.031),(.245,.052,.043),'gold')
    k.sheet([(-.105,-.797,1.038),(.105,-.797,1.038),(.094,-.84,.718),(-.099,-.824,.745)],'team')
    k.sheet([(-.099,-.824,.745),(.094,-.84,.718),(-.015,-.845,.638)],'team')
    _sack(k,.146,-.879,.037,.107,True)
    _sack(k,.375,-.877,.037,.11)
    # A sack cart just fits between the arcade and the east edge of the lot.
    for x in [.618,.944]:
        spindle(k,(x,.191,.195),.159,.044,'iron','x','oak',10)
        spindle(k,(x,.191,.195),.051,.079,'cut','x','iron',6)
    k.box((.781,.11,.235),(.288,.513,.067),'cut')
    for x in [.674,.892]:
        k.beam((x,.283,.246),(x,-.464,.103),.031,.037,'oak')
        k.box((x,-.202,.104),(.045,.065,.136),'oak')
    _sack(k,.781,.167,.268,.134)


def build(k,style,role):
    if style=='desert_oasis':
        (_crescent_court if role=='barracks' else _granaries)(k)
    else:
        (_octagon if role=='barracks' else _gallery)(k)
