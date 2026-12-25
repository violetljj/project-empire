"""Straits: warm brick vaults with a porphyry fan and blue glass tympana."""
from math import sin,cos,tau,pi
from gauge import point, jewel, lathe, polar, fillet, board

Y=.131
RINGS=[(5.942,2.201),(6.303,2.146),(6.721,1.936),(7.084,1.612),
       (7.334,1.218),(7.557,.661),(7.625,.216)]


def cupola(k):
    # Hold the earthy colour of the vault between the reeds. Each sector spans
    # exactly one of the 24 chords. Mouldings cast shadows on the glass.
    for i in range(24):
        def skin(u,t,offset=.022):
            j=min(int(t),5)
            z,r=[a+(b-a)*(t-j) for a,b in zip(RINGS[j],RINGS[j+1])]
            a,b=tau*i/24,tau*(i+1)/24
            return ((r+offset)*((1-u)*cos(a)+u*cos(b)),
                    Y+(r+offset)*((1-u)*sin(a)+u*sin(b)),z+offset)
        for j in range(6):
            fillet(k,[skin(0,j),skin(0,j+1)],.034 if not i%2 else .021,'gold' if not i%2 else 'bronze')
        for low,high in ((.041,.268),(3.93,4.339),(4.932,5.886)):
            k.panel([skin(0,low),skin(1,low),skin(1,high),skin(0,high)],'sapphire')
        # Crown of scallops set into a continuous lower band of glass.
        for row in range(3):
            for j in range(4):
                def tessera(s,t):
                    h=.204+(.864+.081*(i%2))*sin(pi*s)
                    return skin(s,.137+(h-.137)*t,.031)
                a,b=j/4,(j+1)/4
                l,h=row/3,(row+1)/3
                k.panel([tessera(a,l),tessera(b,l),tessera(b,h),tessera(a,h)],'smalt')
        for direction in (-1,1):
            path=[skin(.5+direction*.472*j/6,1.054-.863*(j/6)**1.5,.041) for j in range(7)]
            fillet(k,path,.021,'gold')
            # The tip rests on the next tile course, without crossing the
            # underlying segment. Its width decreases towards the pole.
            fillet(k,[skin(.5,2.82,.027),skin(.5+direction*.24,3,.041),
                      skin(.5+direction*.31,3.41,.041),skin(.5,4.112,.036)],.018,'gold')
        k.panel([skin(.5,.33,.054),skin(.642,.58,.057),skin(.5,.871,.052),
                 skin(.358,.58,.057)],'amber')
        for j in range(4):
            fillet(k,[skin(0,j+.946,.014),skin(1,j+.946,.014)],.022,'brick')
    # Twin leaves surround the original turned finial.
    for j in range(12):
        a=j*tau/12
        f=point(polar(0,Y,.317,7.657,a),(sin(a),-cos(a)))
        jewel(k,f,0,0,-.062,.078,.103,'gold')


def marble(k):
    for i in range(20):
        a=(i+.5)*tau/20
        x,y,_=polar(0,Y,1.934,4.861,a)
        lathe(k,x,y,[(4.802,.084,'gold'),(4.932,.105,'chalk'),(4.956,.082,'gold'),
                     (5.457,.074,'porphyry'),(5.518,.11,'gold'),(5.593,.139,'chalk'),
                     (5.65,.143,'brick')],10)
        a=i*tau/20
        f=point(polar(0,Y,1.936,5.258,a),(sin(a),-cos(a)))
        for s in (-1,1):
            jewel(k,f,s*.084,-.068,.033,.041,.152,'sapphire')
        fillet(k,[f(.236*cos(pi*j/8),.128+.226*sin(pi*j/8),.03) for j in range(9)],.017,'gold',5)


def transept(k,x,y,r,face):
    a,b=face
    def p(t,r,z):
        return x+r*(a*cos(t)-b*sin(t)),y+r*(b*cos(t)+a*sin(t)),z
    for j in range(10):
        t=pi*(j/9-.5)
        path=[p(t,w,z) for z,w in [(3.219,r+.105),(3.62,r+.025),(3.974,r*.79),
                                    (4.263,r*.491),(4.42,r*.113)]]
        fillet(k,path,.036,'bronze')
        if j in (0,9):
            continue
        u,v,_=p(t,r-.004,0.)
        lathe(k,u,v,[(.931,.073,'brick'),(1.147,.102,'chalk'),(1.226,.073,'gold'),
                     (2.599,.058,'porphyry'),(2.731,.12,'fossil'),(2.854,.133,'chalk')],7)
    for j in range(7):
        t=pi*(j-3)/9
        f=point(p(t,r*.988,0.),(a*cos(t)-b*sin(t),a*sin(t)+b*cos(t)))
        board(k,f,0,1.943,.029,.027,1.126,.033,'gold')
        fillet(k,[f(.18*cos(pi*u/10),2.174+.381*sin(pi*u/10),.039) for u in range(11)],.021,'chalk',5)


def carve(k):
    cupola(k)
    marble(k)
    transept(k,0,1.762,1.362,(0,1))
    for s in (-1,1):
        transept(k,s*1.736,Y,1.398,(s,0))
        for a in range(10):
            t=tau*a/10
            x,y=2.334*s,2.151
            path=[polar(x,y,.694*cos(j*pi/12),5.274+.609*sin(j*pi/12),t) for j in range(6)]
            fillet(k,path,.023,'gold')
        x=s*.954
        lathe(k,x,-2.974,[(.59,.144,'quarry'),(.912,.155,'chalk'),(1.014,.109,'gold'),
                          (1.804,.098,'porphyry'),(1.906,.157,'chalk'),(2.097,.174,'quarry')])
    for j in range(15):
        a=pi*j/14
        f=point((.974*cos(a),-2.909,2.128+.974*sin(a)),(0,-1))
        jewel(k,f,0,0,.001,.059,.062,'gold' if j%2 else 'sapphire')
