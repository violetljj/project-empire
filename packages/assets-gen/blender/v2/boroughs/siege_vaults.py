"""The Straits: a barrel-vaulted proof house for a bronze-banded bombard."""
from math import pi, cos, sin, tau

from bastion_standards import standard
from byzantine_med import _block, _walk
from siege_fittings import axle, carriage, coil, turn


def _proof_house(k,x):
    for s in (-1,1):
        u=x+s*.824
        _block(k,u,.532,.026,.254,1.636,1.312)
        for y in (-.234,1.273):
            _block(k,u,y,.024,.334,.254,1.327,'plaster')
            k.box((u,y,1.314),(.421,.309,.073),'fossil')
    # Sweep an unbroken section around the tunnel. The ribs, intrados and
    # terracotta covering share their boundaries, no radial walls inside.
    def tile(r, y, t):
        return x+cos(t)*r,y,1.315+sin(t)*(r-.032)

    for i in range(14):
        a=i*pi/14
        b=(i+1)*pi/14
        glaze='terra' if i%4 else 'umber_tile'
        stone='fossil' if i%3 else 'lime'
        v, r = -.368, .694
        for y,w,m in ((-.232,.694,'chalk'),(-.226,.724,'chalk'),
                      (1.285,.724,'brick'),(1.293,.703,'lime'),(1.415,.703,'lime'),
                      (1.415,.941,'lime'),(1.296,.941,'lime'),(1.285,.927,'brick'),
                      (.679,.927,glaze),(.676,.952,'brick'),(.589,.952,'umber_tile'),
                      (.586,.927,'brick'),(-.226,.927,glaze),(-.231,.958,'brick'),
                      (-.368,.958,'chalk'),(-.368,.694,'lime')):
            k.panel([tile(r,v,a),tile(r,v,b),tile(w,y,b),tile(w,y,a)],m)
            v,r=y,w
        # Projecting voussoirs flanking the recessed brick ring.
        k.extrude([tile(.759,-.351,a+.011), tile(.964,-.351,a+.011),
                   tile(.964,-.351,b-.011),tile(.759,-.351,b-.011)],
                  (0.,-.041,0.),stone)
    k.box((x,-.355,2.147),(.221,.154,.246),'fossil')
    k.box((x,-.439,2.157),(.071,.056,.178),'wine')
    k.box((x,-.447,2.159),(.154,.059,.054),'wine')

    # Barrel slings fall to the trunnions from a capstan seated in both jambs.
    k.box((x,-.153,1.347),(1.811,.137,.164),'tar')
    axle(k,x,-.195,1.513,1.454,.056)
    coil(k,x,-.195,1.517,.542,.118)
    for s in (-1,1):
        k.box((x+s*.417,-.199,1.463),(.092,.147,.28),'oak')
        k.beam((x+s*.212,-.28,1.493),(x+s*.269,-.354,.823),.044,.042,'reed')
    standard(k,'byzantine_med',(x+.819,-.459,1.223),.426,.754)


def _bronze(k,x):
    h=carriage(k,x,-.387,1.108,.876,.286,wood='oxblood',deck=False)
    for s in (-1,1):
        k.beam((x+s*.327,.163,h+.057),(x+s*.327,-.898,h+.27),.144,.21,'oak')
        k.beam((x+s*.394,.127,h+.065),(x+s*.394,-.829,h+.262),.043,.099,'iron')
        k.box((x+s*.322,-.36,.694),(.175,.213,.31),'tar')
        k.box((x+s*.322,-.36,.835),(.184,.252,.068),'gold')
    axle(k,x,-.36,.797,.917,.072)
    for s in (-1,1):
        axle(k,x+s*.447,-.36,.797,.075,.094,'gold')
    def ring(v,r):
        # Positive station out towards the street, with a shallow elevation.
        return [(x+r*cos(i*tau/12),-.36-.98*v+.18*r*sin(i*tau/12),
                 .823+.18*v+.98*r*sin(i*tau/12)) for i in range(12)]
    a=ring(-.766,.111)
    k.panel(a[::-1],'tar')
    for v,r,m in ((-.707,.205,'iron'),(-.589,.264,'gold'),(-.508,.268,'sill'),
                  (-.412,.259,'iron'),(-.361,.254,'gold'),(-.094,.231,'smoke'),
                  (-.082,.257,'gold'),(.044,.255,'gold'),(.06,.226,'iron'),
                  (.479,.196,'smoke'),(.533,.201,'gold'),(.751,.187,'iron'),
                  (.823,.238,'gold'),(.907,.242,'sill'),(.968,.203,'gold'),
                  (.968,.149,'sill'),(.777,.146,'shade')):
        b=ring(v,r)
        k.join(a,b,m)
        a=b
    k.panel(a,'shade')


def _arcade(k):
    start=len(k.verts)
    _walk(k,[-1.174,-.288,.599],0.,.025,.663,1.076,.118,.194)
    turn(k,start,-1.203,.025,-pi*.5)
    _block(k,-.827,1.17,.024,.866,.237,1.079)
    _block(k,-.567,-.217,.024,.21,.903,1.079)
    k.box((-.882,.303,1.112),(.981,2.049,.134),'chalk')
    k.roof((-.898,.298,1.17),1.117,2.235,.246,'terra','umber_tile',.38,axis='y')
    standard(k,'byzantine_med',(-1.43,.062,1.121),.478,.719,(0.,-1.))
    # Dry shot, two deep behind a stop bar.
    for i in range(4):
        for j in (0,1):
            x,y=-1.022+j*.234,-1.114+i*.244
            k.drum((x,y,.026),.067,.126,.099,8,'iron')
            k.dome((x,y,.123),.126,.132,8,'smoke',2)
    k.box((-.897,-1.22,.105),(.677,.086,.157),'oak')
    for u in (-1.143,-.646):
        k.box((u,-.924,.13),(.081,.637,.2),'tar')
    for i in range(3):
        k.drum((-.906,-.982+i*.242,.177),.083,.127,.129,8,'iron')
        k.dome((-.906,-.982+i*.242,.304),.127,.118,8,'sill',2)


def build(k):
    x=.367
    _proof_house(k,x)
    _arcade(k)
    _bronze(k,x)
