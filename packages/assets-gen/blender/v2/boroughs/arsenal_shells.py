"""The desert magazine is drawn by the wind. The straits armoury sits
behind an open stone loggia with the registry under a little copper dome.
"""
from math import sin, cos, pi
from arsenal_works import arms, chocks, delivery_tag, gate, mark, powder
from bastion_battery import Front
from bastion_standards import standard
from keep_stone import courses, loopholes, oblong, rake
import byzantine_med as sea
import desert_oasis as oasis


def wind_house(k):
    x=.256
    # Ventilation house beside the powder vault, with a shaded stone walkway.
    oasis._room(k,-.821,.442,.811,1.739,1.852)
    oasis._wind(k,-.822,.621,1.798,.686,3.257)
    # A glazed corner of the coping hides the crossing stone ties below.
    for s in (-1,1):
        for t in (-1,1):
            k.box((-.822+s*.301,.621+t*.301,3.257),(.145,.145,.033),'turquoise')
    for j in range(3):
        t=-.171+.533*j
        k.beam((-1.361,t,.034),(-1.238,t,1.468),.147,.173,'lime')
        k.box((-1.251,t,1.413),(.196,.233,.147),'plaster')
        k.box((-1.275,t,1.183),(.181,.197,.069),'turquoise')
    for j in (-1,1):
        k.box((-1.228,.359+j*.266,1.154),(.039,.202,.47),'shade')
        k.box((-1.251,.359+j*.266,1.155),(.057,.039,.443),'oak')
    # White barrel-vaulted passage along the right hand return.
    oasis._vault(k,1.073,-.137,1.293,1.289,.67,mat='sand')
    for t in (.081,.522,.971):
        k.box((1.41,t,.798),(.041,.139,.351),'sill')
        k.box((1.433,t,.781),(.034,.073,.265),'shade')
        k.box((1.419,t,.988),(.084,.202,.061),'lime')
    k.box((1.065,1.297,.768),(.212,.076,.453),'shade')
    k.box((1.067,1.343,.761),(.061,.044,.411),'oak')
    k.box((1.065,1.341,1.018),(.352,.067,.069),'sand')
    # Fan vault with a turquoise intrados and raised rings of coloured plaster.
    oasis._vault(k,x,-.362,1.261,1.396,1.489,.162,'snow')
    k.arch((x,-.416,1.396),.558,.047,.152,'turquoise',n=12,rise=.551)
    for i in range(1,12):
        a=i*pi/12
        k.box((x+.677*cos(a),-.472,1.396+.643*sin(a)),(.065,.044,.063),
              'turquoise' if i%2 else 'gold')
    for t in (-.159,.454,1.193):
        k.arch((x,t,1.397),.736,.042,.081,'fossil',n=12,rise=.696)
    k.box((x,.384,.106),(1.477,1.773,.173),'lime')
    k.box((x,-.391,1.376),(1.458,.178,.097),'cut')
    gate(k,x,-.247,.188,.956,1.139,'oak',iron='copper')
    rake(k,x,-.978,.896,.567,.162,3,'lime','fossil')
    mark(k,x,-.519,1.592,1.112,'turquoise')
    standard(k,'desert_oasis',(-.816,-.529,1.806),.532,.839)
    standard(k,'desert_oasis',(1.106,-.277,1.27),.411,.733)
    oasis._screen(k,.121,1.26,.878,.534,.524)
    oasis._screen(k,-.782,1.305,.938,.451,.433)
    delivery_tag(k,Front((1.435,.28),(1.435,1.038)),1.23,.494,.587)
    k.arch((x,1.281,1.407),.545,.082,.106,'lime',n=9,rise=.511)
    for j in range(-2,3):
        k.box((x+j*.17,1.266,1.467),(.083,.069,.204),'turquoise')
    # The small awning is to the side: leave the major entrance and stairs clear.
    oasis._shade(k,(.855,-1.128,1.041),(1.436,-1.067,1.109),
                 (.829,-.171,1.283),(1.382,-.185,1.344),.111,'madder')
    powder(k,Front((.869,-.734),(1.416,-.734)),r=.128)
    arms(k,Front((-1.142,-.763),(-.38,-1.138)),n=5,pitch=.155)


