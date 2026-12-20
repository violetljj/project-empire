"""Life on a two-tile plot. The service windows face the alley, the lower
door opens to the street; work, shade and outdoor stairs occupy the gap.
"""
from math import cos, sin, pi

from byzantine_med import _block, _cupola, _hip, _lantern, _olive, _side, _turn, _walk
from byzantine_med_water import residential_lane
from keep_stone import courses, roundel
from meso_sun_stone import banner, taper
from porphyry_courses import half_vault, mosaic, vault_face


def fan(k, x, y, z, r, h, mat='brick'):
    """Recessed lunette over the lintel with stone jamb blocks."""
    def arc(i, offset=0., depth=.079):
        a = i*pi/8
        return x+(r+offset)*cos(a), y-depth, z+(h+offset)*sin(a)

    # Embedded springing: only the face and exposed lips need dressing.
    for i in range(8):
        a,b = arc(i),arc(i+1)
        c,d = arc(i+1,.045),arc(i,.045)
        k.panel([a,d,c,b],mat if i not in (3,4) else 'fossil')
        k.panel([a,b,arc(i+1,0.,.021),arc(i,0.,.021)],'sill')
        k.panel([d,arc(i,.045,-.018),arc(i+1,.045,-.018),c],mat)
    k.panel([arc(i,0.,.021) for i in range(9)],'shade')
    for j in (-1,0,1):
        a = pi*(2+j)/4
        k.beam((x,y-.041,z),(x+r*cos(a),y-.041,z+h*sin(a)),.019,.022,'cut')
    for s in (-1,1):
        k.box((x+s*(r+.023),y-.044,z),(.094,.098,.049),'chalk')


def bolt(k, x, y, z, w, h, mat):
    """Fabric over a rail. The free hem sags and twists past the parapet."""
    def point(i, t):
        u = i/6
        return (x+w*(u-.5), y-.057*t-.019*cos(i*pi)-.023*sin(3*t),
                z-h*t-.031*sin(pi*u)+.029*u*t)
    for i in range(6):
        for a,b,m in [(0.,.73,mat),(.73,.8,'honey'),(.8,1.,mat)]:
            k.sheet([point(i,a),point(i,b),point(i+1,b),point(i+1,a)],m)


