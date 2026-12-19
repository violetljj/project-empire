"""The Straits: a round last refuge behind a lower wall and two gun drums."""
from math import cos, sin, tau

from byzantine_med import _cupola, _walk
from fortress_crowns import curtain, gate, rondel
from fortress_relief import loopholes, standard
from keep_stone import courses, oblong, port, roundel
from meso_sun_stone import stairs


def _bulwark(k, s):
    x, y = 1.472*s,-1.484
    drum=roundel(x,y,12)
    courses(k,drum,[(.024,.799,None),(.166,.799,'sill'),(.491,.704,'stone'),
                    (.543,.717,'quarry'),(.603,.717,'chalk'),
                    (.678,.638,'brick'),(.757,.634,'brick')])
    loopholes(k,drum,.634,.757,1.446,(1,0)*6,.117,.335,'snow','quarry')
    courses(k,drum,[(1.446,.634,None),(1.497,.657,'brick'),(1.574,.657,'chalk'),
                    (1.648,.634,'brick')])
    loopholes(k,drum,.634,1.648,2.163,(0,1)*6,.109,.251,'snow','quarry')
    courses(k,drum,[(2.163,.634,None), (2.213,.654,'brick'), (2.293,.709,'chalk'),
                    (2.311,.732,'brick'), (2.414,.73,'snow')],top=True)
    rondel(k,x,y,2.429,.704,8,'snow','quarry')
    # A winding stair leads to a hatch, not to a solid domed cap.
    k.box((x,y,2.463),(.493,.516,.096),'brick')
    for j in range(-2,3):
        k.box((x+j*.089,y,2.525),(.081,.443,.048),'oak')
    for u in (-.157,.157):
        k.box((x,y+u,2.559),(.47,.051,.032),'tar')
    for j in range(8):
        a=j*tau/8
        k.beam((x+.611*cos(a),y+.611*sin(a),2.067),
               (x+.678*cos(a),y+.678*sin(a),2.243), .081,.093,'quarry')
    standard(k,'byzantine_med',(x,y-.729,2.377),.57,1.062)


def _lantern(k,x,y):
    """Arched lights and white corner ribs pick out the small brick drum."""
    shell=roundel(x,y,10)
    courses(k,shell,[(3.704,.731,None),(3.757,.696,'chalk'),(3.762,.682,'brick'),
                     (4.273,.682,'brick'),(4.328,.713,'lime')])
    for i in range(10):
        a=tau*i/10
        def point(u,z,r):
            return x+r*sin(a)+u*cos(a),y-r*cos(a)+u*sin(a),z
        for width,top,dye,r in [(.128,4.244,'snow',.655),(.102,4.218,'shade',.661)]:
            k.panel([point(w*width,h,r) for w,h in [(-1.,3.804),(1.,3.804),(1.,top-.089),
                      (.68,top-.026),(0.,top),(-.68,top-.026),(-1.,top-.089)]],dye)
        k.beam(point(.207,3.747,.651),point(.207,4.311,.651),.055,.057,'plaster')
    _cupola(k,x,y,4.341,.801,.596,metal='terra',flutes=8,trim='gold')


