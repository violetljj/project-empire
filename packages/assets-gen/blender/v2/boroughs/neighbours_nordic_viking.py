"""Seven households above the frost quay. The ground-floor door faces the lane."""
from dock_boats import paddle, slip
from nordic_lane import doorway, gable, light, lodge, pier, porch, sail, tun, wall
from nordic_lane_trades import firewood, hide, horn
from nordic_viking import _drying, _flue, _pennant, _steps
from nordic_viking_keel import keel, net, shield, timber


def _turf(k, at, length, width, rise, sweep, north=False, beast=0.):
    first = len(k.mats)
    keel(k, at, length, width, rise, sweep, north=north, beast=beast,
         tail=False, courses=3, boards=7, grass=6, plain=True)
    for i in range(first, len(k.mats)):
        if k.mats[i] == 'coal':
            k.mats[i] = 'moss_tile'


def _netter(k):
    # A short prow over a recessed entrance. Mend the cork line in the
    # sun, on a second pair of stakes in front of the stockfish rack.
    _turf(k, (.184,.095,.734), 1.537,1.32,.485,.109,True,.432)
    lodge(k, -.311,.681,-.393,.698,.088,.734)
    doorway(k, .184,-.45,.088,.368,.565)
    _steps(k, .184,-.573,.424,.088,2)
    light(k, -.356,.113,.246,.243,.227,True)
    _drying(k, -.734,.248,.711,.812,4)
    for x in (-.862,-.124):
        timber(k, (x,-.644,.036),(x,-.576,1.016),.054,'oak')
        timber(k, (x,-.319,.045),(x,-.598,.667),.045,'tar')
    net(k, -.493,-.587,.94,.742,.636)
    timber(k, (.675,-.42,.662),(.675,-.659,.664),.058,'cut')
    _pennant(k, .675,-.624,.663,.197,.345)
    tun(k, .664,-.693,.037,.161)


def _baker(k):
    # A broad, low roof. The oven has its own vaulted throat and a tall
    # exterior flue; the cook can reach the bake-stone from the road.
    _turf(k, (-.136,.318,.697), 1.472,1.181,.51,.103)
    lodge(k, -.711,.458,-.099,.741,.072,.697)
    doorway(k, -.197,-.157,.072,.381,.53)
    light(k, -.754,.379,.218,.283,.213,True)
    # Keep even the lowest scallop above the lintel.
    sail(k, -.409,-.137,.923,.571,.804,.014,'madder')
    _pennant(k, -.81,-.758,.754,.171,.29)
    firewood(k, -.614,-.47,.034)
    k.box((-.197,-.432,.052),(.396,.492,.041),'oak')
    k.box((.526,-.387,.199),(.695,.643,.331),'sill')
    k.box((.526,-.411,.377),(.737,.716,.069),'quarry')
    k.drum((.526,-.37,.411),.32,.309,.146,10,'clay')
    k.dome((.526,-.37,.554),.309,.296,10,'terra',rings=4)
    k.arch((.526,-.679,.448),.155,.064,.153,'fossil',n=7)
    k.box((.526,-.655,.49),(.296,.093,.152),'shade')
    k.box((.526,-.704,.425),(.221,.023,.031),'amber')
    _flue(k, .56,-.286,1.487,.198)
    k.box((.56,-.286,.815),(.263,.253,.314),'quarry')
    k.box((.56,-.286,.92),(.303,.288,.055),'sill')
    k.pot(.748,.252,.037,.169,.288,'clay')


def _woodcutter(k):
    # Two staggered gables. The smaller one is an open splitting shed;
    # its floor doubles as a dry rack for a winter's supply of billets.
    _turf(k, (-.331,.121,.762), 1.51,1.157,.56,.112,True)
    lodge(k, -.768,.114,-.438,.71,.113,.762)
    doorway(k, -.295,-.498,.113,.355,.533)
    _steps(k, -.295,-.596,.433,.113,2)
    light(k, -.813,.143,.269,.302,.242,True)
    timber(k, (-.331,-.521,1.027),(-.331,-.615,1.027),.061,'tar')
    horn(k, -.331,-.607,1.033)
    timber(k, (-.716,-.452,.727),(-.716,-.663,.727),.051,'cut')
    _pennant(k, -.716,-.655,.727,.178,.327)
    gable(k, .54,-.737,.661,.391,.617,.451,'moss_tile')
    for x in (.239,.836):
        for y in (-.612,.595):
            pier(k, x,y,.093,.676,.066)
        timber(k, (x,-.665,.643),(x,.662,.619),.066,'tar')
        timber(k, (x,-.63,.112),(x,.605,.112),.081,'oak')
    wall(k, (.83,.588),(.231,.588),.102,.62,'oak')
    k.box((.536,.008,.128),(.646,1.262,.059),'cut')
    for v in (-.449,-.152,.139):
        firewood(k, .511,v,.157)
    k.drum((.082,-.762,.034),.121,.107,.222,7,'oak')
    k.drum((.082,-.762,.255),.104,.099,.017,7,'cut')
    timber(k, (.09,-.762,.336),(.419,-.776,.529),.041,'cut')
    k.extrude([(.024,-.724,.252),(.155,-.724,.276),(.102,-.724,.39),
               (.046,-.724,.38)],(0,-.073,0),'iron')


