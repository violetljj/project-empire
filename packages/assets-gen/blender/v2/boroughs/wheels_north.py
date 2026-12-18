"""Under the fjord's turf, a bucket race. Under the guild's lean-to, a geared quern."""
from math import cos, sin, tau
from works import spindle, boulder


def _beam(k,a,b,w,mat='oak'):
    k.beam(a,b,w,w,mat)


def _slab(k,x,y,z,w,d,h,mat):
    """Knocked-off corners, a narrower upper bed and a lip catching the sun."""
    c = min(w,d)*.184
    def course(t,inset):
        u,v = w/2-inset,d/2-inset
        return [(x+a,y+b,z+t) for a,b in [(-u+c,-v),(u,-v),(u,v-.9*c),
                (u-.74*c,v),(-u,v),(-u,-v+1.26*c)]]
    low,belly,top = course(0,0),course(.82*h,0),course(h,min(.018,c*.44))
    k.panel(low[::-1],mat)
    k.join(low,belly,mat)
    k.join(belly,top,mat)
    k.panel(top,mat)


def _cloth(k,x,y,z,w,h):
    _beam(k,(x-w*.65,y,z),(x+w*.65,y,z),.037,'cut')
    for i in range(4):
        def p(a,t):
            u = a/4
            return x+w*(u-.5)+.035*t,y-.024*t*(1+sin(9*u)),z-t*(h-w*.58*abs(u-.5))
        k.sheet([p(i,0),p(i,.82),p(i+1,.82),p(i+1,0)],'team')
        k.sheet([p(i,.82),p(i,1),p(i+1,1),p(i+1,.82)],'linen')


def _sack(k,x,y,z,r):
    k.drum((x,y,z),.764*r,r,r*.927,9,'linen')
    k.drum((x,y,z+r*.927),r,r*.707,r*.612,9,'felt')
    k.drum((x,y,z+r*1.488),r*.775,.749*r,r*.154,9,'cut')
    k.dome((x,y,z+r*1.62),r*.713,r*.33,9,'snow',2)


def _race(k,x,w):
    """Cut the shallow bywash into a staggered apron of rounded riverstones."""
    bank = [(-.331,.244,-.948,.037),(-.408,.396,-.881,.049),(-.493,.433,-.811,.083),
            (-.477,.491,-.744,.087),(-.486,.477,.762,.093),(-.537,.339,.896,.089),
            (-.296,.226,.957,.037)]
    def p(j,i):
        a,b,y,z = bank[j]
        return x+w*(a+(b-a)*i*.25),y+.022*cos(i*3+j),z
    for j in range(len(bank)-1):
        for i in range(4):
            k.panel([p(j,i),p(j,i+1),p(j+1,i+1),p(j+1,i)],
                    'copper' if (i,j) in ((3,0),(2,1),(0,5),(0,4)) else 'turquoise')
        for i in (0,4):
            a,b = p(j,i),p(j+1,i)
            edge = [(*p[:2],.037) for p in (a,b) if p[2]>.037]
            k.panel([*edge,b,a][::1 if i else -1],'copper')
    for j in range(11):
        u = x+.183*w*sin(j*5.97)
        y = -.794+.154*j
        k.panel([(u-.093,y,.072),(u+.103,y-.033,.087),(u+.055,y+.003,.102)],
                'porcelain' if j%4 else 'copper')
    for a,y,r in [(-.509,-.884,.073),(-.195,-.933,.058),(.299,-.894,.039),
                  (.462,-.812,.067),(.294,.906,.076),(-.387,.871,.086)]:
        mat = 'quarry' if a<0 else 'sill'
        def ring(u,h):
            return [(x+a*w+u*cos(j*tau/5+a),y+.81*u*sin(j*tau/5+a),h) for j in range(5)]
        crest = ring(.597*r,.037+.891*r)
        k.join(ring(r,.037),crest,mat)
        k.panel(crest,mat)


def _pour(k,x,w,points):
    for i,((y,z),(v,h)) in enumerate(zip(points,points[1:])):
        for j in range(5):
            def p(a,b,c,t):
                return x+w*(a*.2-.5)*(1+.18*sin(4*t)),b+.012*cos(5*a+t),c+.018*sin(5*a+t)
            k.sheet([p(j,y,z,i),p(j+1,y,z,i),p(j+1,v,h,i+1),p(j,v,h,i+1)],
                    'turquoise' if j in (0,2,3) else 'porcelain')


