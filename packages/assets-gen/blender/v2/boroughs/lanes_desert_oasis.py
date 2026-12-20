"""The melon market and the water carriers: two courts develop along the lane."""
from math import cos, pi, sin, tau

from arid import _fruit, _palm, _vine
from desert_oasis import _ensign, _fronds, _screen, _tiles, _vents
from desert_oasis_bays import booth
from desert_oasis_lanes import jar, oriel, portal, sail, trailing_vine
from desert_oasis_masons import corners, wall
from desert_oasis_ornament import arcade, column, screen_wall
from keep_stone import courses, roundel
from meso_sun_stone import basket
from neighbours_desert_oasis import bench, rail_rug
from works import spindle, wheel


def shade(k,x,y,w,d,base,eave,rise,fabric):
    """A square of striped tent cloth staked at four corners. Four gathered
    seams fall away from the high central pole towards the scalloped edges."""
    def corner(j):
        return [(-w,-d),(w,-d),(w,d),(-w,d)][j%4]

    for j in range(4):
        a,b = corner(j)
        c,f = corner(j+1)
        u,v = x+a*.5,y+b*.5
        k.beam((u-.037*a,v-.037*b,base),(u,v,eave+.038),.051,.052,'oak')
        k.drum((u,v,eave-.016),.039,.035,.059,7,'bronze')

        def point(i,t):
            s = i/6
            q = .5*(.092+.908*t)
            bend = .014*sin(i*pi/2)*t
            return (x+q*(a+s*(c-a))+.045*(1-t),y+q*(b+s*(f-b))+.03*(1-t),
                    eave+rise*(1.-t)**1.67-.077*t*sin(s*pi)+bend)

        for i in range(6):
            for lo,hi in [(0,.414),(.414,.923),(.923,1)]:
                m = 'linen' if i in (0,5) else ('honey' if hi==1 else fabric)
                k.sheet([point(i,lo),point(i,hi),point(i+1,hi),point(i+1,lo)],m)
            def hem(a):
                u,v,z = point(a,1.)
                return u,v,z-.046-.059*(a%2)
            k.sheet([point(i,1.),hem(i),hem(i+1),point(i+1,1.)],fabric)
    top = eave+rise
    k.beam((x,y,base),(x+.045,y+.03,top),.071,.067,'tar')
    k.box((x+.045,y+.03,top),(.133*w,.132*d,.043),'bronze')
    k.drum((x+.045,y+.03,top+.018),.045,.012,.081,8,'gold')


def melons(k,x,y):
    """Whole striped melons behind a row of cut fruit on the street edge."""
    bench(k,x,y,.684,.356,.316)
    for i in range(3):
        u,v = x-.221+.221*i,y+.059
        _fruit(k,u,v,.314,.103,.179,'turf',.009,9)
        for j in range(4):
            a = j*pi/2
            low = u+.064*cos(a),v+.064*sin(a),.316
            mid = u+.106*cos(a),v+.106*sin(a),.417
            high = u+.011+.052*cos(a),v+.052*sin(a),.493
            k.beam(low,mid,.017,.019,'leaf')
            k.beam(mid,high,.017,.018,'sage')
        k.drum((u+.009,v,.489),.013,.016,.032,5,'olive_bark')
        # Wedges lie skin down. The flesh is recessed within the pale rind.
        for z,r,m in [(.314,.087,'leaf'),(.35,.082,'linen'),(.365,.073,'rose')]:
            k.drum((u,y-.109,z),r*.877,r,.038 if m=='leaf' else .017,8,m)
        for s in (-1,1):
            a = u+s*.033
            k.panel([(a-.009,y-.114,.384),(a+.009,y-.122,.384),
                     (a+.003,y-.092,.384)],'shade')


