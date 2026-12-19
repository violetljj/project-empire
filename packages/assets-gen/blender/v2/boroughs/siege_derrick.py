"""Ironforge: the walking beam of the pipe foundry.

The large wheel is on the windlass, below the pivot. Five barrels are coming
off the slinging bench together, still a hand's breadth above the carriage.
"""
from math import cos, sin, tau

from bastion_standards import standard
from ironforge_guild_works import bank, flue
from siege_fittings import axle, block, carriage, coil, skids, stack, wheel


def _barrels(k, x, y, z):
    def pipe(u):
        def ring(v, r):
            return [(u+r*cos(i*tau/8), y+v, z+r*sin(i*tau/8)) for i in range(8)]
        # Recessed, blackened muzzles. The pipes taper into the collars.
        a = ring(.392,.069)
        k.panel(a[::-1], 'tar')
        for v,r,m in ((.316,.084,'iron'),(.239,.085,'gold'),(-.308,.064,'iron'),
                      (-.374,.085,'sill'),(-.466,.083,'iron'),(-.466,.051,'gold'),
                      (-.392,.048,'shade')):
            b = ring(v,r)
            k.join(a,b,m)
            a = b
        k.panel(a,'shade')
    for i in range(-2,3):
        pipe(x+i*.184)
    for d in (-1,1):
        v = y+d*.211
        k.box((x,v,z-.099),(.952,.103,.079),'oak')
        k.box((x,v,z+.073),(.927,.062,.042),'gold')
        for s in (-1,1):
            k.box((x+s*.461,v,z-.024),(.049,.084,.259),'iron')
            k.beam((x+s*.463,v,z+.083),(x,y,z+.493),.037+.004*d,.034,'cut')
    k.box((x,y,z+.483),(.135,.14,.071),'iron')


def _forge(k):
    bank(k,-.884,.496,.861,1.654,1.371,'brick')
    # Continuous raised seams follow the asymmetric folded zinc roof.
    profile = [(-1.431,1.394),(-1.18,1.543),(-.796,1.887),(-.397,1.404)]
    for i,((u,a),(v,b)) in enumerate(zip(profile,profile[1:])):
        k.extrude([(u,-.488,a),(v,-.488,b),(v,1.416,b),(u,1.416,a)],
                  (0.,0.,.043),'coal' if i!=1 else 'slate')
        for j in range(7):
            t=-.483+j*.314
            k.beam((u,t,a+.036),(v,t,b+.036),.034+.003*i,.059,'iron')
    for y in (-.408,1.32):
        gable = [(u,y+.043,h+.008) for u,h in profile]
        k.extrude([(-1.431,y+.043,1.34),(-.397,y+.043,1.34),*gable[::-1]],
                  (0.,-.086,0.),'oak')
        for s in (-1,1):
            k.beam((-.799,y-.049,1.723),(-.799+s*.318,y-.049,1.382),.066,.054,'cut')
        k.box((-.796,y-.036,1.585),(.13,.131,.487),'tar')
    k.box((-.796,.458,1.925),(.099,1.962,.079),'iron')
    for u,a in (profile[0],profile[-1]):
        k.box((u,.458,a),(.075,1.957,.092),'tar')
    flue(k,-.839,.949,1.322,2.276,.252)
    k.box((-.839,.949,2.229),(.309,.309,.029),'iron')
    for i in (-1,1):
        k.box((-.887+i*.346,-.394,.79),(.117,.115,1.31),'tar')
        k.beam((-.901+i*.346,-.391,1.07),(-.901+i*.168,-.507,1.378),.072,.063,'cut')
    k.box((-.884,-.423,1.362),(.964,.128,.124),'oak')
    k.box((-.884,-.34,.467),(.477,.057,.906),'shade')
    k.box((-.884,-.376,.358),(.37,.026,.353),'clay')
    for i in range(3):
        k.box((-.884,-.395,.276+.074*i),(.302,.021,.039),'amber')
    standard(k,'ironforge_guild',(-.884,-.559,1.333),.519,.648)

    # A high band of roof vents on the return, away from the loading door.
    for v in (.019,.558,.998):
        k.box((-1.324,v,.932),(.044,.351,.545),'shade')
        for i in range(4):
            h = .733+i*.133
            k.beam((-1.376,v-.189,h),(-1.376,v+.189,h),.069,.047,'iron')
            k.box((-1.347,v,h+.049),(.062,.293,.02),'spice' if i < 2 else 'clay')
    k.box((-1.351,.497,1.271),(.105,1.712,.135),'oak')
    standard(k,'ironforge_guild',(-1.436,.293,1.267),.461,.638,(0.,-1.))


