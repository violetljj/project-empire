"""Five households sharing the same slope. Their work changes the entire roofline."""
from math import cos, sin, tau

from meso_sun_gardens import cascade, tuft
from meso_sun_masons import cornice, staircase as stairs, talud
from meso_sun_lane import casa, hanging, palm
from meso_sun_reeds import blind, canopy, grain_cap, hearth
from meso_sun_stone import agave, banner, basket, coping, pier, taper


def _landing(k, top=.192, width=1.8, entry=0.):
    talud(k, 0, .095, .032, width, 1.568, top-.081, .025, bands=1, pitch=.34)
    taper(k, 0, .095, top-.049, width-.019, 1.546, .049, 'chalk', .002, .046)
    stairs(k, entry, -.953, .044, .427, .282, top-.044, 3, .069)


def _porch(k, x, y, z, w, h, mat='oak'):
    for s in [-1, 1]:
        u = x+s*w*.5
        k.box((u, y, z+h/2), (.062, .069, h), mat)
        k.box((u, y, z+.067), (.114, .113, .135), 'stone')
        for a in [.078, .113]:
            k.box((u, y, z+h-a), (.074, .083, .018), 'reed')
        k.beam((u, y, z+h-.221), (u-s*.17, y, z+h-.023), .045, .044, 'cut')
    k.box((x, y, z+h), (w+.164, .079, .069), mat)