def silk_house(k):
    """A west stair to a loom loft; dye vats under a roofed drying gallery."""
    _block(k,-.162,.436,.032,1.269,.781,1.483)
    _hip(k,-.162,.423,1.478,1.479,.967,.352)
    _block(k,.593,.316,.032,.543,.886,.913,'plaster')
    k.door(.02,.043,.048,.401,.539)
    k.door(-.546,.045,.772,.304,.514)
    fan(k,-.546,.033,1.309,.162,.092)
    k.window(.031,.035,.962,.274,.254)
    k.window(.593,-.135,.321,.247,.306)
    _side(k,-.804,.439,.796)
    # The top tread is a landing; the handrail in the rear-alley kit meets it.
    for i in range(8):
        z = .048+.09*(i+1)
        y = -.826+i*.105
        k.box((-.589,y,(z+.032)/2),(.417,.107,z-.032),'chalk')
        k.box((-.589,y-.009,z-.015),(.443,.116,.032),'fossil')
    k.box((-.589,-.008,.398),(.418,.132,.742),'chalk')
    k.beam((-.792,-.869,.194),(-.792,.004,.901),.103,.139,'snow')
    # Upper rail, lintels and tile lean-to all bear on the lower arcade.
    xs = [-.312,.322,.815]
    _walk(k,xs,-.541,.037,.486,.728,.061,.117)
    taper(k,.247,-.246,.753,1.314,.704,.077,'fossil',-.015,.061)
    k.box((.308,-.529,.841),(1.061,.097,.059),'porphyry')
    for i in range(10):
        x = -.21+.11*i
        k.drum((x,-.533,.857),.027,.017,.163,6,'chalk')
    k.box((.304,-.531,1.035),(1.136,.082,.052),'cut')
    for x in xs:
        k.drum((x,-.542,.812),.045,.032,.439,8,'oak')
        k.box((x,-.54,1.241),(.134,.127,.079),'cut')
        k.beam((x,-.538,1.121),(x,-.319,1.32),.044,.053,'oak')
    k.box((.253,-.537,1.303),(1.265,.115,.081),'tar')
    for i in range(11):
        x = -.363+.124*i
        k.beam((x,-.651,1.328),(x,.115,1.523),.124,.051,'terra')
        k.beam((x-.061,-.651,1.351),(x-.061,.115,1.546),.034,.042,'clay')
    # Cross-beam and braced corner post support the high end of the lean-to.
    k.box((.258,.083,1.471),(1.312,.084,.081),'tar')
    k.box((.823,.079,1.173),(.094,.094,.558),'oak')
    k.beam((.823,.083,1.143),(.604,.083,1.456),.053,.051,'cut')
    k.beam((.842,-.534,1.279),(.842,.087,.887),.073,.058,'oak')
    for y in [-.078,.657]:
        k.box((.693,y,.989),(.438,.07,.166),'fossil')
    k.box((.856,.291,.988),(.081,.768,.163),'chalk')
    k.pot(.673,.471,.914,.119,.245,'turquoise')
    k.shrub(.673,.471,1.145,.195,'blossom')
    for x,w,h,m in [(-.062,.311,.37,'team'),(.357,.227,.269,'wine'),(.635,.166,.32,'linen')]:
        bolt(k,x,-.581,1.069,w,h,m)
    # A series of dyes at different strengths; undyed silk hangs over the tub.
    for x,y,r,h,m in [(.568,-.52,.196,.296,'purple'),(.774,-.758,.118,.212,'wine')]:
        courses(k,roundel(x,y,10),[(.036,r*.83,None),(h-.047,r,'oak'),
                (h-.014,r*1.02,'bronze'),(h,r*.878,'cut'),(h-.025,r*.841,'shade')])
        k.drum((x,y,h-.046),r*.847,r*.844,.023,10,m)
    k.beam((.551,-.559,.247),(.776,-.442,.614),.033,.031,'cut')
    k.pot(-.279,-.754,.037,.096,.201,'turquoise')


def firing(k,x,y):
    """A stoking mouth set into the splayed foot of a bottle kiln."""
    courses(k,roundel(x,y,12),[(.032,.287,None),(.13,.282,'sill'),(.151,.276,'lime'),
            (.413,.268,'brick'),(.441,.28,'chalk'),(.511,.239,'brick'),(.682,.137,'terra'),
            (.707,.129,'chalk'),(.921,.104,'brick'),(.937,.132,'porphyry'),
            (.978,.13,'clay'),(.993,.09,'chalk'),(.909,.086,'soot')])
    k.drum((x,y,.861),.095,.095,.061,12,'shade')
    front = y-.255
    k.box((x,front,.218),(.211,.052,.157),'soot')
    k.box((x,front-.032,.209),(.189,.031,.139),'shade')
    fan(k,x,front-.023,.279,.098,.088,'chalk')
    for s in [-1,1]:
        k.box((x+s*.121,front-.052,.205),(.049,.081,.149),'fossil')
    k.box((x,front-.053,.128),(.333,.156,.051),'sill')
    for i in range(4):
        u = x+.044*(i-1.5)
        k.beam((u,front,.171),(u+.012,front-.128,.173),.038,.044,'cut')


