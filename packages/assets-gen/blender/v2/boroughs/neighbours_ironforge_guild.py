"""Behind the smiths' lane: domestic trades, their yards and upstairs lodgings."""
from math import cos, pi, sin, tau

from furnace_yards_iron import course, jambs
from guild_bench import bench, dividers, mallet, pin
from ironforge_guild_works import entry, flue, hood, lamp, pennant
from ironforge_lane_frames import bay, fold, lean, room, shutters
from siege_fittings import axle, stack, wheel
from smith_tools import turn as vessel
from smith_tools import wheel as spare


def cask(k, x, y, z, r):
    """Tapered heads, three driven hoops and a bung next to the edge."""
    profile = ((0., .81, 'oak'), (.18, .87, 'oak'), (.36, .926, 'iron'),
               (1.13, 1., 'cut'), (1.29, 1., 'iron'), (2.05, .926, 'oak'),
               (2.22, .87, 'iron'), (2.38, .81, 'cut'), (2.38, .71, 'cut'),
               (2.29, .71, 'tar'), (2.29, .687, 'oak'))
    vessel(k, x, y, [(z+r*h, r*a, mat) for h, a, mat in profile], 10)
    k.drum((x-.29*r, y+.31*r, z+2.282*r), .16*r, .13*r, .072*r, 6, 'cut')


def cooper(k):
    """Overlapping shakes over a timber cottage. The hooping yard is open to the sky."""
    room(k, -.288, .157, 1.006, 1.203, .899, 'plaster', sill=.216)
    hood(k, -.299, .149, .903, 1.26, 1.499, .546, True, patched=True)
    entry(k, -.203, -.499, .37, .635)
    lamp(k, -.49, -.575, .794)
    bay(k, -.796, .211, .366, .481, .265, angle=-pi/2, depth=.124)
    shutters(k, -.299, .779, .316, .437, .351, pi)
    shutters(k, .222, -.072, .358, .317, .305, pi/2)
    # A stave rack against the east wall. The unused iron hoops hang from a peg.
    lean(k, .569, .093, .813, .719, .714, .964)
    for x in (.283, .851):
        k.box((x, .733, .469), (.079, .089, .899), 'tar')
    k.box((.563, .732, .393), (.548, .067, .718), 'oak')
    for i in range(6):
        x = .339+.088*i
        k.beam((x, .314, .041), (x+.031, .619, .702+.081*sin(i*2.)),
               .074, .051, 'oak' if i%3 else 'cut', True)
    k.box((.555, .397, .333), (.606, .058, .063), 'tar')
    pin(k, .559, .044, .653, .033, .283, 'oak')
    for r, y in ((.209, .046), (.171, -.024)):
        def ring(a, d):
            return [(.559+a*cos(i*tau/12), y+d, .659-r+a*sin(i*tau/12)) for i in range(12)]
        rows = [ring(a, d) for a, d in ((r, .019), (r, -.019), (r-.025, -.019), (r-.025, .019))]
        for j in range(4):
            k.join(rows[j-1], rows[j], 'iron')
    cask(k, .625, -.408, .03, .262)
    cask(k, .236, -.658, .032, .161)
    h = bench(k, -.687, -.689, .414, .23, .279, tool=False)
    mallet(k, -.678, -.689, h)
    pennant(k, .111, -.606, .854, .208, .325)


def linen(k):
    """The line droops out from a lintel to a forked post; wet hems catch the wind."""
    def line(t):
        return -.851+.827*t, -.72+.518*t, .932+.061*t-.318*t*(1-t)
    for j in range(8):
        k.beam(line(j/8), line((j+1)/8), .019, .02, 'reed')
    k.beam((-.796, -.691, .024), (-.859, -.724, 1.014), .051, .059, 'oak')
    k.beam((-.843, -.71, .789), (-.793, -.735, .961), .041, .035, 'cut')
    k.beam((-.041, .018, .986), (-.024, -.253, .998), .063, .059, 'tar')
    for i, (a, b, height, colour) in enumerate((
            (.078, .291, .351, 'madder'), (.339, .646, .484, 'linen'), (.684, .889, .295, 'indigo'))):
        def point(u, v):
            x, y, z = line(a+(b-a)*u)
            fold = sin(tau*(u-.127*i))
            return (x+v*(.094+.028*fold), y-v*(.116-.037*fold), z-v*(height+.027*fold))
        for j in range(6):
            u, v = j/6, (j+1)/6
            for s, t, mat in ((0., .842, colour), (.842, .919, 'honey'), (.919, 1., colour)):
                k.sheet([point(u,s), point(u,t), point(v,t), point(v,s)], mat)
        for t in (a+.035, b-.035):
            k.box(line(t), (.019, .041, .061), 'cut')


