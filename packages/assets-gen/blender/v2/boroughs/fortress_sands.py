"""The cistern fort: cupola guards, a deep timber screen and a split wind shaft."""
from math import cos, pi, sin, tau

from desert_oasis import _well
from desert_oasis_masons import hood, wind_scoop
from desert_oasis_lanes import oriel
from desert_oasis_ornament import arcade
from fortress_crowns import gate
from fortress_relief import horn, standard
from keep_stone import courses, loopholes, oblong, port, roundel
from meso_sun_stone import stairs


def _guard(k,s):
    """The high walk winds up through splayed ports to an open stone lantern."""
    x,y = 1.574*s,-1.548
    ring = roundel(x,y,18)
    courses(k,ring,[(.019,.726,None),(.152,.726,'sill'),(.222,.694,'stone'),
                    (.598,.583,'stone'),(.702,.556,'quarry'),(.765,.573,'fossil'),(.848,.535,'lime')])
    loopholes(k,ring,.535,.848,1.613,(1,0,0)*6,.127,.364,'sand','fossil')
    courses(k,ring,[(1.613,.535,None),(1.717,.493,'lime')])
    loopholes(k,ring,.493,1.717,2.474,(0,1,0)*6,.118,.359,'plaster','lime')
    courses(k,ring,[(2.474,.493,None),(2.593,.601,'lime'),(2.663,.611,'plaster'),
                    (2.717,.601,'peacock'),(2.809,.595,'lime'),
                    (2.853,.616,'plaster')],top=True)
    # A deep cool core behind eight open archways keeps a ring of legible
    # shadows even in diffuse light. Tie each pier into a stone corbel below.
    k.drum((x,y,2.842),.235,.264,.401,10,'tar')
    for j in range(8):
        a = j*tau/8
        u,v = cos(a),sin(a)
        c,d = cos(a+pi/8),sin(a+pi/8)
        k.beam((x+.461*c,y+.461*d,2.316),(x+.562*c,y+.562*d,2.577),.091,.145,'lime',True)
        k.drum((x+.461*c,y+.461*d,2.831),.071,.054,.243,7,'fossil')
        k.drum((x+.461*c,y+.461*d,3.013),.059,.082,.043,7,'lime')
        arcade(k,x+.487*u,y+.487*v,3.043,.132,.102,.071,3.239,.141,
               axes=(-v,u),bands=('fossil','plaster'),count=4)
    courses(k,ring,[(3.218,.522,None),(3.271,.614,'sand'),
                    (3.315,.608,'peacock'),(3.351,.542,'plaster')],bottom=True,top=True)
    hood(k,x,y,3.348,.514,.467)
    k.drum((x,y,3.784),.066,.031,.153,8,'gold')
    standard(k,'desert_oasis',(x,y-.654,2.823),.589,1.054)


def _gallery(k,x,y):
    """Three corbelled timber bays, shaded by a little tiled lean-to."""
    for j in range(-2,3):
        u = x+.297*j
        k.beam((u,y+.037,2.178),(u,y-.318,2.579),.076,.085,'oak')
        k.box((u,y-.183,2.578),(.088,.565,.086),'tar')
    k.box((x,y-.187,2.654),(1.569,.519,.081),'cut')
    for i in (-1,0,1):
        oriel(k,x+i*.487,y,2.691,.482,.517,projection=.411)
    for j in range(-3,4):
        u = x+.217*j
        k.beam((u,y+.047,3.461),(u,y-.557,3.256),.05,.043,'tar')
    for i in range(3):
        a,b = i/3,(i+1)/3

        def tile(u,t):
            sag = .096*t*(1.-t)
            return x+u*(1.511+.177*t),y+.094-.694*t,3.535-.261*t-sag

        k.sheet([tile(-.5,b),tile(.5,b),tile(.5,a),tile(-.5,a)],'peacock')
        for s in (-.5,.5):
            k.beam(tile(s,a),tile(s,b),.044,.056,'copper')
    k.box((x,y-.598,3.255),(1.705,.062,.067),'oak')


