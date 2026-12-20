"""The bell is a wayfinding mark. Keep the springing line of every bay and
vary the inhabited space above it rather than scaling the masonry."""
from math import sin, cos, pi
from random import Random
from ford_elm_grove import spray, bouquet
from ford_granary_goods import lathe
from ford_spur_wood import roof


def flowers(k, w, z, seed, colour):
    rng = Random(seed)
    start = len(k.verts)
    for i in range(w * 4):
        x = (i + .5) * .25 - w * .5
        y = -.66 + .094 * sin(i * 1.54)
        bouquet(k, rng, (x, y, z + .236), rng.uniform(.116, .188),
                colour if i % 4 < 2 else 'turf')
        if i % 3 == 0:
            spray(k, rng, (x, -.856, z + .187), .123, .244, 'leaf', 'turf')
        if i % 5 == 2:
            spray(k, rng, (x, -.41, z + .33), .17, .28, 'leaf', 'blossom')
    k.verts[start:] = [(x * (w - .33) / w, y * .89, h) for x,y,h in k.verts[start:]]


def lintel(k, w, z):
    # The new piece bears on the same string course as the old one.
    k.box((0, 0, z-.061), (w, 1.876, .135), 'chalk')
    k.box((0, 0, z+.028), (w, 1.971, .057), 'cut')
    for side in (-1, 1):
        k.box((0, .921*side, z-.169), (w, .092, .076), 'oak')
        k.box((0, .875*side, z+.129), (w, .153, .158), 'lime')
        k.box((0, .88*side, z+.221), (w, .197, .05), 'chalk')


def arbor(k, w, z):
    lintel(k, w, z)
    rng = Random(656+w)
    for y in (.073, .823):
        k.box((0, y, z+.682), (w, .073, .086), 'cut')
        for x in (-w*.5+.092, w*.5-.092):
            k.box((x, y, z+.363), (.077, .079, .667), 'oak')
            k.beam((x, y, z+.393), (x*.53, y, z+.653), .055, .047, 'cut')
    for i in range(w*3):
        x = (i+.5)/3.-.5*w
        k.box((x, .417, z+.741), (.055, 1.085, .063), 'oak')
    # Leave the broken sunlit battens exposed at one end.
    for i in range(w*6):
        x = (i+.5)/6.-.5*w
        h = .845+.056*sin(i*1.56)
        if i < w*4:
            for y in (.122,.465,.673):
                spray(k, rng, (x*.77,y,z+h), .154, .142, 'leaf',
                      'blossom' if i % 4 == 1 else 'turf')
            if i % 3 == 0:
                spray(k,rng,(x*.77,.04,z+h-.17),.11,.245,'leaf','herb')
    k.box((0, -.585, z+.137), (w, .503, .148), 'loam')
    flowers(k, w, z, 882+w, 'sage')


def linen(k, w, z):
    lintel(k, w, z)
    # A dyer's awning pulled taut over two poles. The long edge slackens
    # between the pins and the short valance casts a narrow scalloped shadow.
    for x in (-.834, .834):
        k.beam((x,.685,z+.04), (x,.685,z+1.04), .06,.067,'oak')
        k.beam((x,-.404,z+.08), (x,-.404,z+.762), .054,.059,'oak')
        k.beam((x,.67,z+1.001), (x,-.437,z+.725), .053,.06,'cut')
    for y,h in ((.685,1.),(-.424,.733)):
        k.box((0,y,z+h),(1.816,.059,.046),'cut')
    for i in range(7):
        mat = 'linen' if i % 2 else 'jade'
        def point(u,v):
            x = (i+u-3.5)*.254
            return x, .72-1.21*v, z+1.053-.298*v-.069*sin(v*pi)+.031*sin(u*pi)
        for u in (0.,.5):
            for v in (0.,.5):
                corners = [point(u,v),point(u,v+.5),point(u+.5,v+.5),point(u+.5,v)]
                k.panel(corners,mat)
                k.panel([(x,y,h-.012) for x,y,h in corners[::-1]],'reed')
            lip=[point(u,1.),point(u+.5,1.)]
            k.panel([(x,y,z+.625-.059*sin((x+.889)*pi/.254)**2) for x,y,_ in lip]+lip[::-1],mat)
    k.box((0,-.593,z+.14),(w,.542,.14),'loam')
    flowers(k,w,z,777,'herb')