def laundry(k):
    """Broad eaves shelter the boiler. Washboard and linen dry out in the sun."""
    room(k, -.018, .344, 1.443, .872, .943, sill=.309, cut=.156)
    fold(k, -.02, .33, .979, 1.815, 1.209, .364, 'slate', peak=-.062, shoulder=.802)
    flue(k, .538, .453, .86, 1.566, .216)
    entry(k, .217, -.149, .359, .652)
    bay(k, -.405, -.108, .413, .367, .292, depth=.126)
    shutters(k, -.764, .351, .405, .304, .29, -pi/2)
    shutters(k, .031, .799, .387, .558, .298, pi)
    bay(k, .719, .301, .434, .32, .252, angle=pi/2)
    linen(k)
    vessel(k, -.326, -.614, [
        (.024,.219,'oak'), (.093,.225,'oak'), (.134,.233,'iron'), (.303,.25,'cut'),
        (.347,.255,'iron'), (.351,.223,'cut'), (.297,.221,'shade'), (.297,.217,'turquoise')], 10)
    for i in range(5):
        k.drum((-.331+.108*cos(i), -.603+.099*sin(i), .292), .064, .042, .029, 6, 'porcelain')
    for s in (-1,1):
        x = .671+s*.139
        k.beam((x-.065,-.723,.026), (x,-.177,.702), .044, .047, 'tar')
    for i in range(10):
        k.box((.613+.006*i,-.68+.051*i,.081+.063*i), (.271,.061,.056),
              'oak' if i%3==0 else 'cut')
    k.pot(.746, -.696, .033, .133, .208, 'celadon')
    pennant(k, .597, -.238, .917, .203, .278)