def market_stall(k):
    # A modest house at the rear of an open courtyard. The fruit stand
    # sits under its own tall cloth pavilion, not another flat parapet.
    wall(k,-.037,.453,1.608,.738,.948,'sand',parapet=True)
    portal(k,.187,.092,.39,.817,.138)
    oriel(k,.559,.099,.383,.288,.303,projection=.105)
    _screen(k,-.444,.808,.483,.403,.341)
    _screen(k,.346,.809,.502,.443,.359)
    _vents(k,-.822,[.315,.594],.473)
    oriel(k,.747,.487,.348,.414,.318,axis=(0,1),projection=.127)
    k.window(-.529,.086,.316,.314,.288)
    shade(k,-.464,-.359,.858,.749,.033,1.004,.411,'madder')
    melons(k,-.469,-.681)
    _ensign(k,-.837,-.744,1.019,.201)
    k.pot(.641,-.456,.037,.163,.327,'turquoise')
    _fronds(k,.641,-.456,.351,.26)
    basket(k,.593,-.769,.036,.166,'spice')
    _tiles(k,.388,.454,.948)
    _vine(k,-.431,.467,.968,.217)


def roof_market(k):
    # A shaded roof for the family and a lower trellis for the vines.
    # The low wing wraps forward, with a deep street-facing oriel.
    wall(k,.251,.256,1.211,1.147,1.075,'plaster')
    wall(k,-.612,.071,.531,1.358,.874,'sand',parapet=True)
    portal(k,-.054,-.311,.403,.896,.181)
    oriel(k,-.606,-.583,.326,.361,.354,projection=.144)
    oriel(k,.831,.217,.36,.579,.396,axis=(0,1),projection=.093)
    _vents(k,-.856,[-.371,.003,.374],.456)
    _screen(k,.232,.809,.53,.59,.421)
    _screen(k,-.607,.733,.413,.303,.266)
    k.window(.522,-.31,.406,.342,.353)
    shade(k,.241,.238,1.137,1.057,1.064,1.613,.278,'peacock')
    screen_wall(k,.229,-.264,1.074,1.074,.249)
    screen_wall(k,.229,.758,1.074,1.074,.254)
    for y in (-.527,.654):
        k.box((-.612,y,1.055),(.413,.059,.041),'cut')
    for i in range(4):
        x = -.786+.112*i
        k.box((x,.056,1.089),(.053,1.277,.05),'oak')
        _vine(k,x,-.361+.263*i,1.098,2.213*i)
    for x in (-.779,-.429):
        for y in (-.518,.651):
            k.box((x,y,.975),(.052,.054,.183),'oak')
    _ensign(k,-.228,-.346,1.264,.272)
    melons(k,.51,-.693)
    basket(k,-.621,-.79,.038,.153,'honey')


def fruit_pavilion(k):
    # Two peaked roofs at different heights on opposite sides of a gap.
    # The narrow terrace between them has no roof at all.
    wall(k,.286,.408,1.11,.85,1.337,'sand')
    wall(k,-.49,.34,.699,.954,1.184,'plaster',parapet=True)
    portal(k,.064,-.009,.385,.924,.133)
    oriel(k,.452,.002,.554,.438,.416,projection=.157)
    oriel(k,.823,.399,.475,.449,.477,axis=(0,1),projection=.111)
    _vents(k,-.825,[.079,.325,.58],.579)
    _screen(k,-.485,.798,.613,.356,.337)
    _screen(k,.29,.815,.701,.54,.43)
    shade(k,.296,.398,1.016,.791,1.332,1.871,.294,'indigo')
    screen_wall(k,.301,.025,1.324,.975,.233)
    k.box((.301,.766,1.423),(.957,.064,.172),'plaster')
    k.box((.301,.766,1.53),(1.006,.087,.054),'tar')
    # Pointed arches carry the lower terrace above the fruit stall.
    for x in (-.835,-.235):
        column(k,x,-.603,.036,.807,.063)
        k.box((x,-.36,1.079),(.093,.562,.136),'sand')
    arcade(k,-.535,-.664,.8,.236,.206,.065,1.128,.134,count=8)
    k.box((-.534,-.403,1.158),(.761,.69,.096),'fossil')
    shade(k,-.551,-.313,.677,.767,1.191,1.609,.216,'madder')
    screen_wall(k,-.539,-.669,1.197,.608,.217)
    rail_rug(k,-.602,-.703,1.417,.323,.35,'turquoise','linen')
    _ensign(k,.437,-.053,1.559,.315)
    melons(k,-.547,-.699)
    jar(k,.681,-.609,.037,.169,.304,'jade')
    k.pot(.405,-.708,.038,.105,.286)
    trailing_vine(k,.664,-.632,.337,.229)
    _vine(k,-.537,.461,1.189,1.94)


