"""Domestic trades on the straits. The alley sees as much use as the street."""
from math import cos, pi, sin, tau

from byzantine_lane import bolt, fan, vine
from byzantine_med import _block, _hip, _olive, _side, _turn, _walk
from byzantine_med_water import _reveal, high_drum
from dock_tackle import bale, barrel
from keep_stone import courses, roundel
from meso_sun_reeds import canopy
from meso_sun_stone import banner, basket, taper
from nordic_viking_keel import fish, net
from porphyry_courses import half_vault, mosaic, vault_face
from siege_fittings import wheel


def lights(k, wall, z, xs, angle=pi/2):
    """Fanlights with deep sills facing the service alleys."""
    for u in xs:
        x, y = (u, wall) if angle else (wall, u)
        a, b = cos(angle), sin(angle)
        _reveal(k, x+.019*a, y+.019*b, z, angle, .149, .351, 'oxblood')
        k.box((x+.042*a, y+.042*b, z-.021),
              (.344 if b else .108, .108 if b else .344, .048), 'fossil')
        k.box((x+.028*a, y+.028*b, z+.114), (.032,.032,.252), 'cut')


def terrace(k, edges, y, back, h, cornice='fossil'):
    """Shady arcade supporting an occupied terrace, with returning balustrades."""
    _walk(k, edges, y, .032, h-.354, h-.096, .062, .126)
    span = edges[-1]-edges[0]
    x, mid = (edges[0]+edges[-1])/2, (back+y)/2
    taper(k,x,mid,h-.077,span+.184,back-y+.17,.077,cornice,-.012,.078)
    for u in (edges[0],edges[-1]):
        k.box((u,mid,h+.083),(.084,back-y+.062,.177),'chalk')
        k.box((u,y,h+.115),(.11,.128,.245),'brick')
    k.box((x,y,h+.105),(span,.056,.192),'snow')
    k.box((x,y,h+.21),(span+.155,.103,.048),'porphyry')


def vaulted(k, x, y, w, depth, top, rise, seal=False):
    """Shutters in the lower room, a lunette or family crest in the loft."""
    _block(k,x,y,.032,w,depth,top,'plaster')
    half_vault(k,x,y,top-.008,w/2+.059,depth+.194,rise,ribs=3)
    front = y-depth/2
    vault_face(k,x,front,top-.018,w/2+.009,rise-.041,
               dye='snow',crest_size=.135 if seal else 0.)
    vault_face(k,x,y+depth/2-.093,top-.018,w/2+.009,rise-.041,dye='brick')
    if not seal:
        k.window(x,front-.042,top+.032,.215,.111)
        fan(k,x,front-.047,top+.152,.107,.078)


def oil_seller(k):
    # A tall narrow ridge over the living quarters; a walled flat roof over
    # the cool store. Oil jars and bowls of fresh and black olives below.
    _block(k,.341,.112,.032,.897,1.358,1.087)
    _hip(k,.341,.112,1.086,1.095,1.559,.373,'y')
    _block(k,-.472,.377,.032,.737,.798,.815,'plaster')
    terrace(k,[-.793,-.149],-.474,-.016,.884)
    k.door(.204,-.575,.048,.378,.638)
    fan(k,.204,-.591,.7,.192,.133)
    k.window(.616,-.581,.383,.173,.267,'oxblood')
    k.window(-.484,-.031,.306,.263,.24)
    lights(k,.79,.414,[.079,.546])
    lights(k,.777,.261,[-.501])
    lights(k,.79,.42,[-.288,.176,.592],0)
    _side(k,-.845,.385,.293)
    k.box((-.472,.724,.883),(.724,.077,.144),'brick')
    k.box((-.799,.345,.883),(.083,.745,.151),'chalk')
    for x,y,m in [(-.564,.176,'turquoise'),(-.667,.476,'clay'),(-.375,.462,'jade')]:
        k.pot(x,y,.812,.114,.239,m)
    _olive(k,.701,-.773,.138)
    banner(k,-.258,-.541,1.101,.209,.32)
    k.crate(-.467,-.665,.035,.654,.326,.242)
    for x,crop in [(-.644,'turf'),(-.312,'purple')]:
        basket(k,x,-.666,.277,.158,crop)
    k.pot(-.722,-.261,.038,.134,.39)


