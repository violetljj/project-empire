"""Two uses of the same raised guild house: hospice or mounted post."""
from math import cos, pi, sin
from random import Random

from ford_council import lantern, stair
from ford_homes_parts import pots
from ford_elm_grove import elm, spray
from ford_spur_wood import banner, roof
from ford_river_kit import cask

LEVEL=1.353


def vault(k,x):
    # Unlike the archways on the street these are storage bays on a solid
    # plot. The half-open double doors make that distinction from above.
    def p(a,r,d):
        return (x+r*cos(a),d,.581+r*sin(a))
    for i in range(11):
        a,b=i*pi/11,(i+1)*pi/11
        u,v=p(a,.512,-1.094),p(b,.512,-1.094)
        k.panel([v,u,(u[0],u[1],1.308),(v[0],v[1],1.308)],'quarry')
        k.panel([u,v,p(b,.512,-.636),p(a,.512,-.636)],'stone')
        r=.699 if i==5 else .653+.011*sin(8*i)
        ring=[p(a+.003,.499,-1.076),p(a+.003,r,-1.076),
              p(b-.003,r,-1.076),p(b-.003,.499,-1.076)]
        k.extrude(ring,(0,-.181 if i==5 else -.137,0),'fossil' if i%3 else 'quarry')
    k.box((x,-.642,.621),(1.091,.066,1.227),'shade')
    for s in (-1,1):
        for i in range(4):
            u=x+s*(.09+.115*i)
            k.box((u,-.697-.021*i,.508),(.106,.052,.831-.024*i),'cut' if i==1 else 'oak')
        for z in (.236,.78):
            k.beam((x+s*.082,-.732,z),(x+s*.479,-.805,z),.049,.055,'tar')
    k.box((x,-1.124,.091),(1.16,.369,.113),'sill')


def arcade(k):
    k.box((0,.531,.688),(3.436,2.307,1.259),'stone')
    for x in (-.979,.34):
        vault(k,x)
    for x in (-1.632,-.323,.99):
        k.box((x,-.833,.705),(.289,.527,1.223),'stone')
        for j in range(5):
            w = [.378,.303,.346,.281,.295][j]
            k.box((x,-1.068,.161+j*.249),(w,.31,.237),
                  ('sill','quarry','fossil','quarry','quarry')[j])
    # Block-and-post buttresses rise from the stair cheek to the arcade.
    for s in (-1,1):
        for y in (-.378,.573,1.493):
            x=1.775*s
            k.beam((x,y,.102),(x-.072*s,y,1.257),.223,.201,'quarry')
            k.box((x,y,.151),(.277,.291,.21),'sill')
            k.box((x,y,1.191),(.224,.273,.136),'fossil')
        k.box((1.721*s,.57,.48),(.101,2.243,.076),'sill')
    k.box((0,.563,1.291),(3.671,2.469,.124),'fossil')
    k.box((-.308,-.967,1.287),(2.962,.617,.132),'quarry')
    for i in range(10):
        k.box((-1.641+.291*i,-1.246,1.32),(.285,.161,.081),'fossil' if i%3 else 'quarry')
    stair(k,1.481,-.586,LEVEL,10,.713)
    cask(k,-1.211,-1.016,.147,.797)


def loggia(k,royal,military):
    shade = 'oxblood' if military else 'oak'
    garden = royal and not military
    eave = 2.51 if garden else 2.91 if royal else 2.615
    rise = .541 if royal else .487
    # Scalloped shelter with shadowed timber knees. A short spur wing has
    # red shutters, the infirmary keeps a broad breathing gap above its beds.
    xs=(-1.679,-.932,-.116)
    for i,x in enumerate(xs):
        k.box((x,-1.081,1.494),(.184,.179,.301),'quarry')
        k.box((x,-1.081,1.671),(.204,.203,.076),'fossil')
        k.box((x,-1.081,(eave+1.677)*.5),(.116,.109,eave-1.677),shade)
        k.beam((x,-1.071,eave-.04),(x,.083,eave-.04),.094,.096,'oak')
        k.beam((x,-1.058,eave-.427),(x,-.694,eave-.054),.092,.08,'cut')
        if not garden:
            k.box((x,-.485,eave+.181),(.077,.109,.487),'oak')
        if i:
            k.beam((xs[i-1],-1.071,eave-.55),(x-.325,-1.071,eave-.061),.083,.075,'cut')
            k.beam((x,-1.071,eave-.55),(x-.394,-1.071,eave-.061),.083,.075,'cut')
    k.box((-.895,-1.073,eave-.086),(1.892,.176,.142),shade)
    k.box((-.888,-1.16,eave-.152),(1.895,.037,.042),'gold')
    if garden:
        roof_garden(k,eave)
    else:
        def hood(u,v):
            return -.917+.981*u,-.531+.847*v,eave+rise*(1.-abs(v))+.113*u*u
        roof(k,hood,[-1.,-.571,0.,.62,1.],[-1.,-.53,0.,.53,1.],.103,
             trim='gold',material='slate' if military else 'moss_tile')
    k.box((-.896,-1.165,1.449),(1.729,.119,.154),'quarry')
    k.box((-.896,-1.168,1.699),(1.744,.153,.072),'fossil')
    for i in range(8):
        k.box((-1.614+i*.199,-1.153,1.587),(.083,.106,.219),shade)
    if military:
        for x in (-1.414,-.417):
            banner(k,x,-1.346,1.743,.366,.792)
        for i in range(6):
            u=-1.493+i*.233
            k.beam((u,-.856,1.43),(u+.041,-.714,eave-.147),.033,.033,'oak')
            k.box((u+.042,-.716,eave-.228),(.076,.048,.183),'gold')
    else:
        for x in (-1.315,-.542):
            pots(k,x,-1.283,1.577,.72,6 if x<-.9 else 5)
        pots(k,1.757,.371,1.625,.921,5,True)


