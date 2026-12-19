"""The carpet weavers' long loom and the northern carvers' rising dragon stem."""
from math import cos, sin, pi, tau

from bastion_standards import standard
from guild_bench import bench, dividers, pin, slats
from nordic_viking_keel import _beast, keel, shield
from siege_fittings import axle, turn
from steppe_nomad import _lodge
from steppe_nomad_workyards import _dye


def _tapestry(k):
    # The warp plane leans back to meet the raised beam. The left-hand web
    # is wound round the bottom roller; the right bay has only been threaded.
    def p(u,h,depth=0.):
        return u,-.129+.101*h-depth,h
    for s in (-1,1):
        u=s*.849
        k.box((u,.093,.091),(.173,.718,.129),'tar')
        k.beam((u,-.11,.121),(u,.116,2.286),.126,.151,'oak',True)
        k.beam((u,.372,.127),(u,.034,1.48),.081,.099,'cut')
        for z in (.404,1.788,2.187):
            k.box(p(u,z),(.157,.191,.064),'reed')
    for h in (.359,1.862,2.056):
        k.box(p(0.,h),(2.016,.145,.132),'cut' if h>2 else 'tar')
    axle(k,-.227,-.128,.422,.999,.109,'madder',12)
    axle(k,.043,-.104,.421,1.72,.077,'cut')
    for i in range(11):
        u=-.695+i*.091
        k.beam(p(u,1.311,.076),p(u,1.864),.016,.017,'linen')
    for i in range(6):
        u=.327+i*.074
        k.beam(p(u,.36),p(u,1.864),.013,.015,'cut' if i%3==0 else 'felt')

    def mat(v,h,d=0.):
        return p(-.707+v*.941,h,.073+(.066*max(0.,1-h))+d)
    for i in range(8):
        a,b=i/8,(i+1)/8
        for lo,hi,m in [(.423,.533,'wine'),(.533,.592,'honey'),(.592,.688,'indigo'),
                        (.688,1.199,'team'),(1.199,1.252,'linen'),(1.252,1.362,'wine')]:
            k.sheet([mat(a,lo),mat(b,lo),mat(b,hi),mat(a,hi)],m)
        for z in (.641,1.305):
            k.panel([mat(a,z,.009),mat((a+b)/2,z-.043,.009),mat(b,z,.009),
                     mat((a+b)/2,z+.043,.009)],'linen')
    # Two-colour stepped diamonds, not stacked duplicate planes.
    for side in (-1,1):
        u=.5+side*.233
        c=mat(u,.945,.013)
        for j in range(4):
            def pt(i,r):
                t=i*pi*.5
                return mat(u+r*.199*cos(t),.945+r*.219*sin(t),.013)
            k.panel([pt(j,1.),pt(j+1,1.),pt(j+1,.67),pt(j,.67)],'linen')
            k.panel([c,pt(j,.535),pt(j+1,.535)],'honey')
    k.beam(p(-.748,1.467,.088),p(.133,1.53,.078),.037,.047,'oak')
    for s in (-1,1):
        k.beam(p(s*.77,1.819),p(s*.716,1.523,.094),.023,.023,'reed')
    k.beam(p(-.74,1.49,.087),p(.742,1.544,.087),.033,.028,'cut')
    dividers(k,.531,.019,2.051,.422)


def _dyers(k):
    x,y=-.961,-.833
    for s in (-1,1):
        for j in (-1,1):
            k.box((x+s*.344,y+j*.393,.607),(.076,.071,1.161),'oak')
        k.box((x+s*.347,y,1.139),(.093,.951,.137),'tar')
    for i in range(10):
        def edge(j,v):
            a=pi*j/10
            return x+.472*cos(a),y+v,1.146+.331*sin(a)
        a,b=-.471,.47
        k.sheet([edge(i,a),edge(i+1,a),edge(i+1,b),edge(i,b)],'felt')
        for j in (a,.019,b):
            k.beam(edge(i,j),edge(i+1,j),.038,.042,'madder' if j==a else 'reed')
    k.box((x,y-.391,1.131),(.848,.087,.103),'cut')
    standard(k,'steppe_nomad',(x-.47,y,1.141),.457,.677,(0.,-1.))
    k.drum((x,y,.018),.238,.22,.047,9,'sill')
    _dye(k,x,y)
    k.pot(x+.184,y-.274,.028,.102,.231,'copper')