def linen_yard(k):
    # A roof laundry with a dipping line. The real gap between the two wings
    # accommodates the tub, the folding table and a comfortable path home.
    _block(k,0,.402,.032,1.599,.863,.924)
    _block(k,-.518,-.329,.032,.58,.645,.739,'plaster')
    _hip(k,-.518,-.329,.737,.737,.815,.194,'y')
    k.door(.058,-.041,.048,.368,.56)
    fan(k,.058,-.056,.616,.182,.103)
    k.window(-.512,-.661,.239,.284,.252)
    k.window(.535,-.039,.311,.285,.271)
    lights(k,.834,.318,[-.533,-.105,.447])
    lights(k,.801,.304,[.185,.595],0)
    _side(k,-.805,.347,.314)
    for x in (-.762,.762):
        k.box((x,.401,1.002),(.085,.867,.174),'chalk')
    for y in (.794,.005):
        k.box((0,y,1.006),(1.507,.073,.178),'snow')
        k.box((0,y,1.101),(1.593,.105,.044),'brick')
    # The sheets and clothesline share the same pin positions.
    def line(i):
        t = i/4
        return -.694+1.372*t,.198+.223*t,1.5-.093*sin(pi*t)
    for i in (0,4):
        x,y,z = line(i)
        k.beam((x,y,.912),(x,y,z+.071),.058,.052,'tar')
        k.beam((x,y+.199,.915),(x,y,z-.147),.033,.041,'cut')
    for i,mat in enumerate(['linen','smalt','snow','wine']):
        left,right = line(i),line(i+1)
        k.beam(left,right,.029,.023,'oak')
        start = len(k.verts)
        bolt(k,0,.015,0,.326,.366-.079*(i%2),mat)
        for j in range(start,len(k.verts)):
            x,y,z = k.verts[j]
            at = .5+x/(right[0]-left[0])
            k.verts[j] = tuple(a+at*(b-a)+d for a,b,d in zip(left,right,(0,y,z)))
    bolt(k,.509,-.061,1.126,.337,.388,'team')
    # A stick at the rim, half the washing still in the tub.
    courses(k,roundel(.585,-.552,12),[(.032,.203,None),(.139,.229,'oak'),
            (.176,.239,'bronze'),(.31,.254,'cut'),(.348,.258,'oak'),
            (.353,.215,'reed'),(.279,.205,'tar'),(.271,.204,'pool')],top=True)
    k.beam((.546,-.513,.178),(.839,-.304,.653),.035,.046,'cut')
    bolt(k,.642,-.793,.369,.211,.244,'linen')
    k.box((.62,-.739,.316),(.219,.156,.097),'linen')
    k.pot(-.641,-.791,.031,.118,.196,'celadon')
    k.shrub(-.641,-.791,.207,.197,'rose')
    k.shrub(-.56,.062,1.088,.185,'herb')