def _radial(at,a,r,t=0):
    x,y,z = at
    return x,y+r*cos(a)-t*sin(a),z+r*sin(a)+t*cos(a)


def _rim(k,at,inner,outer,width,n,face,edge,lip=None):
    x,y,z = at
    def ring(s,r,lift=0.):
        return [_radial((x+s*(width/2+lift),y,z),i*tau/n,r) for i in range(n)]
    lo,hi = ring(-1,inner),ring(1,inner)
    near,far = ring(-1,outer),ring(1,outer)
    k.join(near,far,edge)
    k.join(hi,lo,edge)
    for s,inside,outside in [(-1,lo,near),(1,hi,far)]:
        mid = ring(s,lip[0],.011) if lip else outside
        for i in range(n):
            k.panel([inside[i-1],inside[i],mid[i],mid[i-1]][::-s],face)
            if lip:
                k.panel([mid[i-1],mid[i],outside[i],outside[i-1]][::-s],lip[1])


def _blade(k,at,a,profile,width,mat):
    x,y,z = at
    k.extrude([_radial((x-width/2,y,z),a,r,t) for r,t in profile],(width,0,0),mat)


def _bearing(k,at,w):
    """Open bronze-lined bushing. Only the inner shaft rotates."""
    _rim(k,at,.079,.143,w,8,'gold','tar',(.104,'iron'))


def _fjord(k,at):
    _,y,z = at
    _race(k,-.446,.621)
    # The outboard bearing sits on a split granite pier with a bywash in its foot.
    for x,w in [(-.837,.214),(-.092,.11)]:
        _bearing(k,(x,y,z),w*.8)
        _slab(k,x,y,.037,w+.032,.589,.203,'sill')
        _slab(k,x,y-.023,.239,w+.02,.497,.188,'quarry')
        _slab(k,x,y,.424,w,.382,.197,'stone')
        _slab(k,x,y,.619,w+.037,.432,.135,'quarry')
        k.box((x,y,.757),(w,.301,.067),'tar')
        for s in (-1,1):
            _beam(k,(x,y+s*.367,.108),(x,y+s*.104,.753),.054)
    for s in (-1,1):
        x = -.83+s*.111
        _beam(k,(x,-.186,.548),(x,-.401,.509),.057,'cut')
    k.box((-.83,-.298,.477),(.224,.229,.047),'tar')
    _pour(k,-.831,.154,[(-.162,.545),(-.388,.527),(-.455,.421),
                       (-.499,.204),(-.624,.11),(-.92,.068)])
    for x,v,r,m in [(-.883,.436,.103,'quarry'),(-.828,.687,.134,'sill'),
                    (-.909,.857,.08,'quarry'),(-.717,.853,.092,'stone'),
                    (-.649,-.89,.069,'sill'),(-.903,-.641,.074,'stone'),
                    (-.883,-.851,.106,'sill'),(-.129,-.687,.152,'quarry'),
                    (-.106,-.879,.089,'sill'),(.814,-.818,.126,'quarry')]:
        boulder(k,(x,v,.037),r,m)
    for x,v in [(-.812,.594),(-.128,-.797),(.751,-.744)]:
        k.shrub(x,v,.061,.113,None)


def _turf(k):
    """Three raked sod courses, exposed reed fringe and a weighted ridge."""
    def pos(s,u,t,lift=0):
        end = (2*u-1)**2
        return (.343*(1-t)+(.397+.558*s)*t,-.383+1.338*u,
                1.967-.663*t-.049*sin(t*3)+end*.079+lift)
    for s in (-1,1):
        for j in range(3):
            a,b = j/3,(j+1)/3
            for i in range(10):
                p,q = i/10,(i+1)/10
                lip = .055+.021*sin(7*i+4*j)
                lower = [pos(s,p,b),pos(s,q,b)]
                top = [pos(s,p,b,lip),pos(s,q,b,lip*.947)]
                k.sheet([pos(s,p,a),pos(s,q,a),top[1],top[0]],'reed' if j==2 else 'turf')
                k.sheet([*lower,*top[::-1]],'cut' if j<2 else 'reed')
                if (i+3*j)%7 in (0,1,5):
                    k.panel([pos(s,p,a,.018),pos(s,q,a,.021),pos(s,q,b-.07,.123),
                             pos(s,p,b-.04,.073)][::-s],'sage' if j<2 else 'reed')
        for u in [0,.263,.671,1]:
            _beam(k,pos(s,u,0,.078),pos(s,u,1,.049),.058,'oak')
        _beam(k,pos(s,0,1),pos(s,.5,1),.063,'tar')
        _beam(k,pos(s,.5,1),pos(s,1,1),.063,'tar')
        for u in [0,1]:
            _beam(k,pos(s,u,1),pos(s,u,-.146),.075,'cut')
            _beam(k,pos(s,u,.497),pos(s,u,.031),.031,'tar')
    for i in range(4):
        _beam(k,pos(1,i*.25,0,.029),pos(1,(i+1)*.25,0,.029),.137,'reed')
    for u in [.07,.386,.74,.94]:
        _beam(k,pos(1,u,.147,.074),pos(1,u,-.081,.073),.047,'oak')


