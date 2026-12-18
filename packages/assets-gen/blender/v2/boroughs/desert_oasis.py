"""The water house. Vaults run away from the street into a cool court.
Tall, porous wind scoops and low, dark shade cloth bracket the water supply.
"""
from math import cos, sin, pi, tau

from desert_oasis_court import guild_turret, stepped_water
from desert_oasis_silks import bougainvillea, silk_shop


def _room(k, x, y, w, d, top, wall='sand', z=.032, terrace=True):
    k.box((x, y, (top+z)/2), (w, d, top-z), wall)
    k.box((x, y, z+.08), (w+.035, d+.035, .15), 'lime')
    k.box((x, y, top-.045), (w+.056, d+.056, .092), 'plaster')
    for i in range(max(2, int(w/.19))):
        u = (i+.5)/max(2, int(w/.19))-.5
        k.box((x+u*w, y-d/2-.035, top-.116), (.046, .132, .047), 'oak')
    if terrace:
        for s in (-1, 1):
            k.box((x+s*(w-.067)/2, y, top+.065), (.072, d, .15), 'lime')
            k.box((x, y+s*(d-.07)/2, top+.056), (w-.12, .07, .128), wall)


def _vault(k, x, front, back, spring, width, z=.032, mat='snow', stall=False, arcade=False):
    # Section through an earthen tunnel: a load-bearing arch in front of a
    # recessed fanlight, a continuous rendered roof, not a dome on a slab.
    r, depth = width/2, back-front
    h = .94*r
    centre = (front+back)/2
    def section(y, rr, rise):
        return [(x+rr*cos(i*pi/10), y, spring+rise*sin(i*pi/10)) for i in range(11)]
    k.extrude(section(back, r, h), (0, -depth+.032, 0), mat)
    k.arch((x, front, spring), r*.79, r*.22, .143, 'lime', 10, h*.79)
    k.panel(section(front+.014, r*.805, h*.81), 'shade')
    for i in (2, 3, 4, 5, 6, 7, 8):
        k.beam((x, front, spring), (x+.81*r*cos(pi*i/10), front, spring+.80*h*sin(pi*i/10)),
               .021, .022, 'cut')
    for sign in [-1, 1]:
        if sign<0 and arcade:
            for y in [front,front+.632,back-.098]:
                k.box((x-.86*r,y,(z+spring)/2),(.114,.154,spring-z),'sand')
                k.box((x-.86*r,y,spring-.081),(.144,.203,.159),'lime')
            k.box((x-.53*r,back-.053,(z+spring)/2),(.387,.105,spring-z),'sand')
        else:
            k.box((x+sign*.894*r, centre, (z+spring)/2), (.212*r, depth+.066, spring-z), 'sand')
        k.box((x+sign*.89*r, front, spring-.032), (.285*r, .205, .072), 'plaster')
        k.box((x+sign*.89*r, front, z+.115), (.29*r, .198, .23), 'lime')
    k.box((x, front-.01, spring-.035), (width, .15, .074), 'oak')
    recess = min(.60 if stall else .163, depth*.78)
    cut = .244 if arcade else 0
    k.box((x+cut/2, centre+recess/2, (z+spring)/2), (width*.82-cut, depth-recess, spring-z), 'sand')
    if stall:
        k.box((x, front+recess, (z+spring)/2), (width*.8, .018, spring-z), 'tar')
        for j in range(3):
            k.box((x, front+recess-.078, z+.31+j*.27), (width*.8, .18, .034), 'cut')
        for u in [-.24, .15]:
            k.pot(x+u*width, front+recess-.09, z+.606, .09, .18, 'clay' if u<0 else 'jade')
    else:
        k.door(x, front+recess, z+.016, min(.46, width*.63), min(.81, spring-z-.1))
    # A seam of masonry behind the keystones catches the zenith light.
    if depth > 1.18:
        k.arch((x, back-.26, spring), r*.977, r*.079, .082, 'lime', 8, h*.972)


