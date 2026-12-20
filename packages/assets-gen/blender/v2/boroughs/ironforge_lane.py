"""Five trades on one street. Door sills and flue mouths are runtime anchors."""
from math import cos, pi, sin, tau

from furnace_yards_iron import billet, course, jambs
from guild_bench import bench, pin
from ironforge_guild_works import entry, flue, implement_rack, lamp, pennant
from ironforge_lane_frames import bay, fold, lean, room, shutters
from siege_fittings import axle, coil, turn


def collier(k):
    """The charcoal clamp sits in front of the house, away from the dry wood."""
    room(k,.147,.221,1.058,1.065,.771,"oak",sill=.218,cut=.177)
    fold(k,.119,.18,.803,1.469,1.384,.447,peak=.212,shoulder=.364)
    flue(k,.549,.315,.742,1.549,.19,False)
    entry(k,.043,-.371,.362,.57)
    lamp(k,.314,-.457,.699)
    bay(k,.686,.184,.342,.394,.199,angle=pi/2,depth=.125)
    shutters(k,.156,.779,.317,.329,.256,pi)
    # The dry side is open at both ends. Hold the timber off the damp ground.
    lean(k,-.584,-.536,.61,.716,.601,.872,mat="coal")
    for x in (-.858,-.313):
        k.box((x,.536,.434),(.071,.093,.807),"tar")
    for z in (.178,.343):
        k.beam((-.857,.551,z),(-.857,-.488,z),.048,.053,"oak")
    for y in (-.372,.397):
        k.box((-.575,y,.092),(.623,.105,.118),"oak")
    for i in range(4):
        for j in range(4-i):
            x = -.584+(j-1.5+i*.5)*.137
            y = -.551-.066*sin(7*i+2*j)
            z = .214+i*.119
            pin(k,x,(y+.542)/2,z,.071,.542-y,"tar" if (i+j)%3 else "oak")
            pin(k,x,y,z,.058,.012,"cut")
    # An axe caught in a split round; the poll, eye and blade differ in section.
    x,y = -.514,-.757
    k.drum((x,y,.031),.151,.137,.197,9,"oak")
    k.drum((x,y,.227),.132,.123,.019,9,"cut")
    k.beam((x-.047,y,.316),(x+.247,y+.063,.61),.045,.042,"cut",True)
    k.extrude([(x+a,y+.031,z) for a,z in
               ((-.019,.241),(.068,.267),(-.052,.386),(-.149,.378))],
              (0.,-.064,0.),"iron")
    k.box((x-.058,y,.332),(.096,.094,.065),"tar")
    x,y = .597,-.606
    k.drum((x,y,.026),.323,.284,.153,11,"sill")
    k.drum((x,y,.179),.286,.132,.278,11,"soot")
    k.drum((x,y,.452),.129,.114,.043,10,"stone")
    k.drum((x,y,.493),.083,.079,.005,9,"shade")
    for i in range(9):
        a = i*tau/9+.23
        k.beam((x+.296*cos(a),y+.296*sin(a),.145),
               (x+.098*cos(a),y+.098*sin(a),.46),.042,.031,"tar")
    for i in range(5):
        billet(k,.741+.098*cos(i),-.821+.036*sin(i),.03+i*.014,
               .071,.067,.092,phase=i)
    pennant(k,-.825,-.594,.603,.187,.252)


def key(k,x,y,z):
    """The sign IS the key: bow, shoulder, shank and two different wards."""
    for a in (-.174,.176):
        k.beam((x+a,y+.196,z),(x+a,y-.039,z),.043,.044,"tar")
        k.beam((x+a,y,z),(x+a,y,z-.157),.019,.019,"iron")
    k.box((x,y,z),(.458,.042,.038),"oak")
    z -= .154
    def ring(r,d):
        return [(x-.174+r*cos(i*tau/12),y+d,z+r*sin(i*tau/12)) for i in range(12)]
    rows = [ring(r,d) for r,d in ((.056,.02),(.093,.02),(.093,-.02),(.056,-.02))]
    for j in range(4):
        k.join(rows[j-1],rows[j],"gold")
    k.beam((x-.093,y,z),(x+.244,y,z),.045,.051,"gold",True)
    for a,h in ((.206,.121),(.135,.082)):
        k.box((x+a,y,z-h*.5),(.042,.048,h),"gold")
    k.box((x-.059,y,z),(.039,.067,.085),"bronze")


