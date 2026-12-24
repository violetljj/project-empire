"""Small encounters on the mill race and the route uphill to the bell."""
from math import sin, cos, tau, pi
from random import Random
from ford_botany import card, crown
from ford_river_kit import cask, lathe, sheaf, roof
from ford_homes_parts import pots
from ford_extras import croft


def stones(k):
    """Broken edges without straight runs of angular pebbles. Water datum at zero."""
    rng=Random(577)
    for i in range(18):
        x,y=i*.243-2.,rng.uniform(-.32,.19)
        h=rng.uniform(.07,.34)
        if i in (3,5,11):
            h*=1.51
        t=rng.random()*pi
        radius=h*rng.uniform(1.2,2.1)
        face=rng.choice(['stone','stone','lime'])
        rows=[]
        for z,r in [(-.846,.83),(.04,1.),(.76,.74),(.948,.55)]:
            rows.append([(x+cos(t+j*tau/7)*r*radius*rng.uniform(.83,1.1)+z*.23*h,
                          y+sin(t+j*tau/7)*r*h*.89,h*(z+rng.uniform(-.115,.083))) for j in range(7)])
        for n,(a,b) in enumerate(zip(rows,rows[1:])):
            for j in range(7):
                k.panel([a[j-1],a[j],b[j],b[j-1]],'loam' if not n else face)
        k.panel(rows[-1],face)
        for j in range(3):
            if rng.random()<.4:continue
            a=rng.choice((.17,1.62,2.84))
            bx=x+cos(a)*radius*.89
            by=y+sin(a)*h
            card(k,(bx,by,.019),.34,.14+h*.53,j*.52-.31,4,.062,.77)
        # A broken, two-coloured curl of foam at the leading edge.
        for j in range(7):
            a=pi+j*.417
            def point(t,r):
                return (x+cos(t)*radius*r,y+sin(t)*h*r,.018+.006*sin(x*23))
            k.panel([point(a,1.13),point(a,1.43),point(a+.44,1.42),point(a+.44,1.11)],
                    'copper' if j%4 else 'sage')
            if j%3!=2:
                k.panel([point(a,1.16),point(a,1.25),point(a+.29,1.231),point(a+.34,1.148)],
                        'blossom')


def brake(k):
    rng=Random(638)
    for i in range(30):
        x,y=rng.uniform(-2.19,2.21),rng.uniform(-.41,.32)
        z=.18+.19*sin(2.41*x)+.148*rng.random()
        w=.184+.215*rng.random()
        # A single pair of sprays reads as a bush; a second coincident pair
        # doubled the fragment work along the bank for very little shape.
        crown(k,rng,(x,y,z*.73),w*1.06,w*1.35,4)
        if i%4==0:
            crown(k,rng,(x+.033,y-.14,z*1.03+.09),w*.58,w*.68,6 if i%3==1 else 7)


def stook(k):
    for j in range(4):
        a,b=[(-.275,.0),(.171,.016),(-.115,.305),(.183,.351)][j]
        h=.78+.081*sin(j*114)
        lathe(k,a,b,0,[(.246,.015),(.108,h*.51),(.111,h*.56),(.186,h*.85),(.054,h)],
              ('reed','tar','straw','reed'),8)
        for m in range(7):
            u,v=cos(m*tau/7),sin(m*tau/7)
            k.beam((a+.205*u,b+.205*v,.031),(a+.106*u,b+.106*v,h*.48),.024,.028,'straw')
            k.beam((a+.07*u,b+.07*v,h*.56),(a+.178*u,b+.178*v,h*.94),.029,.026,'straw')


def washing(k):
    # The line sags, the damp cloth kicks to the same side as the plumes.
    for s in (-1,1):
        k.beam((s*1.423,0,.02),(s*1.5,0,1.33),.062,.061,'oak')
    def p(x,y):
        return x,-.129*y+.032*sin(17*x+1.24*y),1.19+.062*x*x-y+.011*sin(21*x)
    for i,mat in enumerate(('bluecloth','linen','madder','linen','honey')):
        x0=(i-2)*.565
        w=(.416,.501,.342,.532,.294)[i]
        h=.483+.183*sin(i*3.93)
        k.beam(p(x0-.301,0),p(x0+.301,0),.023,.023,'cut')
        for j in range(4):
            a,b=x0+w*(j/4-.5),x0+w*((j+1)/4-.5)
            face=[p(a,0),p(a,h),p(b,h),p(b,0)]
            k.panel(face,mat)
            k.panel(face[::-1],mat)
    cask(k,-1.261,-.182,0,.81)
    cask(k,-.943,-.067,0,.92,'cut')