def _wind(k, x, y, bottom, w, top):
    # The dark throat is open at the top. Splayed plinth, four stone fins,
    # and projecting through-ties leave the tower legible in silhouette.
    root, neck = top-.18*w, top-.18*w-min(1.46*w, (top-bottom)*.68)
    def square(d, h):
        return [(x+a*d*w, y+b*d*w, h) for a,b in ((-1,-1),(1,-1),(1,1),(-1,1))]
    k.join(square(.59, bottom), square(.48, neck), 'sand')
    k.box((x, y, neck-.04), (w*1.115, w*1.115, .094), 'lime')
    k.box((x, y, (root+neck)/2), (.66*w, .66*w, root-neck), 'shade')
    for s in (-1, 1):
        for t in (-1, 1):
            k.box((x+s*.416*w, y+t*.416*w, (root+neck)/2), (.19*w, .19*w, root-neck), 'lime')
        for a,b in ((0,s),(s,0)):
            k.box((x+a*.439*w, y+b*.439*w, top-.09*w),
                  ((.17 if a else 1.062)*w, (.17 if b else 1.062)*w, .18*w), 'plaster')
            for off in ([-.13,.13] if w>.46 else [0]):
                k.box((x+(a*.415+b*off)*w, y+(b*.415+a*off)*w, (neck+root)/2),
                      ((.23 if a else .087)*w, (.23 if b else .087)*w, root-neck), 'sand')
        for h in ([.19, .82] if w>.46 else [.77]):
            k.box((x, y+.29*w*s, neck+(root-neck)*h), (1.32*w, .048, .048), 'oak')
            k.box((x+.29*w*s, y, neck+(root-neck)*h+.026), (.045, 1.32*w, .042), 'oak')


def _well(k, x, y, r, z=.048):
    def rim(radius, dz):
        return [(x+cos(i*tau/12)*r*radius, y+sin(i*tau/12)*r*radius, z+dz*r) for i in range(12)]
    for (a,b),(c,d),mat in (
        ((1.03,0), (1,.18), 'lime'), ((1,.18), (.96,.82), 'turquoise'),
        ((1.04,.80), (1.04,1), 'lime'), ((1.04,1), (.74,1), 'plaster'),
        ((.74,1), (.74,.48), 'shade')
    ):
        k.join(rim(a,b),rim(c,d),mat)
    k.panel(rim(.75,.57), 'indigo')
    for t in [-.287,.16]:
        k.panel([(x-.45*r,y+t*r,z+.578*r),(x+.284*r,y+t*r,z+.578*r),
                 (x-.124*r,y+(t+.102)*r,z+.578*r)],'copper')
    for s in [-1, 1]:
        k.beam((x+s*r*.9,y,z+r*.9),(x+s*r*.9,y,z+r*2.8),.046,.05,'oak')
    k.beam((x-r*1.15,y,z+2.64*r),(x+1.15*r,y,z+2.64*r),.068,.067,'cut')
    k.beam((x,y,z+r*.6),(x,y,z+r*2.72),.017,.019,'reed')
    k.beam((x+1.1*r,y,z+2.64*r),(x+1.1*r,y-.074,z+2.15*r),.032,.032,'iron')


def _shade(k, lf, rf, lb, rb, sag, fabric):
    # A tensioned sail with a stitched border; the hanging edge follows the
    # strain from four unequal tie points instead of a straight awning rod.
    def pt(u, v):
        p = tuple((a*(1-u)+b*u)*(1-v)+(c*(1-u)+d*u)*v for a,b,c,d in zip(lf,rf,lb,rb))
        return p[0],p[1],p[2]-sag*(2.65*u*(1-u)+1.7*v*(1-v))
    knots = [0,.048,.21,.40,.63,.83,.953,1]
    for i,(u,v) in enumerate(zip(knots, knots[1:])):
        for a,b in zip((0,.063,.42,.81),(.063,.42,.81,1)):
            mat = 'smoke' if i in (0,6) or not a else fabric
            k.sheet([pt(u,a),pt(v,a),pt(v,b),pt(u,b)],mat)
        k.beam(pt(u,0), pt(v,0), .021, .025, 'honey')
    for x,y,z in (lf,rf):
        k.beam((x,y,.048), (x,y,z+.055), .054, .055, 'oak')