def locksmith(k):
    """A jettied, narrow lodging over the locksmith; daylight enters from the west."""
    room(k,.203,.134,.901,1.209,.821,"brick",sill=.224)
    room(k,.19,.106,1.073,1.357,1.216,floor=.78,sill=.797,cut=.195)
    fold(k,.18,.106,1.244,1.359,1.611,.49,cross=True,peak=-.112,shoulder=.656)
    for u in (-.188,.539):
        k.beam((u,-.452,.519),(u,-.618,.823),.076,.078,"oak")
    bay(k,.076,-.582,.862,.429,.247)
    bay(k,.66,.103,.408,.55,.251,angle=pi/2,depth=.171)
    shutters(k,.213,.747,.354,.412,.284,pi)
    shutters(k,.743,.121,.871,.434,.215,pi/2)
    entry(k,.083,-.522,.394,.674)
    lamp(k,.408,-.633,.811)
    room(k,-.537,.405,.56,.658,.967,"brick")
    flue(k,-.34,.31,.935,1.78,.223)
    lean(k,-.558,-.632,.808,.776,.913,1.226)
    k.beam((-.858,.124,.03),(-.858,.124,1.062),.074,.078,"tar")
    k.beam((-.858,.681,1.128),(-.858,.124,.84),.051,.064,"cut")
    for x in (-.791,-.302):
        k.beam((x,.683,.932),(x,.683,1.161),.061,.074,"oak")
    k.box((-.533,.679,1.019),(.543,.112,.157),"shade")
    for j in range(4):
        k.box((-.747+.136*j,.745,1.018),(.021,.041,.153),"cut")
    implement_rack(k,-.57,.044,.744,.424)
    key(k,-.557,-.736,.931)
    h = bench(k,-.555,-.554,.594,.306,.306,angle=-.078,tool=False)
    # Long screw through the vice; hand-file points towards the open window.
    k.box((-.682,-.653,h+.052),(.113,.163,.127),"iron")
    for v in (-.728,-.636):
        k.box((-.682,v,h+.118),(.14,.049,.062),"sill")
    pin(k,-.682,-.739,h+.022,.031,.19,"iron")
    k.beam((-.651,-.832,h-.072),(-.711,-.832,h+.126),.026,.026,"cut")
    k.beam((-.706,-.678,h+.126),(-.427,-.606,h+.038),.028,.028,"gold")
    k.beam((-.524,-.487,h+.032),(-.31,-.65,h+.033),.033,.025,"iron")
    k.beam((-.402,-.581,h+.032),(-.306,-.65,h+.033),.05,.046,"cut")
    k.pot(.603,-.658,.032,.151,.298,"clay")
    k.shrub(.591,-.655,.304,.146,"blossom")
    pennant(k,.493,-.672,1.193,.229,.333)


def grindstone(k):
    """A treadle turns a solid stone through a wet trough, not a paddle wheel."""
    start = len(k.verts)
    course(k,0,0,.023,.694,.359,.144,"sill",chip=.126)
    k.box((0,0,.165),(.599,.269,.016),"copper")
    for s in (-1,1):
        k.box((0,s*.154,.188),(.641,.041,.088),"stone")
        for a in (-1,1):
            k.beam((a*.241,s*.16,.153),(a*.028,s*.141,.457),.048,.068,"oak")
        k.box((0,s*.144,.448),(.166,.077,.075),"tar")
    # Chamfered sandstone cheeks, tyre polished by the blade.
    def ring(r,y):
        return [(r*cos(i*tau/20),y,.462+r*sin(i*tau/20)) for i in range(20)]
    last = ring(.294,.083)
    k.panel(last[::-1],"quarry")
    for r,v,mat in ((.322,.061,"stone"),(.322,-.061,"chalk"),(.294,-.083,"stone")):
        row = ring(r,v)
        k.join(last,row,mat)
        last = row
    k.panel(last,"quarry")
    pin(k,0,-.019,.462,.049,.497,"iron")
    pin(k,0,-.103,.462,.116,.039,"iron")
    pin(k,0,-.254,.462,.061,.049,"bronze")
    k.beam((0,-.251,.462),(-.116,-.251,.58),.037,.042,"iron")
    k.beam((-.116,-.251,.58),(.05,-.229,.097),.031,.039,"cut")
    pin(k,-.116,-.257,.58,.037,.071,"gold")
    k.beam((-.304,-.206,.05),(.351,-.24,.137),.096,.046,"oak")
    for v in (-.17,.17):
        k.beam((.228,v,.203),(.269,v,.663),.042,.052,"tar")
    k.box((.265,0.,.652),(.075,.462,.041),"cut")
    k.beam((.199,-.071,.725),(.348,.167,.676),.063,.027,"iron")
    turn(k,start,-.508,-.461,-.215)


