"""Three estuaries: tidal grille, crescent of earth and the prow of a longship."""
from math import cos, sin, pi, tau

from bastion_battery import Front, battery, belt, hinged
from bastion_standards import standard
from harbor_ordnance import gun, hatch, hawsers, light
from nordic_viking_keel import keel, shield
from siege_fittings import axle
from steppe_nomad import _tug


def _lantern(k,x,y):
    # Octagonal watch shaft sits *beside* the tunnel, leaving the raised bars visible.
    lo=.026
    r=.467
    for h,t,m in ((.183,.484,'stone'),(.272,.489,'sill'),(.889,.429,'stone'),
                  (1.347,.406,'quarry'),(1.955,.37,'stone'),(2.028,.402,'sill'),
                  (2.135,.48,'quarry'),(2.205,.466,'chalk')):
        k.drum((x,y,lo),r,t,h-lo,8,m)
        lo,r=h,t
    for i in range(8):
        u,v=cos(i*pi/4),sin(i*pi/4)
        def p(r,z):
            return x+r*u,y+r*v,z
        k.beam(p(.373,2.151),p(.392,2.685),.071,.081,'oak')
        k.beam(p(.355,1.814),p(.467,2.103),.068,.082,'sill')
        k.beam(p(.506,2.722),p(.119,3.084),.042,.041,'iron')
        if i in (0,1,2,3,7):
            k.beam(p(.456,.816),p(.437,1.128),.07,.084,'shade')
    k.drum((x,y,2.632),.469,.52,.091,12,'tar')
    k.drum((x,y,2.713),.516,.341,.141,12,'slate')
    k.drum((x,y,2.853),.341,.11,.244,12,'coal')
    k.drum((x,y,3.084),.113,.066,.066,8,'gold')
    k.drum((x,y,3.145),.069,0.,.114,8,'iron')
    light(k,x,y,2.194,.153)
    k.box((x-.451,y+.056,2.129),(.119,.403,.094),'tar')
    standard(k,'west_europe',(x-.561,y+.088,2.141),.372,.525,(0.,-1.))


def _tunnel(k):
    for s in (-1,1):
        x=s*.618
        def pier(w,d,z):
            u=w/2
            v=d/2
            return [(x+a,-.176+b,z) for a,b in
                    [(-u+.059,-v),(u-.059,-v),(u,-v+.092),(u,v-.092),
                     (u-.059,v),(-u+.059,v),(-u,v-.092),(-u,-v+.092)]]
        a=pier(.65,1.068,.027)
        k.panel(a[::-1],'stone')
        for w,d,h,m in ((.679,1.105,.192,'sill'),(.632,1.072,.273,'stone'),
                        (.531,.943,1.123,'stone'),(.601,.986,1.186,'sill'),
                        (.592,.983,1.322,'quarry')):
            b=pier(w,d,h)
            k.join(a,b,m)
            a=b
        k.panel(a,'stone')
        k.box((s*.363,-.686,.343),(.128,.176,.626),'quarry')
        k.box((s*.363,-.692,.619),(.162,.205,.088),'chalk')
        for i in (0,1):
            k.box((x,-.703,.601+i*.22),(.087,.067,.168),'shade')
        k.box((x,-.727,.71),(.154,.086,.067),'sill')
        k.box((x,-.721,.455),(.122,.109,.064),'quarry')

    # Through-vault: intrados continues into both flanking piers.
    for i in range(12):
        def point(j):
            a=j*pi/12
            return .304*cos(a),.282,.633+.309*sin(a)
        u,v=point(i),point(i+1)
        k.extrude([v,u,(*u[:2],1.302),(*v[:2],1.302)],(0.,-.946,0.),'sill')
    k.arch((0.,-.704,.637),.307,.124,.131,'chalk',11,.312)
    for i in range(7):
        k.box(((i-3)*.095,-.029,.719),(.035,.049,.616),'iron')
    for z in (.531,.773):
        k.box((0.,-.046,z),(.749,.056,.047),'tar')
    k.box((0.,-.696,1.02),(.134,.21,.218),'quarry')


