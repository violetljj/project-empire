"""The cistern fort: cupola guards, a deep timber screen and a split wind shaft."""
from math import cos, sin, tau

from desert_oasis import _well
from fortress_crowns import curtain, gate
from fortress_relief import horn, loopholes, standard
from keep_stone import courses, oblong, port, roundel
from meso_sun_stone import stairs


def _guard(k, s):
    """A pale shell over an enclosed stair; open gun ports below the parapet."""
    x,y=1.574*s,-1.548
    ring=roundel(x,y,12)
    courses(k,ring,[(.019,.726,None),(.152,.726,'sill'),(.222,.694,'stone'),
                    (.702,.556,'stone'),(.765,.573,'fossil'),(.848,.535,'lime')])
    loopholes(k,ring,.535,.848,1.613,(1,0)*6,.118,.346,'sand','fossil')
    courses(k,ring,[(1.613,.535,None),(1.717,.493,'lime')])
    loopholes(k,ring,.493,1.717,2.474,(0,1)*6,.102,.359,'sand','plaster')
    courses(k,ring,[(2.474,.493,None),(2.593,.601,'lime'),(2.663,.611,'plaster'),
                    (2.717,.601,'turquoise'),(2.911,.601,'lime'),
                    (2.967,.616,'plaster')],top=True)
    for j in range(8):
        a=j*tau/8
        u,v=cos(a),sin(a)
        k.beam((x+.472*u,y+.472*v,2.296),(x+.565*u,y+.565*v,2.576),.074,.116,'oak')
        r=.543
        def point(d,w):
            return x+(r+d)*u-v*w,y+(r+d)*v+u*w,2.962
        k.extrude([point(-.086,-.109),point(.081,-.109),point(.081,.109),
                   point(-.086,.109)], (0,0,.208),'sand')
    k.drum((x,y,2.949),.398,.375,.202,12,'fossil')
    k.dome((x,y,3.147),.382,.353,12,'plaster')
    for j in range(6):
        a=j*tau/6
        def rib(i,w):
            t=i*tau/16
            r=.386*cos(t)
            return x+r*cos(a)-w*sin(a),y+r*sin(a)+w*cos(a),3.147+.357*sin(t)
        for i in range(4):
            k.panel([rib(i,-.013),rib(i,.013),rib(i+1,.013),rib(i+1,-.013)],'fossil')
    k.drum((x,y,3.497),.048,.017,.139,8,'gold')
    standard(k,'desert_oasis',(x,y-.654,2.879),.589,1.054)


def _gallery(k,x,y):
    """A projected viewing room. The whole screen hangs from five through-ties."""
    for j in range(-2,3):
        u=x+.297*j
        k.beam((u,y+.037,2.178),(u,y-.318,2.579),.076,.085,'oak')
        k.box((u,y-.183,2.578),(.088,.565,.086),'tar')
    k.box((x,y-.187,2.658),(1.569,.519,.081),'cut')
    k.box((x,y-.114,2.974),(1.411,.299,.554),'shade')
    for i in range(-6,7):
        w=.063 if i%2 else .034
        k.box((x+.117*i,y-.393,2.975),(w,.058,.57),'oak' if i%2 else 'cut')
    for h in (2.761,2.927,3.224):
        k.box((x,y-.401,h),(1.523,.067,.046),'cut')
    for s in (-1,1):
        for d in (.051,.174,.291,.409):
            k.box((x+s*.723,y-d,2.975),(.082,.052,.57),'oak')
        k.box((x+s*.718,y-.195,2.797),(.097,.486,.054),'cut')
    for j in range(-3,4):
        u=x+.217*j
        k.beam((u,y+.047,3.461),(u,y-.527,3.256),.05,.043,'tar')
    k.sheet([(x-.84,y-.574,3.265),(x+.84,y-.574,3.265),
             (x+.84,y+.032,3.483),(x-.84,y+.032,3.483)],'turquoise')
    k.box((x,y-.567,3.247),(1.686,.052,.077),'oak')


def _pennon(k,x,y,z):
    k.drum((x,y,z),.127,.096,.19,8,'lime')
    k.drum((x,y,z+.148),.038,.027,1.048,8,'oak')
    k.drum((x,y,z+1.159),.051,.011,.122,8,'gold')

    def flag(t,d):
        return (x+.851*t,y-t*.368+.107*sin(t*7.322+d*.287),
                z+1.092+.066*t-.087*sin(t*3.25)-d*(.363-.101*t))
    for i in range(9):
        a,b=i/9,(i+1)/9
        for v,w,m in ((0.,.89,'team'),(.89,1.,'honey')):
            k.sheet([flag(a,v),flag(a,w),flag(b,w),flag(b,v)],m)


def _scoop(k,x,y):
    """Through-ties brace four stone fins around an open, dark wind throat."""
    rim=oblong(x,y,.379,.379,.027)
    courses(k,rim,[(2.817,.084,None),(3.046,0.,'sand'),(3.107,.053,'lime'),
                   (3.158,.053,'plaster')],top=True)
    k.box((x,y,3.401),(.443,.444,.584),'shade')
    for s in (-1,1):
        for t in (-1,1):
            k.box((x+s*.319,y+t*.319,3.433),(.143,.142,.597),'lime')
            k.box((x+s*.329,y+t*.096,3.436),(.127,.043,.584),'sand')
            k.box((x+s*.096,y+t*.329,3.436),(.043,.127,.584),'sand')
        for h in (3.206,3.626):
            k.box((x+.322*s,y,h),(.058,.998,.057),'oak')
            k.box((x,y+.322*s,h+.031),(.998,.058,.057),'oak')
    courses(k,rim,[(3.697,.015,None),(3.749,.06,'lime'),(3.845,.06,'plaster'),
                   (3.845,-.138,'fossil'),(3.667,-.138,'sand')])


