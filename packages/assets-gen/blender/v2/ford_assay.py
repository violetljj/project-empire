"""Hearthford, the stone grader. A timber hopper and an open weighing fly.

The receiving mouth is visible from above. Stone comes up the rear ladder,
then runs down the diagonal chute between two grades of spoil. No floor
across the plot: four short piers bear on the actual ground.
"""
from math import cos, pi, sin, tau
from random import Random

from ford_granary_goods import lathe, sack

X,Y = -.326,.263


def chip(k, rng, x,y,z, w,d,h, mat):
    """Broken ore: a low irregular girdle, one oblique cleavage, no cubes."""
    phase = rng.uniform(0,tau)
    def vertex(i,r,a):
        t = phase+i*tau/5
        return x+r*w*cos(t),y+r*d*sin(t),z+a*h
    foot = [vertex(i,.716,0) for i in range(5)]
    waist = [vertex(i,rng.uniform(.78,1.),rng.uniform(.29,.64)) for i in range(5)]
    crown = vertex(.24,.395,1.)
    for i in range(5):
        k.panel([foot[i-1],foot[i],waist[i]],mat)
        k.panel([foot[i-1],waist[i],waist[i-1]],mat)
        k.panel([waist[i-1],waist[i],crown],mat)


def heap(k,rng,x,y,base,w,d,h,grades,count):
    # Compact dark fines inside. Sink the coarser fragments back into that
    # core, reducing both their size and their elevation towards the skirt.
    chip(k,rng,x,y,base,w*.923,d*.91,h*.539,grades[0])
    for j in range(count):
        t = j*2.39996
        r = (j/count)**.649
        s = (1.-.62*r)*rng.uniform(.394,.56)
        a,b = x+w*r*.876*cos(t),y+d*r*.876*sin(t)
        z = base+h*max(0.,.411-.676*r)
        chip(k,rng,a,b,z,w*s,d*s,h*s*1.564,rng.choice(grades))


def feet(k):
    # Three battered courses, chipped corners on alternate beds. Leave
    # room between the front pair for the ore to pass below the sill.
    for s in (-1,1):
        x = X+s*.412
        for t in (-1,1):
            y = Y+t*.398
            for j,mat in enumerate(('sill','stone','quarry')):
                w = (.145,.129,.116)[j]
                plan = [(-.96,-.5),(-.341,-1.),(.697,-.926),(1.,.28),(.55,.96),(-.816,.883)]
                k.extrude([(x+a*w,y+b*w*s*t,j*.113) for a,b in plan[::s*t]],
                          (0,0,.114),mat)
            k.beam((x,y,.321),(x,y,1.389),.111,.109,'oak')
            k.box((x,y,.441),(.125,.124,.066),'tar')
            k.box((x,y,1.29),(.134,.131,.092),'shade')
            k.beam((x,y,.509),(x,y-t*.29,.954),.071,.076,'cut')
        k.box((x,Y,.953),(.121,1.062,.107),'tar')
        k.box((X,Y+s*.397,.981),(1.018,.128,.118),'cut')
        k.beam((X+s*.398,Y+.393,.415),(X-s*.393,Y+.393,.956),.071,.069,'oak')


def receiver(k,rng):
    # Iron hoops, a stepped mouth worn light at the lip, and a dark inset
    # recess. Slope and rim are one shell, not a barrel placed on a box.
    def p(i,r,h):
        t = (i+.5)*tau/8
        return X+r*cos(t),Y+r*sin(t),h
    rings = [(.198,.682,None),(.207,.777,'shade'),(.486,1.071,'oak'),
             (.519,1.082,'tar'),(.519,1.146,'tar'),(.568,1.317,'cut'),
             (.59,1.327,'shade'),(.59,1.388,'shade'),(.602,1.392,'oak'),
             (.603,1.451,'oak'),(.528,1.451,'cut'),(.491,1.255,'tar')]
    for i in range(8):
        for (a,h,_),(b,z,dye) in zip(rings,rings[1:]):
            k.panel([p(i,a,h),p(i+1,a,h),p(i+1,b,z),p(i,b,z)],dye)
        k.beam(p(i,.231,.763),p(i,.553,1.146),.059,.061,'cut')
        k.beam(p(i,.541,1.14),p(i,.586,1.397),.055,.054,'oak')
        k.beam(p(i+.5,.536,1.357),p(i+.5,.561,1.357),.039,.04,'gold')
    k.panel([p(i,.494,1.258) for i in range(8)],'shade')
    k.panel([p(i,.198,.682) for i in reversed(range(8))],'shade')
    heap(k,rng,X+.022,Y,1.258,.42,.408,.35,('slate','slate','sill','stone','gold'),21)


def chute(k,rng):
    def p(u,v,h=0.):
        return X+.402*u+.908*v,Y-.177-.881*u+.414*v,.669-.393*u+h
    for s in (-1,1):
        k.beam(p(0,s*.079),p(1,s*.079),.155,.047,'oak')
        k.beam(p(.014,s*.174,.052),p(1,s*.174,.052),.048,.159,'cut')
        x,y,z = p(.794,s*.147,-.047)
        k.beam((x,y,z),(x,y,0.),.064,.074,'tar')
    k.beam(p(.794,-.226,-.058),p(.794,.226,-.058),.075,.071,'oak')
    for i in range(5):
        a = .256+.154*i
        k.beam(p(a,-.154,.027),p(a,.154,.027),.041,.026,'tar')
    for i,(u,v,w) in enumerate([(.105,.014,.084),(.243,.081,.053),(.283,-.043,.078),
                                (.344,.059,.057),(.569,-.064,.082),(.636,.041,.069),
                                (.878,.045,.057)]):
        chip(k,rng,*p(u,v,.011),w,w*.932,w*1.084,'slate' if i%3 else 'stone')
    # Spill apron; the heap itself keeps the chute end in silhouette.
    for i in range(7):
        chip(k,rng,.094+.148*cos(i*2.3),-.819+.101*sin(i*2.3),0.,
             .084,.061,.071+rng.random()*.084,'sill' if i%2 else 'slate')