def channel(k,x,y,w,d):
    """Sunken water with glints, a continuous rim and an inward-facing lip."""
    ring = corners(x,y,w,d,.033,.067)
    for h,t,m in [(.136,.014,'stone'),(.162,.026,'lime'),(.202,.012,'fossil'),
                  (.201,-.091,'chalk'),(.138,-.108,'turquoise')]:
        upper = corners(x,y,w+t,d+t,h,.061)
        k.join(ring,upper,m)
        ring = upper
    k.panel(ring,'pool')
    for s in (-1,1):
        u,v = x+s*w*.214,y-s*.057
        k.panel([(u-.083,v,.141),(u+.074,v,.141),(u+.037,v+.026,.141)],'mist')


def draw_water(k):
    # A small shaduf over the street-side basin. The light end is high,
    # the counterweight clears both the wall and the path to the door.
    wall(k,.057,.417,1.568,.832,.973,'lime',parapet=True)
    wall(k,.539,-.224,.612,.612,.798,'sand',parapet=True)
    portal(k,-.071,.013,.382,.838,.118)
    oriel(k,.541,-.522,.298,.417,.334)
    _screen(k,-.34,.814,.473,.389,.314)
    _screen(k,.45,.816,.537,.422,.336)
    _vents(k,-.709,[.214,.553],.488)
    oriel(k,.828,.327,.354,.502,.344,axis=(0,1),projection=.104)
    k.window(-.51,.003,.344,.234,.237)
    channel(k,-.572,-.611,.671,.512)
    for x in (-.673,-.49):
        k.beam((x,-.324,.036),(x,-.38,1.089),.065,.062,'oak')
        k.beam((x,-.127,.038),(x,-.375,.704),.052,.049,'cut')
    spindle(k,(-.581,-.383,1.019),.072,.332,'bronze','x')
    k.beam((-.742,-.101,.672),(-.338,-.802,1.527),.069,.078,'cut',True)
    k.box((-.729,-.127,.685),(.161,.173,.191),'sill')
    k.beam((-.366,-.759,1.479),(-.366,-.759,.554),.019,.022,'reed')
    for x in (-.471,-.261):
        k.beam((-.366,-.759,.563),(x,-.759,.451),.019,.017,'iron')
    courses(k,roundel(-.366,-.759,9),[(.275,.086,None),(.31,.091,'iron'),
            (.439,.11,'oak'),(.467,.115,'bronze'),(.468,.093,'cut'),
            (.417,.087,'pool')],bottom=True,top=True)
    _ensign(k,.522,-.584,.923,.241)
    _tiles(k,.353,.422,.973)
    _vine(k,-.373,.445,.983,1.943)
    jar(k,.721,-.734,.038,.132,.342,'jade')
    jar(k,.445,-.702,.038,.106,.211,'turquoise')
    trailing_vine(k,.624,-.287,.911,.188)


def noria(k,x,y,r):
    """A small lifting wheel with scoops around a pair of open rims."""
    h = .134+r
    channel(k,x,y,r*2.29,.478)
    for s in (-1,1):
        wheel(k,(x,y+.073*s,h),r,.039,16,'oak','cut')
        v = y+.169*s
        for u in (-1,1):
            k.beam((x+.607*u*r,v,.183),(x,v,h),.051,.056,'oak')
        k.box((x,v,h),(.149,.074,.117),'cut')
    spindle(k,(x,y,h),r*.137,.498,'iron','y','gold')
    for i in range(10):
        a = tau*i/10
        u,v = cos(a),sin(a)
        k.beam((x+.961*r*u,y,h+.961*r*v),
               (x+1.106*r*u-.046*v,y,h+1.106*r*v+.046*u),.178,.039,'bronze')