def pottery(k):
    """Throw, dry, fire. Pots graduate from the flywheel to the roof parapet."""
    _block(k,.287,.314,.032,1.024,1.068,1.227)
    half_vault(k,.295,.317,1.219,.573,1.241,.57,ribs=2)
    vault_face(k,.295,-.216,1.213,.541,.533,dye='plaster')
    vault_face(k,.295,.755,1.213,.541,.533,dye='brick')
    for j in (-1,0,1):
        z = 1.232
        x = .295+.216*j
        h = .236-.078*abs(j)
        k.box((x,-.259,z+h/2),(.119,.042,h),'shade')
        fan(k,x,-.25,z+h,.06,.07,'oxblood')
    _block(k,-.484,.279,.032,.668,.813,.957,'plaster')
    k.door(.079,-.228,.048,.415,.743)
    fan(k,.079,-.233,.812,.205,.129)
    k.window(.572,-.226,.621,.309,.336)
    k.window(-.529,-.129,.458,.247,.278)
    _side(k,-.816,.288,.437)
    xs = [-.832,-.213]
    _walk(k,xs,-.636,.037,.586,.902,.068,.121)
    start = len(k.verts)
    _walk(k,[-.51,0.],0,.037,.586,.902,.068,.121,columns=[])
    _turn(k,start,-1,-.832,-.636)
    taper(k,-.527,-.381,.933,.784,.657,.081,'fossil',-.013,.066)
    for s in [-1,1]:
        k.box((-.531+s*.329,-.302,1.067),(.071,.699,.119),'brick')
    for i,m in enumerate(['jade','clay','turquoise','clay']):
        k.pot(-.753+i*.143,-.411+.083*(i%2),1.013,.083,.207-.046*(i%2),m)
    k.box((-.527,.557,1.024),(.582,.074,.164),'brick')
    k.box((-.785,.293,1.019),(.075,.509,.158),'fossil')
    k.pot(-.61,.258,.956,.106,.244,'unglazed')
    k.pot(-.389,.383,.956,.102,.296,'unglazed')
    banner(k,-.347,-.716,1.018,.213,.326)
    # Open-sided flywheel with a toe board, clay in progress above the axle.
    x,y = -.551,-.741
    k.drum((x,y,.057),.193,.192,.059,12,'oak')
    k.drum((x,y,.103),.049,.044,.229,7,'tar')
    k.drum((x,y,.294),.153,.172,.058,12,'cut')
    k.pot(x,y,.347,.108,.213,'unglazed')
    firing(k,.612,-.529)
    k.pot(.304,-.742,.037,.092,.238,'celadon')


def vine(k,x,y,z,r):
    """Folded leaves at a woody node, with small berries hanging below."""
    for i in range(12):
        a = 2.39996*i
        reach = r*(.81+.19*cos(1.41*i))
        rise = r*(.29+.51*sin(i*1.113))
        def leaf(t,d,h):
            return (x+reach*(t*cos(a)-d*sin(a)),
                    y+reach*(t*sin(a)+d*cos(a)),z+t*rise+h*r)
        tip = leaf(1.,0.,-.041)
        fold = leaf(.457,0.,.193)
        for sign in (-1,1):
            edge = leaf(.483,.348*sign,.071)
            k.sheet([leaf(0.,0.,0.),edge,fold],'leaf')
            k.sheet([fold,edge,tip],('sage','turf','leaf')[i%3])
    for i in range(3):
        k.drum((x+.048*cos(i*2.4),y+.053*sin(i*2.4),z-.084-.024*i),
               .011,.043,.078,5,'purple')