def board(k):
    """Market cross: a communal well with a carved shield and a winding spindle."""
    lathe(k,0,0,0,[(.792,.012),(.792,.092),(.492,.092),(.492,.413),(.534,.447),
                    (.534,.523),(.376,.523),(.372,.125),(.002,.125)],
          ('stone','chalk','stone','cut','chalk','plaster','stone','jade'),12)
    for x in (-.423,.423):
        k.box((x,0,1.006),(.092,.111,1.042),'oak')
        k.box((x,0,1.337),(.139,.156,.123),'cut')
        for s in (-1,1):
            k.beam((x,0,1.091),(x,s*.374,1.438),.052,.076,'cut')
    k.beam((-.614,0,.956),(.64,0,.956),.094,.094,'oak',True)
    for i in range(5):
        k.beam((-.103+i*.044,0,.956),(-.067+i*.044,0,.956),.156,.147,'reed',True)
    k.beam((.588,0,.956),(.613,.133,.732),.047,.047,'oak')
    k.beam((.603,.132,.732),(.749,.132,.732),.055,.061,'cut')
    k.beam((.011,-.04,.956),(.011,-.04,.245),.022,.022,'tar')
    roof(k,0,0,1.836,.728,.573,.459,'slate',sections=3,courses=3)
    cask(k,-.498,-.372,.089,.682)


def crofter(k,wool):
    from ford_guild import croft_details
    croft(k,'reed' if wool else 'clay')
    if wool:
        k.mats[:]=[{'plaster':'lime','cut':'oxblood'}.get(m,m) for m in k.mats]
        pots(k,.484,-.816,.428,.44,7)
        for i in range(4):
            u=-.902+i*.291
            k.beam((u,.202,1.679),(u+.067,-.894,1.066),.032,.046,'oak')
    else:
        k.mats[:]=['honey' if m=='plaster' else m for m in k.mats]
        k.box((.46,-.894,.369),(.732,.403,.054),'cut')
        for j in range(3):
            card(k,(.93,-.91,j*.23),.474,.442,.126,4 if j<2 else 7)
    croft_details(k,wool)


def cartway(k):
    """The track is worn along the same S-bend as the loaded cart.
    Broken paving gets sparse at the quay, more complete under the arch.
    """
    from math import hypot
    rng=Random(321)
    knots=[(-5.41,-7.22),(-2.14,-4.57),(-.72,-3.52),(.03,-2.16),
           (.22,-1.12),(.02,.38),(-.34,1.93),(-.37,3.3),(.01,5.04)]
    spine=[]
    for (a,b),(x,y) in zip(knots,knots[1:]):
        n=round(hypot(x-a,y-b)/.235)
        spine.extend((a+(x-a)*i/n,b+(y-b)*i/n) for i in range(n))
    spine.append(knots[-1])
    def point(i,w,h):
        x,y=spine[i]
        a,b=spine[max(0,i-2)]
        c,d=spine[min(len(spine)-1,i+2)]
        t=w/hypot(c-a,d-b)
        return x+t*(d-b),y+t*(a-c),h
    for i in range(len(spine)-1):
        apron=.787+.068*sin(i*.56)
        for j in range(6):
            edge=j in (0,5)
            if rng.random() < (.46 if edge else .054) + max(0.,.7-.066*i):
                continue
            w=(j-3)*apron/3
            left=w+(rng.uniform(.02,.17) if j==0 else rng.uniform(.001,.033))
            right=w+apron/3-(rng.uniform(.02,.17) if j==5 else .008)
            p=[point(i,left,.024),point(i,right,.024),point(i+1,right-(.068 if j==5 else .0),.023),
               point(i+1,left+(.068 if j==0 else .0),.023)]
            k.panel(p,rng.choice(['sand','loam','stone'] if edge else ['sand','sand','lime','sand']))
        for side in [-1,1]:
            if rng.random()<.22:
                continue
            w=side*.36
            k.panel([point(i,w-.031,.028),point(i,w+.031,.028),point(i+1,w+.035,.028),
                     point(i+1,w-.025,.028)],'sand' if i%4 else 'loam')


def furnish(emit):
    emit('cartway','cartway',cartway)
    for name,fn in [('shoal',stones),('brake',brake),('stooks',stook),('clothline',washing),('well',board)]:
        emit('detail',name,fn)
    emit('detail','thatcher',crofter,True)
    emit('detail','potter',crofter,False)