def _boatwright(k):
    # A shallow room at the back of the plot leaves an entire slipway on
    # the west. Lower the dock's clinker boat on blocks (no water at home).
    keel(k, (.026,.387,.981), 1.766,1.065,.632,.123,
         beast=.535, courses=4, boards=9, grass=3, plain=True)
    lodge(k, -.687,.748,.031,.766,.144,.981)
    doorway(k, .289,-.027,.144,.396,.698)
    light(k, -.323,-.018,.362,.313,.296)
    _steps(k, .289,-.122,.457,.144)
    start = len(k.verts)
    slip(k, 'nordic_viking')
    for i in range(start, len(k.verts)):
        x,y,z = k.verts[i]
        k.verts[i] = (-.511+.655*x, -.009+.655*y, .182+.782*(z-.729))
    for y in (-.617,-.171):
        for x in (-.801,-.207):
            k.box((x,y,.076),(.124,.154,.096),'sill')
    paddle(k, (-.618,-.782,.508),(-.406,-.057,.658))
    paddle(k, (-.513,-.686,.506),(-.688,-.149,.571))
    # The unfurled test sail hangs from a yardarm rather than covering
    # the boat. Its foot is pulled up at the leeward clew.
    timber(k, (.821,-.731,.031),(.791,-.621,1.408),.069,'oak')
    timber(k, (.745,-.791,1.224),(.942,.143,1.247),.061,'cut')
    def point(t,h):
        return (.762+.16*t-.187*h*(1-h)*4, -.73+.817*t+.108*h*(1-t),
                1.217-.077*t*(1-t)-h*(.691-.212*t*t))
    for j in range(7):
        l,r = j/7,(j+1)/7
        for i in range(4):
            a,b = i/4,(i+1)/4
            k.sheet([point(l,a),point(r,a),point(r,b),point(l,b)], 'linen' if j%2 else 'madder')
        timber(k, point(l,1),point(r,1),.021,'cut')
    timber(k, point(1,1),(.734,-.041,.368),.021,'tar')
    timber(k, (.79,-.61,1.318),(.533,-.61,1.318),.044,'oak')
    _pennant(k, .635,-.643,1.316,.209,.371)
    tun(k, .715,-.362,.036,.147)


def _furrier(k):
    # One narrow lofty heated room. A perpendicular roof shelters the
    # outer drying gallery, above an open ground-floor wood store.
    keel(k, (.235,.087,1.184), 1.615,1.318,.622,.112,north=True,
         beast=.58, courses=4, boards=8, grass=2, plain=True)
    lodge(k, -.241,.717,-.433,.705,.279,1.184,'oxblood')
    doorway(k, .244,-.492,.279,.403,.701)
    _steps(k, .244,-.593,.551,.279,4)
    shield(k, .235,-.695,1.345,.127,'oxblood')
    timber(k, (.659,-.452,1.074),(.659,-.672,1.074),.075,'tar')
    _pennant(k, .659,-.643,1.075,.234,.458)
    _flue(k, .492,.325,1.947,.19)
    for y in (-.177,.635):
        pier(k, -.786,y,.159,1.137,.083)
        timber(k, (-.803,y,.451),(-.207,y,.451),.087,'tar')
        timber(k, (-.806,y,.503),(-.335,y,1.13),.069,'cut')
    k.box((-.551,.23,.524),(.628,.944,.067),'oak')
    for y in (-.135,.051,.237,.423,.609):
        timber(k, (-.836,y,.543),(-.836,y,.817),.043,'cut')
    timber(k, (-.836,-.223,.819),(-.836,.683,.819),.066,'tar')
    light(k, -.28,.263,.651,.321,.29,True)
    start = len(k.verts)
    gable(k, 0,-.924,.219,.577,1.111,.511,'slate')
    for i in range(start, len(k.verts)):
        x,y,z = k.verts[i]
        k.verts[i] = (y,.221-x,z)
    firewood(k, -.59,.031,.036)
    hide(k, -.503,-.568,.129,.597,.808)
    k.pot(.734,-.723,.037,.144,.234,'celadon')


