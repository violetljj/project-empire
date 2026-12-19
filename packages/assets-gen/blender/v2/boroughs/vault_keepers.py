"""Old vaults of the north: a ribbed barrel in ashlar, a circle of lockposts."""
from math import cos, sin, pi, tau
from bastion_battery import Front
from bastion_standards import standard
from bastion_armory import shield
from keep_stone import courses, loopholes, oblong, roundel, rake
from nordic_viking_keel import _beast
from vault_balance import chest, seal, weigh, disc


def barrel(k):
    """Lead-covered stone barrel tied to four exterior buttress frames."""
    x=.062
    def pt(i,y,d=0.):
        a=i*pi/16
        return x+(1.116+d)*cos(a),y,1.448+(1.149+d)*sin(a)
    k.extrude([pt(j,1.229) for j in range(17)],(0.,-1.514,0.),'stone')
    for i in range(16):
        k.panel([pt(i,-.304,.019),pt(i,1.277,.019),pt(i+1,1.277,.019),
                 pt(i+1,-.304,.019)],'slate')
        k.beam(pt(i,-.302,.024),pt(i,1.281,.024),.031,.041,'coal')
    for j in range(4):
        y=-.31+j*.529
        r=.097 if j in (0,3) else .064
        for i in range(16):
            k.extrude([pt(i,y+r,-.043),pt(i,y+r,.106),pt(i+1,y+r,.106),
                       pt(i+1,y+r,-.043)],(0.,-2*r,0.),'quarry' if i%3==0 else 'stone')
        for s in (-1,1):
            u=x+s*1.102
            k.beam((u+s*.139,y,.124),(u,y,1.463),.204,.179,'stone')
            k.box((u+s*.108,y,.206),(.249,.253,.291),'sill')
            k.box((u+s*.109,y,.335),(.246,.256,.061),'quarry')
            k.box((u,y,1.391),(.281,.242,.117),'quarry')
    for s in (-1,1):
        k.box((x+s*1.094,.477,1.47),(.093,1.589,.071),'iron')


def fan(k,x,y,z,r):
    """Three high lights behind a deep stone tracery. Local front at y."""
    for i in range(10):
        a,b=i*pi/10,(i+1)*pi/10
        k.panel([(x,y,z),(x+r*cos(a),y,z+r*sin(a)),
                 (x+r*cos(b),y,z+r*sin(b))],'shade')
    k.arch((x,y-.042,z),r,.086,.104,'quarry',n=10)
    for j in (1,2,3,4,5):
        a=j*pi/6
        k.beam((x,y-.048,z),(x+r*cos(a),y-.048,z+r*sin(a)),.028,.046,'cut')
    k.box((x,y-.052,z),(2*r+.195,.141,.077),'stone')
    disc(k,x,y-.123,z+.027,.115)


def strongbox(k):
    x=.062
    shell=oblong(x,.49,1.108,.779,.086)
    courses(k,shell,[(.023,.104,None),(.227,.088,'stone'),(.317,.023,'quarry'),
                     (.418,.0,'stone')])
    loopholes(k,shell,0.,.418,1.347,[0,0,3,0,4,0,3,0],.097,.417,'stone')
    courses(k,shell,[(1.347,0.,None),(1.421,.026,'quarry'),
                     (1.462,.028,'stone')],top=True)
    barrel(k)
    fan(k,x,-.303,1.811,.473)
    # The rear vent and bars over the delivery lane are not another entrance.
    k.arch((x,1.248,1.898),.331,.071,.143,'quarry',rise=.367)
    k.panel([(x+.334*cos(i*pi/10),1.249,1.898+.373*sin(i*pi/10))
             for i in range(10,-1,-1)],'shade')
    for s in (-1,0,1):
        k.box((x+.157*s,1.278,2.069),(.039,.088,.338),'oak')
    k.box((x,1.282,1.882),(.914,.168,.056),'quarry')
    for s in (-1,1):
        for j in range(3):
            t=-.028+.511*j
            k.box((x+s*1.108,t,.607),(.121,.251,.051),'quarry')
            k.box((x+s*1.102,t,1.124),(.142,.212,.072),'sill')
        for j in range(5):
            k.box((x+s*.531,-.391,.324+.212*j),(.229,.207,.183),
                  'quarry' if j%2 else 'stone')
    # The short spiral access to the archives retains the old west silhouette.
    pier=roundel(-1.058,.712,8)
    courses(k,pier,[(.023,.349,None),(.247,.331,'stone'),(.368,.271,'quarry'),
                    (1.379,.27,'stone'),(1.456,.284,'quarry')])
    loopholes(k,pier,.284,1.456,1.988,1,.067,.248,'stone')
    courses(k,pier,[(1.988,.284,None),(2.08,.323,'quarry'),
                    (2.147,.352,'oak'),(2.336,.186,'slate'),
                    (2.825,.033,'coal')],top=True)
    k.drum((-1.058,.712,2.804),.047,.006,.133,7,'gold')
    for s in (-1,1):
        k.box((x+s*.541,-.363,.738),(.178,.203,1.178),'stone')
        for z in (.251,.967,1.278):
            k.box((x+s*.55,-.366,z),(.219,.228,.097),'quarry')
    k.arch((x,-.37,1.287),.477,.133,.181,'quarry',rise=.406)
    seal(k,x,-.32,.168,.894,1.174,wood='oak')
    rake(k,x,-1.023,.798,.551,.129,3)
    standard(k,'west_europe',(.892,-.455,1.692),.378,.781)
    standard(k,'west_europe',(-.776,-.46,1.692),.357,.729)
    standard(k,'west_europe',(.062,1.351,1.688),.588,.871,(-1.,0.))
    weigh(k,.882,-.953,h=1.444,angle=-.639)
    chest(k,-.899,-1.039,angle=-.492)


