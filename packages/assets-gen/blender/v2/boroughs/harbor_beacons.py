"""The two southern lights: limestone signal court and chain tower of the straits."""
from math import cos, sin, pi, tau

from bastion_battery import battery, belt, hinged, parapet
from bastion_standards import standard
from byzantine_med import _cupola
from harbor_ordnance import gun, hatch, hawsers, light
from siege_fittings import axle, coil, turn


def _fanlight(k,x,y):
    k.drum((x,y,.945),.391,.364,.173,8,'chalk')
    k.drum((x,y,1.116),.327,.294,.664,8,'sand')
    k.drum((x,y,1.706),.329,.355,.116,8,'turquoise')
    k.drum((x,y,1.819),.361,.429,.096,8,'plaster')
    k.drum((x,y,1.909),.414,.396,.069,8,'fossil')
    # Four horseshoe heads frame the lamp. The column feet stand inside the
    # circular coping, the eaves project beyond it.
    for i in range(4):
        start=len(k.verts)
        k.box((-.226,-.229,2.169),(.087,.083,.453),'plaster')
        k.box((-.226,-.229,2.278),(.102,.111,.082),'lime')
        k.arch((0.,-.229,2.294),.156,.068,.088,'fossil',8,.177)
        for s in (-1,1):
            k.beam((s*.20,-.227,2.346),(s*.211,-.227,2.504),.094,.068,'lime')
        turn(k,start,x,y,i*pi*.5)
    light(k,x,y,1.968,.157)
    k.drum((x,y,2.473),.399,.434,.081,8,'sand')
    k.drum((x,y,2.549),.42,.373,.084,8,'turquoise')
    k.drum((x,y,2.631),.374,.393,.033,12,'gold')
    k.dome((x,y,2.661),.369,.278,12,'copper',4)
    k.drum((x,y,2.905),.074,.027,.163,8,'gold')
    k.drum((x,y,3.062),.041,0.,.113,7,'gold')
    # A pair of internal cleats spans the flats of the octagonal frieze.
    k.box((x-.349,y,1.832),(.086,.373,.087),'oak')
    standard(k,'desert_oasis',(x-.479,y,1.839),.351,.552,(0.,-1.))


def _shade(k):
    def sail(u,v):
        return -.259+1.053*u,.126+.703*v,1.88-.236*u+.077*v-.079*sin(pi*v)-.113*sin(pi*u)
    for i in range(7):
        a,b=i/7,(i+1)/7
        for j in range(4):
            u,v=j*.25,j*.25+.25
            k.sheet([sail(a,u),sail(b,u),sail(b,v),sail(a,v)],
                    'turquoise' if i==6 else 'felt')
        for side in (0,1):
            k.beam(sail(a,side),sail(b,side),.032,.039,'honey')
        u,v=sail(a,0),sail(b,0)
        k.sheet([u,v,(*v[:2],v[2]-.047),(*u[:2],u[2]-.047)],'smoke')
    for i in (0,1):
        x,y,z=sail(1,i)
        k.beam((x,y,.951),(x,y,z+.061),.084,.081,'oak')
        k.beam((x,y,z-.236),sail(.754,i),.047,.052,'cut')
        k.box((x,y,1.141),(.145,.154,.394),'chalk')
    k.beam((-.261,.811,1.038),sail(0,1),.068,.076,'oak')
    k.beam((-.264,.819,1.649),sail(.205,1),.043,.038,'cut')
    k.box((.352,.798,1.224),(.963,.117,.539),'sand')
    k.box((.352,.795,1.498),(1.027,.148,.079),'plaster')
    for i in range(3):
        k.box((.027+i*.295,.739,1.317),(.069,.107,.166),'shade')