def _ensign(k, x, y, z, w):
    k.box((x,y+.036,z),(.037,.126,.041),'oak')
    k.box((x,y,z), (w*1.33,.055,.042), 'tar')
    for s in (-1,1):
        k.sheet([(x,y-.011,z),(x+s*w*.5,y,z),(x+s*w*.5,y-.035,z-w*1.17),
                 (x,y-.067,z-w*1.32)],'team')


def _fronds(k, x, y, z, r):
    for i in range(10):
        a, length = i*2.4+.35, r*(.76+.22*(i%2))
        side = .163*r
        palm = x+length*.49*cos(a), y+length*.49*sin(a), z+r*(1.02+.13*(i%3))
        end = x+length*cos(a), y+length*sin(a), palm[2]-r*(.57 if i%3 else .20)
        for s in [-1,1]:
            rib = palm[0]-side*s*sin(a), palm[1]+side*s*cos(a), palm[2]-.155*r
            k.sheet([(x,y,z),rib,palm],'leaf')
            k.sheet([palm,rib,end],'sage' if i%2 else 'turf')


def _market(k):
    # Three bays step down towards the wind scoop. A sheltered shop occupies
    # each side; the offset well leaves the centre of the passage clear.
    _vault(k,-.952,-.556,1.318,1.218,.896,stall=True,arcade=True)
    silk_shop(k)
    _vault(k,-.021,-.105,1.405,1.394,.971,mat='plaster',stall=True)
    _vault(k,.953,-.898,1.289,1.073,.89,stall=True)
    k.box((.977,-.462,1.348),(.819,.838,.299),'sand')
    k.box((.977,-.462,1.507),(.847,.861,.069),'lime')
    _wind(k,.977,-.462,1.533,.613,2.824)
    _shade(k,(-.854,-1.22,1.24),(.565,-1.264,1.375),(-.876,-.579,1.555),
           (.53,-.123,1.542),.223,'bluecloth')
    k.beam((.565,-1.264,1.376),(.694,-.777,1.751),.019,.019,'reed')
    _well(k,-.35,-1.018,.288)
    _ensign(k,1.179,-.985,1.48,.306)
    for i,(x,mat) in enumerate(((.63,'honey'),(.913,'madder'),(1.209,'spice'))):
        k.drum((x,-1.24,.478),.117,.132,.077,8,'reed')
        k.drum((x,-1.24,.554),.127,0,.175-.031*i,8,mat)
    k.box((.928,-1.236,.456),(.924,.32,.055),'cut')
    for x in [.58,1.284]:
        k.box((x,-1.236,.246),(.107,.246,.401),'oak')
    k.crate(-1.053,-.872,.048,.494,.291,.221)
    k.pot(-1.17,-1.214,.048,.159,.391,'jade')
    _fronds(k,-1.17,-1.214,.433,.271)
    k.pot(-.915,-.86,.267,.114,.194)
    for x in (-1.24,-.681,-.291,.249,.694,1.214):
        y = 1.32 if x<-.50 else (1.405 if x<.49 else 1.289)
        k.box((x,y,.736),(.127,.041,.356),'shade')
        k.box((x,y+.022,.56),(.173,.071,.047),'oak')
    for t in range(4):
        k.box((1.395,-.341+t*.434,.489),(.117,.122,.908),'lime')
    for x in (.79,1.046,1.277):
        k.beam((x,-.964,.975),(x,-.96,.794),.014,.014,'reed')
        k.drum((x,-.96,.73),.047,.026,.076,6,'amber')
    bougainvillea(k,-1.216,-.582,1.364,.282)
    bougainvillea(k,-1.288,-.511,1.126,.179)
    bougainvillea(k,-.612,-.558,1.531,.206)
    bougainvillea(k,.479,-.205,1.597,.272)


def _vents(k,x,ys,z):
    for y in ys:
        k.box((x,y,z),(.036,.139,.273),'shade')
        k.box((x-.023,y,z-.148),(.106,.219,.047),'lime')
        k.box((x-.018,y,z),(.032,.027,.291),'oak')
        k.box((x-.01,y,z+.164),(.097,.224,.041),'cut')