def _millhouse(k):
    _slab(k,.444,.196,.037,1.058,1.445,.221,'sill')
    _slab(k,.438,.214,.233,1.034,1.338,.246,'stone')
    for i in range(4):
        _slab(k,.426,-.439-.129*i,.037,.53+.049*i,.147,.436-.109*i,'quarry' if i%2 else 'stone')
    k.box((.43,.302,.936),(.896,1.013,.957),'tar')
    for v in [-.214,.813]:
        sign = -1 if v<0 else 1
        k.sheet([(-.033,v,1.339),(.892,v,1.339),(.343,v,1.968)],'oak')
        for i in range(9):
            x = .032+i*.099
            h = .864+.591*(1-abs(x-.343)/(.503 if x>.343 else .421))
            k.box((x,v,.465+h/2),(.093,.049,h),'oak' if i%4 else 'tar')
        for x in [-.016,.871]:
            _beam(k,(x,v,.442),(x,v,1.382),.098,'oak')
            _beam(k,(x,v,1.322),(.343,v,1.964),.089,'cut')
        for h in [.514,1.334]:
            k.box((.431,v,h),(1.014,.112,.084),'cut')
        k.box((.343,v+sign*.042,1.572),(.162,.053,.247),'shade')
        k.box((.343,v+sign*.067,1.574),(.027,.041,.273),'cut')
    for x in [-.014,.875]:
        for i in range(5):
            k.box((x,.305,.593+i*.16),(.068,1.003,.152),'oak' if i!=2 else 'tar')
        for y in [-.163,.354,.737]:
            k.box((x,y,.912),(.101,.082,.923),'tar')
    start = len(k.verts)
    k.window(.549,.849,.778,.237,.314,'cut')
    for i in range(start,len(k.verts)):
        x,y,z = k.verts[i]
        k.verts[i] = (1.098-x,1.698-y,z)
    k.door(.411,-.26,.472,.366,.682)
    k.window(.711,-.254,.782,.161,.216,'cut')
    k.box((.641,-.296,1.185),(.619,.106,.077),'oak')
    _cloth(k,.865,-.357,1.191,.169,.353)
    k.box((.825,-.478,.317),(.224,.372,.388),'stone')
    _sack(k,.817,-.522,.508,.12)
    _turf(k)


def _buckets(k,at):
    x,y,z = at
    spindle(k,(-.513,y,z),.059,.908,'oak','x','cut')
    spindle(k,at,.132,.495,'oak','x','cut',12)
    for s in (-1,1):
        centre = (x+s*.176,y,z)
        _rim(k,centre,.557,.674,.061,16,'oak','tar',(.633,'cut'))
        spindle(k,(x+s*.239,y,z),.146,.038,'iron','x','gold')
        for i in range(8):
            a = i*tau/8
            _blade(k,centre,a,[(.085,-.058),(.606,-.034),(.606,.034),(.085,.058)],.06,'oak')
            inlay = [(.161,-.036,.2058),(.603,-.016,.211),(.603,.016,.211),(.161,.036,.2058)]
            k.panel([_radial((x+s*u,y,z),a,r,t) for r,t,u in inlay][::s],'cut')
            spindle(k,_radial((x+s*.213,y,z),a,.598),.024,.028,'iron','x','iron',6)
    for i in range(16):
        a = i*tau/16
        _blade(k,at,a,[(.603,-.021),(.756,-.057),(.764,-.01),(.606,.023)],.448,'oak')
        _blade(k,at,a,[(.739,-.052),(.762,-.059),(.776,-.01),(.746,-.003)],.454,'cut')
        _blade(k,at,a,[(.583,-.014),(.601,-.015),(.561,.197),(.542,.198)],.342,'tar')