def sea_gate(k):
    _tunnel(k)
    k.box((0.,-.166,1.346),(1.829,1.053,.134),'chalk')
    for s in (-1,1):
        k.box((s*.83,-.17,1.527),(.131,1.051,.256),'sill')
        for v in (-.619,.257):
            k.box((s*.824,v,1.619),(.168,.177,.362),'quarry')
        k.box((s*.494,-.675,1.463),(.727,.104,.152),'sill')
    k.box((-.011,-.675,1.616),(.221,.146,.443),'stone')
    k.box((-.013,-.677,1.83),(.242,.172,.06),'chalk')
    _lantern(k,-.318,.456)
    gun(k,-.413,-.294,1.411,-.385,.978)
    gun(k,.379,-.28,1.411,.444,1.025)
    standard(k,'west_europe',(.579,-.796,1.372),.388,.562)
    jetty=Front((-.889,.321),(-.889,-.653))
    hawsers(k,jetty,.011,.594,.555,out=-.058)
    for s in (-1,1):
        jetty.bar(k,.011+s*.278,.014,.572,.121,.099,.284,'tar')
        jetty.bar(k,.011+s*.278,.028,.665,.157,.131,.049,'iron')
        jetty.bar(k,.011+s*.278,.034,.631,.146,.113,.034,'reed')
    hatch(k,.417,.165,1.413,w=.377,d=.262)


def _watch(k,x,y):
    k.drum((x,y,.948),.41,.379,1.087,8,'oak')
    for i in range(8):
        a=pi*i/4
        def post(r,h):
            return x+r*cos(a),y+r*sin(a),h
        k.beam(post(.397,.943),post(.381,2.094),.067,.084,'cut')
        k.beam(post(.365,2.125),post(.387,2.607),.068,.073,'tar')
        k.beam(post(.397,1.856),post(.454,2.078),.052,.057,'tar')
    k.drum((x,y,1.967),.378,.48,.126,8,'tar')
    k.drum((x,y,2.074),.48,.483,.096,8,'cut')
    k.drum((x,y,2.166),.453,.44,.034,8,'oak')
    for z,b,h,r,m in ((2.552,.494,.081,.552,'felt'),(2.632,.552,.083,.443,'madder'),
                      (2.714,.443,.103,.319,'felt'),(2.816,.319,.222,.107,'felt'),
                      (3.033,.122,.056,.059,'gold')):
        k.drum((x,y,z),b,r,h,16,m)
    for i in range(8):
        a=pi*i/4
        for b,c,h,t in ((.55,.321,2.634,2.82),(.321,.084,2.82,3.062)):
            k.beam((x+b*cos(a),y+b*sin(a),h),(x+c*cos(a),y+c*sin(a),t),.023,.022,'cut')
    light(k,x,y,2.195,.133)
    _tug(k,x,y,3.046,.634)
    k.beam((x+.115,y,3.358),(x+.113,y-.048,3.202),.024,.025,'reed')
    standard(k,'steppe_nomad',(x-.517,y,2.089),.371,.558,(0.,-1.))
    standard(k,'steppe_nomad',(x,y-.523,2.097),.393,.536)


