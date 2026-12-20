"""House of the Winged Spur. The oath bench follows the curve of the
western apse; horses are received under the lower gallery to the east.
"""
from math import cos, pi, sin

from aegis_dyers_craft import arc_door, window
from ford_dwellings import tiles
from ford_spur_wood import banner, pier
from ford_watch import shield


X, Y = -.469, -.412
SIDES = (-1, 1)


def fan(i, radius, z):
    a = pi*(1.+i/5.)
    return X+radius*cos(a), Y+radius*sin(a), z


def apse(k):
    # Continue the stone courses round the curve. Buttresses are staggered
    # between the lights, not pasted over the middle of a window.
    def course(r, back, low, high, key):
        outline = [fan(i,r,low) for i in range(6)]
        outline += [(X+r,back,low),(X-r,back,low)]
        k.extrude(outline,(0,0,high-low),key)
    course(.872,1.312,.028,.317,'sill')
    course(.792,1.234,.312,1.286,'stone')
    course(.863,1.298,1.216,1.343,'fossil')
    course(.793,1.232,1.343,2.405,'plaster')
    course(.839,1.265,2.264,2.385,'oxblood')
    for i in range(6):
        x,y,_ = fan(i,.877,0)
        u,v,_ = fan(i,.807,0)
        pier(k,x,y,.053,1.17,.225,.135,'quarry',shift=(u-x,v-y))
        pier(k,x,y,.043,.236,.245,.231,'sill')
        k.beam((u,v,1.327),(u,v,2.379),.091,.099,'oxblood')
        k.beam((u,v,1.958),fan(i,.959,2.362),.064,.068,'cut')
    for i in range(5):
        # A stepped, deep reveal; the bright central mullion is a sliver
        # against the dark glass, not a luminous colour on the wall.
        a = pi*(1.+(i+.5)/5.)
        def pt(u,z,d):
            return X+d*cos(a)-u*sin(a),Y+d*sin(a)+u*cos(a),z
        for width,dep,mat in [(.183,.748,'oxblood'),(.145,.784,'shade')]:
            panel = [(-width,1.447),(width,1.447),(width,2.064),
                     (width*.64,2.167),(0.,2.236),(-width*.64,2.167),(-width,2.064)]
            k.extrude([pt(u,z,dep) for u,z in panel],(.047*cos(a),.047*sin(a),0),mat)
        k.beam(pt(0,1.425,.841),pt(0,2.2,.841),.026,.026,'gold')
        k.beam(pt(-.151,1.936,.831),pt(.151,1.936,.831),.034,.035,'oak')
        k.beam(pt(-.198,1.436,.814),pt(.198,1.436,.814),.138,.067,'cut')
        k.beam(pt(0,.533,.759),pt(0,1.028,.759),.087,.087,'shade')
    k.box((X,-1.249,1.385),(.084,.146,.075),'oxblood')
    banner(k,X,-1.312,1.405,.362,.862)
    # The western return is visible all the way down the main street.
    for y in (-.367,.406,1.188):
        k.beam((-1.346,y,.072),(-1.254,y,1.254),.161,.178,'quarry')
        k.box((-1.337,y,.217),(.244,.214,.289),'sill')
        k.box((-1.274,y,1.844),(.095,.108,1.043),'oxblood')
        k.beam((-1.267,y,2.008),(-1.407,y,2.372),.065,.068,'cut')
    for y in (.017,.801):
        window(k,-1.26,y,1.838,.374,.653,'left')
        window(k,-1.261,y,.807,.199,.381,'left')
    # Paired rear lights above the saddle-room, below a split truss.
    for s in SIDES:
        x = X+s*.687
        k.box((x,1.262,1.821),(.112,.084,1.08),'oxblood')
        k.beam((x,1.37,.077),(x,1.255,1.234),.152,.166,'quarry')
        window(k,X+s*.307,1.249,1.826,.458,.659,'back')
        window(k,X+s*.304,1.253,.763,.209,.398,'back')
        k.beam((x,1.274,1.756),(X+s*.364,1.274,2.287),.056,.062,'cut')
    k.box((X,1.283,1.885),(.103,.102,1.113),'oxblood')