def _pavilion(k,x,y,z):
    """A commander's sunshade rigged between the parapet and the signal staff.

    The low scalloped perimeter catches at six cedar posts; a second, darker
    hem breaks the bright outline on the sky. Leave the watch walk open.
    """
    def point(a,t):
        wave = .5-.5*cos(6*a)
        r = .904*t*(1.-.079*wave)
        return (x+r*cos(a), y+.911*r*sin(a),
                z+1.062-.391*t-.322*t*(1.-t)-.093*t*wave)

    for i in range(6):
        u,v,h = point(tau*i/6,1.)
        k.beam((u,v,z),(u,v,h+.038),.076,.081,'tar')
        k.drum((u,v,h+.019),.061,.012,.112,5,'gold')
        k.beam((u,v,h-.286),(x+.516*(u-x),y+.516*(v-y),h+.085),.038,.045,'cut')
    for i in range(30):
        a,b = i*tau/30, (i+1)*tau/30
        for low,high,mat in ((.044,.425,'madder'),(.425,.861,'madder'),
                             (.861,.906,'honey'),(.906,1.,'wine')):
            k.sheet([point(a,low),point(a,high),point(b,high),point(b,low)],mat)
        u,v = point(a,1.),point(b,1.)

        def hem(p,angle):
            return p[0],p[1],p[2]-.052-.046*sin(3.*angle)**2

        k.sheet([u,hem(u,a),hem(v,b),v],'honey')
    k.drum((x,y,z),.097,.078,1.058,7,'oak')
    k.drum((x,y,z+1.028),.109,.048,.133,7,'gold')
    k.drum((x,y,z+1.122),.038,.026,.401,7,'oak')
    k.drum((x,y,z+1.509),.051,.011,.092,7,'gold')

    def flag(t,d):
        return (x+.921*t,y-t*.346+.107*sin(t*7.322+d*.287),
                z+1.461+.063*t-.084*sin(t*3.25)-d*(.338-.098*t))
    for i in range(9):
        a,b = i/9,(i+1)/9
        for v,w,m in ((0.,.89,'team'),(.89,1.,'honey')):
            k.sheet([flag(a,v),flag(a,w),flag(b,w),flag(b,v)],m)