def larch(k):
    # Timber walers bind the radial piles to the packed earth. Keep the full
    # weighted half-ring and high felt peak specified for this coastal garrison.
    angles=[-.075-pi+i*(pi+.15)/16 for i in range(17)]
    def pt(r,a,h):
        return r*cos(a),.058+r*sin(a),h
    plan=[pt(.965,a,0.)[:2] for a in angles]+[(.841,.886),(-.841,.886)]
    profile=[(.023,1.,''),(.216,1.,'sill'),(.608,.928,'loam'),
             (.902,.89,'sand'),(.971,.911,'tar'),(1.027,.891,'cut')]
    battery(k,plan,profile,[0]*len(plan))
    belt(k,plan,1.01,.882,.114,.188,'oak',cap='cut')
    for i,a in enumerate(angles):
        z=1.235+.027*sin(i*1.7)
        k.beam(pt(.919,a,.227),pt(.869,a,z),.11,.114,'oak' if i%3 else 'cut',True)
        k.drum(pt(.869,a,z-.034),.071,.053,.048,7,'cut')
    for a,b in zip(angles,angles[1:]):
        for z,r in ((.531,.944),(1.065,.884)):
            k.beam(pt(r,a,z),pt(r,b,z),.076,.082,'tar')
    _watch(k,-.169,.396)
    for s in (-1,1):
        gun(k,s*.319,-.281,1.026,s*.556,.916,trim='sill',binding='reed')
    hatch(k,.497,.32,1.025,w=.304)
    rear=Front((.808,.799),(-.808,.799))
    hinged(k,rear,-.211,.044,.379,.748,out=.052)
    for u in (-.693,.351,.638):
        k.beam(rear(u,.075,.112),rear(u,-.013,1.228),.081,.096,'oak')
    for s in (-1,1):
        k.beam(rear(.436,.029,.944),rear(.449+s*.26,.029,.436),.079,.072,'cut')
    hawsers(k,Front((-.382,-.77),(.382,-.77)),0.,.899,.513,out=.057)


def fjord(k):
    # Cutwater rather than a square tower. The side cheeks project in front of
    # the hall, doubling as mounts for the tackle that hauls the harbour boom.
    plan=[(-.912,-.46),(-.641,-.761),(.042,-.96),(.666,-.711),
          (.902,-.415),(.884,.768),(.736,.868),(-.813,.84),(-.927,.675)]
    faces=battery(k,plan,[(.021,1.,''),(.182,1.,'stone'),(.66,.922,'sill'),
                          (.719,.948,'tar'),(.906,.874,'oak'),(.964,.941,'cut')],
                  [0]*len(plan))
    belt(k,plan,.954,.921,.081,.18,'tar',cap='cut')
    for i in (0,1,2,3):
        f=faces[i]
        for s in (-1,1):
            u=s*f.length*.312
            k.beam(f(u,.042,.17),f(u,0.,1.163),.081,.089,'tar')
        f.bar(k,0.,.022,.711,f.length+.032,.071,.077,'oak')
    for x in (-.673,.646):
        for y in (.043,.623):
            k.box((x,y,1.317),(.123,.132,.783),'tar')
            k.beam((x,y,1.245),(x*.53,y,1.639),.087,.097,'cut')
        k.box((x,.332,1.339),(.086,.581,.723),'oak')
        k.box((x,.332,1.644),(.16,.824,.122),'cut')
    k.box((0.,.634,1.295),(1.298,.093,.715),'oak')
    for y in (.048,.608):
        k.box((0.,y,1.646),(1.582,.135,.135),'tar')
    keel(k,(-.012,.349,1.674),1.708,1.128,.417,.116,beast=.469,tail=True,
         courses=2,boards=5,grass=0,plain=True)
    for s in (-1,1):
        axle(k,-.826,.349+s*.083,1.957,.127,.021,'oak',5)
        gun(k,s*.341,-.266,.961,s*.33,.982,wood='cut',sleeve='iron',binding='sill')
        shield(k,s*.377,-.817,.755,.155,'team' if s<0 else 'madder')
    standard(k,'nordic_viking',(-.858,.327,1.627),.46,.601,(0.,-1.))
    hawsers(k,faces[8],.041,.742,.617,out=-.037)
    hinged(k,faces[6],-.204,.044,.376,.708,out=.026)
    for s in (-1,1):
        x=s*.438
        k.beam((x,.711,.981),(x+.127*s,.7,1.663),.074,.084,'tar')
        k.beam((.005,.693,1.031),(x,.693,1.593),.063,.08,'cut')
        faces[6].bar(k,.469*s,.036,.831,.116,.118,.318,'tar')
    k.box((.021,-.88,1.127),(.09,.096,.37),'tar')
    light(k,.021,-.88,1.306,.082)
