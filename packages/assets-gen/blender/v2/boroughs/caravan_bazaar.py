"""A caravan court: a tiled iwan, shaded upper rooms and market bays.

The road ends at a set of cedar doors behind the arch; only the smaller
market has a through route. Racks and a loaded cart face the side lanes.
"""
from math import cos, sin, pi, tau

from bastion_standards import standard
from caravan_craft import awning, plane, rim, wheel
from desert_oasis_lanes import jar, oriel, portal, trailing_vine
from desert_oasis_masons import archivolt, corners, wall
from desert_oasis_ornament import arcade, column


def _toll_bell(k,x,y,z,r,h):
    """A flared bronze bell on a leather suspension."""
    k.beam((x,y,z),(x,y,z-h),.024,.027,'tar')
    z -= h
    k.drum((x,y,z-r*.61),r*.71,r*.169,r*.67,10,'gold')
    k.drum((x,y,z-r*1.18),r,r*.694,r*.622,10,'gold')
    k.drum((x,y,z-r*1.26),r*1.022,r,.115*r,10,'copper')
    k.drum((x,y,z-r*1.47),r*.169,r*.217,r*.271,8,'gold')


def _iwan(k):
    x,y = .116,-1.116
    # A second, smaller arch starts behind the glazed face. Its soffit is
    # in shade, so the opening still reads from above at play distance.
    for s in (-1,1):
        u = x+.599*s
        wall(k,u,-.791,.317,.698,1.311,'sand')
        k.box((u,-.793,1.244),(.368,.774,.068),'peacock')
        k.box((u,-.804,1.277),(.393,.796,.041),'fossil')
        standard(k,'desert_oasis',(u,-1.209,1.231),.296,.674)
        for v in (-.161,.161):
            k.beam((u+v,-1.112,.187),(u+v*.894,-1.12,1.228),.063,.112,'plaster',True)
    arcade(k,x,y,1.274,.49,.711,.161,2.179,.679,
           bands=('peacock','peacock','turquoise','peacock'),body='plaster',count=16)
    archivolt(k,x,y+.097,1.275,.43,.646,.082,.513,'fossil')
    # A shallow swelling crest; no straight lintel bridges the street.
    def profile(t,d,h):
        return x+.716*t,y+d,2.221+.216*(1.-t*t)**1.65+h
    for j in range(12):
        a,b = j/6-1,(j+1)/6-1
        for u,v,m in ((-.096,-.034,'peacock'),(-.034,.618,'terra'),(.618,.673,'lime')):
            k.panel([profile(a,u,0),profile(b,u,0),profile(b,v,0),profile(a,v,0)],m)
        for d in (-.096,.673):
            c,e = profile(a,d,0),profile(b,d,0)
            face = [(c[0],c[1],2.159),(e[0],e[1],2.159),e,c]
            k.panel(face if d<0 else face[::-1],'fossil')
    for s in (-1,1):
        u = x+s*.681
        k.box((u,-.823,1.741),(.117,.742,.878),'lime')
        k.box((u,-1.181,1.739),(.052,.036,.872),'peacock')
        k.box((u,-.827,2.194),(.151,.809,.081),'plaster')
        k.drum((u,-1.153,2.231),.066,.032,.109,8,'gold')
    plaque = plane((x,-1.207,2.247),(1,0,0),(0,0,1))
    rim(k,plaque,.141,0.,.038,12,'peacock')
    for i in range(8):
        a = i*pi/4
        k.beam(plaque(.019*cos(a),.019*sin(a),.019),
               plaque(.11*cos(a),.11*sin(a),.019),.027,.034,'gold')
    _toll_bell(k,x,-.918,1.951,.125,.154)
    for s in (-1,1):
        _toll_bell(k,x+.166*s,-.893,1.874,.059,.077)


def _rug(k,x,y,z,w,h,paint):
    def point(j,t):
        u = j/5
        return x-.021*t-.027*cos(j*pi+t),y+w*(u-.5),z-h*t+.015*t*sin(j*2.407)
    for j in range(5):
        for a,b,fill in ((0.,.17,paint),(.17,.242,'honey'),(.242,.757,paint),
                         (.757,.813,'linen'),(.813,1.,paint)):
            k.sheet([point(j,a),point(j,b),point(j+1,b),point(j+1,a)],fill)


