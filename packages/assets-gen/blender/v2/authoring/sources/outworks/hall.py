"""A stepped net house with hill signal and a guild forge with a street-facing power hammer."""
from math import pi, tau, cos, sin
from joinery import BOTH, shift


def skein(k, x,y,z,side):
    # Knotted rope diagram on a working frame; clips are looped round the two spindles.
    a=len(k.verts)
    for h in (-.186,.186):
        k.rod((-.4,0,h),(.4,0,h),.023,'cut')
    for s in BOTH:
        for n in range(-5,6):
            offset=n*.103
            l=max(-.37,-.184-offset)
            r=min(.37,.184-offset)
            if r-l<.006:
                continue
            path=[]
            for i in range(6):
                u=l+(r-l)*i/5
                v=s*(u+offset)
                path.append((u,-.044*(1-(u/.37)**2)*(1-(v/.184)**2)+.004*s,v))
            k.cord(path,.007,'linen' if s<0 else 'reed',5)
        k.rod((s*.368,0,-.196),(s*.368,0,.196),.018,'cut')
    for h in (-.182,.182):
        for j in range(-3,4):
            k.loop(j*.098,0,h,.019,.038,.006,'cut',n=10)
    shift(k,a,x,y,side,z)


def snare_lodge(k):
    # The steep stair terminates on the front terrace. Behind the woven screen:
    # a locked store, not a through route.
    for i in range(5):
        w=1.809-i*.143
        d=1.625-i*.126
        z=.036+i*.12
        k.stone_step(0,.026,z,w,d,.098,'lime' if i%2 else 'quarry')
        for s in BOTH:
            k.box((0,.026+d*.5*s,z+.064),(w,.038,.038),'oxblood')
            k.box((w*.5*s,.026,z+.064),(.038,d,.038),'oxblood')
    for i in range(12):
        k.box((0,-.926+i*.047,.046+i*.05),(.488,.072,.064),'fossil')
    for s in BOTH:
        k.beam((s*.267,-.958,.074),(s*.267,-.383,.674),.076,.072,'quarry',True)
        k.box((s*.267,-.865,.092),(.089,.166,.109),'fossil')
        k.box((s*.244,.24,.857),(.486,.361,.46),'sill')
        for v in (-.389,.391):
            k.lathe((s*.427,v,.61),(s*.427,v,1.18),[(0,.09),(.16,.088),(.23,.065),(.59,.052),
                    (.74,.068),(.84,.064),(1,.093)],['quarry','jade','oak','turquoise','gold','quarry'],8)
        k.rod((s*.427,-.447,1.069),(s*.427,.447,1.069),.042,'oak',8)
    skein(k,0,-.396,.86,0.)
    skein(k,.441,.004,.86,pi*.5)
    for j in range(-4,5):
        k.box((j*.09,.452,.87),(.087,.07,.461),'oak' if j%2 else 'tar')
    k.beam((-.393,.495,.711),(.388,.495,1.075),.035,.055,'gold')
    k.box((0,0,1.138),(1.385,1.128,.094),'oxblood')
    k.box((0,0,1.249),(1.237,1.024,.141),'turquoise')
    for i in range(4):
        first=len(k.verts)
        w,d=((1.20,.516) if i%2==0 else (1.,.616))
        for j in range(-4,5):
            x=j*w*.11
            k.box((x,-d,1.245),(.087,.041,.114),'celadon')
            k.beam((x-.039,-d-.032,1.211),(x+.035,-d-.032,1.277),.016,.016,'gold')
        shift(k,first,angle=i*pi*.5)
    k.box((0,0,1.329),(1.312,1.129,.064),'honey')
    k.box((0,0,1.371),(1.195,1.007,.052),'chalk')
    for i in (-1,0,1):
        x=i*.38
        k.box((x,0,1.45),(.281,.765,.106),'stone')
        k.box((x,0,1.55),(.219,.684,.132),'fossil')
        for s in BOTH:
            k.rod((x,s*.316,1.536),(x,s*.405,1.536),.089,'bronze',16,.091)
            k.rod((x,s*.383,1.536),(x,s*.421,1.536),.069,'turquoise',16,.063)
            k.rod((x,s*.411,1.536),(x,s*.432,1.536),.031,'jade',12)
        k.box((x,0,1.636),(.191,.562,.065),'quarry')
    for s in BOTH:
        k.flag(-s*.432,s*.599,1.13,.224,.328,'peak',angle=pi if s>0 else 0)
        k.loop(s*.608,.163,.816,.134,.148,.014,'cut')
        k.loop(s*.592,.152,.808,.124,.139,.012,'reed')
        k.rod((s*.384,.174,.953),(s*.668,.174,.953),.019,'oak')
    k.pot(.492,-.463,.624,.074,.182,'slip')
    k.pot(-.497,-.464,.624,.073,.22,'potsherd')


def flywheel(k):
    # Wheel faces the side alley, above the ties and the brick pedestal.
    center=(.749,.088,.514)
    for r,thickness,mat in [(.317,.028,'iron'),(.282,.016,'bronze'),(.123,.026,'iron')]:
        for dx in (-.037,.037):
            k.cord([(center[0]+dx,center[1]+r*cos(i*tau/40),center[2]+r*sin(i*tau/40))
                    for i in range(40)],thickness,mat,8,loop=True)
    for i in range(12):
        def rim(r):
            t=tau*i/12
            return center[0],center[1]+r*cos(t),center[2]+r*sin(t)
        k.beam(rim(.066),rim(.308),.09,.041,'cut',True)
        k.rod((.689,*rim(.29)[1:]),(.813,*rim(.29)[1:]),.029,'iron',8)
        k.rod((.807,*rim(.29)[1:]),(.823,*rim(.29)[1:]),.017,'bronze',6)
    k.lathe((.512,.088,.514),(.861,.088,.514),[(0,.045),(.47,.044),(.52,.084),(.83,.092),
            (.88,.107),(.95,.078),(1,.027)],['iron','bronze','oak','iron','bronze','iron'],14)
    k.box((.569,.084,.252),(.159,.308,.423),'brick')
    k.box((.572,.084,.422),(.191,.337,.081),'iron')