def wheelwright(k):
    # The eaves of the tool shed continue as an open lean-to. Finished
    # wheels are stacked upright on the foot board, blanks piled beside it.
    vaulted(k,-.357,.229,.926,1.165,1.024,.497)
    _block(k,.462,.413,.032,.763,.733,.786,'plaster')
    k.door(-.222,-.367,.048,.403,.692)
    k.window(-.636,-.361,.385,.201,.277,'oxblood')
    k.window(.446,.033,.341,.304,.214)
    _side(k,-.821,.061,.408)
    _side(k,-.821,.507,.38)
    lights(k,.811,.381,[-.572,-.155])
    lights(k,.779,.272,[.493])
    lights(k,.846,.253,[.4],0)
    for x in (.155,.806):
        k.box((x,-.557,.389),(.069,.069,.71),'oak')
        k.beam((x,-.561,.482),(x,-.244,.823),.05,.051,'cut')
        k.beam((x,-.648,.727),(x,.151,.92),.065,.081,'tar')
        k.box((x,.152,.836),(.065,.076,.172),'oak')
    k.box((.481,-.571,.709),(.848,.071,.079),'cut')
    k.box((.481,.151,.891),(.848,.068,.077),'cut')
    for i in range(8):
        x = .093+.11*i
        k.beam((x,-.678,.761),(x,.19,.97),.113,.034,'terra')
        k.beam((x-.054,-.678,.778),(x-.054,.19,.987),.031,.035,'clay')
    banner(k,.728,-.712,.752,.207,.294)
    k.box((.48,-.432,.073),(.479,.788,.081),'tar')
    for i in range(3):
        start = len(k.verts)
        wheel(k,0,0,.367,.257,tyre='bronze' if not i else 'oak')
        _turn(k,start,1,.46,-.68+.193*i)
    for i in range(5):
        x = -.791+.073*(i%3)+.041*(i//3)
        k.beam((x,-.444,.084+.075*(i//3)),(x-.02,-.828,.088+.075*(i//3)),
               .073,.068,'oak' if i%2 else 'cut',True)
    k.pot(-.479,-.608,.037,.108,.228,'jade')


def fishmonger(k):
    # The net hangs in the shade of a decagonal lookout, a stall of fish
    # under a sea-green awning opposite. The barrel is brine, not a stove.
    _block(k,-.013,.393,.032,1.639,.808,1.079)
    _block(k,.453,-.242,.032,.768,.492,1.08,'plaster')
    high_drum(k,.366,.093,1.071,.483,.513)
    courses(k,roundel(.366,.093,10),[(1.555,.47,None),(1.586,.569,'oxblood'),
            (1.637,.561,'clay'),(1.904,.08,'terra'),(1.926,.072,'gold')],top=True)
    for u,v,_ in roundel(.366,.093,10)(.567,1.633):
        k.beam((.366,.093,1.935),(u,v,1.633),.033,.031,'clay')
    k.door(-.166,-.024,.048,.373,.739)
    fan(k,-.166,-.03,.798,.184,.129)
    k.window(-.638,-.02,.41,.226,.324)
    lights(k,.797,.436,[-.588,-.16,.493])
    lights(k,.829,.392,[-.269,.202,.558],0)
    _side(k,-.836,.357,.364,.302,.362)
    for x in (.097,.795):
        k.box((x,-.557,.439),(.073,.077,.829),'oak')
        k.beam((x,-.557,.63),(x,-.743,.892),.041,.058,'cut')
    k.box((.445,-.569,.836),(.841,.071,.074),'cut')
    net(k,.444,-.596,.863,.697,.614)
    for x in (-.818,.052):
        k.beam((x,-.554,.035),(x,-.514,.929),.052,.061,'oak')
        k.beam((x,-.535,.648),(x,.015,1.039),.054,.043,'cut')
    k.box((-.379,-.519,.903),(.953,.062,.071),'tar')
    canopy(k,-.399,-.261,1.115,1.007,.653,.173,'turquoise','linen',widths=4)
    # A brass rail above the counter, kept clear of the doorway.
    k.box((-.597,-.71,.75),(.581,.045,.04),'bronze')
    for x in (-.842,-.367):
        k.beam((x,-.714,.745),(x,-.523,.921),.021,.027,'tar')
    for i in range(5):
        fish(k,-.807+.107*i,-.717,.742,.514+.094*(i%3))
    k.crate(-.627,-.66,.035,.488,.386,.25)
    k.box((-.626,-.67,.295),(.546,.417,.049),'cut')
    barrel(k,.758,-.764,.155,.036)
    basket(k,.352,-.784,.038,.148,'turf')
    banner(k,.651,-.537,1.053,.243,.347)
    k.box((-.586,.364,1.142),(.437,.612,.142),'chalk')
    for y,flower in [(.196,'rose'),(.475,'blossom')]:
        k.shrub(-.571,y,1.201,.196,flower)


def dovecote(k):
    # Pairs of nesting holes and landing rails. From the lane it reads
    # as a high tiled family house, rather than a freestanding tower.
    _block(k,-.391,.146,.032,.897,1.266,1.797)
    k.box((.079,.36,.598),(.104,.839,1.13),'brick')
    _hip(k,-.391,.146,1.793,1.088,1.453,.397,'y')
    vaulted(k,.462,.376,.729,.874,1.167,.321)
    k.door(.319,-.069,.048,.378,.73)
    fan(k,.319,-.078,.798,.186,.152)
    terrace(k,[.061,.799],-.577,-.055,1.108)
    k.window(-.39,-.497,.374,.334,.396,'oxblood')
    fan(k,-.39,-.513,.781,.169,.137)
    k.box((-.391,.146,1.045),(.951,1.329,.081),'brick')
    k.box((-.391,.146,1.1),(.976,1.345,.043),'chalk')
    for side,wall,spots in [(False,-.487,[-.662,-.398,-.134]),
                            (True,-.839,[-.306,.004,.308,.596])]:
        angle = pi if side else -pi/2
        for z in (1.168,1.387):
            for t in spots:
                x,y = (wall-.016,t) if side else (t,wall-.016)
                _reveal(k,x,y,z,angle,.087,.201,'brick')
                k.box((x+.051*cos(angle),y+.051*sin(angle),z-.021),
                      (.135,.238,.046) if side else (.236,.134,.046),'oak')
    for x,z,s in [(-.645,1.168,1),(-.154,1.387,-1)]:
        k.dome((x,-.579,z),.062,.076,7,'porcelain',3)
        k.drum((x+.042*s,-.589,z+.03),.034,.031,.062,7,'porcelain')
        k.dome((x+.042*s,-.589,z+.092),.031,.026,7,'porcelain',2)
        k.beam((x+.057*s,-.606,z+.087),(x+.094*s,-.636,z+.082),.023,.016,'gold')
        k.sheet([(x,-.612,z+.039),(x-.124*s,-.603,z+.018),
                 (x-.101*s,-.561,z+.054),(x,-.556,z+.051)],'smoke')
    lights(k,.78,.429,[-.555,-.15])
    lights(k,.78,1.183,[-.389])
    lights(k,.814,.437,[.534])
    lights(k,.827,.469,[.138,.578],0)
    _side(k,-.843,-.071,.418)
    _side(k,-.843,.424,.418)
    bolt(k,.486,-.629,1.347,.338,.429,'team')
    k.box((.422,-.424,1.212),(.592,.148,.209),'porphyry')
    for i in range(3):
        vine(k,.186+i*.237,-.403,1.332,.163)
    _olive(k,-.717,-.741,.174)
    basket(k,-.236,-.697,.042,.176,'straw')
    k.pot(.724,-.799,.039,.118,.267,'turquoise')
    mosaic(k,.346,-.581,.048,.228,petals=8)


def drapers(k):
    # Two adjoining barrel roofs at different levels. The timber display
    # hangs outside the loggia so the rolls of wool can stay in the dry.
    vaulted(k,.326,.326,.983,.962,1.694,.531,True)
    vaulted(k,-.504,.186,.659,1.122,1.388,.371)
    k.door(-.273,-.381,.048,.323,.73)
    fan(k,-.273,-.399,.787,.161,.108)
    k.window(-.667,-.383,.372,.177,.292)
    k.window(-.505,-.383,1.027,.322,.177)
    k.window(.293,-.167,.392,.338,.337)
    k.window(.413,-.171,1.163,.359,.253,'oxblood')
    lights(k,.809,.493,[.073,.569])
    lights(k,.809,1.091,[.361])
    lights(k,.75,.556,[-.482])
    for z in (.403,1.09):
        lights(k,.819,z,[.081,.55],0)
    _side(k,-.838,-.104,.441)
    _side(k,-.838,.421,.618)
    terrace(k,[.008,.793],-.664,-.145,.946)
    _walk(k,[.008,.399,.793],-.661,.944,1.369,1.59,.044,.093,True)
    for x in (.008,.793):
        k.box((x,-.389,1.585),(.083,.572,.122),'brick')
    _hip(k,.394,-.39,1.621,1.001,.786,.2)
    k.box((.212,-.711,1.1),(1.374,.089,.06),'gold')
    k.beam((-.408,-.704,1.093),(-.408,-.361,1.156),.047,.056,'oak')
    for x,w,h,m in [(-.035,.301,.481,'team'),(.291,.241,.394,'linen'),(.596,.287,.557,'purple')]:
        bolt(k,x,-.773,1.13,w,h,m)
    bale(k,-.682,-.624,.043,.354,.289,.21)
    bale(k,-.659,-.614,.252,.286,.247,.161,'madder')
    k.crate(.539,-.668,.038,.473,.387,.249)
    for i,mat in enumerate(('honey','purple','smalt','wine','linen')):
        x = .407+.125*(i%3)+.043*(i//3)
        z = .347+.104*(i//3)
        k.beam((x,-.889,z),(x,-.48,z),.117,.116,mat,True)
        k.beam((x,-.762,z),(x,-.735,z),.122,.123,'gold',True)


def water_garden(k):
    # The tall corner room opens onto a flat rooftop trellis. A tiled apse
    # and the little fountain below share a polygonal, not a square, plan.
    _block(k,-.043,.414,.032,1.593,.742,1.591)
    _block(k,.489,-.219,.032,.653,.569,1.591,'plaster')
    k.door(-.055,.027,.048,.366,.746)
    fan(k,-.055,.011,.816,.183,.174)
    k.window(-.223,.032,1.173,.324,.229)
    k.window(.512,-.516,.957,.324,.267,'oxblood')
    fan(k,.512,-.523,1.242,.163,.124)
    lights(k,.787,.467,[-.572,-.117,.452])
    lights(k,.787,1.041,[-.524,.208,.553])
    lights(k,.819,.469,[-.213],0)
    lights(k,.755,1.015,[.394],0)
    _side(k,-.842,.426,.841)
    x,y = -.587,-.163
    courses(k,roundel(x,y,8),[(.031,.343,None),(.167,.341,'chalk'),
            (.187,.307,'sill'),(.787,.313,'snow'),(.843,.329,'brick'),
            (.91,.344,'lime'),(.953,.383,'oxblood'),(1.225,.085,'terra')],top=True)
    for i in [-2,-1,0,1]:
        a = -pi/2+i*pi/4
        _reveal(k,x+.308*cos(a),y+.308*sin(a),.349,a,.105,.318,'brick')
    for a,b,_ in roundel(x,y,8)(.384,.962):
        k.beam((x,y,1.253),(a,b,.961),.032,.038,'clay')
    taper(k,-.045,.416,1.581,1.73,.863,.066,'chalk',-.011,.071)
    _walk(k,[-.729,-.212,.338],.098,1.643,1.918,2.147,.047,.111,True)
    for u in [-.729,-.212,.338]:
        k.box((u,.693,1.919),(.091,.097,.555),'brick')
        k.box((u,.389,2.163),(.071,.795,.072),'tar')
    k.box((-.198,.687,2.154),(1.206,.118,.072),'oak')
    for i in range(8):
        k.box((-.777+.169*i,.376,2.217),(.084,.883,.055),'clay')
    k.box((-.202,.052,1.738),(1.243,.107,.172),'snow')
    k.box((-.202,.045,1.839),(1.261,.131,.047),'porphyry')
    bolt(k,-.519,-.037,1.875,.361,.452,'team')
    k.box((.471,-.459,1.664),(.664,.084,.165),'porphyry')
    k.box((.48,-.365,1.653),(.599,.151,.144),'chalk')
    k.box((.767,.117,1.664),(.091,1.177,.165),'chalk')
    for i in range(3):
        k.shrub(.232+i*.216,-.373,1.721,.201,'rose')
    mosaic(k,-.114,-.459,.047,.247,petals=8)
    _olive(k,-.664,-.737,.167)
    x,y = .504,-.728
    courses(k,roundel(x,y,12),[(.034,.202,None),(.211,.234,'chalk'),
            (.248,.251,'gold'),(.251,.211,'snow'),(.21,.201,'pool')],top=True)
    k.drum((x,y,.188),.068,.045,.329,8,'porphyry')
    k.drum((x,y,.492),.053,.142,.086,10,'chalk')
    k.drum((x,y,.575),.127,.126,.011,10,'pool')
    k.dome((x,y,.584),.059,.067,8,'gold',2)


def build(k, variant):
    {'tier1b':oil_seller, 'tier1c':linen_yard, 'tier1d':wheelwright,
     'v4':fishmonger, 'tier3b':dovecote, 'tier3c':drapers, 'tier3d':water_garden}[variant](k)
