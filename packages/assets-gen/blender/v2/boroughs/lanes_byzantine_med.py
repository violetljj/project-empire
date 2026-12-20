"""Two more streets on the straits: citrus courtyards and the honey merchants."""
from math import cos, pi, sin

from arid import _fruit
from byzantine_lane import bolt, fan
from byzantine_med import _block, _hip, _side, _turn, _walk
from keep_stone import courses, roundel
from meso_sun_stone import banner, basket
from neighbours_byzantine_med import lights, terrace
from porphyry_courses import crest, mosaic
from porphyry_groves import wood


def orange_tree(k,x,y,h):
    """A crooked standard with bright fruit showing under the tips of the boughs."""
    courses(k,roundel(x,y,9),[(.033,.221,None),(.121,.226,'brick'),
            (.147,.249,'chalk'),(.178,.237,'fossil'),(.178,.184,'lime'),
            (.152,.175,'loam')],top=True)
    wood(k,[(x,y,.138),(x+.041,y-.036,.415*h),(x-.046,y,.703*h),
            (x+.03,y,.892*h)],[.097,.068,.061,.037])
    for i in range(9):
        a = 2.4*i
        span = .197+.046*sin(i*1.74) if i<8 else .021
        u,v = x+span*cos(a),y+span*sin(a)
        z = h*(.67+.035*i)
        r = .184+.028*cos(i*1.6)
        wood(k,[(x-.039,y,.663*h),(x+.57*span*cos(a),y+.58*span*sin(a),z-.078),
                (u,v,z+.046)],[.041,.033,.015],a,5)
        k.drum((u,v,z-.097),.034,r,.131,7,'leaf')
        k.drum((u,v,z+.031),r,r*.739,.119,7,'leaf' if i%2 else 'turf')
        k.drum((u,v,z+.149),r*.741,.041,.078,7,'sage' if i%3 else 'turf')
        for j in (-1,1):
            t = a+.626*j
            _fruit(k,u+.151*cos(t),v+.151*sin(t),z+.016*j,.05,.098,
                   'spice' if j<0 else 'honey')


def fruit_stand(k,x,y):
    k.crate(x,y,.034,.612,.294,.219)
    k.box((x,y,.255),(.667,.342,.045),'cut')
    for u,m in [(x-.147,'spice'),(x+.151,'honey')]:
        basket(k,u,y,.276,.147,m)


def orchard(k):
    # Low flat store beside a high, single-pitch room. Leave the whole
    # south-west corner open to the canopy of the tree.
    _block(k,-.478,.431,.032,.733,.726,.834,'plaster')
    _block(k,.341,.221,.032,.971,1.143,1.046)
    for y in (-.349,.792):
        k.extrude([(-.146,y+.011,1.031),(.831,y+.011,1.031),
                   (.831,y+.011,1.461)],(0,-.048,0),'snow')
    k.box((.794,.216,1.227),(.074,1.132,.447),'brick')
    for i in range(10):
        y = -.443+.141*i
        k.beam((-.249,y,1.025),(.886,y,1.512),.144,.055,'terra')
        k.beam((-.249,y-.066,1.053),(.886,y-.066,1.54),.035,.043,'clay')
    k.box((.878,.192,1.525),(.083,1.455,.085),'oxblood')
    k.door(.097,-.364,.048,.391,.676)
    fan(k,.097,-.379,.741,.191,.121)
    k.window(.595,-.361,.387,.256,.273)
    lights(k,.793,.352,[.091,.569])
    lights(k,.797,.239,[-.51])
    lights(k,.829,.423,[-.106,.281,.601],0)
    _side(k,-.853,.444,.288)
    for x in (-.799,-.216):
        k.box((x,.438,.904),(.085,.751,.16),'chalk')
    k.box((-.503,.079,.901),(.633,.087,.17),'brick')
    k.pot(-.569,.457,.831,.144,.301,'jade')
    k.pot(-.387,.255,.832,.093,.179)
    orange_tree(k,-.555,-.399,1.203)
    fruit_stand(k,.627,-.686)
    banner(k,.587,-.403,1.061,.271,.337)
    basket(k,-.408,-.767,.039,.151,'turf')