def _keep(k):
    """Outer band of warm earth; the stair landing breathes through a tall shaft."""
    x,y=.217,.917
    shell=oblong(x,y,.957,.894,.091)
    courses(k,shell,[(.023,.233,None),(.254,.233,'sill'),(.732,.129,'stone'),
                     (.824,.126,'fossil'),(.885,.096,'plaster')])
    loopholes(k,shell,.096,.885,1.739,(0,0,3,0,4,0,2,0),.141,.357,'sand','lime')
    courses(k,shell,[(1.739,.096,None),(1.853,.084,'lime'),(1.907,.076,'plaster'),
                     (2.229,.0,'sand')])
    loopholes(k,shell,.0,2.229,3.398,(0,0,1,0,1,0,2,0),.19,.504,'sand','fossil')
    # The corner guards stand above a continuous defensive wall, with only
    # four pronounced merlons. Avoid a picket line of little square blocks.
    cap = 3.786
    loopholes(k,shell,.0,3.398,cap,(3,0,4,0,4,0,4,0),.122,.236,'sand','lime')
    courses(k,shell,[(cap,.0,None),(cap+.154,.112,'lime'),(cap+.218,.117,'plaster'),
                     (cap+.283,.117,'peacock'),(cap+.479,.117,'sand'),(cap+.538,.132,'plaster'),
                     (cap+.538,-.064,'fossil'),(cap+.251,-.064,'lime')],top=True)
    for s in (-1,1):
        for t in (-1,1):
            horn(k,x+t*.956,y+s*.916,cap+.531,.165,.339)
    for i in range(-1,2):
        k.box((x+.733*i,y,cap-.02),(.096,2.176,.096),'tar')
        k.box((x,y+.681*i,cap+.032),(2.317,.103,.079),'oak')
        for s in (-1,1):
            k.beam((x+.697*i,y+s*.872,cap-.172),
                   (x+.697*i,y+s*.971,cap+.129),.112,.141,'lime')
            k.beam((x+s*.935,y+.639*i,cap-.172),
                   (x+s*1.034,y+.639*i,cap+.129),.112,.141,'lime')
    _gallery(k,x,y-.894)
    oriel(k,x+.949,y+.072,2.469,.774,.559,axis=(0,1),projection=.273)
    oriel(k,x,y+.882,2.523,.884,.524,axis=(-1,0),projection=.251)
    _pavilion(k,x,y,cap+.233)
    port(k,x,-.073,.517,.634,.612,.401,'lime','plaster')
    stairs(k,x,-.973,.051,.779,.917,.466,6,.102)
    # The scoop shares a wall with the staircase. Its lower opening is lit
    # from the inner court and does not breach the outer defences.
    shaft=oblong(-1.191,.519,.459,.461,.043)
    courses(k,shaft,[(.018,.141,None),(.197,.141,'sill'),(.781,.042,'stone'),
                     (.867,.041,'lime')])
    loopholes(k,shaft,.041,.867,2.689,(2,0,0,0,2,0,0,0),.146,.495,'sand','lime')
    courses(k,shaft,[(2.689,.041,None),(2.766,.064,'plaster'),(2.823,.065,'peacock')],top=True)
    wind_scoop(k,-1.19,.518,2.807,.78,3.869,True)
    standard(k,'desert_oasis',(-1.776,.518,2.801),.673,1.137,(0.,-1.))


def _door(k):
    """A pointed gate below a protected gallery for the gate guard."""
    gate(k,0.,-1.607,.209,2.073,2.597,.891,'sand','lime','fossil','ogive')
    stairs(k,0.,-2.428,.046,1.122,.362,.159,3,.092)
    # Flat cut breccia on the sill; projecting cedar keeps rain off the portal.
    k.box((0.,-1.654,2.084),(2.257,1.089,.136),'lime')
    k.box((0.,-1.663,2.159),(2.284,1.094,.065),'peacock')
    k.box((0.,-1.658,2.209),(2.318,1.128,.068),'fossil')
    for i in (-1,0,1):
        u = i*.574
        arcade(k,u,-2.173,2.396,.219,.142,.068,2.625,.283,
               bands=('fossil','lime'),count=6)
    for i in range(4):
        u = (i-1.5)*.574
        k.box((u,-2.028,2.325),(.149,.287,.184),'sand')
        k.box((u,-2.066,2.384),(.171,.229,.056),'plaster')
        k.beam((u,-2.047,1.763+.079*(i in (1,2))),(u,-2.149,2.085),.109,.131,'lime',True)
    k.box((0.,-2.037,2.634),(1.929,.381,.063),'plaster')
    section = [(-.222,0.),(-.183,.044),(-.119,.076),(-.047,.096),
               (.036,.098),(.121,.079),(.186,.041),(.219,.0)]
    k.extrude([(.966,-2.037+d,2.655+h) for d,h in section],(-1.932,0,0),'peacock')
    for s in (-1,1):
        x = .932*s
        for (d,h),(v,t) in zip(section,section[1:]):
            k.beam((x,-2.037+d,2.657+h),(x,-2.037+v,2.657+t),.041,.037,'copper')
    for s in (-1,1):
        x = s*.772
        k.box((x,-1.542,2.269),(.321,.446,.084),'cut')
        for i in range(-1,2):
            k.box((x+i*.101,-1.54,2.321),(.087,.437,.042),'oak')
        for j in (-1,1):
            k.box((x,-1.54+j*.163,2.359),(.315,.039,.036),'tar')
        # A pair of iron lanterns makes the threshold read from the lane.
        k.beam((x,-2.017,1.437),(x,-2.229,1.523),.041,.048,'iron')
        k.drum((x,-2.212,1.318),.073,.024,.198,7,'iron')
        k.drum((x,-2.212,1.182),.061,.072,.139,7,'amber')
        k.drum((x,-2.212,1.129),.026,.071,.057,7,'iron')


