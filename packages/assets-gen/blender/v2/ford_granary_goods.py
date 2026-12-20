"""Weights, measures, agricultural stores and small trades for the two streets."""
from math import cos, sin, tau

BOTH = (-1, 1)


def lathe(k, x, y, z, sections, sides=7, squash=1.):
    """Open base; the named material covers the course *below* its ring."""
    def ring(h,r):
        return [(x+r*cos(i*tau/sides),y+r*squash*sin(i*tau/sides),z+h) for i in range(sides)]
    previous = None
    for h,r,mat in sections:
        points = ring(h,r)
        if previous:
            for i in range(sides):
                k.panel([previous[i-1],previous[i],points[i],points[i-1]],mat)
        previous = points
    k.panel(points,mat)


def sack(k, x, y, z, w=.22, h=.6, cloth='linen'):
    lathe(k,x,y,z,[(0,w*.79,None),(.41*h,w,cloth),(.79*h,.39*w,cloth),
                   (.86*h,.33*w,'oak'),(h,.58*w,cloth)],6,.92)


def barley(k,x,y,z,w,h):
    # A tied middle and spreading crown, with two ragged head rows.
    lathe(k,x,y,z,[(0,w,None),(h*.62,w*.42,'reed'),(h*.693,w*.46,'cut'),
                   (h*.86,w*.91,'reed'),(h,w*.71,'gold')],7)
    for n in range(7):
        t=n*tau/7
        a=(x+cos(t)*w*.363,y+sin(t)*w*.363,z+.64*h)
        b=(x+cos(t)*w*.98,y+sin(t)*w*.98,z+h*(.99+.116*sin(7*x+n*3.91)))
        u,v=-sin(t)*w*.23,cos(t)*w*.23
        k.panel([a,(b[0]+u,b[1]+v,b[2]),(b[0]-u,b[1]-v,b[2]-.06)],'reed')


def barrel(k,x,y,z):
    lathe(k,x,y,z,[(0,.19,None),(.095,.225,'oak'),(.133,.227,'tar'),(.338,.229,'cut'),
                   (.383,.226,'tar'),(.467,.197,'oak'),(.483,.166,'cut'),(.462,.153,'reed')],8)


def stock(k,x,y,z,n):
    pattern = n % 4
    if pattern == 0:
        for i in range(3):
            barley(k,x+(i-1)*.34,y+.153*(i%2),z,.194,.587+.16*(i%2))
        sack(k,x+.231,y-.226,z,.197,.428)
    elif pattern == 1:
        barrel(k,x-.312,y,z)
        sack(k,x+.126,y+.089,z,.253,.707,'reed')
        sack(k,x+.325,y-.19,z,.193,.624)
    elif pattern == 2:
        for j in range(3):
            for s in BOTH:
                a=x+s*.224+.03*cos(n+j*4)
                cloth='linen' if s<0 else 'reed'
                lathe(k,a,y,z+.169*j,[(0,.194,None),(.067,.246,cloth),
                      (.134,.24,cloth),(.184,.187,cloth)],7,1.18)
        sack(k,x-.032,y+.034,z+.539,.168,.39)
    else:
        k.box((x-.233,y,z+.196),(.452,.426,.392),'oak')
        for s in BOTH:
            k.box((x-.233,y,z+.196+s*.156),(.481,.481,.049),'cut')
            k.box((x-.233+s*.147,y-.233,z+.197),(.046,.045,.347),'tar')
        barley(k,x+.221,y-.088,z,.239,.678)


def balance(k,x,y):
    for s in BOTH:
        a=x+s*.647
        k.box((a,y,.071),(.21,.37,.142),'stone')
        k.beam((a,y,.103),(a-.054*s,y,1.419),.103,.105,'oak')
        k.beam((a,y,.962),(x+.36*s,y,1.342),.059,.071,'cut')
    k.box((x,y,1.366),(1.581,.142,.101),'oak')
    k.box((x,y,1.355),(.098,.172,.147),'gold')
    k.beam((x,y,1.341),(x,y,1.057),.031,.031,'tar')
    k.beam((x-.432,y,1.127),(x+.432,y,1.003),.051,.058,'cut')
    for s in BOTH:
        a=x+.328*s
        h=.56-.048*s
        lathe(k,a,y,h,[(0,.073,None),(.06,.216,'gold'),(.089,.225,'tar')],10,.837)
        for dx,dy in ((-.188,-.046),(.188,-.046),(0,.158)):
            k.beam((a+dx,y+dy,h+.08),(a,y,1.065-.048*s),.016,.016,'tar')
    sack(k,x+.821,y+.15,0,.195,.547)