def citrus_loggia(k):
    # The open gallery crosses the entire back of the court. Its shallow
    # roof overhangs free posts, not a second storey of opaque masonry.
    _block(k,-.021,.421,.032,1.578,.779,1.018)
    _block(k,.621,-.2,.032,.491,.55,.803,'plaster')
    k.door(.061,.023,.048,.408,.664)
    fan(k,.061,.004,.737,.203,.137)
    k.window(.605,-.489,.261,.244,.238)
    lights(k,.812,.379,[-.531,-.035,.474])
    lights(k,.768,.348,[.358],0)
    _side(k,-.815,.439,.399)
    edges = [-.742,-.254,.249,.716]
    for y in (.092,.739):
        _walk(k,edges,y,1.013,1.428,1.681,.049,.108,True)
        k.box((-.016,y,1.093),(1.51,.083,.161),'chalk')
        k.box((-.016,y,1.202),(1.569,.112,.064),'porphyry')
    for x in edges:
        k.box((x,.412,1.691),(.097,.794,.081),'brick')
    _hip(k,-.016,.409,1.723,1.782,.988,.219)
    bolt(k,.428,.008,1.236,.341,.388,'team')
    orange_tree(k,-.529,-.422,1.496)
    fruit_stand(k,.586,-.727)
    k.box((.631,-.223,.881),(.467,.491,.163),'cut')
    for i in range(3):
        basket(k,.516+.21*(i%2)+.106*(i//2),-.34+.233*(i//2),.961,.106,'spice')
    k.pot(-.292,-.724,.035,.12,.296,'turquoise')


def citrus_court(k):
    # The round summer room rests on the corner of two meeting galleries.
    # Thin marble supports let the sky show through below its tiled cap.
    _block(k,-.055,.467,.032,1.547,.689,1.511)
    _block(k,.474,-.114,.032,.684,.586,1.505,'plaster')
    k.door(-.108,.108,.048,.368,.762)
    fan(k,-.108,.085,.813,.184,.156)
    k.window(-.118,.113,1.073,.278,.228)
    k.window(.457,-.412,.756,.338,.392,'oxblood')
    fan(k,.457,-.421,1.152,.171,.112)
    for z in (.389,.952):
        lights(k,.812,z,[-.563,-.072,.461])
        _side(k,-.835,.449,z,.281,.298)
        lights(k,.818,z,[-.113],0)
    _hip(k,-.336,.451,1.511,1.132,.873,.281)
    x,y = .451,.019
    courses(k,roundel(x,y,12),[(1.466,.401,None),(1.526,.482,'lime'),
            (1.591,.492,'porphyry'),(1.62,.461,'chalk')],bottom=True,top=True)
    for i in range(8):
        a = i*pi/4
        p,q = x+.392*cos(a),y+.392*sin(a)
        k.drum((p,q,1.605),.045,.036,.323,7,'snow')
        k.drum((p,q,1.902),.041,.069,.066,8,'gold')
    courses(k,roundel(x,y,12),[(1.948,.46,None),(1.992,.51,'oxblood'),
            (2.043,.507,'terra'),(2.189,.178,'terra'),(2.208,.109,'clay')],
            bottom=True,top=True)
    for u,v,_ in roundel(x,y,12)(.508,2.039):
        k.beam((x,y,2.259),(u,v,2.039),.028,.037,'clay')
    k.drum((x,y,2.173),.113,.055,.094,10,'gold')
    banner(k,.458,-.467,1.573,.327,.424)
    orange_tree(k,-.566,-.385,1.419)
    fruit_stand(k,.583,-.713)
    mosaic(k,-.081,-.515,.045,.234,petals=8)
    k.pot(-.791,-.729,.041,.109,.273,'jade')


def gable(k,x,y,width,depth,base,rise):
    """True tiled pediment with contrasting bands and a recessed oculus."""
    r = width/2
    front,back = y-depth/2,y+depth/2
    k.extrude([(x-r,back,base-.032),(x+r,back,base-.032),(x,back,base+rise)],
              (0,-depth,0),'snow')
    for s in (-1,1):
        for yp in (front-.076,back+.076):
            k.beam((x,yp,base+rise),(x+s*(r+.06),yp,base-.016),.084,.071,'oxblood')
        for i in range(10):
            d = (depth+.173)/10
            yp = front-.086+(i+.5)*d
            k.beam((x,yp,base+rise),(x+s*(r+.064),yp,base-.023),d+.002,.058,'terra')
            k.beam((x,yp-d*.44,base+rise+.026),(x+s*(r+.068),yp-d*.44,base+.01),
                   .035,.039,'clay')
    k.box((x,y,base+rise+.031),(.087,depth+.26,.079),'oxblood')
    crest(k,x,front-.014,base+rise*.358,min(.12,rise*.286))
    k.box((x,front-.032,base-.023),(width+.149,.114,.074),'brick')
    k.box((x,back+.032,base-.023),(width+.149,.114,.074),'brick')


def hives(k,x,y,n):
    """Coiled straw skeps under a boarded cap; dark slot and landing lip."""
    span = n*.289
    for u in (x-span*.411,x+span*.411):
        k.box((u,y,.123),(.069,.266,.183),'oak')
    k.box((x,y,.215),(span+.076,.348,.063),'cut')
    for i in range(n):
        u = x+(i-(n-1)/2)*.289
        wall = [(.242,.13,None),(.318,.141,'reed')]
        for j in range(4):
            z,r = .36+.054*j,.137-.004*j*j
            wall.extend([(z,r,'straw'),(z+.016,r-.008,'cut')])
        wall.append((.583,.029,'reed'))
        courses(k,roundel(u,y,9),wall,top=True)
        k.box((u,y-.131,.298),(.081,.032,.064),'shade')
        k.box((u,y-.151,.261),(.107,.093,.019),'oak')


def apiary(k):
    _block(k,-.265,.27,.032,1.098,1.054,.984)
    gable(k,-.265,.27,1.098,1.054,.983,.432)
    _block(k,.559,.398,.032,.582,.824,.749,'plaster')
    k.door(-.083,-.269,.048,.413,.609)
    fan(k,-.083,-.281,.668,.209,.146)
    k.window(-.586,-.274,.343,.243,.299)
    _side(k,-.821,.027,.367)
    _side(k,-.821,.482,.351)
    lights(k,.799,.345,[-.519,.018])
    lights(k,.811,.247,[.564])
    lights(k,.854,.24,[.394],0)
    hives(k,.546,-.511,2)
    for x in (.298,.842):
        k.beam((x,-.587,.035),(x,-.587,.764),.053,.053,'oak')
        k.beam((x,-.587,.517),(x,-.294,.819),.049,.043,'cut')
    k.box((.57,-.593,.765),(.681,.074,.068),'tar')
    for i in range(7):
        x = .271+.098*i
        k.beam((x,-.698,.783),(x,.137,.883),.096,.056,'cut' if i%2 else 'reed')
    k.box((.562,.121,.814),(.551,.131,.138),'brick')
    banner(k,.775,-.715,.789,.212,.318)
    k.pot(-.62,-.576,.039,.163,.29,'turquoise')
    k.shrub(-.62,-.576,.307,.286,'rose')
    basket(k,.533,.449,.749,.169,'straw')


def honey_store(k):
    # The higher, crosswise roof is continuous over a long deep shop.
    _block(k,.015,.324,.032,1.579,.952,1.434)
    start = len(k.verts)
    gable(k,0,0,.952,1.579,1.434,.402)
    _turn(k,start,-1,.015,.324)
    _side(k,-.779,.314,.521,.412,.491)
    lights(k,.808,.498,[.059,.586],0)
    lights(k,.802,.711,[-.527,.025,.546])
    k.door(.29,-.165,.048,.406,.746)
    fan(k,.29,-.181,.799,.208,.132)
    k.window(-.411,-.166,.457,.38,.364)
    k.window(.617,-.161,1.018,.229,.185)
    terrace(k,[-.805,.008],-.67,-.134,1.041)
    hives(k,-.409,-.591,3)
    k.box((-.387,-.335,1.146),(.724,.302,.217),'cut')
    for i in range(3):
        k.shrub(-.635+.226*i,-.33,1.224,.162,'herb' if i else 'blossom')
    bolt(k,-.603,-.741,1.297,.302,.429,'team')
    for i in range(3):
        k.pot(.701-.116*(i%2),-.356-i*.194,.039,.106,.273+.071*(i%2),
              'honey' if i%2 else 'jade')


def wax_hall(k):
    # Stepped aisles flank a deep clerestory. A lower covered market
    # opens into the court on both sides of the entrance.
    _block(k,-.047,.214,.032,.764,1.176,1.76)
    gable(k,-.047,.214,.764,1.176,1.754,.394)
    k.door(-.039,-.385,.048,.419,.763)
    fan(k,-.039,-.391,.825,.218,.134)
    k.window(-.038,-.392,1.179,.367,.274,'oxblood')
    fan(k,-.038,-.41,1.462,.187,.117)
    lights(k,.801,.464,[-.055])
    lights(k,.801,1.166,[-.055])
    for s,x in [(-1,-.614),(1,.588)]:
        w = .439 if s<0 else .549
        _block(k,x,.464,.032,w,.609,1.031,'plaster')
        for y in (-.124,.218,.552):
            _side_window = -.434 if s<0 else .34
            first = len(k.verts)
            k.window(0,0,1.373,.168,.155,'oxblood')
            _turn(k,first,s,_side_window,y)
        lights(k,.768,.384,[x])
        low = x+s*w*.375
        _walk(k,[x-.189,x+.189],-.56,.037,.794,.989,.044,.097,True)
        k.box((low,-.161,.974),(.096,.837,.112),'brick')
        a,b = x-s*(w*.5+.09),low+s*.126
        end = x+s*w*.5
        inset = x-s*w*.5
        slope = [(min(end,inset),.761,1.009),(max(end,inset),.761,1.009),
                 (inset,.761,1.269)]
        k.extrude(slope,(0.,-.598,0.),'plaster')
        for i in range(11):
            y = -.611+.138*i
            k.beam((a,y,1.326),(b,y,1.034),.14,.052,'terra')
            k.beam((a,y-.061,1.351),(b,y-.061,1.061),.036,.037,'clay')
        k.box((b,.079,1.021),(.058,1.531,.073),'oxblood')
    _side(k,-.839,.464,.392)
    lights(k,.865,.419,[.456],0)
    hives(k,-.622,-.721,2)
    k.crate(.595,-.662,.034,.525,.351,.236)
    for i in range(3):
        x = .413+.177*i
        k.drum((x,-.695,.267),.069,.09,.111,8,'clay')
        k.dome((x,-.695,.375),.088,.071,8,'honey',2)
    banner(k,.598,-.627,.998,.249,.356)
    mosaic(k,-.042,-.644,.046,.205,petals=8)


def build(k, variant):
    {'tier1e':orchard, 'v5':citrus_loggia, 'tier3e':citrus_court,
     'tier1f':apiary, 'v6':honey_store, 'tier3f':wax_hall}[variant](k)