def carrier(k):
    # The small drum at the rear is a covered water store; its terracotta
    # lid slopes straight down to a turquoise drip, not a wind tower.
    wall(k,.273,.361,1.122,.919,1.065,'plaster')
    wall(k,-.55,.46,.586,.718,.831,'sand',parapet=True)
    portal(k,.166,-.091,.397,.914,.172)
    _screen(k,.294,.801,.552,.557,.383)
    _screen(k,-.549,.803,.427,.309,.254)
    oriel(k,.815,.314,.357,.547,.393,axis=(0,1),projection=.107)
    _vents(k,-.824,[.286,.598],.449)
    k.window(.592,-.098,.383,.267,.321)
    x,y = .289,.356
    courses(k,roundel(x,y,10),[(1.024,.444,None),(1.168,.443,'fossil'),
            (1.199,.414,'turquoise'),(1.435,.396,'sand'),(1.48,.426,'plaster'),
            (1.505,.484,'peacock'),(1.581,.468,'turquoise'),(1.843,.072,'clay'),
            (1.905,.04,'gold')],top=True)
    for i in range(10):
        a = tau*i/10
        u,v = sin(a),-cos(a)
        k.beam((x+.393*u,y+.393*v,1.224),(x+.386*u,y+.386*v,1.406),
               .094,.022,'shade')
        u,v = sin(a-pi/10),-cos(a-pi/10)
        k.beam((x+.47*u,y+.47*v,1.577),(x+.064*u,y+.064*v,1.849),
               .031,.033,'fossil')
    noria(k,-.509,-.521,.347)
    _ensign(k,-.573,.055,.967,.272)
    sail(k,(.376,-.691,.849),(.833,-.689,.875),
         (.413,-.093,1.054),(.777,-.091,1.063),.067,'turquoise','linen')
    jar(k,.654,-.603,.039,.136,.362)
    jar(k,.451,-.411,.037,.111,.286,'jade')
    k.pot(-.585,.46,.831,.151,.286,'turquoise')
    _fronds(k,-.585,.46,1.094,.277)


def water_estate(k):
    # A date palm occupies the cutout at the left; the upper vault and
    # its screened side both overlook the irrigation wheel on the right.
    wall(k,.284,.394,1.107,.864,1.161,'sand')
    wall(k,-.533,.542,.649,.541,.915,'lime',parapet=True)
    portal(k,-.027,-.024,.36,.915,.123)
    _screen(k,.353,.809,.577,.494,.401)
    _screen(k,-.525,.794,.519,.317,.302)
    _vents(k,-.832,[.403,.658],.458)
    oriel(k,.819,.401,.396,.537,.409,axis=(0,1),projection=.112)
    k.window(.514,-.032,.473,.361,.331)
    # The barrel is aligned across the lane, springing from an elevated
    # gallery. The side facing the court remains completely open.
    base = 1.155
    k.box((-.435,.431,1.003),(.353,.744,.231),'sand')
    k.box((-.405,.376,1.12),(.572,.969,.079),'fossil')
    k.box((.37,.395,1.135),(.986,1.026,.054),'fossil')
    start = len(k.verts)
    booth(k,0,-.692,.701,.628,.939,open_side=True,paint='plaster')
    for i in range(start,len(k.verts)):
        x,y,z = k.verts[i]
        k.verts[i] = .094-y,.384+x,z+base-.03
    for x in (-.334,.145,.578):
        column(k,x,-.032,1.135,1.764,.054)
    screen_wall(k,.104,-.069,1.147,.979,.248)
    _ensign(k,.265,-.143,1.431,.245)
    rail_rug(k,-.216,-.119,1.397,.331,.329,'wine','honey')
    noria(k,.534,-.613,.343)
    courses(k,roundel(-.586,-.314,10),[(.035,.222,None),(.179,.247,'stone'),
            (.202,.262,'fossil'),(.231,.194,'loam')],top=True)
    _palm(k,-.515,-.288,False)
    _vine(k,-.53,.563,.926,2.32)
    jar(k,-.731,-.725,.039,.124,.329,'turquoise')
    jar(k,-.426,-.703,.039,.113,.222,'jade')


def build(k, variant):
    {'tier1e':market_stall, 'v5':roof_market, 'tier3e':fruit_pavilion,
     'tier1f':draw_water, 'v6':carrier, 'tier3f':water_estate}[variant](k)
