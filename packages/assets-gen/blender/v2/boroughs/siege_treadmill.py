"""The Crescent: tread-driven sling crane, wind scoop and unshod ram bed."""
from math import cos, sin, tau

from bastion_standards import standard
from desert_oasis import _room, _shade, _wind
from siege_fittings import axle, block, carriage, coil, wheel


def _tower(k):
    _room(k,-.814,.837,1.027,1.014,1.429)
    _wind(k,-.919,.875,1.372,.623,2.458)
    for i in range(3):
        y = .578+i*.279
        k.box((-1.338,y,.785),(.041,.158,.585),'shade')
        k.box((-1.353,y,.768),(.049,.064,.58),'oak')
        k.box((-1.345,y,.497),(.067,.213,.056),'plaster')
    k.door(-.765,.318,.023,.441,.893)
    k.arch((-.765,.314,.934),.236,.083,.13,'lime',7,.193)
    k.box((-.761,.308,.945),(.519,.127,.085),'plaster')
    # A single trapezoidal sail, higher at the attachment on the hoist.
    fore=(.018,.197,1.657),(1.274,.373,1.45)
    aft=(-.412,1.21,1.498),(1.172,1.194,1.771)
    _shade(k,*fore,*aft,.174,'linen')
    for x,y,z in (*fore,aft[1]):
        k.box((x,y,.166),(.145,.148,.274),'lime')
        if y>1.:
            k.beam((x,y,.232),(x,y,z+.077),.098,.091,'oak')
    k.beam((-.398,1.185,1.474),(1.175,1.182,1.73),.087,.073,'cut')
    k.box((.421,1.255,.253),(1.552,.137,.451),'sand')
    k.box((.413,1.255,.469),(1.667,.161,.069),'chalk')
    standard(k,'desert_oasis',(-1.426,.902,1.337),.438,.637,(0.,-1.))


def _crane(k,x,y):
    for s in (-1,1):
        u=x+s*.895
        k.box((u,y,.14),(.224,1.424,.222),'tar')
        k.box((u,y,1.106),(.187,.182,1.930),'oak')
        k.box((u,y,.376),(.201,.199,.107),'iron')
        k.box((u,y,1.844),(.204,.203,.093),'cut')
        for v in (-1,1):
            k.beam((u,y+v*.641,.191),(u,y+v*.031,1.383),.116,.121,'cut')
            k.box((u,y+v*.601,.132),(.233,.096,.201),'iron')
        k.beam((u,y,1.453),(u-s*.347,y,2.071),.114,.118,'tar')
    k.box((x,y,2.061),(2.317,.206,.206),'oak')
    for s in (-1,1):
        k.box((x+s*.895,y,2.081),(.098,.253,.232),'reed')
    k.box((x,y,2.166),(2.345,.243,.045),'cut')
    # Narrow tread boards join two flanges. The outer spoke ends take the thrust.
    wheel(k,-1.272,y,.853,.597,tyre='oak',heavy=True)
    wheel(k,-.997,y,.853,.597,tyre='tar')
    for i in range(14):
        a=tau*i/14
        k.beam((-1.316,y+.512*cos(a),.853+.512*sin(a)),
               (-.933,y+.512*cos(a),.853+.512*sin(a)),.079,.078,
               'cut' if i%4 else 'oak')
    axle(k,-.961,y,.853,.981,.069,'tar')
    coil(k,-.818,y,.853,.217,.133)
    k.beam((-.82,y-.124,.854),(-.716,y-.152,2.037),.031,.03,'reed')
    k.beam((-.716,y-.152,2.037),(x,y-.152,2.037),.034,.032,'reed')
    for u in (-.716,x):
        k.box((u,y-.097,2.027),(.138,.238,.169),'iron')
        axle(k,u,y-.154,2.032,.163,.079,'gold')
    for s in (-1,1):
        k.beam((x,y-.136+s*.073,2.031),(x,y-.112+s*.079,1.589),.032,.032,'reed')
    block(k,x,y-.112,1.575,.102)
    standard(k,'desert_oasis',(x+.803,y-.218,2.023),.411,.684)


def _ram(k,x,y):
    z=carriage(k,x,y,.946,.884,.259,tyre='tar',deck=False)
    for v in (-1,1):
        for s in (-1,1):
            k.beam((x+s*.338,y+v*.401,z-.031),(x+s*.236,y+v*.394,z+.347),.107,.097,'oak')
            k.box((x+s*.232,y+v*.393,z+.31),(.126,.168,.118),'iron')
        k.box((x,y+v*.393,z+.218),(.533,.099,.091),'tar')

    # A turned bronze shoe is slipped over the end of the cedar. No roof or
    # front wall hides the two slings from the three-quarter view.
    def ring(v,r):
        return [(x+r*cos(i*tau/10),y+v,1.043+r*sin(i*tau/10)) for i in range(10)]
    a=ring(.789,.118)
    k.panel(a[::-1],'cut')
    for v,r,m in ((.704,.148,'tar'),(.536,.149,'iron'),(.49,.145,'gold'),
                  (-.438,.169,'cut'),(-.498,.177,'tar'),(-.566,.194,'gold'),
                  (-.726,.204,'iron'),(-.767,.186,'gold'),(-.857,.098,'sill'),
                  (-.894,.063,'iron')):
        b=ring(v,r)
        k.join(a,b,m)
        a=b
    k.panel(a,'iron')
    for v in (-.325,.291):
        k.join(ring(v+.046,.143),ring(v+.041,.183),'cut')
        k.join(ring(v+.041,.183),ring(v-.041,.183),'reed')
        k.join(ring(v-.041,.183),ring(v-.046,.142),'cut')
        for s in (-1,1):
            k.beam((x+s*.166,y+v,1.026),(x,y-.003,1.491),.039,.036,'reed')


def build(k):
    _tower(k)
    _crane(k,.288,-.453)
    _ram(k,.288,-.555)
    k.crate(.376,.694,.027,.389,.327,.316)
    k.crate(.755,.723,.027,.276,.397,.271)