def bakehouse(k):
    """Round oven beside the bakery. A peel goes into the mouth, loaves out to the awning."""
    room(k, -.274, .298, 1.018, .964, .867, 'brick', sill=.297)
    fold(k, -.248, .274, .886, 1.332, 1.256, .471, peak=.148, shoulder=.391)
    entry(k, -.119, -.242, .36, .605)
    bay(k, -.802, .313, .393, .396, .261, angle=-pi/2, depth=.099)
    shutters(k, -.303, .794, .385, .471, .288, pi)
    shutters(k, -.558, -.206, .412, .253, .297, 0.)
    # Brick haunches carry the stack at the back of the dome.
    x = .501
    course(k, x, .089, .024, .646, 1.156, .624, 'stone', chip=.112)
    course(k, x, .191, .567, .579, .809, .401, 'brick', chip=.168)
    course(k, x, .194, .918, .604, .85, .086, 'sill', chip=.149)
    flue(k, x, .073, .895, 1.497, .273)
    k.drum((x,-.293,.073), .398,.382,.373, 12,'brick')
    k.drum((x,-.293,.417), .398,.415,.077, 12,'chalk')
    k.dome((x,-.293,.493), .393,.46, 12,'terra')
    k.drum((x,-.293,.542), .396,.387,.045, 12,'iron')
    k.box((x,-.659,.588), (.338,.105,.213),'shade')
    pin(k, x,-.655,.642,.151,.11,'shade',12)
    jambs(k,x,-.593,.624,.154,.167,.063,.139,9)
    for s in (-1, 1):
        course(k,x+s*.185,-.67,.449,.089,.174,.183,'quarry',.006)
    course(k,x,-.726,.389,.511,.217,.088,'sill')
    for i in range(4):
        u = x-.109+i*.069
        k.drum((u,-.721,.478),.056,0.,.112+.051*sin(i),5,'spice')
        k.drum((u,-.753,.478),.039,0.,.081+.038*sin(i),5,'amber')
    k.drum((.459,-.755,.482), .111,.11,.031,9,'cut')
    k.beam((.453,-.764,.499),(.149,-.884,.047),.038,.057,'oak')
    for v in (-.07,.512):
        k.box((.793,v,.529),(.094,.086,.861),'brick')
        k.box((.796,v,.666),(.112,.11,.057),'iron')
    for z in (.452,.735):
        k.box((.797,.231,z),(.062,.623,.037),'iron')
    for u in (-.843,-.324):
        k.beam((u,-.174,.641),(u,-.738,.798),.043,.045,'tar')
        k.beam((u,-.149,.946),(u,-.738,.798),.037,.046,'cut')
    k.cloth((-.581,-.439,.963),.624,.603,.14,.048,'honey','linen')
    h = bench(k,-.611,-.584,.579,.376,.326,tool=False)
    for i in range(5):
        u,v = -.773+.183*(i%3)+.087*(i//3),-.668+.173*(i//3)
        k.dome((u,v,h), .09,.093,8,'straw',3)
        k.box((u,v,h+.078),(.026,.112,.024),'cut')
    pennant(k,-.805,-.767,.796,.176,.267)


def wheelwright(k):
    """An upturned spare against the jetty; the cart rests on a trestle in the long yard."""
    room(k, -.336,.177,.879,1.097,.816,'brick')
    room(k, -.317,.128,.979,1.237,1.286,floor=.786,sill=.813)
    hood(k, -.311,.139,1.311,1.211,1.551,.556,True,'slate',-.044)
    entry(k,-.258,-.429,.388,.656)
    bay(k,-.305,-.509,.889,.469,.259,depth=.141)
    shutters(k,-.827,.134,.902,.504,.226,-pi/2)
    shutters(k,-.32,.767,.887,.417,.23,pi)
    lamp(k,.024,-.562,.829)
    for x in (-.658,.037):
        k.beam((x,-.351,.454),(x,-.519,.818),.068,.072,'oak')
    for y in (.001,.693):
        k.beam((-.812,y,.296),(-.812,y,.809),.085,.077,'oak')
    lean(k,.535,-.113,.814,.826,.901,1.195,mat='coal')
    for x in (.208,.873):
        k.box((x,.709,.571),(.088,.086,1.109),'tar')
    stack(k,.546,.381,.593)
    spare(k,-.702,-.595,.272,.245)
    # The shafts go under the shed and the tailboard faces south. One wheel
    # has its tyre and axle pin; a bare wooden rim still awaits its iron band.
    axle(k,.527,-.481,.301,.829,.056)
    for s in (-1,1):
        wheel(k,.527+s*.306,-.481,.301,.268,tyre='iron' if s==1 else 'cut')
        u = .527+s*.173
        k.beam((u,-.792,.289),(u,.154,.532),.067,.073,'tar')
        k.beam((u,-.737,.346),(u,-.276,.465),.047,.114,'oak')
        k.beam((u,-.764,.459),(u,-.238,.594),.063,.065,'cut')
        for v,z in ((-.731,.349),(-.285,.46)):
            k.beam((u,v,z-.053),(u,v-.041,z+.137),.038,.055,'iron')
        k.beam((u,-.188,.028),(u,-.132,.454),.067,.067,'oak')
    for i in range(5):
        k.box((.527,-.711+.091*i,.352+.023*i),(.319,.091,.039),'cut')
    k.box((.527,-.758,.399),(.333,.058,.168),'oak')
    pennant(k,-.635,-.605,1.246,.206,.337)


def dial(k,x,y,z):
    """A sample dial hanging outside for adjustment; the hands stand clear of the markers."""
    for v,r,d,m in ((.041,.317,.126,'iron'),(-.023,.291,.038,'gold'),
                    (-.043,.258,.024,'tar'),(-.056,.238,.018,'linen')):
        pin(k,x,y+v,z,r,d,m,20)
    def at(a,r,v):
        return x+r*sin(a), y-v, z+r*cos(a)
    for i in range(12):
        angle = i*tau/12
        k.beam(at(angle,.164 if i%3==0 else .19,.071),at(angle,.223,.071),.026,.027,'tar')
    for a,r,v in ((-.93,.128,.086),(1.08,.192,.107)):
        k.beam(at(a,-.04,v),at(a,r,v),.036,.036,'iron')
    pin(k,x,y-.124,z,.041,.044,'gold')


def clockmaker(k):
    """A narrow gabled house with a dial in lieu of the central oriel."""
    room(k,-.29,.113,.913,1.198,.839,'brick',sill=.301)
    room(k,-.281,.074,1.097,1.404,1.548,floor=.816,sill=.835)
    hood(k,-.278,.06,1.57,1.357,1.678,.591,True,'coal',-.027,'plaster')
    entry(k,-.232,-.542,.398,.657)
    for u in (-.646,.068):
        k.beam((u,-.493,.398),(u,-.699,.844),.074,.083,'oak')
        k.beam((u,-.672,.836),(u,-.682,1.493),.053,.052,'cut')
    dial(k,-.265,-.734,1.204)
    bay(k,-.838,-.197,1.007,.442,.339,angle=-pi/2,depth=.091)
    shutters(k,-.841,.397,.969,.318,.359,-pi/2)
    shutters(k,-.281,.804,.998,.522,.333,pi)
    lamp(k,-.557,-.694,.809)
    # A pitched aisle at the side. A tiny brass bell is ready to fit to its yoke.
    room(k,.508,.348,.597,.862,1.073,'oak',sill=.257)
    shutters(k,.84,.298,.471,.392,.32,pi/2)
    shutters(k,.519,.812,.433,.287,.32,pi)
    fold(k,.513,.331,1.094,.831,1.139,.269,'slate',cross=True,peak=.013)
    lean(k,.504,-.606,-.02,.809,.916,1.028,mat='copper')
    dividers(k,.359,-.647,.948,.298)
    h = bench(k,.514,-.567,.594,.304,.327,tool=False)
    vessel(k,.633,-.56,[(h,.119,'gold'),(h+.037,.129,'bronze'),(h+.09,.091,'gold'),
                        (h+.195,.072,'bronze'),(h+.242,.044,'gold')],10)
    k.box((.631,-.559,h+.265),(.038,.051,.061),'iron')
    mallet(k,.369,-.58,h)
    pennant(k,.088,-.745,1.484,.202,.342)


def lantern(k):
    """A full-size octagonal display window. Each light has a central jewel set in lead."""
    x,y = .448,-.39
    def pt(i,r,h):
        a = (i+.5)*tau/8
        return x+r*cos(a), y+r*sin(a), h
    def ring(r,h):
        return [pt(i,r,h) for i in range(8)]
    profile = [(.433,.025,'stone'),(.396,.683,'stone'),(.431,.702,'quarry'),
               (.431,.762,'sill'),(.411,.831,'oak'),(.479,.949,'tar'),
               (.478,1.016,'oak'),(.473,1.529,'shade'),(.491,1.606,'tar'),
               (.551,1.624,'iron'),(.476,1.715,'copper'),(.127,2.037,'copper'),
               (.128,2.087,'iron')]
    for (a,z,_),(b,w,m) in zip(profile,profile[1:]):
        k.join(ring(a,z),ring(b,w),m)
    k.panel(ring(.128,2.087),'gold')
    k.drum((x,y,2.087),.077,.031,.116,8,'gold')
    for i in range(8):
        k.beam(pt(i,.412,.653),pt(i,.488,.952),.047,.056,'oak')
        k.beam(pt(i,.477,.973),pt(i,.477,1.587),.046,.053,'cut')
        k.beam(pt(i,.551,1.624),pt(i,.476,1.715),.037,.042,'iron')
        k.beam(pt(i,.476,1.715),pt(i,.127,2.037),.033,.041,'iron')
        if i in (1,2):
            continue
        frame = [pt(i,.49,1.013),pt(i+1,.49,1.013),pt(i+1,.49,1.537),pt(i,.49,1.537)]
        mid = [tuple((a+b)*.5 for a,b in zip(frame[j-1],frame[j])) for j in range(4)]
        for j in range(4):
            k.panel([mid[j],frame[j],mid[(j+1)%4]],'smoke' if j%2 else 'turquoise')
            k.beam(mid[j],mid[(j+1)%4],.02,.029,'iron')
        k.panel(mid,'amber' if i%2 else 'gold')
    for i in (4,5,6):
        p = pt(i,.398,.287)
        q = pt(i+1,.398,.287)
        k.beam(p,q,.047,.053,'sill')
        for t in (.29,.52,.75):
            u,v,h = [(1-t)*a+t*b for a,b in zip(p,q)]
            k.beam((u,v,h),(u,v,.53),.043,.063,'shade')


def glazier(k):
    """The jewelled lantern turns a corner; panes await cutting on the west bench."""
    room(k,-.009,.332,1.503,.883,1.431,'plaster',sill=.654)
    fold(k,-.006,.325,1.455,1.816,1.196,.469,peak=.135,shoulder=.713)
    flue(k,-.594,.362,1.379,2.209,.239)
    lantern(k)
    entry(k,-.228,-.172,.402,.648)
    bay(k,-.318,-.132,.928,.579,.343,depth=.14)
    shutters(k,-.788,.381,.846,.38,.361,-pi/2)
    shutters(k,.76,.355,.308,.391,.293,pi/2)
    for x in (-.366,.348):
        shutters(k,x,.794,.836,.392,.365,pi)
    lamp(k,-.519,-.267,.834)
    h = bench(k,-.684,-.539,.466,.427,.316,tool=False)
    # Slotted supports hold the coloured sheets upright, sorted by height.
    for u in (-.845,-.531):
        k.box((u,-.457,h+.209),(.035,.206,.428),'tar')
    for j,mat in enumerate(('mist','smoke','turquoise','amber')):
        k.box((-.692,-.566+j*.061,h+.114+j*.044),(.303,.047,.228+j*.088),mat)
    k.box((-.692,-.586,h+.105),(.393,.052,.052),'oak')
    k.beam((-.826,-.671,h+.028),(-.572,-.638,h+.021),.043,.046,'iron')
    k.box((-.76,-.667,h+.031),(.127,.061,.066),'cut')
    pennant(k,.448,-.903,.939,.225,.392)


def brewhouse(k):
    """Twin steep roofs above the taproom, a copper mash tun out by the street."""
    room(k,-.006,.245,1.515,1.027,.892,'brick',sill=.264)
    room(k,.001,.213,1.579,1.181,1.482,floor=.848,sill=.876,cut=.116)
    hood(k,-.399,.124,1.513,.999,1.545,.628,True,'slate',.052)
    hood(k,.462,.212,1.492,.943,1.361,.473,True,'coal',-.033)
    flue(k,.599,.371,1.421,2.242,.193)
    entry(k,.064,-.327,.397,.673)
    shutters(k,-.81,.352,.998,.483,.314,-pi/2)
    bay(k,.81,.051,1.006,.468,.294,angle=pi/2,depth=.114)
    shutters(k,-.357,.82,.384,.427,.344,pi)
    shutters(k,.388,.82,1.031,.416,.311,pi)
    shutters(k,.427,-.402,.992,.351,.301,0.)
    bay(k,-.343,-.407,.993,.473,.298)
    # Cantilevered drying balcony with hops spilling over the front rail.
    for u in (-.656,-.324,.321):
        k.beam((u,-.263,.502),(u,-.737,.874),.057,.079,'oak')
        k.beam((u,-.274,.842),(u,-.806,.842),.074,.097,'tar')
    for i in range(4):
        k.box((-.174,-.443-i*.096,.897),(1.174,.094,.063),'oak' if i%2 else 'cut')
    for u in (-.729,-.477,-.219,.073,.376):
        k.box((u,-.741,1.014),(.046,.049,.271),'tar')
    for z in (.977,1.133):
        k.box((-.176,-.753,z),(1.181,.051,.047),'cut')
        for u in (-.723,.376):
            k.box((u,-.574,z),(.052,.34,.046),'oak')
    for x in (-.514,-.313):
        k.shrub(x,-.759,1.081,.146,'honey')
    cask(k,-.539,-.545,.028,.229)
    cask(k,-.251,-.653,.033,.119)
    lamp(k,.302,-.71,.888)
    x,y = .635,-.551
    vessel(k,x,y,[(.024,.261,'stone'),(.222,.232,'stone'),(.259,.246,'iron'),
                  (.381,.263,'bronze'),(.614,.263,'gold'),(.651,.269,'iron'),
                  (.691,.233,'bronze'),(.817,.091,'bronze'),(.858,.062,'iron')],12)
    k.beam((x,y,.848),(x,-.276,1.041),.084,.084,'bronze',True)
    pin(k,x,-.862,.433,.044,.171,'iron')
    k.box((x,-.895,.492),(.139,.037,.043),'cut')
    k.pot(x,-.894,.028,.091,.184,'clay')
    pennant(k,.021,-.826,1.135,.237,.327)


def build(k, variant):
    {'tier1b': cooper, 'tier1c': laundry, 'tier1d': bakehouse, 'v4': wheelwright,
     'tier3b': clockmaker, 'tier3c': glazier, 'tier3d': brewhouse}[variant](k)
