"""The Straits: a compression arch still on its wooden centring.

The last voussoir hangs from the shear legs. The fragments on the ground
and the completed gallery behind it show the masons' sequence of work.
"""
from math import cos, sin, pi

from bastion_standards import standard
from byzantine_med import _block, _walk
from guild_bench import bench, dividers, slats
from siege_fittings import axle, block, coil, turn, wheel


def _lodge(k):
    _block(k,.333,1.189,.026,1.839,.197,1.454)
    _block(k,1.177,.702,.024,.179,1.031,1.441)
    _walk(k,(-.581,.042,.678,1.232),.193,.035,.877,1.385,.097,.188)
    k.box((.32,.719,1.432),(2.109,1.314,.097),'lime')
    k.roof((.302,.726,1.477),2.281,1.352,.475,'terra','umber_tile',.427)
    for u in (.046,.78):
        start=len(k.verts)
        slats(k,0.,0.,.477,.458,.069,.582,'cut')
        turn(k,start,u,1.282,pi)
    k.door(.443,1.067,.026,.488,1.06)

    # Brick string-courses of the polygonal pattern library.
    x,y=-.861,.71
    for z,r,h,t,m in ((.024,.505,.181,.504,'sill'),(.2,.451,.354,.446,'snow'),
                      (.548,.461,.087,.444,'brick'),(.631,.443,.896,.412,'snow'),
                      (1.519,.451,.111,.441,'brick'),(1.622,.468,.128,.483,'fossil')):
        k.drum((x,y,z),r,t,h,10,m)
    k.dome((x,y,1.747),.489,.428,12,'terra',4)
    k.drum((x,y,2.147),.095,.064,.14,8,'gold')
    for angle in (0.,.921,2.159):
        start=len(k.verts)
        k.window(0.,-.422,.797,.188,.492,'oak')
        k.arch((0.,-.417,1.29),.117,.052,.099,'brick',7)
        turn(k,start,x,y,angle)
    standard(k,'byzantine_med',(-1.411,.688,1.699),.408,.744,(0.,-1.))


def _voussoir(k,i,stone,lift=0.):
    # The keystone tapers towards the intrados; leave room for its sling.
    def p(t,r):
        a=pi*t/11
        return .121+r*cos(a),-.565,.761+r*sin(a)+lift
    a,b=i+.016,i+.984
    k.extrude([p(a,.561),p(a,.819),p(b,.819),p(b,.561)],(0.,-.329,0.),stone)


def _centre(k):
    for s in (-1,1):
        u=.121+s*.691
        k.box((u,-.735,.123),(.439,.45,.189),'quarry')
        k.box((u,-.73,.429),(.278,.363,.471),'snow')
        k.box((u,-.733,.702),(.354,.427,.139),'brick')
        k.box((u,-.731,.761),(.376,.445,.061),'fossil')
        # Ribs of a demountable formwork fan out from the central king post.
        for i in range(3):
            t=(i+.443)*pi/6
            k.beam((.121,-.862,.454),(.121+s*.541*cos(t),-.862,.772+.54*sin(t)),
                   .067,.069+.007*i,'cut')
    for i in range(11):
        if i==5:
            continue
        _voussoir(k,i,'chalk' if i%3 else 'lime')
    k.arch((.121,-.731,.761),.489,.078,.303,'oak',11)
    for i in range(9):
        a=pi*(i+.56)/9
        k.box((.121+.512*cos(a),-.738,.761+.512*sin(a)),(.066,.361,.058),'tar')
    k.box((.121,-.787,.531),(.119,.177,1.013),'tar')
    k.box((.121,-.736,.749),(1.216,.297,.122),'oak')
    k.box((.121,-.786,.116),(.256,.284,.173),'cut')
    _voussoir(k,5,'fossil',.303)
    for s in (-1,1):
        u=.121+s*.104
        k.box((u,-.736,1.744),(.031,.361,.222),'reed')
        k.beam((u,-.739,1.836),(.121,-.737,2.066),.028,.03,'reed')


def _legs(k):
    for u in (-.997,1.191):
        k.box((u,-.677,.104),(.186,1.235,.15),'tar')
        for s in (-1,1):
            k.beam((u,-.664+s*.496,.133),(u,-.727,2.399),.122,.127,'oak')
            k.box((u,-.675+s*.49,.136),(.198,.069,.136),'iron')
        k.box((u,-.741,2.363),(.152,.319,.126),'cut')
        k.beam((u,-.836,1.952),(.124+(u-.124)*.659,-.751,2.38),.094,.095,'cut')
    k.box((.09,-.741,2.405),(2.569,.198,.193),'tar')
    for u in (-.988,.093,1.197):
        k.box((u,-.743,2.42),(.075,.229,.216),'iron')
    # Outboard winch. One fall lifts the stone, the other passes over the sheave.
    axle(k,-.997,-.732,1.176,.728,.057)
    k.box((-.983,-.722,1.184),(.184,.811,.147),'tar')
    wheel(k,-1.233,-.729,1.177,.431,tyre='cut',heavy=True)
    coil(k,-.773,-.727,1.183,.191,.137)
    k.beam((-.756,-.879,1.172),(-.725,-.865,2.419),.035,.032,'reed')
    k.beam((-.725,-.865,2.419),(.124,-.865,2.419),.034,.032,'reed')
    for u in (-.761,.117):
        k.box((u,-.828,2.407),(.139,.148,.119),'gold')
    for s in (-1,1):
        k.beam((.122,-.762+s*.076,2.372),(.122,-.759+s*.078,2.113),.03,.031,'reed')
    block(k,.122,-.754,2.11)
    dividers(k,.637,-.847,2.451,.423)
    standard(k,'byzantine_med',(-.363,-.937,2.391),.398,.589)


def centring(k):
    _lodge(k)
    _centre(k)
    _legs(k)
    bench(k,-.262,-1.18,.722,.272,.213)
    for i in range(2):
        k.box((.398+i*.298,-1.172,.149),(.257,.219,.237),'chalk' if i else 'sill')
    k.box((.67,-1.174,.298),(.253,.189,.086),'fossil')
