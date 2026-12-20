"""The water house. Vaults run away from the street into a cool court.
Tall, porous wind scoops and low, dark shade cloth bracket the water supply.
"""
from math import cos, sin, pi, tau

from desert_oasis_court import guild
from desert_oasis_lanes import drying_line, jar, oriel, portal, sail, trailing_vine
from desert_oasis_masons import corners, hood, wall, wind_scoop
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
    """A soot-stained oven with a flared lip around a hollow chimney."""
    k.drum((x,y,.035),.303,.283,.315,14,'loam')
    k.dome((x,y,.348),.285,.327,16,'clay',6)
    k.drum((x,y+.053,.566),.137,.074,.308,10,'terra')
    k.drum((x,y+.053,.837),.081,.093,.077,10,'clay')
    k.drum((x,y+.053,.911),.066,.068,.009,10,'shade')
    k.box((x,y-.279,.203),(.237,.062,.203),'shade')
    k.arch((x,y-.286,.299),.116,.043,.122,'lime',8,.083)
    fan = [(x+.118*cos(j*pi/8),y-.299,.297+.083*sin(j*pi/8)) for j in range(9)]
    k.panel(fan,'shade')
    k.box((x,y-.337,.098),(.374,.202,.082),'stone')
    for i in (-1,0,1):
        u = x+.051*i
        k.beam((u,y-.384,.159),(u+.024*i,y-.246,.175),.049,.047,'tar',True)


