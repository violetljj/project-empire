"""A brass voice under blue eaves and a wind-cut stair of hanging jade."""
from math import cos, sin

from abbey_cloisters import bell, herb
from east_asia_roofs import lamp, post, screen, tiles
from fortress_relief import standard
from keep_stone import courses, oblong
from meso_sun_stone import stairs


def _lantern(k,x,y):
    k.drum((x,y,.033),.167,.133,.099,8,'quarry')
    k.drum((x,y,.128),.076,.061,.281,8,'sill')
    k.box((x,y,.421),(.242,.239,.067),'stone')
    k.box((x,y,.548),(.142,.143,.198),'amber')
    for s in (-1,1):
        for t in (-1,1):
            k.box((x+s*.075,y+t*.075,.563),(.035,.035,.218),'tar')
    k.box((x,y,.657),(.231,.228,.052),'sill')
    k.drum((x,y,.679),.224,.046,.131,8,'slate')
    k.drum((x,y,.803),.057,.032,.073,7,'quarry')


def _plum(k,x,y):
    """A twisted branch over the gravel, staying below the open gallery."""
    def limb(a,b,w):
        k.beam((x+a[0],y+a[1],a[2]),(x+b[0],y+b[1],b[2]),w,w*.82,'tar')
    limb((0,0,.033),(-.059,-.038,.321),.09)
    limb((-.059,-.038,.321),(.049,-.018,.587),.063)
    for i,(a,b,z) in enumerate([(-.153,.083,.509),(.066,.128,.697),(-.069,-.138,.77)]):
        limb((-.043,-.031,.348) if not i else (.026,-.019,.553),(a,b,z),.044)
        for j in range(4):
            u=x+a+.087*cos(2.4*j)
            v=y+b+.084*sin(2.4*j)
            m=('sage','rose','blossom','rose')[j]
            k.drum((u,v,z-.032+.015*j),.112,.081,.091+.021*sin(j*2.52),6,m)


def bronze(k):
    """A visible hollow bell, hanging striker and bracketed open pavilion."""
    y=.183
    base=oblong(0.,y,1.122,.908,.103)
    courses(k,base,[(.013,.071,None),(.131,.071,'stone'),(.176,.004,'quarry'),
                    (.367,.0,'sill'),(.454,.061,'chalk')],top=True)
    stairs(k,0.,-1.438,.044,1.098,.679,.406,6,.098)
    for s in (-1,1):
        for t in (-1,1):
            x,v=.858*s,y+t*.639
            post(k,x,v,.451,2.076,.158,ornate=True)
            k.box((x,v,.722),(.207,.205,.088),'oxblood')
            k.box((x,v,1.742),(.207,.206,.086),'cut')
        # Railings stop on either side of the entry, not across it.
        for j in range(5):
            k.box((.859*s,y+(j-2)*.245,.654),(.056,.058,.398),'oxblood')
        for z in (.537,.856):
            k.box((.861*s,y,z),(.081,1.211,.071),'cut')
        k.box((s*.858,y,1.997),(.162,1.633,.149),'tar')
        k.box((0.,y+s*.635,1.981),(2.091,.19,.173),'oxblood')
        k.beam((.857*s,y-.629,1.593),(.544*s,y-.638,1.977),.079,.064,'cut')
        k.beam((.689*s,y-.636,1.967),(.566*s,y-.744,1.762),.03,.028,'tar')
        lamp(k,.565*s,y-.744,1.763,.31)
        _lantern(k,.731*s,-1.17)
    # An amber lattice behind the empty side bays catches the depth of the hall.
    screen(k,0.,y+.696,.464,1.421,1.36,paper='felt',wood='tar')
    k.box((0.,y+.739,1.041),(1.46,.079,1.263),'tar')
    for j in range(-4,5):
        k.box((j*.15,y+.78,1.132),(.053,.069,1.155),'cut')
    k.box((0.,y+.79,1.691),(1.521,.088,.102),'oxblood')
    k.box((0.,y-.384,1.889),(1.812,.179,.142),'tar')
    for s in (-1,1):
        k.box((s*.719,y-.021,1.944),(.091,1.239,.106),'oak')
        k.beam((s*.125,y-.385,1.867),(s*.039,y-.381,1.653),.053,.048,'iron')
    bell(k,0.,y-.379,1.682,.432,'copper','gold',16)
    k.drum((0.,y-.379,1.113),.376,.349,.051,16,'gold')
    for v in (y-.522,y+.234):
        k.beam((-.541,v,1.993),(-.543,v,.925),.021,.019,'tar')
    k.beam((-.543,y-.649,.924),(-.543,y+.374,.924),.106,.102,'oak',True)
    k.box((0.,y,2.042),(1.972,1.526,.139),'cut')
    tiles(k,(0.,y,2.109),2.811,2.329,.468,.192,'slate',hip=.379,detail=1,gilt=True)
    # A smaller enclosed register above the bell carries the green crown.
    k.box((0.,y,2.639),(1.309,1.155,.681),'plaster')
    for s in (-1,1):
        for t in (-1,1):
            k.box((.657*s,y+.571*t,2.732),(.143,.149,.641),'oxblood')
        screen(k,0.,y+.581*s,2.531,1.073,.381,paper='shade',wood='cut')
        screen(k,.667*s,y,2.523,.862,.411,side=s,paper='shade',wood='cut')
        k.box((0.,y+.611*s,2.947),(1.673,.132,.185),'oxblood')
        k.box((.667*s,y,2.968),(.15,1.488,.176),'cut')
    tiles(k,(0.,y,3.052),2.388,1.923,.592,.227,'jade',hip=.387,detail=1,gilt=True)
    for s in (-1,1):
        standard(k,'east_asia',(.853*s,y-.816,1.728),.331,.714)
    standard(k,'east_asia',(-.985,y,1.967),.414,.744,(0.,-1.))
    standard(k,'east_asia',(0.,y+.872,1.674),.396,.701,(-1.,0.))
    _plum(k,-1.135,-1.014)
    herb(k,1.136,-.977,.025,.216)


def jade(k):
    from meso_sun_spillways import rain_house
    rain_house(k)