def mantle(k):
    # The ridge dissolves into a fan of five concave roof planes. The last
    # fan rib and first longitudinal verge are the same length and height.
    def z(r):
        return 3.081-1.094*r+.412*r*r
    stations = (0.,.336,.696,1.)
    def spoke(i,r):
        return fan(i,.965*r,z(r))
    for i in range(6):
        for a,b in zip(stations,stations[1:]):
            k.beam(spoke(i,a),spoke(i,b),.053,.061,'gold' if i%2 else 'cut')
            if i:
                panel = [spoke(i-1,a),spoke(i-1,b),spoke(i,b)]
                if a:
                    panel.append(spoke(i,a))
                tiles(k,panel,'slate',.062)
        if i:
            k.beam(spoke(i-1,1.),spoke(i,1.),.089,.117,'oxblood')
    def ridge(s,r,t):
        return X+s*.965*r,Y+1.819*t,z(r)+.101*t*t
    for p,q in [(0.,.37),(.37,.71),(.71,1.)]:
        for s in SIDES:
            for a,b in zip(stations,stations[1:]):
                tiles(k,[ridge(s,a,p),ridge(s,b,p),ridge(s,b,q),ridge(s,a,q)],'slate',.061)
            k.beam(ridge(s,1.,p),ridge(s,1.,q),.09,.116,'oxblood')
        k.beam(ridge(1,0.,p),ridge(1,0.,q),.115,.103,'cut')
    for s in SIDES:
        for a,b in zip(stations,stations[1:]):
            k.beam(ridge(s,a,1.),ridge(s,b,1.),.073,.101,'gold')
        frame = [ridge(s,r,1.) for r in stations]+[(X+s*.774,1.407,2.298),(X,1.407,2.298)]
        k.panel(frame[::-s],'oxblood')
        k.beam((X,1.429,2.298),ridge(s,.696,1.),.063,.074,'cut')
        k.beam((X,1.423,2.549),ridge(s,.336,1.),.047,.05,'honey')
    k.box((X,1.334,2.308),(1.599,.205,.122),'oak')
    k.box((X,1.428,2.711),(.092,.082,.873),'cut')


def wings(k):
    # A crest, not a steeple. Each feather is a folded plate with a raised
    # spine, pale on top and dark underneath, readable from either bank.
    k.beam((X,Y,2.928),(X,-.742,3.373),.103,.126,'oxblood')
    for s in SIDES:
        k.beam((X,-.626,3.189),(X+s*.526,-.50,3.367),.077,.091,'gold')
        k.beam((X+s*.43,-.563,3.316),fan(1 if s<0 else 4,.618,2.52),.053,.064,'cut')
        for i in range(3):
            w=.867-.068*i
            h=3.692-.191*i
            # Scalloped trailing edge with a distinct notch between tips.
            blade=[(.122,3.144-i*.057),(.526,h-.279),(w-.112,h-.157),
                   (w,h),(.476,h-.136),(.109,3.293-i*.09)]
            def pt(u,z,d=0.):
                return X+s*u,-.721+.234*u+d,z
            rim = [pt(u,v) for u,v in blade[::s]]
            eye=pt(.428,h-.238,-.073)
            back=[(x,y+.043,z) for x,y,z in rim]
            boss=pt(.428,h-.238,.079)
            for j,b in enumerate(rim):
                a=rim[j-1]
                k.panel([eye,a,b],'honey' if (s==1)==(j in (4,5,0)) else 'gold')
                k.panel([a,back[j-1],back[j],b],'cut')
                k.panel([boss,back[j],back[j-1]],'gold')
    shield(k,X,-.811,3.232,.521,'team')