def belfry(k, w, z):
    lintel(k,w,z)
    # Turned bronze hung in an open frame with a shadowed interior, flared
    # skirt and visible clapper. Mouth pushed forward for the RTS camera.
    half = min(1.124,w*.473)
    r = min(.436,half*.57)
    y = -.274
    floor = z + .478
    for side in (-1,1):
        x=side*(half-.106)
        for d in (-.54,.542):
            k.box((x,d,z+.759),(.129,.145,1.434),'oak')
            k.box((x,d,z+.23),(.198,.223,.371),'lime')
            k.box((x,d,z+.459),(.216,.232,.088),'chalk')
            k.box((x,d,z+1.333),(.181,.185,.143),'gold')
            k.beam((x,d,z+.998),(x*.48,d,z+1.411),.098,.081,'cut')
            k.beam((x,d,z+.839),(x,.13*d,z+1.357),.091,.079,'cut')
        k.box((x,0,z+1.428),(.146,1.574,.169),'oxblood')
        if w > 1:
            k.box((side*(w*.25+half*.5-.07),.849,z+.41),
                  (w*.5-half+.12,.084,.072),'cut')
    k.box((0,y,z+1.405),(2*half-.09,.141,.156),'cut')
    k.beam((0,y,floor+.79),(0,y,z+1.427),.102,.123,'tar')
    lathe(k,0,y,floor,[(.218,r*.19,None),(.011,r*.88,'shade'),(.036,r,'gold'),
          (.098,r*.988,'gold'),(.139,r*.84,'cut'),(.333,r*.7,'gold'),
          (.645,r*.54,'gold'),(.692,r*.584,'honey'),(.761,r*.45,'gold'),
          (.826,.071,'gold')],12)
    lathe(k,0,y,floor, [(-.135,.03,None),(-.066,.075,'cut'),(.045,.039,'tar')],7)
    # The gate's folded verdigris cap is distinct from the hall's slate.
    def tile(u,v):
        return half*v, .906*u, z+2.466-1.383*abs(v)+.437*v*v+.144*u*u
    for side in (-1,1):
        d=.754*side
        k.box((0,d,z+1.461),(half*1.97,.126,.142),'cut')
        k.panel([(-half*.909,d,z+1.51),(half*.909,d,z+1.51),(0,d,z+2.384)][::-side],'plaster')
        for v in [-.66,-.34,0.,.34,.66]:
            k.beam((half*v,d+side*.039,z+1.521),(half*v,d+side*.039,tile(.86,v)[2]-.047),
                   .057,.063,'oak')
        k.box((0,d,z+1.552),(half*1.94,.148,.064),'gold')
        for e in (-1,1):
            k.beam((0,d,z+1.542),(e*half*.56,d,z+1.842),.077,.081,'cut')
        lathe(k,0,side*.805,z+2.51,[(0,.061,None),(.17,.093,'gold'),(.42,.008,'gold')],7)
    roof(k,tile,[-1.,-.6,0.,.6,1.],[-1.,-.68,-.33,0.,.33,.68,1.],.098,trim='gold',material='copper')
    if w>1:
        for side in (-1,1):
            x=side*(w*.25+.292)
            k.box((x,-.641,z+.171),(w*.5-.554,.377,.227),'stone')
            rng=Random(457+side)
            for i in range(w):
                spray(k,rng,(x+(i-(w-1)*.5)*.194,-.65,z+.351),.132,.153,'leaf','herb')