def _walk(k, side, x, y, length, openings):
    """A real chemin de ronde. Tapered buttresses pick up widely spaced shields."""
    a,b = ((1,0),(0,1),(-1,0),(0,-1))[side]
    half = length*.5
    p,q = (half,.262) if a else (.262,half)
    ring = oblong(x,y,p,q,.056)
    courses(k,ring,[(.014,.109,None),(.162,.107,'sill'),(.231,.079,'quarry'),
                    (.619,.0,'stone'),(.683,.011,'fossil')])
    slits = [0]*8
    slits[side*2] = openings
    loopholes(k,ring,.011,.683,1.362,slits,.145,.294,'sand','plaster')
    courses(k,ring,[(1.362,.011,None),(1.41,.037,'lime'),
                    (1.486,.025,'fossil')],top=True)

    def point(u,d,h):
        return (x+u*a+d*b,y+u*b-d*a,h)

    def shield(u,w,h,d):
        return [point(u+t*w,.23+s*d,h) for t,s in
                ((-.74,1.),(.79,1.),(1.,.6),(1.,-.63),
                 (.74,-1.),(-.76,-1.),(-1.,-.65),(-1.,.65))]

    k.beam(point(-half,.181,1.571),point(half,.181,1.571),.18,.198,'sand')
    k.beam(point(-half,.181,1.683),point(half,.181,1.683),.207,.057,'plaster')
    spacing = (length-.137)/openings
    for i in range(1,openings):
        u = (i-openings*.5)*spacing
        h = 1.976+.047*sin(2.187*i+side)
        d = .173+.018*sin(i*3.85)
        cap = shield(u,d*.469,h,.066)
        k.join(shield(u,d,1.682,.097),shield(u,d*.762,h-.076,.084),'lime')
        k.join(shield(u,d*.762,h-.076,.084),cap,'plaster')
        k.panel(cap,'fossil')
        if i%2:
            k.beam(point(u,.268,1.251),point(u,.324,1.427),.124,.145,'lime',True)
            continue

        def spur(w,d,z):
            return [point(u+t*w,r,z) for t,r in
                    ((-.574,d),(.66,d),(1.,d-.046),(1.,.184),(-1.,.184),(-1.,d-.046))]

        k.join(spur(.159,.502,.013),spur(.141,.429,.426),'stone')
        k.join(spur(.141,.429,.426),spur(.103,.377,1.307),'lime')
        k.join(spur(.103,.377,1.307),spur(.116,.412,1.424),'plaster')
        k.panel(spur(.116,.412,1.424),'chalk')


def wind_court(k):
    _door(k)
    _keep(k)
    _well(k,1.252,-.72,.236)
    for s in (-1,1):
        _guard(k,s)
        _walk(k,1 if s>0 else 3,1.967*s,.392,3.172,5)
        # The two small corner spurs support the rear walk but leave the
        # larger, domed towers to the exposed approach.
        spur=oblong(s*2.041,2.048,.206,.196,.069)
        courses(k,spur,[(.022,.144,None),(.191,.144,'sill'),(.685,.056,'stone'),
                        (.783,.056,'lime'),(1.43,.0,'sand'),(1.579,.041,'lime'),
                        (1.736,.044,'sand'),(1.829,.056,'plaster')],top=True)
        horn(k,s*2.041,2.048,1.826,.187,.359)
    _walk(k,2,0.,1.942,4.331,7)