def crescent(k):
    plan=[(-.941,-.331),(-.675,-.704),(-.418,-.814),(.34,-.814),(.816,-.524),
          (.93,-.233),(.921,.702),(.758,.837),(-.761,.837),(-.913,.654)]
    faces=battery(k,plan,[(.023,1.,''),(.152,1.,'sill'),(.393,.94,'sand'),
                          (.817,.94,':lime'),(.889,.98,'turquoise'),(.986,.951,'fossil')],
                  (1,0,0,1,0,2,0,0,0,1),reveal='chalk',arch=True)
    parapet(k,plan,.984,.94,'lime',rise=.151,deep=.102,cap='plaster')
    hinged(k,faces[7],.164,.033,.394,.719,out=.05)
    rear=faces[7]
    for s in (-1,1):
        rear.bar(k,.544*s,.057,.457,.115,.156,.856,'chalk')
    _fanlight(k,-.427,.39)
    _shade(k)
    gun(k,.194,-.215,.983,.271,1.325,sleeve='copper',wood='oxblood')
    for i in (1,4):
        f=faces[i]
        f.bar(k,0.,-.007,1.102,.17,.154,.287,'sand')
        f.bar(k,0.,-.013,1.242,.198,.172,.061,'fossil')
    faces[2].hang(k,'desert_oasis',.914,.421,.617,out=.106,u=-.134)
    hawsers(k,faces[9],-.064,.408,.516,out=-.042,fall=.13)
    hatch(k,.436,.453,.987,w=.309,d=.282)


def _pharos(k,x,y):
    # Rings alternate in material and thickness; the lower brick bands line up
    # with those of the western apse.
    for z,h,r,t,m in ((.963,.233,.409,.393,'chalk'),(1.193,.18,.391,.381,'brick'),
                      (1.369,.49,.351,.33,'snow'),(1.858,.127,.333,.386,'brick'),
                      (1.981,.11,.394,.443,'snow'),(2.081,.065,.441,.398,'lime')):
        k.drum((x,y,z),r,t,h,10,m)
    for i in range(8):
        a=tau*i/8
        u=x+.311*cos(a)
        v=y+.311*sin(a)
        k.drum((u,v,2.126),.042,.032,.391,7,'fossil')
        k.drum((u,v,2.448),.042,.066,.093,6,'chalk')
        k.beam((x+.357*cos(a),y+.357*sin(a),1.817),
               (x+.422*cos(a),y+.422*sin(a),2.071),.061,.076,'brick')
    k.drum((x,y,2.509),.389,.419,.091,12,'snow')
    k.drum((x,y,2.586),.417,.381,.08,12,'brick')
    light(k,x,y,2.137,.128)
    _cupola(k,x,y,2.665,.389,.335,'copper',8)
    standard(k,'byzantine_med',(x,y-.482,2.087),.4,.459)


def _boom(k):
    # Chain house. A timber winding drum braces the short side tower. One end
    # of the chain drops vertically under the flap of the wall.
    x,y=-.497,.341
    k.drum((x,y,.972),.358,.335,.416,10,'snow')
    k.drum((x,y,1.362),.342,.363,.104,10,'brick')
    k.drum((x,y,1.462),.376,.401,.074,10,'chalk')
    for s in (-1,1):
        for t in (-1,1):
            k.box((x+s*.228,y+t*.213,1.743),(.078,.077,.454),'plaster')
        k.box((x+s*.228,y,1.747),(.104,.458,.121),'tar')
    axle(k,x,y,1.72,.734,.061)
    coil(k,x,y,1.714,.321,.138,'sill')
    k.drum((x,y,1.925),.396,.429,.099,10,'brick')
    k.dome((x,y,2.016),.405,.172,10,'terra',3)
    k.drum((x,y,2.178),.082,.052,.071,7,'gold')
    standard(k,'byzantine_med',(-.915,y,1.461),.366,.474,(0.,-1.))


def straits(k):
    bow=[(.928*cos(i*pi/10),.064+.94*sin(i*pi/10)) for i in range(10,21)]
    plan=bow+[(.898,.694),(.631,.858),(-.684,.858),(-.882,.692)]
    faces=battery(k,plan,[(.021,1.,''),(.178,.998,'stone'),(.36,.957,'snow'),
                          (.444,.932,'brick'),(.815,.932,':snow'),(.889,.978,'brick'),
                          (1.013,.973,'chalk')],[i%2 if i<10 else 0 for i in range(15)],
                  reveal='brick',arch=True)
    belt(k,plan,.984,.952,.139,.18,'snow',cap='lime')
    hinged(k,faces[12],.12,.029,.413,.743,out=.013)
    _pharos(k,.319,.389)
    _boom(k)
    gun(k,.008,-.284,1.011,.137,1.131,twin=True,sleeve='iron')
    for i in (0,2,7,9):
        f=faces[i]
        f.bar(k,0.,-.056,1.201,.166,.162,.273,'brick')
        f.bar(k,0.,-.056,1.339,.191,.183,.056,'snow')
    hawsers(k,faces[14],0.,.564,.417,out=-.066,fall=.133)