def oven_house(k):
    """The baker's house: a barrel oven and a board of loaves below grape vines."""
    _block(k,-.114,.205,.032,1.271,1.153,1.013)
    _hip(k,-.114,.206,1.013,1.479,1.316,.401)
    _block(k,.641,.062,.032,.448,1.076,.781,'plaster')
    k.arch((.656,.061,.773),.032,.238,1.271,'terra',8,.013)
    k.door(-.049,-.374,.048,.426,.642)
    k.window(-.528,-.386,.394,.244,.291)
    for y in [.021,.522]:
        _side(k,-.754,y,.437)
    # Draw flue above the oven, not above the family room.
    courses(k,roundel(.691,-.053,8),[(.883,.174,None),(1.067,.151,'brick'),
            (1.095,.117,'chalk'),(1.309,.1,'brick'),(1.338,.13,'lime'),
            (1.395,.127,'terra'),(1.414,.08,'clay'),(1.346,.076,'soot')],top=True)
    k.box((.646,-.49,.415),(.274,.079,.196),'shade')
    fan(k,.646,-.505,.511,.136,.111)
    for s in (-1,1):
        k.box((.646+.154*s,-.529,.405),(.042,.085,.192),'brick')
        k.beam((.646+.124*s,-.497,.142),(.646+.124*s,-.682,.307),.051,.055,'oak')
    k.box((.648,-.612,.308),(.473,.318,.049),'sill')
    for i in range(5):
        u = .531+.055*i
        k.beam((u,-.498,.085),(u+.012,-.746,.088+(i%2)*.036),.059,.066,'cut',True)
    k.beam((.625,-.67,.351),(.299,-.892,.355),.033,.033,'oak')
    k.drum((.645,-.633,.333),.112,.112,.029,9,'cut')
    k.dome((.645,-.633,.361),.087,.063,8,'honey',2)
    for x in (-.8,.265):
        k.beam((x,-.816,.032),(x,-.79,.859),.059,.058,'oak')
        k.beam((x,-.79,.628),(x,-.536,.864),.046,.049,'cut')
    k.box((-.268,-.796,.836),(1.208,.071,.073),'cut')
    for i in range(6):
        x = -.797+.211*i
        k.beam((x,-.898,.864),(x,-.339,.986),.051,.054,'oak')
        vine(k,x,-.712+.039*cos(i*3.1),.906,.161+.029*sin(i*1.78))
    banner(k,.219,-.849,.833,.203,.314)
    for x in (-.716,-.382):
        for y in (-.771,-.513):
            k.beam((x,y,.034),(x,y,.328),.052,.063,'oak')
    k.box((-.551,-.647,.329),(.511,.389,.064),'cut')
    for i in range(6):
        x,y = -.716+.159*(i%3),-.728+.166*(i//3)
        k.dome((x,y,.36),.077,.059,8,'honey' if i%2 else 'sand',2)
        k.beam((x-.044,y-.018,.409),(x+.044,y+.018,.409),.014,.017,'linen')


def vintner(k):
    """An open grape press against the high shaded sleeping porch."""
    _block(k,-.538,.328,.032,.619,.921,1.563,'plaster')
    _block(k,.347,.371,.032,1.036,.843,1.056)
    _hip(k,.348,.363,1.056,1.169,1.039,.325)
    _side(k,-.852,.149,.482,.216,.323)
    _side(k,-.852,.546,.92,.269,.339)
    k.door(.058,-.057,.048,.338,.715)
    fan(k,.058,-.067,.773,.166,.104)
    k.door(-.55,-.14,.838,.298,.466)
    k.window(.656,-.056,.424,.257,.318)
    # A sleeping loggia over a cool store, open on three sides.
    _walk(k,[-.818,-.252],-.481,.037,.499,.744,.061,.131)
    taper(k,-.535,-.314,.761,.756,.518,.077,'fossil',-.013,.063)
    _walk(k,[-.818,-.252],-.479,.837,1.251,1.526,.06,.104)
    for x in [-.818,-.252]:
        k.box((x,-.295,1.492),(.098,.459,.122),'brick')
        k.box((x,-.287,.961),(.059,.346,.247),'chalk')
    _hip(k,-.538,.124,1.559,.798,1.544,.345,'y')
    for i in range(7):
        k.box((-.793+i*.086,-.493,.937),(.039,.049,.221),'chalk')
    k.box((-.541,-.493,1.052),(.594,.073,.054),'oak')
    bolt(k,-.567,-.544,1.083,.287,.383,'team')
    _olive(k,-.731,-.769,.138)
    k.pot(-.379,-.659,.037,.133,.338,'clay')
    # Retain the screw in the alley kit; the juice drains into a small jar.
    x,y = .541,-.434
    k.drum((x,y,.042),.226,.241,.231,10,'oak')
    k.drum((x,y,.269),.218,.218,.027,10,'wine')
    for z in [.074,.211]:
        k.drum((x,y,z),.244,.246,.029,10,'bronze')
    k.beam((x,-.618,.234),(.407,-.789,.194),.046,.044,'cut')
    k.pot(.397,-.793,.037,.093,.152,'jade')
    # A bent vine climbs the lone front post then runs along the trellis.
    k.beam((.858,-.766,.034),(.837,-.727,.966),.068,.066,'oak')
    k.beam((.804,-.745,.674),(.579,-.74,.947),.057,.053,'cut')
    k.box((.483,-.731,.932),(.913,.085,.075),'oak')
    k.beam((.114,-.771,.936),(-.265,-.283,1.067),.055,.063,'oak')
    for i in range(5):
        u = .066+.192*i
        k.beam((u,-.836,.968),(u,.011,1.048),.048,.056,'cut')
        vine(k,u,-.522+.162*cos(i*3.33),1.001,.159+.021*sin(i*2.57))
    k.beam((.069,-.359,1.005),(.847,-.693,.991),.041,.057,'olive_bark')
    for j in range(3):
        u = .804-.106*j
        k.drum((u,-.759,.707+.046*j),.013,.064,.176-.038*j,6,'purple')
    k.beam((.849,-.816,.097),(.789,-.705,.518),.043,.038,'leaf')
    k.beam((.789,-.705,.518),(.852,-.797,.952),.038,.036,'leaf')


def merchant(k):
    """Arcaded reception terrace between the merchant's tiled side rooms."""
    _block(k,-.015,.394,.032,1.515,.841,1.338)
    _lantern(k,-.061,.314,1.307,.495,.258,10)
    _cupola(k,-.061,.314,1.561,.538,.421,'terra',8)
    for s in [-1,1]:
        _block(k,s*.674,-.074,.032,.344,1.016,.985,'plaster')
        _hip(k,s*.674,-.077,.983,.508,1.252,.269,'y')
        k.window(s*.672,-.592,.359,.178,.243)
        fan(k,s*.672,-.597,.633,.087,.104)
    k.door(0,-.038,.048,.447,.666)
    fan(k,0,-.048,.741,.231,.173)
    _side(k,-.855,-.056,.429)
    _walk(k,[-.426,.426],-.639,.037,.698,1.098,.082,.151)
    taper(k,0,-.323,1.13,1.069,.863,.084,'fossil',-.023,.117)
    _walk(k,[-.434,0,.434],-.641,1.213,1.478,1.706,.049,.103,True)
    _hip(k,0,-.459,1.744,1.139,.759,.161)
    for s in [-1,1]:
        k.box((s*.426,-.362,1.691),(.105,.597,.107),'brick')
        k.box((s*.421,-.349,1.301),(.079,.62,.175),'chalk')
        k.drum((s*.418,-.126,1.348),.041,.036,.318,7,'porphyry')
        k.box((s*.437,-.656,1.091),(.203,.184,.046),'gold')
    k.box((0,-.692,1.256),(.852,.139,.096),'porphyry')
    banner(k,.042,-.782,1.313,.289,.369)
    mosaic(k,0,-.533,.046,.317,petals=8)
    _olive(k,-.706,-.802,.124)
    k.pot(.706,-.771,.041,.141,.271,'turquoise')
    k.shrub(.705,-.782,.296,.221,'rose')
    k.shrub(-.292,-.666,1.299,.167,'herb')


def house(k,variant):
    residential_lane(k,variant)
    {'tier1':oven_house, '':silk_house, 'tier3':merchant, 'v2':pottery, 'v3':vintner}[variant](k)
