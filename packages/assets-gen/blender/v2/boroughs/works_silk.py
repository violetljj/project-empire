"""Two trades of the southern sea: shaded timber and a cut through stone.

The oasis dries its precious boards out of the sun; the straits move logs
through open galleries. The quarry sheds each borrow their city's skyline.
"""
from math import cos, pi, sin

from works import boulder, logs, planks, wheel, winch


def _quarter(k, start, x, y):
    for i in range(start, len(k.verts)):
        u, v, z = k.verts[i]
        k.verts[i] = x+v, y-u, z


def _batter(k, x, y, z, w, d, h, taper, mat):
    def ring(a, b, height):
        return [(x+i*a/2, y+j*b/2, height) for i, j in [(-1,-1), (1,-1), (1,1), (-1,1)]]
    low, high = ring(w, d, z), ring(w-taper, d-taper, z+h)
    k.join(low, high, mat)
    k.panel(high, mat)
    k.panel(low[::-1], mat)


def _blade(k, x, y, z, width, height, n):
    # Leave a slit of daylight below the moving cut. Teeth face down.
    k.box((x,y,z+height/2), (width,.023,height), 'iron')
    k.box((x,y,z+height), (width+.062,.071,.049), 'cut')
    for i in range(n):
        u, t = x-width/2+width*i/n, width/n
        k.sheet([(u,y,z+.002), (u+t*.82,y,z-.032), (u+t,y,z+.002)], 'iron')


def _ribbon(k, x, y, z, w, h):
    # Two raised corners and a swinging fork below the knot.
    for i in range(4):
        def pt(j, v):
            t = j/4
            return (x+w*(t-.5)+.042*v, y+.028*sin(t*9+v), z-h*v*(.78+.22*abs(2*t-1)))
        k.sheet([pt(i,0), pt(i+1,0), pt(i+1,.89), pt(i,.89)], 'team')
        k.sheet([pt(i,.89), pt(i+1,.89), pt(i+1,1.), pt(i,1.)], 'gold')


def _barrel(k, x, front, back, z, r, h, copper):
    # A true hollow soffit. The rib feet land on the piers, not on a slab.
    n = 10
    bays = 3
    def shell(i, y, t):
        a = pi*i/n
        return x+(r+t)*cos(a), y, z+(h+t)*sin(a)
    def band(y, end, t, inner, mat):
        for i in range(n):
            a,b = shell(i,y,t),shell(i+1,y,t)
            c,d = shell(i,end,t),shell(i+1,end,t)
            e,f = shell(i,y,inner),shell(i+1,y,inner)
            g,l = shell(i,end,inner),shell(i+1,end,inner)
            k.panel([a,c,d,b], mat(i))
            k.panel([e,a,b,f], mat(i))
            k.panel([g,l,d,c], mat(i))
            if inner < 0:
                k.panel([e,f,l,g], 'tar' if copper else 'sand')
    dy = (back-front)/bays
    for j in range(bays):
        def plate(i):
            if not copper:
                return 'sand' if (j+i)%7 == 2 else 'lime'
            if i in (0,n-1) or (i-1-j*3)%(n-1) < 2:
                return 'copper'
            return 'terra' if j == 1 else 'clay'
        band(front+j*dy+.004, front+(j+1)*dy-.004, 0, -.055, plate)
    for j in range(bays+1):
        at = front+j*dy
        edge = j == 0 or j == bays
        w = .019 if copper and not edge else .058
        mat = ('copper' if edge else 'gold') if copper else 'chalk'
        band(at-w, at+w, .024 if copper else .061, -.058 if edge else -.013,
             lambda i: 'fossil' if not copper and i%4 == 2 else mat)
    k.panel([shell(i,front+.032,-.035) for i in range(n+1)], 'shade')
    for i in range(-2, 3):
        u = i*.269
        k.box((x+r*u,front+.007,z+.397*h*(1-u*u)**.5),
              (.045 if not copper else .076,.064,.846*h*(1-u*u)**.5), 'snow' if copper else 'cut')
    for s in [-1,1]:
        k.box((x+s*(r-.048),(front+back)/2,z-.025), (.157,back-front+.14,.082),
              'chalk' if copper else 'oak')
    k.box((x,front,z-.017),(2*r+.044,.161,.101),'fossil' if copper else 'oak')