def _guild_bank(k,at):
    _,y,z = at
    _race(k,.506,.448)
    for x in [-.863,.849]:
        _bearing(k,(x,y,z),.127)
        _slab(k,x,y,.037,.224,.556,.234,'sill')
        _slab(k,x,y,.251,.208,.411,.165,'brick')
        for s in (-1,1):
            _beam(k,(x,y+s*.172,.387),(x,y+s*.076,.775),.094,'tar')
        k.box((x,y,.757),(.163,.451,.086),'oak')
        k.box((x,y,.438),(.217,.446,.051),'cut')
    # The two abutments stop short of the iron wheel's sweep.
    for x in [-.006,.867]:
        for v in [-.513,.526]:
            _slab(k,x,v,.037,.211,.697,.126,'sill')
            k.box((x,v,.23),(.193,.461,.162),'brick')
        for v in [-.689,.695]:
            _slab(k,x,v,.302,.221,.228,.082,'quarry')
    for x,v,r,m in [(-.792,.551,.128,'quarry'),(-.61,.669,.153,'sill'),
                    (-.688,.808,.117,'stone'),(-.361,.78,.125,'quarry'),
                    (-.714,-.744,.145,'sill'),(.864,-.866,.123,'stone'),
                    (-.043,-.885,.067,'sill')]:
        boulder(k,(x,v,.037),r,m)
    k.shrub(-.449,.72,.038,.179,None)
    k.shrub(.829,-.862,.111,.132,None)


def _quern(k):
    """Stationary bedstone, runner kerf and meal spout under the lantern drive."""
    x,y = -.445,.047
    k.drum((x,y,.037),.412,.378,.249,13,'stone')
    k.drum((x,y,.261),.357,.376,.057,14,'sill')
    k.drum((x,y,.309),.35,.35,.038,14,'iron')
    k.drum((x,y,.341),.334,.312,.177,14,'quarry')
    for i in range(14):
        a,b = i*tau/14,(i+1)*tau/14
        def p(angle,r,z):
            return x+cos(angle)*r,y+sin(angle)*r,z
        k.panel([p(a,.315,.516),p(a+.101,.308,.526),p(b,.113,.517)],'sill')
        if i%2==0:
            _beam(k,p(a,.373,.115),p(a,.344,.371),.041,'iron')
    k.drum((x,y,.511),.146,.153,.082,11,'oak')
    k.drum((x,y,.583),.161,.126,.057,11,'iron')
    k.box((x,y,.637),(.313,.277,.091),'tar')
    # The bran outlet sits off-axis: the sack can be lifted without fouling a post.
    k.beam((x,-.284,.411),(-.367,-.598,.321),.166,.047,'cut')
    for s in [-1,1]:
        _beam(k,(x+s*.084,-.289,.443),(-.367+s*.084,-.594,.348),.044,'oak')
    _sack(k,-.369,-.645,.037,.14)
    _sack(k,-.14,-.58,.037,.103)


