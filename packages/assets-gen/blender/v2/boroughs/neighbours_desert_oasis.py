"""Seven households in the new-moon quarter, from spice court to rooftop diwan."""
from caravan_craft import awning, plane, rim
from desert_oasis import _ensign, _fronds, _screen, _tiles, _vents
from desert_oasis_bays import booth, carpet
from desert_oasis_court import _date_palm
from desert_oasis_lanes import jar, oriel, portal, sail, trailing_vine
from desert_oasis_masons import hood, wall, wind_scoop
from desert_oasis_ornament import arcade, column, cupola, screen_wall
from dock_tackle import bale
from keep_stone import courses, roundel
from meso_sun_stone import basket


def bench(k, x, y, w, d, top):
    for side in (-1,1):
        u = x+side*w*.38
        k.box((u,y,top*.5),(.077,d*.82,top-.049),'oak')
        k.box((u,y,.064),(.102,d*.917,.083),'sill')
    k.box((x,y,top-.038),(w,d,.076),'cut')
    k.box((x,y-d*.483,top-.093),(w-.043,.032,.063),'tar')


def rail_rug(k, x, y, z, w, drop, body, border):
    """Carry the border around the fold; the fringed edge hangs free."""
    k.box((x,y,z-.035),(w+.057,.064,.063),'oak')
    carpet(k,x,y,w,[(.183,z-.082),(.051,z),(-.018,z+.015),(-.069,z-.031),
                     (-.098,z-.61*drop),(-.079,z-.773*drop),(-.102,z-.834*drop),
                     (-.122,z-drop)],body,border)


def pepper_house(k):
    # The wind scoop is at the rear of a cool, deep store. The shopkeeper
    # can cross to the drying trays without going out under the market sail.
    wall(k,-.345,.192,1.021,1.241,.996,'sand',parapet=True)
    wall(k,.491,.481,.746,.703,.838,'lime',parapet=True)
    wind_scoop(k,-.502,.412,.986,.398,1.513)
    _tiles(k,.479,.482,.841)
    portal(k,-.15,-.417,.383,.839,.126)
    oriel(k,-.613,-.419,.336,.316,.382,paint='oak')
    _vents(k,-.84,[-.107,.226,.542],.517)
    _screen(k,-.332,.791,.499,.454,.366)
    _screen(k,.497,.818,.427,.326,.279)
    oriel(k,.843,.476,.293,.419,.278,axis=(0,1),projection=.083)
    k.window(.51,.138,.315,.288,.269)
    sail(k,(.207,-.61,.747),(.864,-.59,.929),
         (.186,.131,1.067),(.794,.129,.918),.079,'madder','linen')
    k.beam((.185,.143,.756),(.186,.139,1.087),.047,.047,'cut')
    k.beam((.799,.164,.721),(.794,.134,.937),.045,.043,'oak')
    _ensign(k,.831,-.638,.929,.207)
    bench(k,.492,-.649,.73,.37,.342)
    for i,m in enumerate(['spice','straw','wine']):
        x = .251+i*.239
        courses(k,roundel(x,-.679,9),[(.341,.063,None),(.397,.097,'reed'),
                (.412,.11,'oak'),(.437,.113,'cut'),(.436,.101,'linen')])
        k.drum((x,-.679,.431),.105,.024,.122-.017*i,9,m)
    jar(k,.712,-.224,.037,.133,.264,'jade')
    jar(k,-.638,-.759,.036,.149,.29,'turquoise')
    _fronds(k,-.638,-.759,.308,.189)
    trailing_vine(k,-.657,-.395,1.081,.192)


def perfume_flask(k,x,y,z,r,body):
    """Small jewelled bottle with a stepped neck and a solid stopper."""
    k.drum((x,y,z),.578*r,r,.557*r,8,body)
    k.drum((x,y,z+.55*r),r,.96*r,.601*r,8,body)
    k.drum((x,y,z+1.145*r),.968*r,.244*r,.569*r,8,body)
    k.drum((x,y,z+1.711*r),.242*r,.373*r,.484*r,8,'gold')
    k.drum((x,y,z+2.152*r),.345*r,.209*r,.319*r,6,'slate')