def hoist(k,x):
    # Projecting arm, pulley and a hanging sling of grain.
    k.beam((x,-.536,2.288),(x,-1.606,2.288),.115,.13,'oak')
    k.beam((x,-.576,1.792),(x,-1.27,2.268),.079,.079,'cut')
    k.box((x,-1.472,2.291),(.152,.139,.17),'tar')
    k.beam((x,-1.482,2.226),(x,-1.482,1.374),.027,.03,'cut')
    sack(k,x,-1.47,.88,.207,.547,'reed')
    for s in BOTH:
        k.beam((x+.215*s,-1.483,1.084),(x,-1.483,1.444),.026,.027,'tar')
        k.beam((x+.215*s,-1.483,1.084),(x,-1.483,.889),.026,.027,'tar')


def table(k,x,y,n):
    for dx in BOTH:
        for dy in BOTH:
            k.box((x+dx*.614,y+dy*.179,.377),(.074,.076,.528),'oak')
    k.box((x,y,.636),(1.443,.53,.082),'cut')
    k.box((x,y-.025,.558),(1.344,.477,.085),'oak')
    for i in range(4):
        q=x+(i-1.5)*.333
        dye=('clay','gold','leaf','reed')[(n+i)%4]
        if n%3==0:
            lathe(k,q,y,.672,[(0,.08,None),(.16,.14,dye),(.262,.071,dye),
                              (.307,.062,dye),(.342,.082,'gold')],7)
        elif n%3==1:
            # Flat loaves with a browned lower crust.
            for j in range(2):
                lathe(k,q,y,.674+.126*j,[(0,.147,None),(.068,.159,'cut'),(.138,.123,'reed')],6,1.35)
        else:
            k.box((q,y,.729),(.337,.414,.124),'cut')
            for j in range(2):
                lathe(k,q,y-.105+.218*j,.789,[(0,.123,None),(.09,.093,dye)],5)
    # Short cloth overhang over the centre of the stall.
    k.box((x,y-.28,.471),(.442,.024,.39),'madder' if n%2 else 'indigo')
    k.box((x,y-.295,.311),(.441,.013,.026),'gold')


def shop(k,x,n):
    """Back shelves, shop timbers and the baker's gently glowing oven."""
    table(k,x,-1.107,n)
    k.box((x,-.436,1.647),(1.926,.146,.139),'cut')
    for s in BOTH:
        k.beam((x+s*.038,-.428,1.674),(x+s*.619,-.428,2.312),.082,.108,'cut')
        k.box((x+s*.694,-.392,1.094),(.096,.16,1.981),'oak')
    if n==1:
        k.box((x,-.437,.819),(1.253,.304,1.402),'stone')
        k.box((x,-.582,.883),(1.155,.286,.105),'chalk')
        for i in range(11):
            def ring(j,r):
                a=tau*j/22
                return x+r*cos(a),-.607,.939+r*sin(a)
            a,b=ring(i,.402),ring(i+1,.402)
            k.extrude([ring(i,.518),ring(i+1,.518),b,a],(0,-.067,0),
                      'chalk' if i%3 else 'clay')
            k.panel([a,b,(x,-.607,.939)],'shade')
            k.panel([(x,-.611,.941),ring(i,.271),ring(i+1,.271)],'clay')
        for i in range(5):
            a=x+(i-2)*.081
            k.panel([(a-.062,-.626,.921),(a+.053,-.626,.921),
                     (a+.057,-.639,1.142+.077*sin(i*2))],'gold')
    elif n==6:
        stock(k,x,-.629,.138,2)
    else:
        for row in range(2):
            z=.831+row*.382
            k.box((x,-.446,z),(1.343,.334,.073),'cut')
            for i in range(5):
                a=x+(i-2)*.235
                h=.276+.044*sin(1.67*i+n+.73*row)
                dye=('clay','gold','reed','jade','linen')[(i+n+row)%5]
                lathe(k,a,-.467,z+.033,[(0,.071,None),(.123,.101,dye),
                      (.197,.05,dye),(h,.033,'gold')],5)