def _silk_lane(k):
    """The west face is two deep market bays, not a uniform outer wall."""
    wall(k,-.637,-.047,.184,1.693,1.228,'sand')
    for u in (-.464,.328):
        arcade(k,-1.288,u,.824,.311,.279,.085,1.208,.177,axes=(0,-1),
               bands=('fossil','plaster'),count=8)
    for v in (-.86,-.068,.724):
        column(k,-1.207,v,.029,.836,.099)
    k.box((-.948,-.072,1.235),(.844,1.797,.089),'fossil')
    k.box((-.953,-.071,1.295),(.787,1.752,.068),'lime')
    k.box((-.877,-.062,.977),(.049,1.531,.061),'cut')
    for y in (-.73,.582):
        k.beam((-.686,y,.741),(-.913,y,.989),.043,.049,'oak')
    for i,m in enumerate(('indigo','madder','honey','wine')):
        _rug(k,-.885,-.607+.351*i,.978,.326,.708-.087*(i%2),m)
    k.box((-.972,-.059,.275),(.376,1.425,.047),'cut')
    for y in (-.68,.553):
        k.box((-.979,y,.149),(.312,.079,.237),'tar')
    for i,m in enumerate(('linen','wine','bluecloth','honey')):
        z = .339+i*.071
        k.beam((-1.111,-.638,z),(-.917,-.648,z),.169,.092,m,True)
    # The front guest room is reached from the court, with shuttered
    # windows over spare carpets rolled up on the terrace.
    for i,m in enumerate(('wine','honey','indigo')):
        u = -.986+.181*(i%2)+.093*(i//2)
        h = 1.389+.115*(i//2)
        k.beam((u,-.733,h),(u,-.027,h),.151,.145,m,True)
        for y in (-.641,-.139):
            k.beam((u,y,h),(u,y+.04,h),.16,.163,'reed',True)
    trailing_vine(k,-1.238,-.749,1.327,.176)
    jar(k,-1.106,-1.125,.036,.163,.387,'jade')
    jar(k,-.819,-1.183,.036,.118,.274,'clay')


def _lodging(k):
    wall(k,0.,.985,2.591,.738,1.551,'sand',parapet=True)
    wall(k,1.059,.119,.638,1.441,1.314,'plaster',parapet=True)
    portal(k,.119,.619,.588,1.088,.185)
    for x in (-.754,.679):
        oriel(k,x,1.339,.666,.77,.519,axis=(-1,0),projection=.109)
    oriel(k,1.362,.096,.418,.792,.546,axis=(0,1),projection=.094)
    oriel(k,1.063,-.583,.561,.394,.413)
    k.window(.101,.629,1.269,.522,.174,'oak')
    # A large dipped canopy is visible behind the crest of the gate.
    lf,rf = (-1.221,.119,1.878),(1.248,.181,1.802)
    lb,rb = (-1.182,1.273,2.067),(1.178,1.238,2.186)
    for a,b in ((lf,lb),(rf,rb)):
        for x,y,z in (a,b):
            k.beam((x,y,1.267 if y<.5 else 1.532),(x,y,z+.065),.063,.065,'tar',True)
            k.drum((x,y,z+.056),.052,.014,.087,7,'gold')
        k.beam(a,b,.046,.063,'oak')
    awning(k,lf,rf,lb,rb,.206,.074,'madder','honey')


def _cart(k):
    x,y = 1.147,-1.026
    k.beam((x-.24,y,.243),(x+.24,y,.243),.061,.057,'iron')
    k.box((x,y,.287),(.382,.496,.077),'cut')
    for s in (-1,1):
        wheel(k,(x+s*.22,y,.243),s,.212,12,6)
        k.box((x,y+s*.237,.387),(.374,.041,.126),'oak')
        k.beam((x+s*.137,y,.282),(x+s*.114,-1.423,.113),.047,.057,'oak')
    for i,m in enumerate(('reed','linen','wine')):
        v = y-.086+.171*(i%2)+.078*(i//2)
        z = .394+.134*(i//2)
        k.beam((x-.159,v,z),(x+.159,v,z),.159,.147,m,True)
        for s in (-1,1):
            k.beam((x+s*.099,v,z),(x+s*.067,v,z),.168,.161,'tar',True)


def exchange(k):
    _lodging(k)
    _silk_lane(k)
    _iwan(k)
    _cart(k)
    # Public steps leading to the cool court, not a closed wall behind the arch.
    for i in range(3):
        y,z = -1.282+i*.139,.082+.029*i
        lo = corners(.116,y,.846,.175,.031,.035)
        hi = corners(.116,y,.82,.166,z,.035)
        k.join(lo,hi,'lime')
        k.panel(hi,'chalk')
    k.box((.105,-.464,.081),(.829,1.016,.117),'fossil')