def watch(k,royal,military):
    z = 2.743 if royal else 2.275
    width = 1.397 if royal else 1.28
    x,y=.609,-.533
    for s in (-1,1):
        u=x+s*width*.409
        for t in (-1,1):
            v=y+t*width*.377
            k.box((u,v,1.555),(.22,.217,.404),'quarry')
            k.box((u,v,1.746),(.229,.245,.119),'fossil')
            k.beam((u,v,1.718),(u,v,z),.164,.161,'oxblood' if military else 'oak')
            k.beam((u,v,z-.371),(x+.086*s,v,z-.026),.068,.077,'cut')
        k.box((u,y,z-.068),(.162,width,.164),'tar')
    k.box((x,y,z-.023),(width+.071,width*.89,.16),'cut')
    k.box((x,y,z+.066),(width+.129,width*.94,.054),'gold')
    lantern(k,x,y,z+.067,width,royal,military)
    banner(k,1.126,-1.228,z+.073,.302,.737 if not royal else 1.139)
    if not royal:
        return
    # A long paired post standard versus the white elm of the commons.
    if military:
        for sign in (-1,1):
            u=.629+sign*.496
            k.beam((u,-1.187,z+.043),(u,-1.187,z+1.737),.062,.063,'tar')
            banner(k,u,-1.227,z+1.649,.242,1.294)
        banner(k,-1.742,-1.274,2.847,.263,1.175)
        standard(k,x,y,z+2.72)


def roof_garden(k,z):
    """The infirmary grows a white-crowned cloister instead of another slate roof."""
    k.box((-.961,-.71,z+.026),(1.945,1.636,.172),'quarry')
    k.box((-.958,-.727,z+.119),(1.993,1.659,.074),'fossil')
    k.box((-1.029,-.825,z+.177),(1.68,1.379,.077),'sill')
    for x in (-1.667,-.932,-.116):
        k.beam((x,-1.053,z-.523),(x,-1.483,z-.019),.093,.09,'oak')
        k.box((x,-1.415,z-.036),(.164,.22,.122),'cut')
    for i in range(7):
        x=-1.806+.281*i
        k.box((x,-1.514,z+.221),(.276,.151,.158),'fossil' if i%4 else 'sill')
    for x in (-1.846,-.09):
        k.box((x,-.79,z+.211),(.142,1.326,.177),'quarry')
        k.box((x,-.79,z+.304),(.155,1.341,.043),'fossil')
    garden=Random(479)
    # Wind from the river trains the crown over the parapet. Keep the tree
    # inside this four-tile lot and to the west of the moving bell's frame.
    mark=len(k.verts)
    elm(k,garden,(0,0,z+.184),2.012,True)
    verts=k.verts[mark:]
    sx=.862/max(abs(x) for x,_,_ in verts)
    sy=.823/max(abs(y) for _,y,_ in verts)
    k.verts[mark:]=[(-1.073+x*sx,-.946+y*sy,h) for x,y,h in verts]
    for j in range(9):
        x=-1.721+j*.185
        spray(k,garden,(x,-1.493,z+.281),.111,.164,'leaf','herb' if j%4==1 else 'turf')
        if j%2:
            spray(k,garden,(x-.027,-1.582,z+.193),.133,.213,'leaf','turf')


def standard(k,x,y,z):
    """Split cavalry colours bent out from a ferruled mast. One existing team slot."""
    tip=z+1.303
    k.beam((x,y,z-.083),(x,y,tip),.067,.067,'tar')
    for h in (z+.21,tip-.757,tip-.127):
        k.box((x,y,h),(.111,.116,.061),'gold')
    for sign in (-1,1):
        k.beam((x+sign*.117,y,tip-.067),(x,y,tip+.074),.041,.041,'gold')
    def point(t,u):
        l=t-.249*max(0.,1.-2.*abs(u-.5))*max(0.,(t-.672)/.328)
        return (x-1.515*l, y+.308*l+.115*sin(6.28*t+.76*u)*t,
                tip-.142-.568*u-.192*l+.081*l*sin(8.*t+u))
    steps=[0.,.161,.334,.506,.672,1.]
    ribs=[0.,.105,.5,.895,1.]
    for a,b in zip(steps,steps[1:]):
        for u,v in zip(ribs,ribs[1:]):
            cloth=[point(a,u),point(b,u),point(b,v),point(a,v)]
            dye='team' if u>0. and v<1. else 'gold'
            k.panel(cloth,dye)
            k.panel(cloth[::-1],dye)


def raised(k, royal, military):
    arcade(k)
    loggia(k,royal,military)
    watch(k,royal,military)
    if not military:
        rng=Random(124)
        for i in range(8):
            spray(k,rng,(-1.41+.149*i,-1.426,1.641+.066*sin(i*1.72)),
                  .121,.161,'leaf','turf' if i%3 else 'herb')
    else:
        # Sunlit caps at the foot of the sloping horse ramp.
        for s in (-1,1):
            k.box((1.481+.36*s,-1.754,.543),(.101,.111,.131),'gold')