def _cookhouse(k):
    _landing(k, .161, 1.666, .006)
    casa(k, -.028, .261, .161, 1.431, 1.098, .706, .006, .361)
    blind(k, -.43, -.264, .393, .225, .183)
    _porch(k, -.002, -.412, .161, 1.397, .643)
    palm(k, -.019, .068, .867, 1.873, 1.574, .576, .876)
    banner(k, -.679, -.459, .803, .207, .316)
    for x in [-.643, -.342, .012, .352, .631]:
        k.box((x, -.372, .832), (.066, .385, .069), 'cut')
    # The smoke curls up through a louvred break in the thatch.
    for x in [.102, .296]:
        k.box((x, .043, 1.523), (.069, .154, .126), 'clay')
    taper(k, .199, .043, 1.584, .358, .255, .053, 'sand', .021)
    # Outdoor griddle, utensils and the fuel stacked beside the low hearth.
    k.drum((.497, -.527, .161), .2, .165, .224, 9, 'clay')
    k.drum((.497, -.527, .385), .2, .2, .033, 9, 'sill')
    k.box((.493, -.706, .249), (.134, .03, .136), 'shade')
    k.box((.493, -.718, .218), (.099, .046, .041), 'spice')
    for x, y in [(.56, -.451), (.404, -.527), (.526, -.603)]:
        k.drum((x, y, .418), .071, .062, .015, 7, 'straw')
    k.pot(.69, -.827, .046, .111, .196, 'sand')
    basket(k, -.444, -.508, .161, .155)
    for i in range(6):
        base = -.829+.103*(i%3)+.025*(i//3)
        end = (base+.137, -.902+.023*sin(i*31), .102+.088*(i//3))
        k.beam((base, -.673, .201+.091*(i//3)),end,.089,.081,'oak',bevel=True)
        k.beam(end,(end[0]+.008,end[1]-.013,end[2]-.006),.081,.071,'cut')
    # A slatted drying rack in the warm pocket under the eastern hip.
    for a in (.713,.823):
        k.beam((a,.414,.042),(a,.414,.381),.047,.057,'oak')
        k.beam((a,-.11,.161),(a,.444,.402),.054,.046,'oak')
    for j in range(6):
        y = -.037+j*.087
        k.box((.761,y,.217+.039*j),(.211,.065,.026),'reed')
    for i in range(4):
        k.beam((.713,.019+i*.096,.278+i*.043),(.84,.048+i*.096,.287+i*.043),
               .052,.042,'spice' if i%2 else 'madder')
    agave(k, .776, .666, .163, .183)
    tuft(k, -.798, .488, .153, .18, 'straw')
    k.pot(-.826, .138, .161, .116, .213, 'clay')
    k.pot(-.834, -.13, .161, .101, .167, 'sand')


def _potter(k):
    _landing(k, entry=-.064)
    casa(k, -.325, .34, .192, 1.057, .997, .824, -.064, .309)
    palm(k, -.342, .303, 1.016, 1.204, 1.213, .46, .47)
    blind(k, -.569, -.133, .395, .233, .204)
    _porch(k, -.227, -.569, .192, 1.07, .562)
    canopy(k, -.263, -.405, 1.015, 1.278, .631, .184, edge='linen')
    k.beam((-.928,-.716,.769),(.402,-.716,.769),.044,.047,'cut',bevel=True)
    for u in (-.763,.309):
        k.beam((u,-.127,.894),(u,-.569,.734),.038,.044,'cut')
        k.beam((u,-.554,.768),(u,-.725,.777),.048,.048,'oak')
    banner(k, -.756, -.608, .758, .202, .304)
    # The smoke socket is fixed at the kiln mouth. Stock curves around its
    # apron instead of piling up on a second floor.
    hearth(k, .547, .307, .192, .357, 1.48)
    for y in (-.63, -.408):
        for u in (.438, .774):
            k.beam((u,y,.191),(u+.022,y+.025,.433),.055,.051,'oak')
        k.beam((.366,y,.345),(.858,y,.345),.036,.033,'cut')
    for i in range(3):
        k.box((.611,-.647+.122*i,.42),(.524,.116,.043),'cut' if i else 'oak')
    k.pot(.716, -.466, .442, .124, .259, 'jade')
    k.pot(.466, -.48, .442, .095, .213, 'clay')
    for i in range(3):
        k.drum((.612, -.639, .442+.043*i), .082, .128, .047, 8, ('clay','sand','clay')[i])
    k.drum((.612, -.639, .575), .109, .109, .004, 8, 'loam')
    k.pot(-.524, -.422, .192, .159, .316, 'jade')
    k.pot(-.408, -.588, .192, .114, .205, 'sand')
    k.pot(-.522, -.791, .045, .122, .227)
    agave(k, -.84, .003, .132, .148)
    tuft(k, .799, .728, .192, .178, 'rose')


def _dyer(k):
    _landing(k, entry=.108)
    # A raised loft straddles the washing porch. The door and plaster are
    # well back in its shade; the two baths catch the light at the street.
    casa(k, .314,.454,.192,1.087,.784,.792,.108,.316,'jade')
    _porch(k,.343,-.321,.192,.898,.733)
    for u in (-.109,.334,.79):
        k.beam((u,-.417,.943),(u,.26,.943),.076,.086,'oak')
    taper(k,.318,.247,.973,1.132,1.198,.063,'cut',.018,.185)
    casa(k,.337,.267,1.036,.979,1.076,.655,.345,.351,window=True)
    palm(k,.334,.262,1.687,1.286,1.268,.426,.558,along=True)
    banner(k, .762,-.391,.962,.203,.371)
    # Three separately dyed lengths roll off the edge of a lean-to. Their
    # other ends are pegged to the raised side beam of the house.
    for y in (-.448,.616):
        _porch(k,-.552,y,.192,.574,1.008)
    for x in (-.843,-.561,-.266):
        k.beam((x,-.536,1.221),(x,.683,1.414),.047,.057,'cut')
        k.beam((x,.601,1.168),(x,.624,1.433),.044,.046,'oak')
    for y in (-.501,.657):
        h = 1.246 if y < 0 else 1.438
        k.box((-.543,y,h),(.764,.057,.061),'cut')
    for x,mat,edge,length in [
        (-.788,'turquoise','honey',.725),
        (-.536,'madder','linen',.886),
        (-.295,'indigo','honey',.548),
    ]:
        k.cloth((x,.082,1.474),.241,1.161,.184,.076,mat,edge)
        hanging(k,x,-.526,1.288,.236,length,mat,edge)
    for x,y,mat in [(-.58,.206,'wine'),(-.564,-.178,'indigo'),(.488,-.507,'turquoise')]:
        k.drum((x,y,.192),.112,.16,.204,10,'terra')
        k.drum((x,y,.391),.17,.172,.04,10,'potsherd')
        k.drum((x,y,.43),.139,.142,.006,10,mat)
        k.beam((x-.114,y+.104,.671),(x+.067,y-.073,.421),.025,.034,'cut')
    k.pot(.771,-.547,.192,.093,.218,'sand')
    tuft(k,-.714,-.766,.051,.178,'herb')
    tuft(k,.75,-.744,.051,.154,'blossom')
    for i in range(9):
        y = -.242+i*.084
        k.beam((-.859,y,.526),(-.836,y,1.303+.158*y),.022,.019,
               'linen' if i%4 else 'madder')
    for z in (.495,.735):
        k.box((-.852,.064,z),(.058,1.088,.05),'cut')


def _grainhouse(k):
    _landing(k, .215, entry=-.264)
    casa(k,-.432,.159,.215,.884,1.143,.736,-.264,.282,'jade')
    palm(k,-.494,.117,.952,1.512,.932,.569,.758,along=True)
    # Slatted round granary; stones keep the raised floor dry in the rainy season.
    x, y = .361, .301
    for i in range(6):
        a = i*tau/6
        k.drum((x+.311*cos(a), y+.311*sin(a), .215), .074, .058, .322, 6, 'oak')
    for z, r, s, h, mat in [
        (.537, .434, .455, .077, 'cut'), (.614, .395, .367, .594, 'reed'),
        (.689, .409, .404, .043, 'oak'), (1.097, .387, .384, .042, 'oak'),
        (1.208, .501, .512, .055, 'tar')
    ]:
        k.drum((x, y, z), r, s, h, 12, mat)
    for i in range(12):
        a = i*tau/12
        k.beam((x+.409*cos(a), y+.409*sin(a), .61),
               (x+.382*cos(a), y+.382*sin(a), 1.22), .04, .044, 'cut')
    grain_cap(k, x, y, 1.252)
    k.box((x, y-.394, .872), (.213, .052, .331), 'shade')
    for u in [-1, 1]:
        k.beam((x+u*.122, -.557, .215), (x+u*.122, -.087, .794), .026, .033, 'oak')
    for i in range(5):
        k.box((x, -.511+.094*i, .274+i*.116), (.302, .044, .044), 'cut')
        for s in [-1, 1]:
            k.box((x+s*.122, -.511+.094*i, .274+i*.116), (.029, .051, .055), 'reed')
    banner(k, -.659, -.504, .911, .224, .342)
    # Pegs beneath the deep side eave carry braided bundles of ripe maize.
    for y in (-.271,.623):
        k.beam((-.892,y,.183),(-.896,y,.944),.051,.061,'oak')
    k.beam((-.904,-.361,.83),(-.904,.718,.83),.049,.055,'cut')
    for j in range(5):
        y = -.183+j*.147
        top = .732+.039*cos(8*j)
        k.beam((-.91,y,.846),(-.913,y,top),.022,.027,'reed')
        for i in (-1,0,1):
            u,v = -.922-.026*(i==0), y+.037*i
            k.drum((u,v,top-.19),.014,.039,.125,5,'spice' if i==0 else 'straw')
            k.drum((u,v,top-.065),.039,.018,.073,5,'cut')
    basket(k,.727,-.474,.215,.159,'spice')
    k.pot(.771, -.194, .215, .083, .203, 'clay')
    tuft(k, .702, -.772, .051, .174, 'straw')
    agave(k, -.693, -.631, .215, .182)
    # A small shaded gap below the granary becomes a rack of harvested ears.
    k.box((.395, .21, .275), (.571, .327, .113), 'oak')
    for j in range(7):
        k.beam((.17+j*.071, .306, .353), (.184+j*.071, -.013, .378+.024*cos(j)),
               .047, .057, 'straw' if j % 3 else 'reed')


def _jade_carver(k):
    _landing(k, .237, entry=-.046)
    casa(k,-.047,.497,.237,1.574,.702,.806,-.046,.356,'sill','chalk')
    for x in [-.733, -.244, .685]:
        pier(k, x, -.464, .237, .72, .124)
    taper(k, -.018, -.146, .953, 1.672, .907, .093, 'fossil', .006)
    k.beam((-.845, -.566, .95), (.801, -.566, .95), .137, .081, 'oak', bevel=True)
    coping(k, -.024, -.57, .997, 1.709, .128, .076, 7)
    casa(k,-.301,.364,1.043,.985,.859,.752,-.283,.428,'turquoise','plaster',window=True)
    # The artisan punches a deep slot in the facade for a gallery. The
    # jade comb is a screen above the flat garden, not a second stone box.
    taper(k,-.301,.353,1.793,1.082,.979,.058,'plaster',.017,.158)
    for x in [-.613, .016]:
        taper(k, x, .449, 1.795, .296, .29, .192, 'lime', .051)
        k.box((x, .449, 2.029), (.157, .169, .097), 'jade')
    cornice(k, -.299, .448, 2.076, .915, .278, .116, 'chalk', 'stone', 'oak')
    taper(k, -.299, .445, 2.192, .683, .186, .079, 'stone', .036)
    k.box((-.299, .308, 2.127), (.467, .045, .04), 'jade')
    for j in range(3):
        x, z = -.422+.123*j, 1.927+.039*(j % 2)
        k.beam((x, .371, z), (x, .371, 2.102), .012, .014, 'gold')
        k.extrude([(x, .389, z-.057), (x+.041, .389, z),
                   (x, .389, z+.057), (x-.041, .389, z)], (0, -.041, 0), 'turquoise')
    # The ledge wraps the corner. Tall cut-outs keep the far gallery in shade.
    for j in range(4):
        y = .03+j*.215
        k.box((-.799, y, 1.114), (.087, .202, .142), 'chalk')
        k.box((-.827, y, 1.275), (.065, .124, .184), 'sill')
        k.box((-.857, y, 1.362), (.049, .142, .057), 'jade')
    # Frayed cloth protects the master carver from the low afternoon sun.
    canopy(k,-.312,-.274,1.747,1.103,.557,.174,'turquoise','linen',widths=4)
    for u in (-.786,.147):
        k.beam((u,.074,1.311),(u,-.542,1.512),.038,.039,'cut')
        k.beam((u,.074,1.609),(u,-.542,1.49),.038,.038,'oak')
    k.beam((-.876,-.542,1.514),(.242,-.542,1.514),.042,.043,'oak')
    coping(k,-.29,-.073,1.851,.893,.115,.083,4)
    tuft(k,-.577,.074,1.853,.162,'blossom')
    cascade(k,-.622,-.127,1.911,.132)
    # A wood stair floats above the sales arcade. The stone landing behind
    # it is a garden, not a second square room.
    for x in (.31,.641):
        k.beam((x,-.434,1.054),(x,.527,1.334),.059,.069,'oak')
        k.beam((x,-.404,1.054),(x,-.394,1.234),.046,.057,'oak')
        k.beam((x,.436,1.297),(x,.436,1.554),.046,.048,'oak')
        k.beam((x,-.427,1.24),(x,.485,1.568),.045,.046,'cut')
    for j in range(6):
        k.box((.475,-.33+j*.148,1.099+j*.05),(.402,.159,.042),'cut' if j%3 else 'oak')
    taper(k, .47, .625, 1.043, .58, .301, .321, 'lime', .023)
    agave(k, .458, .592, 1.365, .198)
    tuft(k, -.619, -.358, 1.042, .182, 'straw')
    cascade(k, -.676, -.642, 1.047, .158)
    banner(k, .683, -.634, 1.057, .215, .391)
    # Unfinished greenstone tablets lie beside the trimming bench.
    for u in (-.682,-.363):
        k.beam((u,-.354,.234),(u,-.088,.479),.062,.061,'oak')
        k.beam((u,-.082,.234),(u,-.362,.479),.059,.059,'cut')
    k.box((-.514,-.208,.494),(.44,.36,.063),'sill')
    for i in range(3):
        taper(k, -.526, -.172+.021*i, .526+i*.069, .345-.034*i, .279, .07, 'jade', .012)
    # A sample hangs from the lintel beside two polished beads. A disk of
    # dark volcanic glass makes their true silhouettes legible at the curb.
    k.beam((.247,-.531,.916),(.571,-.531,.916),.032,.031,'cut')
    for i in range(3):
        a,b = .283+.119*i,.706-.095*(i%2)
        k.beam((a,-.531,.923),(a,-.531,b),.013,.013,'gold')
        edge = [(a+.069*cos(t*tau/8),-.531,b+.069*sin(t*tau/8)) for t in range(8)]
        k.extrude(edge,(0.,-.031,0.),'turquoise' if i!=1 else 'obsidian')
        k.extrude([(a,-.565,b-.04),(a+.034,-.565,b),(a,-.565,b+.04),(a-.034,-.565,b)],
                  (0.,-.012,0.),'gold')
    k.pot(.472, -.324, .237, .13, .243, 'turquoise')
    k.pot(.348, -.519, .237, .075, .114, 'sand')
    for j in range(3):
        a = .36+.134*j
        k.drum((a,-.826,.043),.072,.066,.043+.034*(j%2),7,'jade')
    tuft(k, -.655, -.769, .051, .191, 'blossom')


def house(k, variant):
    builders = {'tier1': _cookhouse, '': _potter, 'v2': _dyer, 'v3': _grainhouse, 'tier3': _jade_carver}
    builders[variant](k)