def grinder(k):
    """One broad, low eave, a high strip of north light and a blade-drying stand."""
    room(k,-.028,.325,1.504,.906,.944,sill=.301,cut=.169)
    fold(k,-.029,.311,.959,1.836,1.284,.417,"slate",peak=.135,shoulder=.723)
    flue(k,-.49,.31,.924,1.76,.221)
    # A clerestory lets reflected sky light fall on the cutting edge.
    k.extrude([(-.084,y,z) for y,z in
               ((-.15,1.023),(.261,1.147),(.261,1.443),(-.15,1.356))],
              (.662,0.,0.),"oak")
    k.box((.247,-.154,1.234),(.597,.017,.166),"shade")
    for j in range(4):
        k.box((.024+j*.148,-.168,1.237),(.119,.022,.14),"amber" if j==2 else "smoke")
    k.beam((.247,-.246,1.348),(.247,.299,1.447),.758,.059,"coal")
    for x in (-.113,.128,.366,.607):
        k.beam((x,-.246,1.379),(x,.299,1.478),.022,.029,"iron")
    k.box((.247,-.253,1.348),(.782,.053,.07),"iron")
    entry(k,.061,-.178,.357,.674)
    bay(k,-.794,.298,.441,.405,.284,angle=-pi/2,depth=.113)
    shutters(k,.19,.792,.397,.477,.316,pi)
    shutters(k,.743,.309,.409,.321,.261,pi/2)
    lamp(k,-.249,-.277,.893)
    grindstone(k)
    lean(k,.593,-.641,.151,.628,.714,.952,mat="coal")
    # Four blade blanks, from a dark bar to the silver final edge.
    k.box((.596,-.536,.195),(.498,.063,.067),"oak")
    k.box((.596,-.591,.384),(.498,.063,.067),"oak")
    for j in range(4):
        x = .411+j*.108
        h = .49+.079*sin(j*3.84)
        k.beam((x,-.617,.042),(x+.026,-.492,h),.073,.034,
               ("iron","sill","quarry","iron")[j],True)
        k.beam((x+.026,-.5,h),(x+.029,-.46,h+.113),.033,.029,"tar")
        k.box((x+.026,-.494,h),(.111,.05,.036),"bronze")
    pennant(k,.766,-.711,.73,.207,.289)