def rail_hammer(k):
    k.stone_step(0,.111,.026,1.642,1.335,.083,'stone')
    for s in BOTH:
        k.box((s*.66,.119,.518),(.097,1.247,.862),'brick')
        k.box((s*.67,.11,.907),(.144,1.271,.095),'soot')
        k.box((s*.695,-.502,.574),(.124,.111,1.043),'tar')
        k.beam((s*.68,-.5,.653),(s*.379,-.5,.934),.062,.067,'cut',True)
        k.lathe((s*.68,-.529,.116),(s*.68,-.529,.317),[(0,.094),(.51,.096),(.57,.083),(1,.079)],['iron','bronze','iron'],8)
    k.box((0,.672,.498),(1.368,.098,.87),'oak')
    for j in range(-3,4):
        k.box((j*.191,.733,.508),(.056,.064,.783),'tar')
    k.box((0,.757,.601),(1.391,.076,.064),'iron')
    # Smith's service hatch under the stack; louvres keep rain off the bellows.
    k.box((-.72,.189,.472),(.044,.617,.452),'shade')
    for j in range(7):
        k.box((-.75,.189,.274+j*.063),(.071,.597,.031),'oak')
    for d in BOTH:
        k.box((-.756,.189+d*.303,.463),(.096,.051,.514),'iron')
        for z in (.269,.654):
            k.rod((-.792,.189+d*.303,z),(-.818,.189+d*.303,z),.017,'bronze',8)
    for side in BOTH:
        y=.117+side*.623
        k.extrude([(-.69,y+.041,.906),(.69,y+.041,.906),(0,y+.041,1.374)],(0,-.082,0),'brick')
        k.box((0,y,.933),(1.547,.121,.079),'tar')
        k.rod((0,y,1.118),(0,y+.069*side,1.118),.111,'bronze',16)
        k.rod((0,y+.066*side,1.118),(0,y+.075*side,1.118),.087,'soot',16)
        for j in (-1,0,1):
            k.box((.038*j,y+.079*side,1.118),(.017,.017,.125),'iron')
        k.flag(.603*side,y+.081*side,.942,.197,.379,mark='peak',angle=pi if side>0 else 0)
    k.tiles(0,.114,.905,1.567,1.45,.506,'coal',11,8,'iron')
    # The hot channel and the lower service window aim away from the loading line.
    k.box((-.444,.409,.979),(.39,.36,1.889),'brick')
    for z in (.463,.745,1.25,1.719,1.876):
        k.box((-.444,.409,z),(.426,.399,.064),'iron')
    k.box((-.444,.409,1.913),(.453,.415,.051),'soot')
    k.box((-.444,.409,1.944),(.31,.279,.019),'shade')
    for i in range(5):
        k.box((-.604+i*.078,.409,1.976),(.029,.396,.056),'iron')
    k.box((-.396,.073,.422),(.405,.386,.643),'brick')
    k.box((-.387,-.141,.33),(.294,.068,.264),'shade')
    k.arch_stones(-.389,-.143,.436,.139,.057,.074,'iron','bronze',.146)
    for j in range(6):
        k.rod((-.5+j*.046,-.181,.25),(-.5+j*.046,-.181,.422),.013,'iron',8)
    k.dome((-.389,-.16,.205),.137,.106,14,'live_coal')
    # Power shaft reaches from bearing to counterweight; hammer hangs above the anvil.
    flywheel(k)
    k.rod((.745,.088,.511),(-.117,.088,.511),.037,'iron')
    k.beam((-.167,.089,.503),(-.16,-.386,.522),.063,.078,'iron',True)
    k.beam((-.367,-.399,.447),(.327,-.399,.727),.081,.097,'oak',True)
    k.box((-.162,-.419,.304),(.137,.145,.397),'oak')
    k.rod((-.159,-.531,.527),(-.159,-.212,.527),.069,'bronze',12)
    k.box((.252,-.391,.634),(.197,.182,.246),'iron')
    k.box((.252,-.392,.651),(.222,.201,.051),'bronze')
    k.box((.252,-.392,.506),(.131,.139,.048),'iron')
    k.box((.252,-.376,.254),(.24,.25,.255),'oak')
    for z in (.178,.337):
        k.box((.252,-.378,z),(.255,.265,.032),'iron')
    k.box((.252,-.398,.389),(.191,.199,.048),'iron')
    k.box((.252,-.398,.441),(.367,.173,.058),'soot')
    for i in range(5):
        k.box((.05,-.891+.105*i,.064),(.974,.078,.071),'tar')
    for s in BOTH:
        k.box((.05+s*.296,-.687,.101),(.045,.585,.058),'iron')
        for j in range(5):
            x=.05+s*.334
            k.drum((x,-.891+.105*j,.103),.015,.014,.022,7,'bronze')
    k.lantern(.536,-.584,.914,.256,.057)
    # A stack of prepared billets marks the end of the short loading track.
    for i in range(6):
        x=-.687+.067*(i%3)
        z=.079+.063*(i//3)
        k.box((x,-.76,z),(.064,.32,.06),'iron')
        k.box((x,-.916,z),(.052,.018,.037),'soot')
        k.box((x,-.79,z),(.066,.032,.065),'bronze')