def apse(k,x,y):
    shell=oblong(x,y,.454,.448,.193)
    courses(k,shell,[(.018,.079,None),(.163,.071,'lime'),(.304,0.,'brick'),
                     (1.301,0.,'snow'),(1.379,.023,'brick'),(1.433,0.,'chalk')])
    loopholes(k,shell,0.,1.433,2.119,1,.122,.269,'snow','lime')
    courses(k,shell,[(2.119,0.,None),(2.234,.074,'brick'),
                     (2.293,.077,'lime')],top=True)
    sea._lantern(k,x,y,2.279,.429,.384,windows=10)
    sea._cupola(k,x,y,2.664,.491,.372,flutes=9)


def straits(k):
    x,y=.219,.476
    sea._block(k,x,y,.027,1.926,1.472,1.744)
    # Ground loggia. The arms go through the broad middle arch; the
    # interior face of the arch remains in shadow even at a low view.
    sea._walk(k,[-1.048,-.344,.782,1.314],-.532,.044,1.006,1.589,.094,.218)
    sea._hip(k,.123,.314,1.706,2.653,2.101,.681)
    k.box((.125,.342,1.669),(2.475,1.871,.103),'brick')
    k.box((.121,.306,1.602),(2.446,1.957,.08),'lime')
    for s in (-1,1):
        k.box((x+s*.514,-.317,.785),(.171,.37,1.405),'snow')
        k.box((x+s*.514,-.363,.843),(.177,.261,.082),'brick')
    k.box((x,-.264,.936),(1.027,.052,1.42),'shade')
    gate(k,x,-.308,.191,.855,.897,'tar',trim='oak')
    k.box((x,.302,.108),(1.734,1.872,.145),'chalk')
    rake(k,x,-1.153,.814,.603,.151,3,'lime','chalk')
    k.arch((x,-.654,1.004),.469,.055,.051,'clay',n=10,rise=.428)
    mark(k,x,-.742,1.568,.907,'wine')
    standard(k,'byzantine_med',(-.689,-.731,1.542),.456,.858)
    standard(k,'byzantine_med',(1.057,-.727,1.553),.374,.743)
    apse(k,-.817,.443)
    standard(k,'byzantine_med',(-1.379,.449,1.589),.481,.78,(0.,-1.))
    # Exposed walk where the portico returns against the registry wall.
    k.box((-1.064,-.236,1.644),(.201,.776,.117),'brick')
    k.box((-1.066,-.274,1.561),(.156,.661,.064),'chalk')
    sea._arch(k,-.828,-.362,1.074,.186,.079,.26,.148,1.566,7)
    for j in (-1,1):
        k.box((-.828+j*.233,-.36,.565),(.114,.126,1.033),'snow')
        k.box((-.828+j*.233,-.36,.154),(.148,.153,.195),'chalk')
    # Narrow glazed vents on three elevations. Carry the paired brick bands
    # round the rear face instead of repeating a second ceremonial entry.
    for j in range(4):
        t=-.432+j*.441
        k.box((t,1.217,.953),(.238,.068,.553),'shade')
        k.box((t,1.261,.947),(.033,.041,.568),'cut')
        for h in (.673,1.223):
            k.box((t,1.245,h),(.286,.119,.057),'lime')
    for j in range(3):
        t=.031+j*.447
        k.box((1.194,t,.967),(.032,.174,.499),'shade')
        k.box((1.217,t,.968),(.065,.041,.451),'cut')
        for h in (.708,1.238):
            k.box((1.216,t,h),(.109,.237,.066),'lime')
    for j in range(4):
        t=-.201+j*.45
        k.box((1.191,t,.832),(.143,.14,1.255),'lime')
        k.box((1.199,t,.358),(.172,.173,.084),'brick')
        k.box((1.196,t,1.378),(.157,.171,.077),'brick')
    for j in range(-2,3):
        k.box((x+j*.327,1.254,1.474),(.186,.148,.099),'lime')
    chocks(k,Front((-1.198,-.824),(-.479,-1.086)),r=.174)
    arms(k,Front((.825,-1.141),(1.289,-.87)),n=3,pitch=.153)
    k.crate(-1.177,-.319,.042,.349,.311,.393)