def _shieldsmith(k):
    # Set the two fronts at unequal depths and keep a narrow covered
    # passage between them. One is a shuttered loft, one an open stall.
    keel(k, (.017,.448,1.207), 1.707,1.002,.62,.101,
         beast=.536, courses=4, boards=8, grass=2, plain=True)
    lodge(k, -.678,.704,.052,.789,.198,1.207,'oxblood')
    doorway(k, -.069,-.008,.198,.383,.748)
    porch(k, -.069,.064,-.492,.621,.198,1.082)
    for i in range(6):
        x = -.372+i*.122
        k.beam((x,-.575,1.102),(x,.071,1.238),.12,.049,'slate' if i%3 else 'coal')
    timber(k, (-.435,-.573,1.077),(.297,-.573,1.077),.063,'cut')
    _steps(k, -.069,-.578,.43,.198)
    _pennant(k, .263,-.616,1.026,.221,.408)
    _flue(k, -.182,.58,2.032,.18)
    gable(k, -.545,-.811,.446,.403,1.161,.628,'slate')
    for x in (-.819,-.305):
        pier(k, x,-.712,.142,1.214,.084)
        timber(k, (x,-.717,.691),(x,.06,.691),.082,'oak')
        timber(k, (x,-.719,.241),(x,-.346,.681),.063,'cut')
        k.box((x,-.297,.947),(.071,.796,.493),'oak')
    k.box((-.561,-.343,.943),(.503,.769,.463),'tar')
    light(k, -.567,-.731,.783,.283,.256)
    light(k, -.86,-.339,.79,.264,.237,True)
    k.crate(-.59,-.53,.043,.426,.252,.28)
    gable(k, .572,-.581,.367,.364,1.012,.447,'umber_tile')
    for x in (.319,.831):
        pier(k, x,-.489,.149,1.029,.084)
    for z in (.246,.556):
        timber(k, (.276,-.496,z),(.892,-.496,z),.079,'cut')
    shield(k, -.544,-.829,1.398,.159,'wine')
    shield(k, .438,-.536,.561,.178,'oxblood')
    shield(k, .705,-.595,.41,.168,'smoke')
    shield(k, .577,-.619,1.168,.114,'moss_tile')
    tun(k, .354,-.765,.034,.124)


def _pilot(k):
    # An enclosed watch loft straddles the transverse lower ridge. The
    # ship's gilded vane replaces a second pair of heavy dragon heads.
    keel(k, (.013,.163,.929), 1.781,1.443,.483,.092,
         beast=.478, courses=3, boards=8, grass=3, plain=True)
    lodge(k, -.719,.73,-.363,.672,.193,.932)
    doorway(k, -.227,-.421,.193,.39,.62)
    porch(k, -.227,-.362,-.688,.804,.193,.947)
    _steps(k, -.227,-.724,.469,.193)
    _pennant(k, -.661,-.783,.872,.227,.419)
    light(k, .419,-.405,.356,.294,.317)
    light(k, -.766,.127,.357,.326,.279,True)
    gable(k, -.227,-.823,-.041,.484,.943,.374,'moss_tile')
    horn(k, -.227,-.858,1.064)
    _flue(k, -.579,.357,1.673,.186)
    # The boards of the loft are laid vertically between two heavy sills.
    k.box((.203,.226,1.434),(.769,.749,.509),'tar')
    for z in (1.375,1.672):
        k.box((.203,.226,z),(.859,.843,.076),'oak')
    for x in (-.169,.575):
        for y in (-.149,.597):
            timber(k, (x,y,1.237),(x,y,1.706),.066,'cut')
    light(k, .201,-.159,1.421,.299,.189)
    light(k, -.192,.233,1.421,.297,.189,True)
    k.window(.198,.608,1.415,.286,.211,'cut')
    keel(k, (.203,.206,1.681), 1.132,1.039,.323,.068,
         north=True, courses=2, boards=5, plain=True)
    timber(k, (.203,.116,2.032),(.203,.116,2.264),.039,'cut')
    k.drum((.203,.116,2.219),.045,.018,.063,7,'gold')
    k.extrude([(.184,.14,2.197),(-.042,.14,2.252),(-.205,.14,2.207),
               (-.143,.14,2.067)],(0,-.038,0),'gold')
    for i in range(3):
        paddle(k, (.368+i*.152,-.653,.059),(.597+i*.126,-.496,1.004))
    timber(k, (.721,-.382,.433),(.721,-.622,.433),.056,'tar')
    timber(k, (.346,-.633,.432),(.88,-.633,.432),.051,'cut')
    tun(k, .694,-.792,.036,.137)


def build(k, variant):
    {'tier1b': _netter, 'tier1c': _baker, 'tier1d': _woodcutter,
     'v4': _boatwright, 'tier3b': _furrier, 'tier3c': _shieldsmith,
     'tier3d': _pilot}[variant](k)