def _keep(k):
    """Outer band of warm earth; the stair landing breathes through a tall shaft."""
    x,y=.217,.917
    shell=oblong(x,y,.957,.894,.091)
    courses(k,shell,[(.023,.233,None),(.254,.233,'sill'),(.732,.129,'stone'),
                     (.824,.126,'fossil'),(.885,.096,'plaster')])
    loopholes(k,shell,.096,.885,1.739,(0,0,3,0,4,0,2,0),.141,.357,'sand','lime')
    courses(k,shell,[(1.739,.096,None),(1.853,.084,'lime'),(1.907,.076,'plaster'),
                     (2.229,.0,'sand')])
    loopholes(k,shell,.0,2.229,3.398,(0,0,3,0,4,0,3,0),.19,.504,'sand','fossil')
    loopholes(k,shell,.0,3.398,3.998,(4,0,4,0,4,0,4,0),.122,.306,'sand','lime')
    courses(k,shell,[(3.998,.0,None),(4.152,.112,'lime'),(4.216,.117,'plaster'),
                     (4.281,.117,'turquoise'),(4.477,.117,'sand'),(4.536,.132,'plaster'),
                     (4.536,-.064,'fossil'),(4.249,-.064,'lime')],top=True)
    for i in range(-2,3):
        f=i*.494
        for s in (-1,1):
            horn(k,x+f,y+s*.921,4.532,.139,.317)
            if abs(i)<2:
                horn(k,x+s*.978,y+f*.938,4.532,.139,.317)
        k.box((x+.437*i,y,3.978),(.082,2.176,.096),'tar')
        k.box((x,y+.397*i,4.03),(2.317,.083,.079),'oak')
    for i in range(4):
        for s in (-1,1):
            k.beam((x+.437*(i-1.5),y+s*.872,3.826),
                   (x+.437*(i-1.5),y+s*.971,4.127),.096,.141,'lime')
            k.beam((x+s*.935,y+.413*(i-1.5),3.826),
                   (x+s*1.034,y+.413*(i-1.5),4.127),.096,.141,'lime')
    _gallery(k,x,y-.894)
    _pennon(k,x-.389,y+.08,4.241)
    port(k,x,-.073,.517,.634,.612,.401,'lime','plaster')
    stairs(k,x,-.973,.051,.779,.917,.466,6,.102)
    # The scoop shares a wall with the staircase. Its lower opening is lit
    # from the inner court and does not breach the outer defences.
    shaft=oblong(-1.191,.519,.459,.461,.043)
    courses(k,shaft,[(.018,.141,None),(.197,.141,'sill'),(.781,.042,'stone'),
                     (.867,.041,'lime')])
    loopholes(k,shaft,.041,.867,2.689,(2,0,0,0,2,0,0,0),.146,.495,'sand','lime')
    courses(k,shaft,[(2.689,.041,None),(2.766,.064,'plaster'),(2.823,.065,'turquoise')],top=True)
    _scoop(k,-1.19,.518)
    standard(k,'desert_oasis',(-1.776,.518,2.801),.673,1.137,(0.,-1.))


def _door(k):
    gate(k,0.,-1.607,.209,2.124,2.597,.891,'sand','lime','fossil','ogive')
    stairs(k,0.,-2.428,.046,1.122,.362,.159,3,.092)
    # The high pointed gate is separated from the gallery by a deep shadow
    # line under the corbels and the projecting cedar ends of the hoarding.
    k.box((0.,-1.654,2.112),(2.257,1.089,.136),'lime')
    k.box((0.,-1.663,2.204),(2.284,1.094,.065),'turquoise')
    k.box((0.,-1.658,2.253),(2.318,1.128,.068),'fossil')
    k.box((0.,-2.093,2.357),(2.218,.211,.166),'sand')
    for s in (-1,1):
        k.box((s*.781,-1.69,2.331),(.347,.49,.089),'cut')
        for i in range(-1,2):
            k.box((s*.781+i*.107,-1.69,2.388),(.095,.441,.044),'oak')
        for j in (-1,1):
            k.box((s*.781,-1.69+j*.155,2.417),(.331,.038,.024),'tar')
    for i in range(-4,5):
        u=i*.218
        k.box((u,-2.112,2.009),(.091,.282,.082),'oak')
        if not i%2:
            horn(k,u,-2.092,2.435,.122,.257)


def wind_court(k):
    _door(k)
    _keep(k)
    _well(k,1.252,-.72,.236)
    for s in (-1,1):
        _guard(k,s)
        curtain(k,1 if s>0 else 3,1.967*s,.392,3.172,1.484,
                'sand','fossil','lime',6,depth=.515)
        # The two small corner spurs support the rear walk but leave the
        # larger, domed towers to the exposed approach.
        spur=oblong(s*2.041,2.048,.206,.196,.069)
        courses(k,spur,[(.022,.144,None),(.191,.144,'sill'),(.685,.056,'stone'),
                        (.783,.056,'lime'),(1.43,.0,'sand'),(1.579,.041,'lime'),
                        (1.736,.044,'sand'),(1.829,.056,'plaster')],top=True)
        horn(k,s*2.041,2.048,1.826,.187,.359)
    curtain(k,2,0.,1.942,4.331,1.483,'sand','fossil','lime',9,depth=.551)