def _rack(k, x, y, width, length):
    # Log bunks raised off the damp floor, bright end grain at the lane.
    for s in [-1,1]:
        k.box((x,y+s*length*.34,.121),(width,.105,.168),'oak')
        for t in [-1,1]:
            k.box((x+t*width/2,y+s*length*.34,.42),(.041,.05,.511),'cut')
    logs(k, (x+.132,y,.204), length, .076, 3, 'y')
    planks(k, (x-.256,y-.011,.205), length+.093, .25, 8, 'y')
    k.box((x,y+.036,.646),(width,.844,.06),'cut')
    planks(k,(x+.028,y-.013,.677),length-.058,.31,4,'y')


def _drive(k, x, y, z, r):
    # Shaft through the wall, outboard pillow block on a forked shoe.
    wheel(k,(x,y,z),r,axis='x',teeth=True)
    k.beam((x-.136,y,z),(x+.396,y,z),.065,.065,'iron')
    for s in [-1,1]:
        k.beam((x-.102,y+s*r*.85,.073),(x-.102,y,z),.054,.061,'cut')
    k.box((x-.102,y,.095),(.138,2*r+.048,.111),'oak')
    k.box((x-.106,y,z),(.071,.161,.108),'oak')


def _vault_saw(k):
    x, front, back, spring = .072, -.401, .833, 1.10
    _barrel(k,x,front,back,spring,.576,.444,False)
    for side in [-1,1]:
        u = x+.513*side
        for y in [front, back]:
            _batter(k,u,y,.037,.227,.254,1.039,.082,'sand')
            k.box((u,y,.136),(.245,.273,.188),'lime')
            k.box((u,y,1.013),(.201,.223,.093),'plaster')
        k.box((u,.207,.909),(.121,1.184,.287),'sand')
        for y in [-.16,.236,.608]:
            k.box((u,y,.949),(.125,.119,.201),'shade')
            k.box((u,y,.853),(.143,.151,.035),'chalk')
    k.box((x,back,.555),(.911,.123,1.033),'oak')
    _rack(k,x,.013,.772,1.14)
    # Silk escapes the crown of the arch and is pinned to low reed poles.
    k.cloth((x,-.669,1.104),1.009,.524,.201,.122,'wine','team')
    for u in (x-.504,x+.504):
        k.drum((u,-.925,.039),.034,.024,.92,7,'oak')
        k.drum((u,-.925,.856),.045,.043,.055,7,'gold')
        k.beam((u,-.925,.906),(u,front,1.084),.032,.035,'cut')
    _drive(k,-.679,.489,.494,.324)
    k.beam((-.739,.484,.362),(-.739,.069,.525),.039,.042,'cut')
    for i in range(6):
        def point(j, v):
            t = j/6
            return (-.542-.048*sin(pi*t), front+1.228*t,
                    1.115-.126*sin(pi*t)-v*(.126-.056*sin(pi*t)))
        k.sheet([point(i,0),point(i+1,0),point(i+1,1),point(i,1)],'wine')
    start = len(k.verts)
    _blade(k,0,0,.447,.568,.099,9)
    _quarter(k,start,-.687,-.225)
    for y in [-.504,.061]:
        k.box((-.69,y,.323),(.079,.08,.561),'oak')
    planks(k,(-.705,-.204,.045),.76,.224,5,'y')
    k.pot(-.707,-.746,.037,.132,.296,'clay')
    k.pot(.799,-.446,.037,.112,.21,'turquoise')
    k.crate(.811,.091,.037,.23,.405,.303)


def _steps(k, x, y, n, w, d, height, mat):
    for i in range(n):
        top = .037+height*(i+1)/n
        k.box((x,y+i*d,(top+.037)/2),(w,d,top-.037),mat)
        k.box((x,y+i*d-.021,top-.021),(w+.027,d+.031,.049),'fossil')