def _drum(k):
    # An upper round court, raised on concentric brick-bound stone rings.
    x,y=0.,.681
    shell=roundel(x,y,20)
    courses(k,shell,[(.018,1.516,None),(.142,1.516,'sill'),(.263,1.477,'quarry'),
                     (.748,1.342,'stone'),(.796,1.346,'chalk'),(.911,1.322,'brick')])
    loopholes(k,shell,1.322,.911,1.714,(0,1)*10,.158,.417,'snow','quarry')
    courses(k,shell,[(1.714,1.322,None),(1.791,1.351,'brick'),
                     (1.863,1.354,'chalk'),(1.932,1.302,'brick')])
    loopholes(k,shell,1.302,1.932,2.724,(1,0)*10,.166,.461,'snow','quarry')
    courses(k,shell,[(2.724,1.302,None),(2.781,1.344,'brick'),(2.837,1.351,'fossil'),
                     (2.895,1.379,'brick'),(3.028,1.411,'snow'),(3.073,1.441,'quarry')],top=True)
    rondel(k,x,y,3.107,1.416,16,'snow','fossil')
    for j in range(16):
        a=j*tau/16
        k.beam((1.272*cos(a),y+1.272*sin(a),2.587),
               (1.384*cos(a),y+1.384*sin(a),2.929), .103,.146,'quarry')
    # A compact domed council chamber sits *inside* a complete fighting walk.
    k.drum((x,y,3.063),1.,.993,.418,16,'snow')
    k.drum((x,y,3.473),1.024,1.035,.081,16,'brick')
    k.drum((x,y,3.549),1.034,.736,.172,16,'terra')
    _lantern(k,x,y)
    # Entrance of the upper refuge, at the head of the stair behind the outer gate.
    k.box((0.,-.604,.924),(1.04,.478,1.283),'brick')
    port(k,0.,-.839,.412,.641,.576,.36,'quarry','chalk',wood='tar',trim='cut')
    k.box((0.,-.667,1.558),(1.173,.507,.118),'chalk')
    stairs(k,0,-1.398,.052,.775,.583,.359,5,.086)
    for s in (-1,1):
        standard(k,'byzantine_med',(s*1.422,y,2.854),.721,1.236,(0.,s))
    standard(k,'byzantine_med',(0.,y+1.433,2.893),.673,.904,(-1.,0.))


def _gatehouse(k):
    gate(k,0.,-1.835,.173,1.819,2.145,.743,'snow','brick','fossil','round',wood='tar')
    stairs(k,0.,-2.457,.051,1.087,.255,.123,2,.092)
    k.box((0.,-1.851,1.823),(2.125,.938,.105),'brick')
    # Three true openings under one narrow, red-tiled long ridge.
    _walk(k,[-.891,-.297,.297,.891],-2.038,1.879,2.098,2.428,.067,.212,small=True)
    k.box((0.,-1.641,2.135),(1.946,.168,.544),'snow')
    k.box((0.,-1.654,2.398),(2.017,.232,.108),'brick')
    k.roof((0.,-1.851,2.485),2.275,.872,.252,'terra','brick',hip=.336)
    for i in range(-6,7):
        k.box((i*.131,-2.302,1.817),(.042,.085,.093),'chalk')
    k.box((0.,-2.308,1.706),(.438,.169,.218),'wine')
    for j in range(3):
        k.box(((j-1)*.114,-2.399,1.707),(.059,.029,.107 if j!=1 else .178),'gold')


def sea_gates(k):
    _drum(k)
    _gatehouse(k)
    for s in (-1,1):
        _bulwark(k,s)
        curtain(k, 1 if s>0 else 3, s*1.881,.176,2.683,1.512,
                'snow','brick','chalk',6,depth=.539)
        # The flanking return is deliberately square; it keys the broad half-round
        # battery into the straight curtain and leaves a visible corner behind.
        x,y=1.652*s,1.633
        body=oblong(x,y,.518,.517,.137)
        courses(k,body,[(.019,.15,None),(.183,.15,'sill'),(.676,.0,'stone'),
                        (.742,.0,'brick')])
        loopholes(k,body,.0,.742,1.454,(1,0)*4,.118,.389,'snow')
        courses(k,body,[(1.454,.0,None), (1.549,.016,'brick'),(1.657,.062,'stone'),
                        (1.735,.069,'chalk')],top=True)
        for u in (-1,1):
            for v in (-1,1):
                k.box((x+.418*u,y+.418*v,1.925),(.221,.221,.387),'snow')
                k.box((x+.418*u,y+.418*v,2.134),(.244,.244,.052),'chalk')
            k.box((x+.417*u,y,1.829),(.166,.7,.196),'snow')
            k.box((x,y+.417*u,1.829),(.752,.166,.196),'snow')
    curtain(k,2,0.,1.97,2.832,1.331,'snow','brick','chalk',5)