def turf(k,x,y):
    """Three living courses of turf over tarred shakes with a ridged beast vent."""
    ring=roundel(x,y,12)
    levels=[(1.702,1.313,None),(1.788,1.347,'tar'),(1.874,1.342,'cut'),
            (1.911,1.358,'moss_tile'),(2.169,.924,'moss_tile'),
            (2.191,.971,'oak'),(2.448,.547,'moss_tile'),(2.471,.597,'cut'),
            (2.651,.331,'moss_tile'),(2.734,.344,'tar')]
    courses(k,ring,levels,bottom=True,top=True)
    for i in range(12):
        a=(i-.5)*tau/12
        def point(r,h):
            return x+r*sin(a),y-r*cos(a),h
        k.beam(point(1.363,1.897),point(.337,2.674),.063,.071,'tar')
        if i in (1,2,8,9,11):
            k.shrub(*point(1.017,2.098),.109,None)
    k.box((x,y,2.784),(.691,.236,.119),'oak')
    def head(u,v,h):
        return x+u,y+v,h
    _beast(k,head,-.274,2.816,-1,.891,True)
    _beast(k,head,.274,2.817,1,.779,False)
    for s in (-1,1):
        k.box((x+s*.145,y,2.799),(.074,.251,.137),'cut')
        k.beam((x+s*.227,y,2.756),(x,y-s*.36,2.638),.043,.047,'tar')
    # Scalloped strips follow the courses rather than cutting across their hips.
    for a in range(12):
        u,v=(a-.5)*tau/12,(a+.5)*tau/12
        for r,z,m in [(.941,2.19,'tar'),(1.331,1.886,'cut')]:
            k.beam((x+r*sin(u),y-r*cos(u),z),(x+r*sin(v),y-r*cos(v),z),
                   .047,.062,m)


def ring_hall(k):
    x,y=.043,.111
    outer=roundel(x,y,12)
    def shell(r,z):
        return [(u,max(-.856,v),h) for u,v,h in outer(r,z)]
    courses(k,shell,[(.021,1.323,None),(.191,1.267,'stone'),(.396,1.121,'stone'),
                     (.456,1.156,'quarry'),(.534,1.163,'tar'),
                     (.646,1.087,'cut'),(1.169,1.066,'oak'),
                     (1.289,1.087,'tar'),(1.479,1.092,'shade'),
                     (1.622,1.112,'cut'),(1.715,1.263,'tar')],top=True)
    start=shell(1.099,.511)
    for i,(p,q) in enumerate(zip(start,start[1:]+start[:1])):
        if i in (0,1,11):
            continue
        f=Front(p,q)
        u=-f.length*.5
        k.beam(f(u,.096,.32),f(u,.009,1.711),.106,.112,'tar')
        k.beam(f(u,-.009,1.207),f(u,.18,1.719),.074,.082,'oak')
        f.bar(k,0.,0.,1.023,f.length,.092,.082,'cut')
        if i in (2,4,5,7,8,10):
            shield(k,f,.0,.071,1.096,.199,'madder' if i%2 else 'team')
        if i in (3,6,9):
            f.hang(k,'nordic_viking',1.571,.384,.779,out=.113)
    turf(k,x,y)
    # Cut a broad square porch into the circular base. The deep sill is
    # raised above damp ground, on the same bedding as the lockposts.
    for s in (-1,1):
        k.box((x+s*.53,-.745,.735),(.197,.552,1.369),'tar')
        k.box((x+s*.53,-.798,.261),(.24,.519,.345),'stone')
        for h in (.489,1.214):
            k.box((x+s*.53,-.839,h),(.227,.438,.091),'cut')
        k.beam((x+s*.541,-1.012,1.303),(x-s*.091,-1.058,1.933),.083,.086,'oak')
        k.beam((x+s*.579,-1.31,1.453),(x-s*.125,-1.312,1.889),.063,.071,'cut')
        k.beam((x+s*.533,-1.123,.983),(x+s*.533,-1.25,1.443),.083,.087,'oak')
    k.box((x,-.89,1.389),(1.373,.373,.183),'tar')
    k.roof((x,-.891,1.467),1.371,.813,.321,'coal','oak',hip=.201,axis='y')
    seal(k,x,-.921,.288,.858,.977,edge='cut')
    k.box((x,-1.27,1.506),(1.191,.103,.085),'tar')
    for s in (-1,1):
        k.box((x+s*.482,-1.049,.467),(.202,.081,.101),'cut')
        for h in (.587,.748,.908):
            k.box((x+s*.522,-1.075,h),(.088,.077,.084),'iron')
    rake(k,x,-1.464,.638,.418,.247,4,'quarry','stone')
    weigh(k,-.944,-1.026,arm=.369,angle=-.689,h=1.544)
    chest(k,.988,-1.066,angle=.292)