def loom(k):
    _lodge(k,-.473,.581,.025,.793,1.226,.719,'madder',.194,14)
    _dyers(k)
    start=len(k.verts)
    _tapestry(k)
    turn(k,start,.348,-.804,-.214)
    # Stretched skeins and a low rack of rug rolls fill the second work court.
    for u in (.489,1.163):
        k.box((u,.792,.797),(.105,.136,1.533),'tar')
        k.box((u,.792,.11),(.179,.508,.156),'cut')
    k.box((.83,.799,1.479),(1.028,.093,.113),'cut')
    standard(k,'steppe_nomad',(.774,.659,1.467),.453,.59)
    for s in (-1,1):
        k.box((.474+s*.258,-1.217,.148),(.077,.212,.226),'tar')
    k.box((.473,-1.221,.271),(.735,.257,.07),'cut')
    axle(k,.632,-1.238,.369,.31,.081,'wine')
    for i in range(4):
        z=.133+i*.198
        axle(k,.824,.664,z,.672-i*.013,.11,('linen','indigo','wine','felt')[i])
        for s in (-1,1):
            axle(k,.824+s*.237,.664,z,.036,.118,'reed',7)


def _stem(k):
    # Unlike the roof beasts this carving is still in the stock: the neck ends
    # in a square tenon and the far eye is missing its inlay.
    x=-.878
    def cut(poly,depth,m):
        if sum(a*d-b*c for (a,b),(c,d) in zip(poly,poly[1:]+poly[:1]))>0:
            poly=poly[::-1]
        k.extrude([(x-u,depth*.5,z) for u,z in poly],(0.,-depth,0.),m)

    cut([(-.127,.973),(.061,.982),(.109,1.225),(.221,1.487),(.076,1.65),
         (-.074,1.39)],.193,'oak')
    cut([(-.042,1.472),(.029,1.763),(.202,1.746),(.423,1.59),(.413,1.465),
         (.23,1.478),(.136,1.513)],.221,'cut')
    cut([(.352,1.452),(.466,1.415),(.521,1.511),(.46,1.615),(.38,1.603)],.233,'oak')
    cut([(.161,1.473),(.252,1.434),(.447,1.353),(.341,1.329),(.146,1.394)],.141,'cut')
    cut([(.312,1.51),(.397,1.489),(.353,1.399)],.074,'fossil')
    for s in (-1,1):
        k.beam((x-.047,s*.088,1.051),(x-.004,s*.096,1.351),.051,.058,'cut')
        k.beam((x-.004,s*.096,1.351),(x-.133,s*.089,1.591),.054,.058,'cut')
        pin(k,x-.198,.111*s,1.635,.076,.047,'shade')
        pin(k,x-.459,.116*s,1.541,.029,.029,'tar')
        k.beam((x-.066,s*.066,1.699),(x+.109,s*.114,1.898),.088,.076,'oak')
        k.beam((x-.122,s*.106,1.718),(x+.081,s*.136,1.787),.069,.065,'cut')
    pin(k,x-.213,-.138,1.63,.049,.023,'gold')
    pin(k,x-.221,-.153,1.63,.022,.019,'tar')
    for i in range(3):
        a=1.164+i*.133
        cut([(-.06,a),(-.19+i*.035,a+.043),(.036,a+.131)],.12,'sand')