def kiln(k):
    """The ends of the oval firebrick jacket close *around* a deep, vaulted mouth."""
    x = -.49
    def loop(z,y,a,b):
        return [(x+u*a, y+v*b,z) for u,v in (
            (-.641,-1.),(.641,-1.),(.923,-.774),(1.,-.369),(.943,.611),
            (.717,.927),(.206,1.),(-.58,.986),(-.904,.642),(-1.,.05),(-.927,-.735))]

    base = loop(.026,.056,.459,.633)
    top = loop(.466,.063,.416,.602)
    for i in range(len(top)):
        if i != 1:
            k.panel([base[i-1],base[i],top[i],top[i-1]],"stone")
    for z,y,a,b,m in ((.583,.068,.418,.621,"brick"),(.641,.068,.425,.63,"iron"),
                      (.704,.073,.417,.616,"brick"),(.918,.159,.377,.515,"brick"),
                      (1.113,.216,.309,.371,"brick"),(1.162,.224,.306,.358,"iron"),
                      (1.386,.297,.213,.241,"brick"),(1.438,.302,.201,.221,"iron")):
        new = loop(z,y,a,b)
        k.join(top,new,m)
        top = new
    k.panel(top,"soot")
    # A pair of ties keep the mantle from spreading over the crown.
    for s in (-1,1):
        pts = [(x+s*u,v,h) for u,v,h in
               ((.246,-.568,.612),(.242,-.554,.704),(.216,-.362,.918),
                (.176,-.16,1.113),(.17,-.142,1.15))]
        for a,b in zip(pts,pts[1:]):
            k.beam(a,b,.039,.037,"iron")
        for p in pts[::2]:
            pin(k,*p,.027,.053,"bronze")
    # The arch intrados, firebed and back are separate surfaces, not a
    # painted dark rectangle. Close the spandrels to the first full course.
    k.box((x,-.209,.327),(.581,.093,.628),"shade")
    k.arch((x,-.45,.271),.211,.092,.303,"quarry",11,.18)
    k.arch((x,-.278,.271),.201,.104,.156,"soot",9,.167)
    for i in range(11):
        def head(j, top_edge):
            a = (1-j/11)*pi
            return (x+.222*cos(a),-.526,.497 if top_edge else .271+.185*sin(a))
        k.panel([head(i,False),head(i+1,False),head(i+1,True),head(i,True)],"brick")
    for s in (-1,1):
        course(k,x+s*.267,-.44,.026,.141,.382,.267,chip=.026)
        course(k,x+s*.273,-.467,.241,.152,.373,.062,"quarry")
    course(k,x,-.487,.022,.488,.456,.096,"iron",chip=.022)
    k.box((x,-.446,.128),(.371,.313,.046),"clay")
    for j in range(9):
        billet(k,x+.117*((j%3)-1),-.355-.093*(j//3),.139,
               .079,.072,.108+.056*sin(j*2),"amber" if j%4 else "spice",j)
    for i in range(4):
        k.beam((x-.15+i*.1,-.581,.108),(x-.169+i*.108,-.572,.226),.028,.033,"iron")
    flue(k,-.49,.31,1.392,2.,.242)


def kettle(k,x,y,z,r,metal):
    """Cast iron or bronze with a light-catching lip and a pivoting bail."""
    k.drum((x,y,z),r*.552,r,.76*r,10,metal)
    k.drum((x,y,z+.758*r),r,r*.853,.48*r,10,metal)
    k.drum((x,y,z+1.223*r),r*.963,r*.94,.13*r,10,"bronze")
    k.drum((x,y,z+1.343*r),r*.806,r*.80,.019*r,10,"shade")
    k.arch((x,y,z+r*1.064),r*.898,.021,.022,"iron",8)
    for s in (-1,1):
        k.box((x+s*.94*r,y,z+r*1.041),(.047,.074,.055),"tar")


def caster(k):
    room(k,.301,.341,1.018,.879,.951,sill=.255,cut=.162)
    fold(k,.291,.318,.989,1.309,1.21,.479,shoulder=.396,peak=.139)
    entry(k,.116,-.151,.408,.684)
    bay(k,.795,.282,.378,.377,.277,angle=pi/2,depth=.126)
    shutters(k,.331,.792,.346,.401,.302,pi)
    kiln(k)
    # Kettles hang from the cooler side. Drape the awning between two iron
    # outriggers so the path below stays clear of poles and suspended loads.
    for x in (.014,.824):
        k.beam((x,-.091,.683),(x,-.632,.887),.036,.049,"tar")
        k.beam((x,-.117,1.044),(x,-.632,.89),.041,.052,"oak")
    k.beam((.01,-.616,.891),(.888,-.616,.891),.04,.044,"oak")
    k.beam((.018,-.558,.843),(.835,-.558,.843),.031,.042,"tar")
    k.cloth((.421,-.357,1.047),.882,.563,.143,.061,"madder","honey")
    for x,r in ((.461,.079),(.702,.112)):
        k.beam((x,-.558,.87),(x,-.558,.708),.018,.021,"iron")
        kettle(k,x,-.558,.72-2.*r,r,"bronze" if x<.5 else "iron")
    kettle(k,.508,-.698,.04,.162,"iron")
    kettle(k,.777,-.47,.033,.137,"bronze")
    # Tongs laid down in front of the grate.
    for s in (-1,1):
        k.beam((-.328+s*.042,-.671,.139),(-.062-s*.069,-.836,.056),.032,.029,"iron")
    pennant(k,-.008,-.668,.891,.198,.276)


def gallery(k):
    """The master's counting room is carried over an open loading arcade."""
    room(k,-.464,-.077,.734,1.211,1.506,floor=.818,sill=.829,cut=.164)
    fold(k,-.462,-.089,1.533,.986,1.567,.591,cross=True,peak=-.076)
    bay(k,-.459,-.686,1.014,.467,.322,depth=.164)
    bay(k,-.836,-.241,1.023,.446,.305,angle=-pi/2,depth=.092)
    jambs(k,-.476,-.474,.541,.274,.221,.083,.171,9)
    for s in (-1,1):
        x = -.476+s*.312
        course(k,x,-.551,.031,.174,.229,.162,"sill")
        course(k,x,-.551,.177,.134,.154,.366,"stone",.014)
        course(k,x,-.551,.492,.162,.209,.079,"quarry",.008)
        k.beam((x,-.551,.533),(x,-.722,.875),.073,.089,"oak")
    # A shuttered store behind the arch, bundles of bar stock propped against it.
    shutters(k,-.461,-.128,.141,.433,.423,0.)
    k.beam((-.817,-.712,.811),(-.817,.159,.811),.106,.101,"tar")
    k.beam((-.13,-.712,.811),(-.13,.159,.811),.106,.101,"tar")
    for i in range(4):
        x = -.601+i*.083
        k.beam((x,-.426,.055),(x+.077,-.176,.514+.044*sin(i)),.063,.054,"iron",True)


def master(k):
    """The master moves bundles off the cart with a short hand-operated hoist."""
    room(k,.012,.355,1.498,.878,1.378,"plaster",sill=.682,cut=.125)
    fold(k,.016,.304,1.406,1.792,1.204,.552,"slate",peak=.133,shoulder=.717)
    gallery(k)
    flue(k,-.34,.31,1.389,2.24,.233)
    flue(k,-.654,.364,1.313,2.059,.158,False)
    entry(k,.137,-.143,.419,.643)
    bay(k,.785,.338,.887,.386,.294,angle=pi/2,depth=.117)
    bay(k,.227,-.103,.918,.426,.294,depth=.134)
    shutters(k,.228,.809,.814,.47,.389,pi)
    shutters(k,.789,.361,.187,.309,.28,pi/2)
    course(k,.139,-.379,.02,.519,.263,.061,"sill")
    lamp(k,.383,-.291,.832)
    # Timber, jib and stay form a braced triangle; a reeved line reaches the winch.
    x=.616
    k.beam((x,-.179,.047),(x,-.179,1.416),.098,.113,"tar")
    course(k,x,-.181,.024,.199,.174,.206,"stone")
    k.beam((x,-.041,1.147),(x,-.853,1.489),.088,.103,"oak",True)
    k.beam((x,-.189,.571),(x,-.761,1.447),.066,.084,"cut")
    for u in (-.102,.102):
        k.beam((x,-.179,.331),(x+u,-.291,.487),.053,.057,"oak")
    axle(k,x,-.778,1.452,.198,.092)
    axle(k,x,-.778,1.452,.219,.041,"gold")
    axle(k,x,-.291,.487,.284,.033)
    coil(k,x,-.291,.487,.179,.061)
    k.beam((x+.124,-.291,.491),(x+.124,-.323,.379),.025,.029,"iron")
    axle(k,x+.181,-.323,.379,.133,.024,"cut")
    k.beam((x,-.323,.481),(x,-.728,1.531),.022,.025,"reed")
    k.beam((x,-.849,1.486),(x,-.849,.683),.021,.022,"reed")
    for u in (-.123,.123):
        k.beam((x,-.849,.688),(x+u,-.826,.418),.022,.021,"reed")
        k.beam((x+u,-.911,.31),(x+u,-.729,.31),.032,.036,"tar")
        for v in (-.908,-.728):
            k.beam((x+u,v,.309),(x+u,-.826,.451),.026,.027,"reed")
    for i in range(5):
        y = -.773-.053*(i%3)
        k.beam((x-.21,y,.348+i//3*.058),(x+.207,y,.348+i//3*.058),
               .053,.057,"bronze" if i==3 else "iron",True)
    pennant(k,-.136,-.749,1.489,.207,.416)


def build(k, variant):
    {"tier1": collier, "": locksmith, "v2": grinder,
     "v3": caster, "tier3": master}[variant](k)