def rose_water(k):
    # The domed chamber projects towards the street, leaving room for
    # a petal seller in the shade of the little cedar shelf.
    wall(k,.332,.067,1.031,1.474,1.029,'plaster')
    hood(k,.333,.229,1.026,.483,.477)
    wall(k,-.514,.38,.701,.838,.913,'sand',parapet=True)
    portal(k,.141,-.665,.363,.869,.116)
    oriel(k,.599,-.654,.385,.31,.358,projection=.137)
    oriel(k,.831,.109,.367,.527,.357,axis=(0,1),projection=.107)
    _vents(k,-.843,[.156,.377,.621],.491)
    _screen(k,-.506,.782,.514,.33,.271)
    _screen(k,.265,.783,.524,.551,.364)
    k.window(-.526,-.035,.281,.354,.291)
    for u in (-.804,-.242):
        k.beam((u,-.481,.783),(u,.04,.937),.053,.058,'tar')
        k.beam((u,-.448,.781),(u,-.027,.383),.052,.05,'oak')
    for i in range(8):
        x = -.86+i*.097
        k.beam((x,-.52,.802),(x,.04,.968),.093,.039,'cut' if i%3 else 'reed')
    k.box((-.527,-.485,.779),(.775,.07,.068),'oak')
    _ensign(k,-.258,-.537,.806,.196)
    bench(k,-.548,-.541,.657,.4,.324)
    for i,m in enumerate(['turquoise','amber','wine','jade','honey','smalt']):
        x = -.753+.198*(i%3)+.039*(i//3)
        perfume_flask(k,x,-.629+.197*(i//3),.321,.063+.011*((i*2)%3),m)
    basket(k,-.701,-.817,.038,.129,'rose')
    jar(k,-.556,.342,.913,.172,.257,'turquoise')
    trailing_vine(k,-.537,.283,1.143,.253)
    trailing_vine(k,.554,-.563,1.057,.219)


def date_court(k):
    # Family roof garden above the store. A reed shade is woven around
    # four corner posts, rather than cut from the spice merchant's canvas.
    wall(k,.053,.371,1.591,.924,.951,'lime')
    wall(k,-.522,-.199,.656,.667,.769,'sand',parapet=True)
    _date_palm(k,-.53,-.224,.766,.222,-.034)
    portal(k,.172,-.083,.404,.802,.191)
    _screen(k,-.365,.81,.497,.391,.338)
    _screen(k,.448,.81,.497,.451,.352)
    _vents(k,-.727,[.282,.567],.447)
    oriel(k,.832,.43,.343,.529,.339,axis=(0,1),projection=.112)
    oriel(k,-.517,-.512,.271,.365,.296,paint='oak')
    k.window(.622,-.083,.318,.211,.303)
    # A very shallow rolled reed canopy over the upper room, open to breezes.
    for x in (-.132,.785):
        for y in (-.009,.716):
            k.beam((x,y,.945),(x,y,1.405),.058,.057,'oak')
            k.beam((x,y,1.156),(x,.368,1.371),.04,.043,'cut')
        k.box((x,.353,1.359),(.061,.884,.08),'tar')
    for i in range(11):
        k.box((.328,-.079+.09*i,1.422),(1.116,.079,.062),'reed' if i%3 else 'cut')
    for x in (-.183,.676):
        k.box((x,.37,1.457),(.034,1.016,.029),'tar')
    screen_wall(k,.326,-.023,.947,.934,.211)
    screen_wall(k,.326,.711,.947,.934,.207)
    _ensign(k,.061,-.058,1.153,.255)
    _tiles(k,-.441,.482,.954)
    k.box((-.697,.482,1.019),(.072,.671,.147),'lime')
    k.box((-.432,.791,1.032),(.557,.077,.18),'plaster')
    basket(k,-.552,-.726,.033,.181,'chestnut')
    k.crate(.641,-.572,.036,.372,.424,.223)
    basket(k,.636,-.576,.256,.184,'honey')
    jar(k,.686,-.287,.037,.121,.349,'clay')
    trailing_vine(k,.661,.057,.975,.177)


def loom(k,x,y):
    """Tilted frame loom. Threads run continuously behind the weft and shuttle."""
    for s in (-1,1):
        u = x+.274*s
        k.beam((u,y,.035),(u,y+.104,.93),.055,.061,'oak',True)
        k.beam((u,y+.362,.035),(u,y+.067,.694),.049,.056,'cut')
        k.box((u,y+.157,.071),(.084,.497,.078),'tar')
    for z in (.177,.824):
        k.box((x,y+z*.116,z),(.72,.073,.077),'cut')
    for i in range(14):
        u = x-.226+.035*i
        k.beam((u,y+.021,.168),(u,y+.097,.837),.012,.019,'linen' if i%2 else 'reed')
    carpet(k,x,y,.465,[(.043,.594),(.021,.54),(.009,.457),(-.006,.382),
                        (-.023,.34),(-.04,.298),(-.051,.169),(-.082,.143)],'wine','honey')
    k.beam((x-.217,y-.037,.622),(x+.174,y+.041,.657),.046,.032,'cut',True)
    k.sheet([(x,y-.04,.51),(x+.109,y-.05,.412),(x,y-.057,.324),
             (x-.109,y-.05,.412)],'linen')
    k.sheet([(x,y-.046,.465),(x+.056,y-.056,.412),(x,y-.059,.369),
             (x-.056,y-.056,.412)],'peacock')


def rug_weaver(k):
    # The front of the second storey oversails the recessed entry. Broader
    # carpets lie on the sun roof; the loom stands to the left of the door.
    wall(k,-.434,.407,.866,.843,1.014,'sand',parapet=True)
    wall(k,.397,.251,.911,1.104,1.066,'lime')
    wall(k,.359,.192,1.026,1.249,1.812,'plaster',bottom=1.017,parapet=True)
    portal(k,.241,-.29,.411,.892,.137)
    oriel(k,.358,-.414,1.206,.705,.393,projection=.203,paint='oak')
    oriel(k,.842,.248,1.236,.739,.323,axis=(0,1),projection=.091)
    _screen(k,.329,.796,1.414,.525,.366)
    _screen(k,.479,.779,.541,.407,.382)
    _screen(k,-.48,.806,.586,.32,.343)
    _vents(k,-.846,[.182,.433,.638],.518)
    _vents(k,-.137,[.209,.449,.664],1.437)
    for u in (-.053,.793):
        k.beam((u,-.26,.735),(u,-.472,1.049),.069,.074,'tar')
        k.box((u,-.357,1.022),(.093,.332,.071),'oak')
    loom(k,-.517,-.699)
    sail(k,(-.836,-.688,1.128),(-.088,-.644,1.173),
         (-.772,-.012,1.157),(-.093,-.039,1.39),.102,'linen','wine')
    k.beam((-.783,.037,.936),(-.772,.024,1.195),.058,.054,'oak')
    rail_rug(k,.133,-.439,1.959,.386,.479,'turquoise','honey')
    rail_rug(k,.612,-.434,1.923,.339,.343,'madder','linen')
    for u in (.113,.579):
        k.box((u,.471,1.874),(.065,.238,.122),'oak')
    k.box((.355,.489,1.933),(.59,.284,.047),'cut')
    for i,m in enumerate(('wine','indigo','linen')):
        x = .155+.19*i
        k.beam((x,.228,2.007),(x,.675,2.007),.128,.107,m,True)
    _ensign(k,.736,-.486,1.084,.238)
    bench(k,.636,-.658,.457,.41,.279)
    for i,m in enumerate(('bluecloth','honey','wine')):
        x,z = .541+.178*(i%2)+.093*(i//2),.36+.152*(i//2)
        k.beam((x,-.878,z),(x,-.442,z),.17,.171,m,True)
        k.beam((x,-.889,z),(x,-.847,z),.114,.105,'linen',True)
        k.beam((x,-.898,z),(x,-.863,z),.06,.06,'tar',True)
    trailing_vine(k,-.731,.145,1.13,.18)


def lamp(k,x,y,top,r):
    """Brasswork surrounding a coloured glass inset; unlit in daylight."""
    k.beam((x,y,top),(x,y,top-1.39*r),.014,.014,'bronze')
    z = top-4.37*r
    courses(k,roundel(x,y,6),[(z,.053*r,None),(z+.71*r,r,'bronze'),
            (z+1.861*r,r,'amber'),(z+2.209*r,1.096*r,'gold'),
            (z+3.09*r,.188*r,'bronze')],top=True)
    for u,v,_ in roundel(x,y,6)(r,z):
        k.beam((u,v,z+.697*r),(u,v,z+1.911*r),.015,.016,'tar')


def lamp_maker(k):
    # Counterweighted pair of domes. One roof is glazed above the family
    # rooms, the other pale and unglazed over the open-fronted lamp shop.
    wall(k,.267,.314,1.124,1.029,1.657,'plaster')
    wall(k,-.532,.104,.618,1.338,1.156,'sand')
    cupola(k,.271,.307,1.64,.531,.59,True)
    k.drum((.271,.307,2.171),.047,.026,.093,8,'gold')
    hood(k,-.543,-.157,1.152,.373,.414,thin=True)
    portal(k,.091,-.189,.391,.902,.166)
    oriel(k,.271,-.179,1.08,.674,.337,projection=.149)
    oriel(k,.808,.277,.543,.518,.552,axis=(0,1),projection=.113)
    _screen(k,.289,.809,1.068,.523,.332)
    _screen(k,-.538,.756,.518,.304,.376)
    _vents(k,-.821,[-.294,.091,.474],.53)
    k.window(-.537,-.551,.361,.372,.417)
    k.box((-.541,-.751,.941),(.761,.095,.086),'oak')
    for u in (-.782,-.29):
        k.beam((u,-.481,.94),(u,-.858,.936),.066,.076,'cut')
        k.beam((u,-.549,.652),(u,-.739,.92),.048,.055,'oak')
    for i in range(3):
        lamp(k,-.774+.228*i,-.76,.917,.084-.018*(i%2))
    bench(k,-.54,-.723,.632,.326,.282)
    for i in range(3):
        k.drum((-.745+i*.21,-.736,.281),.049,.096,.081,8,'bronze')
        k.drum((-.745+i*.21,-.736,.362),.096,.077,.012,8,'gold')
    _ensign(k,-.682,-.614,1.172,.219)
    k.pot(.623,-.629,.037,.187,.478,'turquoise')
    _fronds(k,.623,-.629,.497,.324)
    jar(k,.389,-.735,.038,.117,.253,'clay')
    trailing_vine(k,-.62,.451,1.169,.189)
    # Small back-lane high lights vent the room above the shop.
    for x in (-.051,.199,.449,.699):
        k.box((x,.817,1.436),(.117,.042,.186),'shade')
        k.box((x,.843,1.334),(.184,.075,.035),'turquoise')
        k.box((x,.841,1.442),(.023,.037,.199),'oak')


def observers(k):
    # An open rooftop reading terrace. Gaps between arches and a deep
    # shadow beneath the cloth distinguish the roof from a solid floor.
    wall(k,-.023,.31,1.597,1.004,1.395,'sand')
    wall(k,.49,-.408,.634,.576,.918,'plaster',parapet=True)
    portal(k,-.183,-.185,.402,.984,.182)
    oriel(k,-.593,-.17,.482,.336,.504,projection=.172,paint='oak')
    oriel(k,.468,-.68,.284,.402,.394)
    oriel(k,.752,.356,.503,.606,.398,axis=(0,1),projection=.145)
    _vents(k,-.805,[.084,.351,.577],.712)
    for x in (-.417,.352):
        _screen(k,x,.791,.729,.451,.488)
    xs = [-.723,.006,.71]
    for i,x in enumerate(xs):
        column(k,x,-.112,1.391,1.873,.064)
        k.box((x,.674,1.749),(.106,.107,.752),'oak')
        if i!=1:
            k.beam((x,-.256,2.153),(x,.78,2.128),.068,.066,'tar')
            k.box((x,-.198,2.181),(.068,.082,.098),'cut')
            k.box((x,.702,2.159),(.068,.082,.091),'cut')
    for a,b in zip(xs,xs[1:]):
        arcade(k,(a+b)/2,-.18,1.865,(b-a)/2-.064,.18,.064,2.133,.139,
               bands=('turquoise','fossil'),count=8)
        screen_wall(k,(a+b)/2,-.122,1.399,b-a-.085,.2)
        screen_wall(k,(a+b)/2,.672,1.394,b-a-.084,.214)
    k.box((-.008,.681,2.109),(1.589,.092,.063),'cut')
    awning(k,(-.734,-.223,2.226),(.73,-.226,2.217),(-.725,.71,2.209),
           (.713,.71,2.201),.044,.063,'bluecloth','honey')
    # An armillary on the exposed terrace next to the shaded writing room.
    x,y,z = .494,-.458,1.391
    k.drum((x,y,.917),.159,.121,.114,10,'bronze')
    k.drum((x,y,1.03),.051,.037,.277,8,'gold')
    k.drum((x,y,1.297),.061,.146,.051,8,'bronze')
    for i,(a,b) in enumerate([((1,0,0),(0,0,1)),((.75,.44,.55),(-.56,0,.83)),
                                ((1,0,0),(0,1,.31))]):
        p = plane((x,y,z+.145),a,b)
        rim(k,p,.246-.016*i,.222-.016*i,.031,16,'gold' if i!=1 else 'bronze')
    k.drum((x,y,z+.082),.061,.078,.074,9,'peacock')
    k.dome((x,y,z+.156),.079,.062,9,'turquoise',2)
    k.beam((x,y,z-.097),(x,y,z+.421),.025,.029,'bronze')
    _ensign(k,-.199,-.241,1.444,.251)
    rail_rug(k,-.555,-.232,1.472,.366,.401,'wine','linen')
    _date_palm(k,-.644,-.624,.041,.314,.048)
    k.pot(.759,-.791,.037,.112,.216,'jade')


def freight_house(k):
    # The high end faces the lane. Both wind scoops remain open and carry
    # no smoke. A loading jib protrudes from the screened upper door.
    wall(k,-.37,.277,1.002,1.105,1.564,'lime',parapet=True)
    wind_scoop(k,-.586,.547,1.544,.417,2.272,True)
    wind_scoop(k,-.15,.095,1.555,.345,2.078)
    booth(k,.508,-.49,.805,.949,.747,open_side=True,paint='sand')
    portal(k,-.147,-.264,.383,.879,.129)
    _screen(k,-.319,.811,1.185,.563,.353)
    _screen(k,-.404,.809,.492,.468,.328)
    _screen(k,.516,.787,.544,.405,.361)
    _vents(k,-.854,[-.071,.25,.557],.568)
    oriel(k,-.85,.282,1.048,.626,.34,axis=(0,-1),projection=.101)
    oriel(k,-.147,-.259,1.084,.371,.311)
    k.door(-.601,-.27,.823,.354,.575)
    k.box((-.6,-.325,.798),(.507,.203,.078),'cut')
    for u in (-.798,-.405):
        k.beam((u,-.413,.783),(u,-.23,.526),.049,.058,'oak')
        k.beam((u,-.279,1.533),(-.583,-.708,1.582),.047,.047,'tar')
    k.beam((-.595,.167,1.539),(-.594,-.83,1.592),.093,.107,'oak',True)
    p = plane((-.589,-.759,1.532),(0,1,0),(0,0,1))
    rim(k,p,.085,.042,.078,10,'bronze')
    k.beam((-.58,-.68,1.521),(-.58,-.68,.959),.021,.021,'reed')
    k.beam((-.58,-.833,1.519),(-.801,-.419,.793),.02,.02,'reed')
    # The four sling ends meet the same knot. A second bale still waits.
    for i in (-1,1):
        for j in (-1,1):
            k.beam((-.58,-.68,.973),(-.58+i*.145,-.68+j*.111,.713),.018,.021,'reed')
    bale(k,-.58,-.68,.513,.364,.291,.217)
    k.crate(-.623,-.658,.037,.421,.403,.364)
    for i,mat in enumerate(('wine','bluecloth','straw')):
        bale(k,.497,-.314+.095*i,.043+.204*i,.493,.423,.202,mat)
    jar(k,.593,-.734,.037,.143,.338,'turquoise')
    k.pot(.348,-.629,.037,.098,.214,'jade')
    _ensign(k,.629,-.577,.987,.249)
    trailing_vine(k,-.67,-.164,1.642,.222)


def build(k, variant):
    {'tier1b':pepper_house, 'tier1c':rose_water, 'tier1d':date_court,
     'v4':rug_weaver, 'tier3b':lamp_maker, 'tier3c':observers, 'tier3d':freight_house}[variant](k)