def _prow(k):
    # Clinker planks rise towards both ends of a shallow ribbed cradle.
    def plank(u,side,h):
        return .884*u,side*(.209+.095*h)*(1-.84*u*u),.445+.251*h+abs(u)**3*.253
    for s in (-1,1):
        for i in range(8):
            a,b=i*.25-1,i*.25-.75
            k.sheet([plank(a,s,0.),plank(b,s,0.),plank(b,s,1.),plank(a,s,1.)],'oak')
            for h,m in ((.09,'tar'),(.464,'cut'),(.97,'cut')):
                k.beam(plank(a,s,h),plank(b,s,h),.042,.047,m)
    for i in range(5):
        u=-.728+.364*i
        k.beam(plank(u,-1,.06),plank(u,1,.06),.066,.065,'tar')
        for s in (-1,1):
            k.beam(plank(u,s,.016),plank(u,s,1.223),.056,.067,'cut')
    for s in (-1,1):
        k.box((s*.46,.0,.128),(.149,.726,.198),'tar')
        k.box((s*.46,.0,.299),(.116,.149,.34),'oak')
        k.box((s*.46,.0,.44),(.137,.529,.117),'oak')
        k.beam((s*.881,0.,.661),(s*.882,0.,1.121),.138,.119,'oak')
    # One master carving, oversize and still lashed to the stock.
    _stem(k)
    _beast(k,lambda u,v,h:(u,v,h),.875,1.104,1,.729,False)
    k.box((-.886,.0,.92),(.162,.139,.063),'reed')
    k.box((-.884,.0,1.031),(.161,.155,.059),'reed')
    for s in (-1,1):
        shield(k,s*.259,-.281,.61,.118,'madder' if s<0 else 'team')


def carvers(k):
    for x in (-1.138,.076,1.081):
        for y in (.126,1.131):
            k.box((x,y,.222),(.228,.246,.39),'sill')
            k.box((x,y,.888),(.164,.177,1.199),'tar')
            k.box((x,y,1.256),(.189,.195,.058),'iron')
        k.box((x,.637,1.443),(.149,1.362,.142),'oak')
    for y in (.11,1.165):
        k.box((-.029,y,1.393),(2.526,.17,.154),'oak')
        for s in (-1,1):
            k.beam((s*1.107,y,.926),(s*.618,y,1.438),.115,.084,'cut')
    k.box((-.029,1.162,.743),(2.363,.145,1.423),'oak')
    for x in (-1.145,1.112):
        k.box((x,.622,.686),(.126,1.153,1.298),'cut')
        for h in (.248,1.225):
            k.box((x,.631,h),(.177,1.299,.102),'tar')
    # Shutter facing the quay and a pair of spare planks drying under the eaves.
    start=len(k.verts)
    slats(k,0.,0.,.54,.561,.087,.599,'cut')
    turn(k,start,1.167,.618,pi*.5)
    for s in (-1,1):
        k.beam((-.031,1.261,.187),(s*1.128,1.261,1.369),.074,.108,'tar')
        k.box((s*.555,1.312,.432),(.127,.231,.343),'tar')
        k.box((.059,1.396,.448+s*.106),(2.027+.124*s,.078,.194),'cut')
    keel(k,(-.034,.641,1.478),2.695,1.523,.655,.173,
         courses=3,boards=7,grass=5,plain=True)
    for s in (-1,1):
        axle(k,-1.281,.637+s*.107,1.907,.132,.016,'oak',5)
    dividers(k,-1.237,.855,1.248,.627,-pi*.5)
    standard(k,'nordic_viking',(-1.337,.339,1.358),.425,.656,(0.,-1.))
    standard(k,'nordic_viking',(.789,-.054,1.386),.421,.651)
    start=len(k.verts)
    _prow(k)
    turn(k,start,-.042,-.814,-.159)
    bench(k,.737,.529,.534,.309,.449)
    # A smaller carved blank still held between the two dogs of the bench.
    bench(k,-1.036,-1.098,.623,.278,.359,angle=-.224)
    for u in (.639,.942):
        k.box((u,.556,.519),(.094,.162,.137),'oak')
    k.beam((.635,.504,.556),(.972,.556,.713),.098,.109,'cut',True)
    slats(k,-.547,.113,.034,.862,.126,.753,'oak')