def _drying(k):
    # A stepped terrace for drying long boards. Open air through the
    # sunshade above; a traveller can see the wheel and saw in one plane.
    _steps(k,-.717,-.71,6,.356,.177,.954,'sand')
    k.box((-.707,.605,.513),(.366,.688,.954),'lime')
    for j in [0,2,4,6]:
        k.drum((-.873,-.697+.177*j,.172+.159*min(j,5)),.027,.024,.296,6,'oak')
    k.beam((-.873,-.716,.442),(-.873,.202,1.264),.047,.05,'cut')
    k.beam((-.873,.179,1.256),(-.873,.828,1.256),.047,.05,'cut')
    k.box((-.873,.79,1.115),(.064,.059,.281),'oak')
    start = len(k.verts)
    _ribbon(k,0,0,1.272,.314,.447)
    _quarter(k,start,-.908,.553)
    _batter(k,.166,.562,.037,1.431,.716,.92,.102,'sand')
    k.box((.134,.565,.974),(1.542,.799,.087),'plaster')
    k.door(.361,.212,.048,.381,.69)
    k.arch((.361,.189,.714),.187,.058,.109,'chalk',8,.091)
    for x in [.143,.579]:
        k.box((x,.187,.378),(.069,.117,.669),'lime')
        k.box((x,.19,.685),(.103,.134,.073),'chalk')
    for x in [-.38,-.208,.587,.756]:
        k.box((x,.173,.858),(.06,.231,.057),'oak')
    k.box((.115,.892,1.072),(1.477,.127,.174),'lime')
    planks(k,(-.227,.597,1.019),.527,.35,3)
    # The slatted head catches light as individual strokes, not one roof.
    for x in [.128,.797]:
        for y in [.333,.813]:
            k.box((x,y,1.354),(.076,.075,.702),'oak')
        k.box((x,.567,1.649),(.113,.731,.072),'cut')
    for j in range(7):
        k.box((.452,.233+.108*j,1.705),(.936-.034*(j%3),.077,.055),'cut' if j%2 else 'oak')
    for x in [.128,.797]:
        for y in [.333,.813]:
            k.beam((x,y,1.405),(.47,y,1.641),.035,.035,'oak')
            k.drum((x,y,1.581),.058,.062,.056,6,'straw')
    winch(k,(.464,.151,1.305),.084,.415)
    for u in [.196,.731]:
        k.beam((u,.371,1.033),(u,.148,1.328),.069,.08,'cut')
        k.beam((u,.148,1.305),(u,.41,1.58),.045,.047,'oak')
        k.box((u,.151,1.306),(.09,.113,.122),'oak')
    planks(k,(.434,.597,1.021),.526,.25,4)
    k.cloth((.037,-.229,1.013),.956,.812,.203,.097,'honey','wine')
    for x in [-.438,.512]:
        k.box((x,-.636,.464),(.059,.06,.846),'oak')
        k.beam((x,-.636,.821),(x,.207,1.019),.04,.035,'cut')
    k.box((.481,.189,1.614),(.646,.05,.053),'oak')
    for x in [.16,.793]:
        k.beam((x,.195,1.608),(x,.336,1.535),.042,.052,'oak')
    # The teeth clear the bench and the open stair on the left.
    wheel(k,(-.127,-.52,.47),.292,teeth=True)
    k.beam((-.127,-.778,.47),(-.127,.286,.47),.057,.057,'iron')
    for x in [-.376,.15]:
        k.beam((x,-.719,.058),(-.127,-.719,.502),.067,.064,'oak')
    k.box((-.127,-.719,.49),(.131,.12,.135),'cut')
    _blade(k,.364,-.698,.408,.413,.117,7)
    for x in [.17,.593]:
        k.box((x,-.68,.317),(.087,.092,.556),'oak')
    planks(k,(.462,-.835,.037),.647,.234,5)
    for i in range(4):
        k.beam((.664+i*.076,-.352,.057),(.608+i*.076,.196,1.113),.065,.059,'cut' if i%2 else 'oak')
    logs(k,(.094,-.12,.037),.789,.087,2)
    k.pot(-.801,.578,.992,.09,.17,'jade')