def _screen(k,x,y,z,w,h):
    # Projecting privacy window, viewed from the rear lane.
    k.box((x,y+.019,z), (w,.051,h), 'shade')
    for s in (-1,1):
        k.box((x,y+.051,z+s*h*.49), (w+.092,.125,.051), 'cut')
        k.beam((x+w*.327*s,y+.085,z-.49*h),
               (x+w*.327*s,y,z-.49*h-.137),.043,.043,'oak')
    for i in range(-2,3):
        k.box((x+w*i*.238,y+.046,z),(.026,.027,h),'oak')
    for i in [-1,1]:
        k.box((x,y+.065,z+i*.154*h),(w,.019,.024),'cut')


def _tiles(k,x,y,z):
    # Shallow drying trays in the sun. The frame holds woven curbs.
    k.box((x,y,z+.017),(.342,.408,.044),'reed')
    for s in [-1,1]:
        k.box((x+s*.161,y,z+.037),(.03,.416,.061),'cut')
        k.box((x,y+s*.197,z+.037),(.312,.025,.06),'oak')
    for i in range(6):
        k.drum((x+(.061 if i%2 else -.061),y+.115*(i//2-1),z+.04),
               .059,.052,.041,7,'straw' if i%3 else 'spice')


def _oven(k,x,y):
    k.drum((x,y,.048),.294,.275,.31,9,'loam')
    k.dome((x,y,.35),.279,.332,10,'clay')
    k.drum((x,y,.58),.102,.079,.343,7,'sand')
    k.drum((x,y,.883),.099,.103,.069,7,'clay')
    k.drum((x,y,.954),.068,.068,.006,7,'shade')
    k.box((x,y-.277,.212),(.243,.048,.21),'shade')
    k.arch((x,y-.263,.306),.116,.043,.109,'lime',6,.078)
    k.box((x,y-.334,.104),(.418,.211,.082),'stone')


def _dyer(k):
    # Fabrics are pegged to a line above the dye jars, with an unbroken
    # space left between the two batches for the door.
    for s in (-1,1):
        k.box((s*.812,-.70,.621),(.051,.044,1.156),'oak')
        k.beam((s*.812,-.7,1.06),(s*.76,-.236,.949),.039,.045,'cut')
    k.beam((-.88,-.701,1.123),(.879,-.701,1.093),.036,.046,'cut')
    for x,drop,mat in [(-.68,.48,'madder'),(-.445,.66,'bluecloth'),(.588,.549,'honey')]:
        def pt(j,t):
            return x+(j-1.5)*.075+.032*t,-.701-.041*t+.038*(j%2),1.114-.016*x-drop*t+.024*(j%2)
        for i in range(3):
            for a,b,m in [(0,.88,mat),(.88,1,'linen')]:
                k.sheet([pt(i,a),pt(i+1,a),pt(i+1,b),pt(i,b)],m)
    for x,m in [(-.621,'jade'),(.453,'clay')]:
        k.pot(x,-.76,.048,.156,.302,m)


def _house(k,v):
    if v=='tier1':
        # Oven and flour store built against the cooler side of a single vault.
        _vault(k,-.226,-.432,.843,.948,1.12)
        _room(k,.596,.467,.541,.829,.895,'loam')
        _oven(k,.591,-.384)
        _vents(k,-.782,[-.12,.382,.673],.59)
        _shade(k,(-.709,-.853,.822),(.234,-.883,.801),
               (-.719,-.459,1.08),(.229,-.459,1.087),.064,'honey')
        k.window(.582,.048,.273,.259,.368)
        _ensign(k,-.616,-.856,.856,.218)
        k.crate(-.681,-.635,.048,.251,.222,.271)
        k.pot(.137,-.644,.048,.132,.297,'reed')
        _tiles(k,.596,.463,.899)
        _screen(k,-.157,.843,.533,.461,.364)
        _screen(k,.565,.881,.469,.281,.277)
        for i in range(5):
            x = .275+.073*(i//3)
            k.beam((x,-.515+i%3*.068,.093),(x+.033,-.43+i%3*.068,.409),
                   .064,.061,'oak' if i%2 else 'cut',True)
    elif not v:
        _room(k,-.323,.276,1.123,1.093,1.199,'plaster')
        k.door(-.102,-.271,.048,.403,.792)
        k.window(-.611,-.286,.504,.292,.372,'cut')
        _wind(k,-.576,.414,1.17,.337,1.817)
        _vault(k,.567,-.485,.79,.942,.653,mat='lime',stall=True)
        _vents(k,-.881,[.051,.408,.649],.731)
        _dyer(k)
        _screen(k,-.276,.821,.703,.552,.452)
        _screen(k,.541,.79,.424,.345,.301)
        _ensign(k,-.189,-.332,1.33,.235)
        k.pot(-.106,.271,1.201,.128,.269,'clay')
        k.pot(.046,.56,1.201,.103,.217,'jade')
    elif v=='v2':
        # Wayfarer's shop with a wind-cooled guest chamber.
        _room(k,.371,.436,1.031,.83,1.296)
        _wind(k,.521,.421,1.27,.467,2.091)
        _screen(k,.351,.851,.711,.494,.447)
        _screen(k,-.509,.751,.578,.315,.297)
        _vault(k,-.508,-.57,.751,.911,.723,stall=True)
        _vents(k,-.87,[-.292,.139,.523],.528)
        k.door(.164,.021,.048,.376,.82)
        k.window(.659,.009,.627,.25,.356)
        _shade(k,(-.227,-.806,.86),(.765,-.741,.978),
               (-.218,-.169,1.181),(.746,.012,1.29),.118,'madder')
        _ensign(k,.71,-.783,1.05,.242)
        k.crate(.571,-.47,.048,.396,.379,.304)
        k.crate(.603,-.451,.348,.303,.291,.229)
        k.pot(-.459,-.766,.048,.153,.366)
        k.shrub(-.18,-.103,1.043,.213,'blossom')
        for i in range(3):
            k.beam((-.02+i*.083,.178,1.36),(-.02+i*.083,.598,1.36),.08,.101,'reed',True)
    elif v=='v3':
        # The water carrier's roof is reached by a stair from the street.
        _room(k,.278,.324,1.09,1.092,1.176,'lime',terrace=False)
        k.dome((.273,.329,1.176),.529,.538,14,'snow')
        _room(k,-.581,.543,.622,.679,.901)
        k.door(.074,-.226,.048,.406,.855)
        k.window(.596,-.246,.461,.266,.351)
        _well(k,.571,-.614,.233)
        _screen(k,.389,.868,.684,.391,.451)
        _screen(k,-.582,.883,.527,.34,.268)
        k.pot(.684,-.26,.048,.107,.245,'jade')
        k.pot(.383,-.301,.048,.116,.276,'clay')
        k.box((.854,-.481,.174),(.103,.826,.282),'sand')
        k.box((.854,-.485,.314),(.133,.854,.051),'lime')
        for i in range(4):
            k.box((-.872,-.762+i*.259,.142+i*.21),(.099,.112,.161+i*.413),'sand')
        k.drum((.273,.329,1.171),.538,.538,.068,14,'plaster')
        k.drum((.273,.329,1.241),.551,.551,.038,14,'turquoise')
        for i in range(8):
            k.box((-.64,-.819+.135*i,.095+i*.053),(.423,.14,.1+i*.106),'lime')
        k.beam((-.867,-.86,.242),(-.867,.26,1.118),.098,.141,'plaster')
        _shade(k,(-.267,-.791,.784),(.32,-.742,.847),
               (-.291,-.223,1.128),(.342,-.232,1.126),.072,'indigo')
        _ensign(k,-.279,-.804,.864,.212)
        k.pot(-.603,.449,.908,.182,.229,'jade')
        _fronds(k,-.603,.449,1.132,.315)
        _vents(k,-.89,[.408,.678],.521)
    else:
        _room(k,.081,.497,1.578,.729,1.642,'plaster')
        _room(k,-.598,-.169,.666,.843,1.25,'sand',terrace=False)
        _wind(k,-.599,-.164,1.221,.51,2.259)
        _vault(k,.577,-.597,.138,.819,.65,mat='lime',stall=True)
        k.dome((.299,.487,1.641),.377,.409,12,'snow')
        k.door(-.005,.125,.048,.433,.83)
        for x in [-.026,.48]:
            k.window(x,.103,1.051,.278,.372,'oak')
        k.window(-.601,-.598,.554,.325,.442)
        _vents(k,-.918,[-.362,-.101,.109],.698)
        _screen(k,-.348,.862,1.167,.441,.343)
        _screen(k,.398,.862,1.164,.441,.343)
        _shade(k,(-.315,-.853,1.005),(.21,-.839,.948),
               (-.32,.122,1.197),(.31,.117,1.21),.091,'bluecloth')
        _ensign(k,-.646,-.65,1.238,.274)
        k.shrub(.718,-.299,1.083,.222,'rose')
        k.pot(-.616,-.776,.048,.142,.354,'turquoise')
        k.pot(.653,-.794,.048,.152,.295)


def _hall(k,v):
    # Even the founding council shares its water with the street.
    rank = ['dark','feudal','castle'].index(v)
    h = [1.687,1.994,2.387][rank]
    _room(k,.0,1.083,1.957,1.435,h,'sand')
    stepped_water(k,rank)
    k.door(0,.364,.533,.712,.824)
    k.arch((0,.103,1.064),.604,.174,.481,'plaster',10,.461)
    for s in [-1,1]:
        k.box((s*.692,.112,.571),(.215,.468,1.061),'lime')
        k.box((s*.692,.118,1.045),(.251,.512,.101),'turquoise')
        k.box((s*.694,.102,.566),(.296,.533,.204),'chalk')
        _ensign(k,s*.707,-.184,1.246,.315)
        a = s*1.391
        terrace = 1.278+rank*.189+(.203 if s<0 else 0)
        _room(k,a,.892,.924,1.811,terrace,'sand',terrace=False)
        _screen(k,a,1.798,terrace-.536,.439,.422)
        k.window(a,-.027,.592+.036*rank,.458,.498,'cut')
        k.arch((a,-.037,1.087+.036*rank),.229,.09,.105,'plaster',8,.12)
        k.pot(a,-1.302,.198,.192,.352,'jade')
        _fronds(k,a,-1.302,.546,.422)
        if s<0:
            _wind(k,a,1.131,terrace-.021,.797,[2.851,3.581,4.351][rank])
            k.dome((a,.307,terrace-.012),.322,.353,10,'snow')
        else:
            guild_turret(k,a,.404,terrace,rank)
            if rank:
                k.dome((a,1.371,terrace-.02),.394,.336,12,'snow')
    _vents(k,-1.855,[.254,.582,1.164,1.493],.843+rank*.16)
    k.box((-1.86,.872,.481),(.061,1.819,.064),'turquoise')
    for t in [.056,.882,1.722]:
        k.box((-1.87,t,.762+rank*.09),(.129,.147,1.459+rank*.18),'lime')
    if not rank:
        k.dome((0,1.073,h-.023),.73,.573,14,'snow')
    else:
        k.drum((0,1.054,h-.025),.801,.75,.248,12,'lime')
        k.drum((0,1.054,h+.192),.777,.779,.074,12,'turquoise')
        k.dome((0,1.054,h+.255),.782,.675+rank*.039,16,'snow')
        for x in (-.685,-.241,.241,.685):
            k.window(x,.332,h-.548,.239,.297,'cut')
        bougainvillea(k,-1.076,-.072,1.376+rank*.216,.297)
    if rank==2:
        k.box((0,.096,1.694),(1.982,.577,.144),'oak')
        for x in (-.821,-.42,0,.42,.821):
            k.box((x,-.142,2.027),(.068,.076,.573),'cut')
        for x in [-.62,-.21,.21,.62]:
            k.arch((x,-.129,2.158),.167,.058,.165,'lime',6,.126)
        k.box((0,.115,2.376),(1.955,.73,.128),'plaster')
        k.box((0,-.107,1.805),(1.833,.085,.195),'sand')
        k.shrub(.724,-.232,1.816,.234,'rose')


def build(k, role, variant):
    if role == 'market':
        _market(k)
    elif role == 'house':
        _house(k,variant)
    else:
        _hall(k,variant)