def herbal(k,w,z):
    # A sheltered drying loft with the copper eave swept up at its ends.
    lintel(k,w,z)
    def tile(u,v):
        return .962*u,.395+.521*v,z+1.376-.405*abs(v)+.112*u*u
    roof(k,tile,[-1.,-.46,.13,.61,1.],[-1.,-.48,0.,.48,1.],.075,trim='cut',material='copper')
    for x in (-.834,.834):
        for y in (-.011,.786):
            k.box((x,y,z+.555),(.095,.113,1.018),'cut')
            k.beam((x,y,z+.659),(.57*x,y,z+.997),.068,.072,'oak')
    for y in (.024,.78):
        k.box((0,y,z+.946),(1.883,.096,.116),'oak')
    k.box((0,-.585,z+.137),(w,.503,.148),'loam')
    flowers(k,w,z,215,'turf')
    rng = Random(194)
    for i in range(6):
        x=(i-2.5)*.244
        h=.539+.067*cos(1.2*i)
        k.beam((x,0.,z+h),(x,0.,z+.931),.023,.023,'reed')
        spray(k,rng,(x,0.,z+h),.093,.186,'leaf','sage' if i%3 else 'herb')
    for side in (-1,1):
        for j in range(4):
            spray(k,rng,(side*(.733-.103*j),-.578,z+.437+.081*sin(j)),.152,.246,'leaf','blossom')


def weigh(k,w,z):
    from ford_granary_goods import barrel,sack
    from ford_river_kit import rope
    lintel(k,w,z)
    # A low lean-to at the rear, and a braced oak derrick. The suspended
    # goods stay behind the parapet; the cart arch below is always open.
    def tile(u,v):
        return .953*u,.527+.375*v,z+.973-.347*abs(v)+.072*u*u
    roof(k,tile,[-1.,-.41,.41,1.],[-1.,0.,1.],.072,trim='cut',material='moss_tile')
    for x in (-.811,.811):
        for y in (.213,.827):
            k.box((x,y,z+.362),(.103,.096,.69),'oak')
    k.box((0,.224,z+.597),(1.77,.122,.134),'cut')
    barrel(k,-.693,-.421,z+.057)
    sack(k,-.302,-.224,z+.057,.165,.467,'linen')
    mast=(.34,-.23)
    k.box((*mast,z+.861),(.156,.164,1.642),'oak')
    for h in (.223,1.267,1.552):
        k.box((*mast,z+h),(.18,.184,.081),'cut')
    k.beam((.343,-.222,z+.42),(-.368,-.538,z+1.445),.12,.112,'cut')
    k.beam((.683,-.08,z+1.402),(-.749,-.678,z+1.504),.137,.137,'oak')
    rope(k,(.34,-.228,z+1.643),(-.665,-.645,z+1.554),.042,'reed',4,.025)
    k.beam((-.635,-.629,z+1.471),(-.635,-.629,z+1.088),.026,.026,'reed')
    for sign in (-1,1):
        k.beam((-.635,-.629,z+1.097),(-.635+.178*sign,-.629,z+.875),.021,.021,'reed')
    k.box((-.635,-.629,z+.789),(.394,.348,.304),'cut')
    for sign in (-1,1):
        k.box((-.635+.131*sign,-.629,z+.789),(.038,.37,.332),'tar')
    lathe(k,.34,-.23,z+1.654,[(0,.101,None),(.109,.103,'gold'),(.233,.016,'gold')],6)


def herbseller(k):
    from ford_shopfront import awning
    rng=Random(1342)
    awning(k,['sage','sage','linen','sage','sage'],-.072)
    # The asymmetrical corner is laced up over the taller glazed pot.
    for i in range(3):
        x=.393*(i-1)
        y=-.732+.063*sin(i*1.9)
        h=(.338,.217,.264)[i]
        lathe(k,x,y,.538,[(0,.125,None),(.69*h,.162,('jade','clay','oxblood')[i]),
              (.839*h,.135,'cut'),(h,.155,'honey')],7)
        for n in range(3):
            spray(k,rng,(x+.082*(n-1),y+.008,.545+h+.074*sin(n)),.114,.207,'leaf',
                  ['herb','sage','blossom'][i])
    k.box((0,-.24,.902),(1.078,.318,.052),'cut')
    for i in range(4):
        lathe(k,-.378+.252*i,-.285,.927,[(0,.071,None),(.128,.094,'jade' if i%2 else 'honey'),
              (.162,.056,'cut'),(.21,.055,'linen')],5)
    k.box((0,-.871,.322),(.984,.081,.313),'jade')
    for i in (-1,0,1):
        x=.303*i
        k.panel([(x,-.92,.209),(x+.098,-.92,.317),
                 (x,-.92,.435),(x-.098,-.92,.317)],'linen')