def _throat(k, x, y, z):
    # Four perforated faces. A pointed vent really is open through the
    # tower; the through-timbers cast the dark lines across the interior.
    for i in [-1,1]:
        for j in [-1,1]:
            k.box((x+i*.286,y+j*.286,z+.454),(.084,.084,.919),'lime')
            k.drum((x+i*.286,y+j*.286,z+.941),.047,.041,.081,7,'sand')
            k.dome((x+i*.286,y+j*.286,z+1.022),.042,.042,7,'chalk',2)
    for i in range(4):
        a = pi*i/2
        start = len(k.verts)
        k.box((0,-.286,z+.441),(.054,.072,.912),'sand')
        for base in [z,z+.433]:
            for u in [-.137,.137]:
                for s in [-1,1]:
                    pts = [(u+s*t,-.249,base+h) for t,h in
                           [(0,.39),(.065,.345),(.114,.289),(.114,.433),(0,.433)]]
                    k.extrude(pts if s>0 else pts[::-1],(0,-.079,0),'lime')
        for j in range(start,len(k.verts)):
            u,v,h = k.verts[j]
            k.verts[j] = x+u*cos(a)-v*sin(a),y+u*sin(a)+v*cos(a),h
    for j in range(3):
        k.box((x,y,z+j*.433),(.692,.692,.052),'chalk')
        for side in [-.188,.188]:
            k.box((x+side,y,z+j*.433-.021),(.041,.866,.042),'oak')
            k.box((x,y+side,z+j*.433-.056),(1.071,.044,.047),'oak')
    k.box((x,y,z+.924),(.753,.753,.069),'sand')


