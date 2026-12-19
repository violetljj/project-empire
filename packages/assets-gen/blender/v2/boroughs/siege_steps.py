"""Sun terraces: step-jointed gate, reed thatch and a forked throwing engine.

Stock comes down the stone steps on the left. The throwing arm is dressed
with the same green axle bindings as on the solar army's field carriages.
"""
from math import cos, sin, tau

from bastion_standards import standard
from meso_sun_stone import agave, coping, palapa, pier, stairs, taper
from siege_fittings import axle, carriage, turn


def _dais(k):
    taper(k,-.886,.324,.024,1.037,2.059,.262,'sill',.068,.082)
    taper(k,-.886,.324,.279,.985,2.029,.157,'lime')
    coping(k,-.885,-.668,.43,.977,.171,.088,4)
    stairs(k,-.877,-1.27,.026,.629,.596,.457,5,.095)
    for x in (-1.19,-.556):
        for v in (-.401,1.074):
            pier(k,x,v,.424,1.021,.177,'turquoise')
        k.box((x,.331,1.443),(.177,1.801,.126),'tar')
    # A side screen of reed stakes stops stray stone chips.
    for i in range(11):
        k.box((-1.216,-.275+i*.121,.769),(.098,.103,.671+i%3*.043),'cut')
    for z in (.544,.906):
        k.box((-1.252,.346,z),(.084,1.382,.073),'oak')
    # The ridge runs along the length of the bay. Wrapping the long eave
    # over a short ridge pinches the uppermost reed rolls inside out.
    start = len(k.verts)
    palapa(k,0.,0.,1.511,2.174,1.16,.576,1.09)
    k.verts[start:] = [(-.884-y,.339+x,z) for x,y,z in k.verts[start:]]
    standard(k,'meso_sun',(-1.38,.303,1.416),.585,.74,(0.,-1.))
    k.crate(-.829,.83,.431,.397,.381,.347)
    k.crate(-.837,.417,.431,.312,.34,.29)


def _lintel(k):
    for x in (-.223,1.092):
        taper(k,x,.968,.022,.563,.792,.283,'sill',.051,.074)
        taper(k,x,.968,.298,.49,.71,.91,'lime',.056)
        k.box((x,.942,1.198),(.438,.727,.102),'turquoise')
        taper(k,x,.943,1.235,.436,.695,.205,'chalk',-.066)
        taper(k,x,.942,1.437,.576,.769,.132,'fossil',-.046)
    taper(k,.432,.955,1.554,2.014,.856,.252,'lime',.031,.03)
    k.box((.432,.941,1.726),(1.981,.872,.086),'jade')
    coping(k,.432,.939,1.798,2.039,.967,.113,7)
    for s in (-1,1):
        k.box((.432+s*.462,.942,1.999),(.326,.531,.182),'fossil')
        for j in range(3):
            k.box((.432+s*(.448+j*.176),.49,1.68),(.094,.078,.129),'honey')
    # The ray tips sit above the parapet; the stone boss is visible from both ends.
    k.box((.432,.932,2.012),(.655,.629,.279),'sill')
    k.box((.432,.905,2.165),(.393,.65,.168),'lime')
    k.drum((.432,.914,2.233),.084,.064,.059,6,'gold')
    for s in (-1,1):
        k.box((.432,.925+s*.328,2.045),(.128,.062,.52),'sand')
        k.box((.432,.925+s*.338,2.047),(.526,.067,.121),'sand')
        u=.925+s*.372
        ring=[(.432+.178*cos(i*tau/12),u,2.046+.178*sin(i*tau/12)) for i in range(12)]
        k.extrude(ring[::s],(0.,-s*.041,0.),'gold')
    standard(k,'meso_sun',(1.097,.465,1.211),.418,.729)


def _spoon(k):
    # The shallow cane cup tips towards the stop beam.
    def ring(r,h):
        return [(r*cos(i*tau/10),.385+.813*r*sin(i*tau/10)-h*.582,
                 1.656+.582*r*sin(i*tau/10)+h*.813) for i in range(10)]
    a=ring(.077,-.161)
    k.panel(a[::-1],'oak')
    for r,h,m in [(.187,-.067,'oak'),(.237,.011,'cut'),(.233,.078,'reed'),
                  (.192,.082,'gold'),(.161,-.01,'loam'),(.093,-.061,'tar')]:
        b=ring(r,h)
        k.join(a,b,m)
        a=b
    k.panel(a,'tar')


def _engine(k):
    z=carriage(k,0.,0.,1.051,.951,.246,tyre='tar')
    for s in (-1,1):
        for t in (-1,1):
            k.beam((s*.356,t*.611,z-.041),(s*.291,-.151,.912),.119,.127,'oak')
            for n in (-1,1):
                k.beam((s*.218,t*.462+n*.039,z+.026),
                       (s*.438,t*.49+n*.039,z-.125),.047,.042,'turquoise')
        k.box((s*.328,-.532,z+.302),(.105,.134,.663),'tar')
        k.box((s*.322,-.532,z+.488),(.135,.163,.077),'turquoise')
        axle(k,s*.298,-.151,.901,.144,.146,'jade')
    axle(k,0.,-.151,.901,.973,.094,'cut')
    k.box((0.,-.532,z+.588),(.84,.169,.132),'cut')
    k.beam((0.,-.411,.571),(0.,.289,1.519),.172,.184,'cut',True)
    for s in (-1,1):
        k.beam((s*.043,.138,1.313),(s*.151,.436,1.571),.062,.068,'tar')
        axle(k,s*.207,-.151,.9,.072,.139,'reed')
        k.beam((s*.044,.261,1.473),(s*.204,.559,z+.146),.022,.022,'reed')
        k.box((s*.208,.554,z+.044),(.127,.108,.226),'tar')
    _spoon(k)
    k.box((0.,.541,z+.147),(.674,.083,.109),'cut')
    for x in (-.109,.115):
        k.drum((x,.219,z-.014),.082,.104,.135,7,'stone')
        k.dome((x,.219,z+.109),.109,.088,7,'sill',2)


def build(k):
    _dais(k)
    _lintel(k)
    start = len(k.verts)
    _engine(k)
    turn(k,start,.37,-.374,-.286)
    agave(k,-1.306,-.816,.026,.173)
    agave(k,1.205,-.853,.025,.182)