def _gantry(k,x,y):
    skids(k,x,.613,1.50,1.055)
    for s in (-1,1):
        foot = x+s*.526
        neck = x+s*.342
        for d,v in ((-1,-.011),(1,1.211)):
            k.beam((foot,v,.149),(neck,y,1.961),.189,.179,'oak',True)
            k.beam((foot-.052,v+.081*d,.146),(neck-.052,y+.075*d,1.874),
                   .054,.058,'iron')
        k.box((neck,y,1.877),(.231,.353,.214),'iron')
        k.box((neck,y,1.998),(.256,.334,.067),'sill')
        axle(k,neck+s*.114,y,1.895,.134,.125,'gold')
    axle(k,x,y,1.896,1.171,.083)
    axle(k,x+.056,y,1.361,1.32,.063,'tar')
    # Broad outer truss constrains the shaft at the driving wheel.
    for s in (-1,1):
        v = x+s*.404
        k.box((v,y,1.357),(.212,.812,.151),'tar')
        k.box((v,y,1.372),(.229,.211,.159),'iron')
        axle(k,v+s*.113,y,1.36,.089,.103,'sill')
    wheel(k,x+.618,y,1.361,.456,tyre='tar',heavy=True)
    axle(k,x+.739,y-.338,1.196,.22,.049,'cut',6)
    coil(k,x,y,1.36,.461,.184)

    # Two built-up spars, not a solid slab. Clamp the heel to a stack of ingots.
    def on(v):
        return 1.896 + (y-v)*1.049
    for s in (-1,1):
        u = x+s*.122
        k.beam((u,1.175,on(1.175)),(u,-.833,on(-.833)),.118,.166,'cut',True)
        k.beam((u+.064*s,1.113,on(1.113)),(u+.064*s,-.786,on(-.786)),
               .028,.042,'iron')
        for v in (-.518,.067,.636,.968):
            k.beam((x-.188,v-.045*s,on(v-.045*s)),(x+.188,v+.045*s,on(v+.045*s)),
                   .074+.008*s,.093,'tar')
        k.beam((x+s*.153,-.762,3.031),(x+s*.171,.372,2.464),.031,.031,'tar')
        k.beam((x+s*.171,.372,2.464),(x+s*.161,1.166,1.067),.031,.031,'tar')
        k.beam((x+s*.151,y,1.883),(x+s*.171,.372,2.464),.069,.083,'iron')
    axle(k,x,.37,2.461,.449,.064,'gold')
    k.box((x,1.104,1.005),(.483,.436,.409),'iron')
    for i in range(2):
        k.box((x,1.104,.871+.217*i),(.51,.466,.048),'sill')
    for s in (-1,1):
        k.box((x+s*.159,1.104,1.015),(.047,.478,.463),'gold')

    # Twin falls run down past the open slot at the nose.
    axle(k,x,-.772,on(-.772),.479,.094,'gold')
    for s in (-1,1):
        k.beam((x+s*.046,y-.169,1.378),(x+s*.043,-.777,on(-.772)),.027,.027,'reed')
        k.beam((x,-.768+s*.076,on(-.772)),(x,-.768+s*.069,1.488),.03,.03,'reed')
    block(k,x,-.768,1.481,.105)


def build(k):
    _forge(k)
    _gantry(k,.319,.316)
    h = carriage(k,.319,-.768,1.141,.614,.279,deck=False)
    for s in (-1,1):
        k.box((.319+s*.392,-.763,h+.094),(.122,.842,.215),'oxblood')
        k.box((.319+s*.392,-.763,h+.197),(.145,.673,.043),'iron')
    _barrels(k,.319,-.768,.887)
    stack(k,1.216,.474,1.56)
    k.crate(-1.154,-.747,.033,.37,.372,.374)
    k.crate(-.79,-.917,.028,.276,.351,.291)