def _leanto(k):
    """An open machine shed, with bolted trusses rather than a blank gable."""
    def top(x,y):
        return 1.988+.302*y-.106*x+.061*y*y
    for x in [.013,.877]:
        for v in [-.806,.919]:
            s = -1 if v<0 else 1
            _slab(k,x,v,.039,.194,.146,.236,'stone')
            k.box((x,v,.313),(.172,.145,.099),'brick')
            k.box((x,v,.342),(.148,.147,.08),'sill')
            _beam(k,(x,v,.358),(x,v,top(x,v)),.111,'tar')
            for h in [.563,1.172]:
                k.box((x,v,h),(.124,.121,.054),'iron')
            base = top(x,v)
            _beam(k,(x,v,base-.501),(x,v-s*.41,top(x,v-s*.41)-.083),.076,'oak')
            k.box((x,v,base-.143),(.129,.136,.082),'cut')
        _beam(k,(x,-.837,top(x,-.837)-.091),(x,.935,top(x,.935)-.091),.103,'oak')
    for v in [-.807,.903]:
        _beam(k,(-.046,v,top(-.046,v)-.109),(.936,v,top(.936,v)-.109),.106,'tar')
        for x,s in [(.013,1),(.877,-1)]:
            _beam(k,(x,v,top(x,v)-.673),(x+s*.426,v,top(x+s*.426,v)-.127),.067,'cut')
            _beam(k,(x,v,.596),(x+s*.183,v,.363),.076,'oak')
        _beam(k,(.019,v,.421),(.87,v,.421),.073,'tar')
    for v in [-.862,-.088,.376,.901]:
        _beam(k,(-.061,v,top(-.061,v)-.052),(.976,v,top(.976,v)-.052),.082)
    for i in range(9):
        a = -.079+i*.118
        b = a+.117
        l = -.899+.052*cos(i*4)
        r = .924+.049*sin(i*3)
        for j,(u,v) in enumerate([(l,-.219),(-.221,.416),(.414,r)]):
            k.extrude([(x,t,top(x,t)-.038) for x,t in [(a,u),(b,u),(b,v),(a,v)]],
                      (0,0,.051+.018*sin(i*3)), 'cut' if i in (0,7) or (i,j)==(4,2) else 'oak')
        if i in (0,5,8):
            _beam(k,(a+.047,l,top(a,l)+.018),(a+.047,r,top(a,r)+.018),.044,'iron')
    for v in [-.812,.854]:
        _beam(k,(-.089,v,top(-.089,v)+.029),(.976,v,top(.976,v)+.029),.056,'tar')
    _cloth(k,.736,-.863,1.452,.236,.396)
    _beam(k,(.751,-.84,1.434),(.751,-.801,1.621),.04,'cut')
    for v in [.417,.626,.827]:
        k.box((-.185,v,.091),(.433,.149,.104),'oak')
    k.crate(-.168,.633,.139,.276,.336,.328)


def _gear(k,at):
    x,y,z = at
    spindle(k,(-.014,y,z),.061,1.877,'iron','x','gold',12)
    spindle(k,(.394,y,z),.137,.65,'oak','x','cut',12)
    spindle(k,(.107,y,z),.158,.066,'iron','x','gold',10)
    _rim(k,at,.499,.66,.169,20,'oak','tar',(.576,'iron'))
    for i in range(20):
        a = tau*i/20
        _blade(k,at,a,[(.626,-.059),(.738,-.041),(.761,-.024),
                       (.761,.026),(.733,.047),(.626,.057)],.159,'iron')
        if i%2==0:
            _blade(k,at,a,[(.083,-.077),(.546,-.029),(.557,.028),(.103,.044)],.146,'oak')
            _blade(k,(x-.079,y,z),a,[(.124,-.053),(.518,-.012),(.518,.019),(.124,.008)],.029,'cut')
            spindle(k,_radial((x-.096,y,z),a,.614),.023,.021,'gold','x',n=6)
    # Rear bucket crown takes the stream; both wheels and the pinion share an axle.
    rear = (.634,y,z)
    _rim(k,rear,.501,.599,.068,12,'oak','tar')
    for i in range(12):
        a = tau*i/12
        if i%2==0:
            _blade(k,rear,a,[(.094,-.057),(.559,-.027),(.559,.026),(.094,.057)],.063,'oak')
        _blade(k,(.482,y,z),a,[(.536,.005),(.741,-.059),(.758,-.008),(.547,.051)],.354,'cut')
    pin = -.445
    for s in (-1,1):
        spindle(k,(pin+s*.099,y,z),.182,.046,'oak','x','iron',12)
        spindle(k,(pin+s*.122,y,z),.119,.017,'gold','x','gold')
    for i in range(10):
        spindle(k,_radial((pin,y,z),i*tau/10,.144),.035,.183,'cut','x',n=6)


def build(k,style):
    if style=='nordic_viking':
        at = (-.435,.041,.888)
        _fjord(k,at)
        _millhouse(k)
        first = len(k.verts)
        _buckets(k,at)
    elif style=='ironforge_guild':
        at = (.232,.063,.889)
        _guild_bank(k,at)
        _quern(k)
        _leanto(k)
        first = len(k.verts)
        _gear(k,at)
    else:
        raise ValueError(style)
    return first,'MillWaterwheel',at