def _bakehouse(k):
    # The cooling room lies at the far end of the oven wall. The barrel
    # vault itself carries a lower awning than the larger tenements do.
    _vault(k,-.226,-.432,.843,.948,1.12)
    wall(k,.59,.467,.566,.829,.895,'loam',parapet=True)
    _oven(k,.591,-.384)
    oriel(k,.858,.475,.346,.418,.276,axis=(0,1),projection=.096)
    oriel(k,-.778,.217,.419,.668,.397,axis=(0,-1),projection=.133)
    sail(k,(-.709,-.853,.863),(.234,-.883,.847),
         (-.719,-.429,1.08),(.229,-.429,1.087),.078,'honey','wine')
    k.window(.582,.066,.273,.259,.368)
    _ensign(k,-.616,-.856,.856,.218)
    k.crate(-.681,-.635,.048,.251,.222,.271)
    jar(k,.137,-.644,.048,.132,.297,'reed')
    _tiles(k,.596,.463,.896)
    _screen(k,-.157,.843,.533,.461,.364)
    _screen(k,.565,.861,.469,.281,.277)
    for i in range(5):
        x = .275+.073*(i//3)
        k.beam((x,-.515+i%3*.068,.093),(x+.033,-.43+i%3*.068,.409),
               .064,.061,'oak' if i%2 else 'cut',True)


def _dyer(k):
    wall(k,-.317,.276,1.101,1.093,1.199,'plaster',parapet=True)
    portal(k,-.094,-.267,.398,.951)
    oriel(k,-.605,-.255,.462,.379,.401)
    wind_scoop(k,-.535,.414,1.17,.379,1.857)
    _vault(k,.567,-.485,.79,.942,.653,mat='lime',stall=True)
    oriel(k,-.847,.237,.505,.567,.457,axis=(0,-1),projection=.109,paint='oak')
    oriel(k,.883,.31,.396,.483,.344,axis=(0,1),projection=.084)
    drying_line(k)
    _screen(k,-.276,.807,.703,.552,.452)
    _screen(k,.541,.79,.424,.345,.301)
    _ensign(k,-.644,-.334,1.299,.255)
    k.pot(-.106,.271,1.197,.128,.269,'clay')
    k.pot(.046,.56,1.197,.103,.217,'jade')
    trailing_vine(k,.079,-.225,1.227,.199)


def _guest_room(k):
    # A draped hostel. Rolls of spare sleeping mats are stored on the roof.
    wall(k,.371,.436,1.058,.83,1.296,'sand',parapet=True)
    wind_scoop(k,.495,.431,1.282,.489,2.182,True)
    _screen(k,.351,.839,.711,.494,.447)
    _screen(k,-.509,.751,.578,.315,.297)
    _vault(k,-.508,-.57,.751,.911,.723,stall=True)
    oriel(k,-.861,.039,.328,.705,.441,axis=(0,-1),projection=.098)
    portal(k,.141,.027,.372,.876,.159)
    oriel(k,.623,.037,.549,.322,.418,paint='oak')
    sail(k,(-.227,-.806,.914),(.765,-.741,1.003),
         (-.269,-.169,1.142),(.746,.023,1.29),.152,'madder','linen')
    _ensign(k,.727,-.783,1.054,.242)
    k.crate(.571,-.47,.048,.396,.379,.304)
    k.crate(.603,-.451,.348,.303,.291,.229)
    jar(k,-.459,-.766,.048,.153,.366)
    trailing_vine(k,-.235,-.439,1.119,.213)
    for i in range(3):
        u = .008+(i%2)*.119+.06*(i//2)
        z = 1.351+.097*(i//2)
        k.beam((u,.178,z),(u,.625,z),.109,.118,'reed',True)
        for y in (.228,.57):
            k.beam((u,y,z),(u,y+.025,z),.119,.124,'oak',True)


def _cistern(k):
    # The landing and the water jars share one small terrace; broad treads
    # and a swept parapet replace the old handrail on freestanding blocks.
    wall(k,.278,.324,1.113,1.092,1.176,'lime')
    k.drum((.273,.329,1.152),.552,.545,.105,14,'turquoise')
    hood(k,.273,.329,1.249,.529,.513)
    k.drum((.273,.329,1.749),.062,.029,.112,8,'gold')
    wall(k,-.581,.543,.676,.679,.901,'sand')
    portal(k,.073,-.218,.395,.837,.165)
    oriel(k,.592,-.204,.439,.353,.391)
    _well(k,.571,-.614,.233)
    _screen(k,.389,.853,.684,.391,.451)
    _screen(k,-.582,.868,.527,.34,.268)
    k.pot(.684,-.298,.048,.107,.245,'jade')
    k.pot(.383,-.303,.048,.116,.276,'clay')
    wall(k,.854,-.481,.121,.826,.319,'sand')
    for i in range(8):
        y = -.819+.134*i
        top = .145+i*.108
        lo = corners(-.574,y,.544,.155,.029,.025)
        hi = corners(-.574,y,.539,.146,top,.024)
        k.join(lo,hi,'lime')
        k.panel(hi,'chalk')
    line = [(-.883,-.868,.263),(-.883,-.441,.571),(-.883,.051,.989),(-.883,.366,.989)]
    for a,b in zip(line,line[1:]):
        u,v = a[1],b[1]
        k.extrude([(-.939,u,.029),(-.939,v,.029),(-.939,v,b[2]),(-.939,u,a[2])],
                  (.117,0,0),'sand')
        k.beam(a,b,.154,.097,'plaster',True)
    oriel(k,-.908,-.137,.267,.342,.287,axis=(0,-1),projection=.058)
    sail(k,(-.247,-.791,.877),(.32,-.742,.913),
         (-.247,-.223,1.171),(.342,-.232,1.173),.091,'indigo','linen')
    _ensign(k,-.238,-.804,.908,.212)
    k.pot(-.603,.449,.897,.182,.229,'jade')
    _fronds(k,-.603,.449,1.122,.315)
    _vents(k,-.911,[.461,.678],.521)


def _townhouse(k):
    # A shallow screened loggia over the entrance. It bridges the cooler
    # wind shaft and the family shop, leaving deep shade in the passage.
    wall(k,.081,.497,1.578,.761,1.642,'plaster',parapet=True)
    wall(k,-.598,-.169,.666,.843,1.25,'sand')
    wind_scoop(k,-.599,-.164,1.221,.551,2.261,True)
    _vault(k,.577,-.597,.138,.819,.65,mat='lime',stall=True)
    for x in (.344,.806):
        k.box((x,-.036,.596),(.038,.046,.638),'oak')
    oriel(k,.858,.512,.614,.422,.513,axis=(0,1),projection=.099)
    hood(k,.328,.483,1.633,.372,.454,thin=True)
    portal(k,-.005,.128,.408,.942,.218)
    oriel(k,-.018,.122,1.112,.549,.351,projection=.306)
    oriel(k,.571,.129,1.158,.357,.309,paint='oak')
    oriel(k,-.602,-.577,.449,.411,.499)
    _vents(k,-.916,[-.362,-.101,.109],.698)
    _screen(k,-.348,.862,1.167,.441,.343)
    _screen(k,.398,.862,1.164,.441,.343)
    sail(k,(-.315,-.853,1.005),(.21,-.839,.948),
         (-.32,-.181,1.171),(.263,-.174,1.165),.137,'bluecloth','honey')
    _ensign(k,-.646,-.65,1.238,.274)
    trailing_vine(k,.718,-.299,1.083,.222)
    trailing_vine(k,.639,-.468,1.17,.157)
    jar(k,-.616,-.776,.048,.142,.354,'turquoise')
    jar(k,.653,-.794,.048,.152,.295)


def _house(k,v):
    homes = {'tier1':_bakehouse,'':_dyer,'v2':_guest_room,'v3':_cistern,'tier3':_townhouse}
    homes[v or ''](k)


def build(k, role, variant):
    if role == 'market':
        _market(k)
    elif role == 'house':
        _house(k,variant)
    else:
        guild(k, ('dark', 'feudal', 'castle').index(variant), _screen)