def gallery(k):
    # No false tunnel: the double doors are set back under the arch.
    k.box((.82,.04,.612),(.998,1.741,1.115),'stone')
    arc_door(k,.806,-.849,.097,.741,1.009)
    for i in range(3):
        k.box((.809,-1.352+i*.198,.063+i*.012),(.89,.195,.076),'quarry' if i else 'sill')
    k.box((.792,.015,1.206),(1.173,2.672,.138),'quarry')
    k.box((.795,.016,1.282),(1.231,2.703,.075),'fossil')
    bays=(-1.175,-.387,.409,1.204)
    for x in (.326,1.272):
        for y in bays:
            if x<1 and y not in (bays[0],bays[-1]):
                continue
            pier(k,x,y,.046,1.152,.217,.151,'quarry')
            k.box((x,y,.184),(.244,.259,.205),'sill')
            k.box((x,y,.765),(.232,.243,.082),'fossil')
            k.box((x,y,1.754),(.096,.135,.911),'oxblood')
            k.box((x,y,1.449),(.146,.156,.273),'oak')
            k.beam((x,y,1.837),(.786,y,2.143),.066,.073,'cut')
    for side in SIDES:
        y = 1.18*side
        def pt(t,r,dy):
            return .799+r*cos(t),y+side*dy,.733+.866*r*sin(t)
        for i in range(9):
            a,b=(i+.011)*pi/9,(i+.989)*pi/9
            r=.593 if i==4 else .532
            frame=[pt(a,.382,-.087),pt(a,r,-.087),pt(b,r,-.087),pt(b,.382,-.087)]
            k.extrude(frame[::-side],(0,side*(.258 if i==4 else .208),0),'quarry' if i%2 else 'fossil')
        k.box((.796,y,1.537),(1.016,.118,.074),'cut')
        k.box((.799,y,2.135),(1.082,.135,.115),'oxblood')
        for i in range(5):
            k.box((.8+(i-2)*.162,y,1.416),(.051,.062,.226),'oxblood')
    for a,b in zip(bays,bays[1:]):
        y=(a+b)*.5
        window(k,1.316,y,.722,.291,.497,True)
        for t in (a,b):
            k.beam((1.279,t,1.758),(1.279,y,2.141),.066,.08,'cut')
            k.beam((1.336,t,.788),(1.336,y,1.143),.094,.085,'quarry')
    for z,w,h,mat in [(1.413,.082,.149,'oxblood'),(1.527,.144,.053,'gold'),(2.125,.142,.126,'oxblood')]:
        k.box((1.286,.015,z),(w,2.511,h),mat)
    for y in (bays[0],bays[2]):
        k.box((1.361,y,1.572),(.17,.068,.067),'oxblood')
        banner(k,1.423,y,1.585,.294,.792,pi/2)
    k.box((.779,1.301,1.564),(.09,.224,.067),'oxblood')
    banner(k,.779,1.393,1.573,.421,.968,pi)
    # Paired upturned ends leave a notch between the two roofs.
    def hood(s,u,v):
        return .793+.631*s*u,1.389*v,2.628-.673*u+.217*u*u+.113*v*v
    for s in SIDES:
        for i in range(4):
            p,q=i*.5-1.,i*.5-.5
            for a,b in [(0.,.53),(.53,1.)]:
                tiles(k,[hood(s,a,p),hood(s,b,p),hood(s,b,q),hood(s,a,q)],'moss_tile')
            k.beam(hood(s,1.,p),hood(s,1.,q),.092,.088,'oxblood')
            if s>0:
                k.beam(hood(s,0.,p),hood(s,0.,q),.084,.066,'gold')
        for t in SIDES:
            for a,b in [(0.,.53),(.53,1.)]:
                k.beam(hood(s,a,t),hood(s,b,t),.073,.086,'cut')
            k.beam((.793,t*1.18,2.114),hood(s,.47,t),.078,.079,'oxblood')
    k.box((.794,-1.267,1.564),(.143,.18,.122),'tar')
    shield(k,.794,-1.386,1.579,.394,'oxblood')


def build(k):
    court=[(-1.49,-.818),(-1.174,-1.298),(-.644,-1.49),(1.236,-1.49),
           (1.49,-1.243),(1.49,1.306),(1.289,1.49),(-1.305,1.49),(-1.49,1.222)]
    k.extrude([(x,y,0.) for x,y in court],(0,0,.072),'sill')
    apse(k)
    mantle(k)
    gallery(k)
    wings(k)