def fly(k):
    # A single linen sail bows over the scale rather than a second roof.
    # The two landward poles pin its high edge to the hopper frame.
    def p(t,u):
        return (.293+.601*t,.303+.552*u,
                1.672-.426*t-.142*sin(pi*t)+.073*u*u+.029*u)
    for s in (-1,1):
        for j in (0,1):
            a,b,c = p(j,s)
            k.beam((a-.047*j,b-.049*s,.061),(a,b,c+.079),.061,.063,'oak')
            k.box((a,b,c+.039),(.079,.079,.071),'cut')
            lathe(k,a-.041*j,b-.044*s,0.,[(0.,.103,None),(.161,.085,'sill'),
                  (.178,.099,'stone'),(.212,.091,'quarry')],6)
        k.beam((.077,Y+s*.396,.897),p(0,s)[0:2]+(1.417,),.064,.07,'cut')
        t = (s+1)/2
        for u in (-1.,-.5,0.,.5):
            k.beam(p(t,u),p(t,u+.5),.04,.042,'tar')
    cuts = [-1.,-.79,-.633,-.212,.217,.632,.79,1.]
    for i,(u,v) in enumerate(zip(cuts,cuts[1:])):
        mat = 'team' if i in (0,6) else 'cut' if i in (1,5) else 'linen'
        for j in range(4):
            a,b = j/4,(j+1)/4
            pts = [p(a,u),p(b,u),p(b,v),p(a,v)]
            k.panel(pts,mat)
            k.panel(pts[::-1],mat)
        x,y,z = p(1,u)
        _,b,c = p(1,v)
        tab = [(x,y,z),(x+.017,y,z-.107),(x+.023,(b+y)/2,(z+c)/2-.163),
               (x+.017,b,c-.107),(x,b,c)]
        k.panel(tab,mat)
        k.panel(tab[::-1],mat)


def balance(k):
    # The iron ore pan hangs a little lower than its brass counterweight.
    for x in (.401,.792):
        k.box((x,.014,.163),(.08,.306,.326),'oak')
    k.box((.598,.014,.342),(.628,.34,.072),'cut')
    k.box((.591,-.081,.613),(.055,.059,.506),'tar')
    k.beam((.333,-.113,.824),(.853,-.113,.759),.033,.037,'gold')
    k.box((.591,-.114,.818),(.081,.069,.079),'gold')
    for s in (-1,1):
        x = .593+.181*s
        z = .518-.022*s
        lathe(k,x,-.113,z,[(0.,.049,None),(.041,.12,'gold'),(.057,.122,'cut')],8,.797)
        for t in (-1,1):
            k.beam((x,-.113,z+.273),(x+.107*t,-.113,z+.054),.014,.016,'tar')
        k.box((x,-.112,z+.087),(.081,.08,.066),'gold' if s<0 else 'slate')
    # A metal-banded kibble, waiting at the back of the weigh table.
    lathe(k,.597,.546,0.,[(0.,.149,None),(.064,.157,'oak'),(.103,.168,'shade'),
          (.313,.186,'cut'),(.364,.188,'tar'),(.364,.16,'oak'),(.257,.133,'shade')],9)
    for s in (-1,1):
        k.beam((.597+s*.177,.546,.31),(.597+s*.067,.546,.512),.022,.024,'tar')
    k.box((.597,.546,.508),(.156,.058,.057),'oak')
    sack(k,.435,.763,0.,.119,.343)
    sack(k,.739,.787,0.,.128,.411,'reed')


def pick(k):
    # The tool hangs outside the west pair of piers, not across the chute.
    k.beam((-.902,.062,.024),(-.879,.403,1.187),.054,.053,'cut')
    k.box((-.879,.391,1.122),(.097,.095,.115),'tar')
    k.box((-.807,.389,1.051),(.221,.097,.086),'tar')
    for s in (-1,1):
        def edge(t,top):
            return (-.924,.387+s*.317*t,1.103-s*.082*t-.094*t*t+
                    (.069 if top else 0.)*(1.-.928*t))
        for a,b in ((0.,.5),(.5,1.)):
            pts = [edge(a,0),edge(b,0),edge(b,1),edge(a,1)]
            k.extrude(pts[::s],(.083,0,0),'slate')


def build(k):
    rng = Random(9701)
    feet(k)
    receiver(k,rng)
    chute(k,rng)
    fly(k)
    balance(k)
    pick(k)
    for s in (-1,1):
        x = X+s*.153
        k.beam((x,.947,.005),(x,.832,1.489),.047,.063,'oak')
        k.box((x,.817,1.345),(.061,.101,.055),'tar')
    for i in range(8):
        k.box((X,.947-.013*i,.127+i*.173),(.369,.069,.053),'cut')
    heap(k,rng,-.621,-.572,0.,.329,.319,.471,('sill','quarry','stone','fossil'),25)
    heap(k,rng,.633,-.595,0.,.298,.271,.321,('slate','sill','slate','quarry'),18)