def _wind_mine(k):
    x, y = .141, .424
    _batter(k,x,y,.037,1.056,1.032,.985,.402,'sand')
    _batter(k,x,y,.039,1.093,1.068,.131,.047,'lime')
    _throat(k,x,y,1.019)
    start = len(k.verts)
    _ribbon(k,0,0,1.419,.296,.525)
    _quarter(k,start,-.218,y)
    k.box((-.208,y,1.403),(.077,.439,.054),'cut')
    # Worn top curb of the shaft and the return of the hoisting rope.
    k.box((.315,-.474,.06),(.585,.612,.041),'shade')
    for s in [-1,1]:
        k.box((.315+s*.296,-.474,.114),(.089,.731,.143),'quarry')
        k.box((.315,-.474+s*.329,.114),(.518,.072,.142),'chalk')
    wheel(k,(.315,-.227,.622),.402,.087,14,'tar','cut')
    winch(k,(.315,-.54,.622),.141,.446,'y')
    k.beam((.315,-.871,.622),(.315,.032,.622),.064,.063,'iron')
    k.beam((.443,-.548,.61),(.443,-.548,.073),.024,.023,'straw')
    for y in [-.806,-.146]:
        for u in [-.038,.693]:
            k.beam((u,y,.068),(.315,y,.673),.071,.079,'oak')
            k.box((u,y,.118),(.157,.138,.129),'sill')
        k.box((.315,y,.632),(.162,.089,.109),'cut')
    # Malachite and ochre, not bright ingots before the ore is smelted.
    k.box((-.522,-.56,.09),(.656,.532,.091),'tar')
    for s in [-1,1]:
        k.box((-.522+s*.315,-.56,.19),(.049,.574,.266),'oak')
        k.box((-.522,-.56+s*.247,.195),(.613,.043,.248),'cut')
        for t in [-1,1]:
            k.box((-.522+s*.279,-.56+t*.267,.197),(.052,.046,.293),'iron')
    for i,mat in enumerate(('stone','copper','sill','turquoise','clay','copper','quarry')):
        boulder(k,(-.516+.197*(i%3-1),-.652+.195*(i//3%2),.119+.164*(i//6)),.106+.016*(i%3),mat)
    for i in range(3):
        boulder(k,(-.651+.105*(i%2),-.063+.319*i,.037),.19-.021*i,'stone' if i!=1 else 'chalk')
    k.shrub(-.762,.739,.04,.152,'blossom')


def _pillar(k, x, y, z, top):
    k.box((x,y,z+.088),(.201,.202,.176),'quarry')
    k.drum((x,y,z+.169),.085,.061,top-z-.268,8,'snow')
    k.drum((x,y,top-.139),.07,.096,.079,8,'fossil')
    k.box((x,y,top-.034),(.193,.19,.083),'chalk')
    k.box((x,y,top-.082),(.176,.179,.026),'brick')


def _finial(k, x, y, z):
    k.drum((x,y,z),.045,.023,.094,8,'gold')
    k.drum((x,y,z+.094),.039,0,.075,8,'gold')


def _copper_saw(k):
    x, front, back = .054, -.577, .784
    _barrel(k,x,front,back,1.237,.554,.389,True)
    _finial(k,x,front,1.636)
    for side in [-1,1]:
        u = x+.504*side
        for edge in [front,.111,back]:
            _pillar(k,u,edge,.037,.911)
        for at in [-.233,.448]:
            start = len(k.verts)
            k.arch((0,0,.903),.269,.087,.153,'snow',6,.248)
            _quarter(k,start,u,at)
        k.box((u,.106,1.185),(.172,1.512,.057),'brick')
    k.arch((x,front,.909),.415,.094,.16,'snow',7,.243)
    k.arch((x,back,.909),.415,.094,.16,'chalk',6,.243)
    _rack(k,x,.041,.798,1.276)
    _drive(k,-.673,.42,.52,.327)
    _blade(k,-.193,-.749,.537,.487,.088,8)
    for u in [-.43,.047]:
        k.box((u,-.749,.36),(.052,.067,.643),'oak')
        k.box((u,-.733,.113),(.119,.21,.133),'cut')
    # Gathered wine cloth hangs along the cool north arcade.
    for s in [-1,1]:
        for i in range(6):
            def pt(j, v):
                t = j/6
                return (-.548+.026*cos(t*8), .11+s*(.69*t+.014),
                        1.21-.103*sin(t*pi)-v*(.449*(1-t)**2+.033))
            k.sheet([pt(i,0), pt(i+1,0), pt(i+1,1), pt(i,1)], 'wine')
    _ribbon(k,.54,-.681,.953,.17,.51)
    k.drum((-.694,-.676,.038),.122,.134,.303,10,'oak')
    for h in [.071,.26]:
        k.drum((-.694,-.676,h),.142,.141,.037,10,'iron')
    planks(k,(.804,.269,.037),.985,.218,5,'y')
    k.crate(.786,-.494,.037,.247,.29,.263)


def _apse_saw(k):
    # A crosswise tile loft. One round stair bay takes the weight of the
    # east gable; boards leave on rollers down the broad stair to the west.
    _steps(k,-.725,-.786,4,.365,.199,.392,'quarry')
    k.box((-.192,.412,.223),(1.479,.831,.374),'brick')
    k.box((-.192,.412,.398),(1.522,.863,.097),'quarry')
    for x in [-.704,.239]:
        _pillar(k,x,.122,.443,1.037)
        k.box((x,.774,.819),(.136,.161,.757),'brick')
        k.box((x,.454,1.18),(.109,.986,.094),'oak')
        for y in [.11,.794]:
            k.beam((x,y,1.176),(x,.451,1.61),.063,.063,'cut')
    k.arch((-.233,.122,1.023),.39,.091,.176,'snow',9,.216)
    k.box((-.201,.125,1.307),(1.266,.207,.07),'fossil')
    k.box((-.227,.763,1.258),(1.171,.107,.206),'oak')
    k.roof((-.174,.43,1.279),1.546,1.008,.361,'terra','oxblood')
    k.box((-.174,.428,1.647),(1.617,.086,.05),'gold')
    k.box((-.914,.429,1.286),(.061,.936,.055),'oak')
    for i in range(-2,3):
        h = .331-.096*abs(i)
        k.box((-.915,.429+.132*i,1.284+h/2),(.034,.038,h),'cut')
    k.box((-.916,.428,1.356),(.049,.649,.023),'oxblood')
    _finial(k,-.906,.43,1.65)
    logs(k,(-.197,.484,.447),.82,.079,2)
    u, v = .553, -.221
    for z,base,top,h,mat in [
        (.037,.388,.361,.225,'quarry'), (.238,.339,.334,.779,'snow'),
        (.357,.36,.346,.052,'brick'), (.879,.351,.353,.059,'brick'),
        (.976,.357,.379,.089,'chalk'), (1.061,.386,.379,.05,'gold'),
    ]:
        k.drum((u,v,z),base,top,h,12,mat)
    for i in range(5):
        a = (i-4.5)*pi/6
        x,y = u+.324*cos(a), v+.324*sin(a)
        k.beam((x,y,.572),(x,y,.814),.087,.087,'shade')
        k.drum((x,y,.531),.072,.065,.05,6,'chalk')
        k.dome((x,y,.807),.047,.055,6,'shade',2)
    k.dome((u,v,1.111),.379,.227,16,'copper',5)
    _finial(k,u,v,1.331)
    wheel(k,(-.22,-.18,.59),.322,.079,13,'oak','cut',teeth=True)
    k.beam((-.22,-.342,.59),(-.22,.225,.59),.072,.078,'iron')
    for x in [-.445,.003]:
        k.beam((x,-.283,.085),(-.22,-.283,.616),.067,.067,'oak')
    k.box((-.213,-.282,.09),(.59,.147,.106),'chalk')
    _blade(k,.042,-.322,.507,.271,.096,6)
    for x in [-.094,.178]:
        k.box((x,-.333,.367),(.065,.083,.637),'oak')
    planks(k,(-.004,-.663,.037),.885,.289,6)
    logs(k,(.672,-.793,.037),.564,.087,2)
    _ribbon(k,-.639,-.004,1.335,.231,.437)


def _brick_mine(k):
    # The ashlar is cut on a travelling bed below a hanging gate saw.
    x,y = .047,.204
    for side in [-1,1]:
        u = x+.625*side
        _batter(k,u,y,.037,.482,.896,.196,.047,'quarry')
        k.box((u,y,.441),(.262,.726,.478),'brick')
        k.box((u,y,.631),(.306,.814,.123),'chalk')
        for j in range(4):
            edge = x+side*(.746-.07*j)
            k.box((edge,y,.424+.144*j),(.184,.622,.543+.268*j),'brick')
            k.box((edge,y,.71+.277*j),(.197,.682,.062),'stone')
    k.arch((x,y,.652),.529,.146,.721,'brick',13,.598)
    for at in [y-.363,y+.363]:
        k.arch((x,at,.654),.523,.038,.057,'clay',11,.586)
    # Slim gold-painted trestle head, open through both gables.
    k.box((x,y,1.39),(.962,.737,.092),'oak')
    for i in [-1,1]:
        for j in [-1,1]:
            u,v = x+i*.391,y+j*.278
            k.box((u,v,1.595),(.085,.091,.421),'cut')
            k.box((u,v,1.444),(.118,.123,.076),'gold')
            k.beam((u,v,1.489),(x,v,1.759),.051,.063,'cut')
            k.beam((u,v,1.53),(u,y,1.757),.049,.048,'oak')
            _finial(k,u,v,1.784)
    k.roof((x,y,1.764),1.043,.857,.215,'terra','gold',hip=.249)
    k.box((x+.199,y,2.004),(.027,.027,.277),'gold')
    _ribbon(k,x+.376,y,2.139,.346,.155)
    k.box((x+.376,y,2.138),(.387,.044,.024),'gold')
    k.beam((x,y,1.332),(x,y,.709),.045,.048,'iron')
    k.box((x,y,.829),(.894,.101,.079),'cut')
    for s in [-1,1]:
        k.box((x+s*.415,y,.664),(.055,.072,.406),'oak')
        k.beam((x,y,1.089),(x+s*.382,y,.836),.026,.028,'gold')
        k.box((x+s*.214,-.237,.095),(.076,1.374,.109),'oak')
    _blade(k,x,y,.536,.781,.154,14)
    k.box((x,-.296,.162),(.553,1.044,.071),'cut')
    _batter(k,x,-.358,.199,.444,1.091,.286,.04,'quarry')
    wheel(k,(-.656,-.285,.449),.248,.066,12,'tar','cut')
    winch(k,(-.656,-.446,.449),.079,.196,'y')
    k.beam((-.656,-.662,.449),(-.656,-.082,.449),.053,.052,'iron')
    for u in [-.839,-.474]:
        k.beam((u,-.612,.081),(-.656,-.612,.477),.061,.071,'oak')
    for i,mat in enumerate(['stone','quarry','sill','fossil']):
        boulder(k,(.501+i*.115,-.456-.218*(i%2),.037),.146-.012*i,mat)
    for i in range(3):
        k.box((-.537+i*.048,.84-i*.164,.108+.093*i),(.658-.041*i,.25,.142+.186*i),'quarry')
        boulder(k,(.398+i*.176,.764,.037),.164-i*.021,'quarry' if i else 'sill')


def build(k, style, role, variant):
    yards = {
        'desert_oasis': (_vault_saw, _drying, _wind_mine),
        'byzantine_med': (_copper_saw, _apse_saw, _brick_mine),
    }
    bay = 2 if role == 'mining_camp' else int(variant == 'v2')
    yards[style][bay](k)
