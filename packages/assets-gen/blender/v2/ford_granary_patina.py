"""Low street dressing, with flowers limited to the outside of the riding rail."""
from math import cos, sin, pi
from random import Random

from ford_botany import card
from ford_granary_goods import BOTH, lathe, barrel, sack


def fringe(k,elm,fourth):
    rng=Random(3387+int(elm))
    for i in range(46):
        x=(i-22.5)*.34
        # Keep open lengths of bare edge between the lower drifts.
        if i%11 in (2,6,7) or abs(x)<.435:
            continue
        z=2.56
        n=3 if fourth else 2
        for j in range(n):
            h=rng.uniform(.141,.378)*(1 if elm else .78)
            a=rng.uniform(-.61,.61)
            dye=4 if j==0 else rng.choice([4,4,7,6 if elm else 7])
            card(k,(x+rng.uniform(-.106,.106),rng.uniform(-1.64,-1.435),z),
                 rng.uniform(.303,.507),h,a,dye,.026*cos(i*j),rng.uniform(.8,.973))
        if i%7 in (1,3) and abs(x)>1.68:
            # Trailing leaves wrap over, rather than end at, the timber lip.
            card(k,(x,-1.776,2.318+.08*sin(i)),.41,.409,.052,4,.079,.86)
    # A dark bedding course separates the high coping from the arch blocks.
    for s in BOTH:
        k.box((4.776*s,-1.599,2.459),(6.416,.161,.116),'tar')
        for i in range(17):
            x=s*(1.727+i*.381)
            k.beam((x,-1.68,2.511),(x,-1.573,2.307),.126,.138,
                   'cut' if not fourth or i%3 else 'chalk')
        k.box((4.776*s,-1.649,2.514),(6.416,.125,.043),'oak')


def border(k,x,y,width,index,elm=False):
    rng=Random(482+int(x*43))
    n=4+index%3
    x=max(-7.65+width*.5,min(x,7.65-width*.5))
    for i in range(n):
        a=x+width*(i/(n-1)-.5)
        height=rng.uniform(.26,.54)
        color=(6 if elm else 7) if i%3==1 else 4
        card(k,(a,y+rng.uniform(-.116,.106),.002),rng.uniform(.43,.59),height,
             rng.uniform(-.47,.47),color,.052,.959)
        card(k,(a,y+.032,.018),.406,height*.64,rng.uniform(-1.35,1.29),
             4 if i%2==1 else 7,-.047,.862)


def colors(k,x,y,z,w,h):
    # Indigo swallow shield, yellow welt, double-sided reverse for rake views.
    k.box((x,y+.046,z),(w*1.25,.079,.071),'gold')
    def p(u,v,depth=0):
        return (x+w*u,y-.044*cos(u*9)-.07*v+depth,
                z-h*v+.405*w*v*abs(2*u))
    for a,b in zip((-.5,-.442,-.24,0,.24,.442),(-.442,-.24,0,.24,.442,.5)):
        for c,d in ((0,.086),(.086,.94),(.94,1)):
            mat='gold' if d==1 or abs(a+b)>.9 else 'team' if c==0 else 'bluecloth'
            face=[p(a,d),p(b,d),p(b,c),p(a,c)]
            k.panel(face,mat)
            k.panel(face[::-1],mat)
    # A single eight-pointed guild mark rather than many fine lines.
    center=(x,y-.121,z-.52*h)
    for j in range(8):
        def ray(t,r):
            return (x+w*r*sin(t*pi/4),center[1],center[2]+w*r*1.476*cos(t*pi/4))
        k.panel([center,ray(j+.5,.105),ray(j,.319 if j%2==0 else .248),
                 ray(j-.5,.105)],'gold')
    for s in BOTH:
        k.box((x+s*.566*w,y+.046,z),(.057,.097,.123),'gold')


def hanging_basket(k,x,z,n):
    y=-1.385
    for s in BOTH:
        k.beam((x+s*.143,y,z-.415),(x,y,z),.017,.017,'cut')
    lathe(k,x,y,z-.54,[(0,.061,None),(.121,.16,'oxblood'),(.147,.17,'cut')],7)
    for i in range(3):
        card(k,(x+.112*(i-1),y-.092,z-.49+.041*cos(n+i)),
             .394,.325,.619*(i-1),4 if i!=1 else 6,.047*sin(n+i))


def lantern(k,x,y,z):
    # A cantilever fixed to the masonry, with a scalloped bronze cap.
    k.beam((x,y+.457,z),(x,y-.045,z-.036),.048,.068,'tar')
    k.beam((x,y+.399,z-.317),(x,y+.094,z-.003),.046,.046,'oxblood')
    k.beam((x,y,z-.256),(x,y,z),.032,.032,'tar')
    lathe(k,x,y,z-.646,[(0,.042,None),(.098,.147,'tar'),(.128,.135,'gold'),
                         (.257,.166,'straw'),(.319,.13,'honey'),(.346,.174,'tar'),
                         (.456,.057,'oxblood'),(.505,.048,'gold')],8)
    for s in BOTH:
        k.beam((x+s*.124,y-.088,z-.543),(x+s*.124,y-.09,z-.302),.023,.027,'tar')
    k.box((x,y-.164,z-.437),(.106,.019,.122),'blossom')


def rack(k,x,w,n,fortress):
    # Staggered tie-beam, vent slats and paired knees in the dark reveal.
    z=1.347 if fortress else 1.191
    k.box((x,-.474,z),(w*.902,.169,.129),'cut')
    k.box((x,-.497,z-.085),(w*.851,.131,.05),'oxblood')
    for s in BOTH:
        a=x+s*w*.323
        k.box((a,-.436,.847),(.075,.097,1.452),'oak')
        k.beam((a,-.461,z-.427),(a-.282*s,-.461,z),.067,.077,'cut')
        k.beam((x,-.481,z),(x+s*.507,-.481,z+.569),.076,.082,'oak')
    if fortress:
        for i in range(-2,3):
            k.box((x+i*.235,-.39,1.609),(.057,.071,.671),'oak')
        # Squat bales of wheat tied with dark fibre and stacked at the rear.
        for i in range(3):
            a=x+(i-1)*.446
            h=.682+.193*cos(i+n*2.314)
            k.box((a,-.637,.138+h*.5),(.421,.39,h),'cut')
            lathe(k,a,-.707,.137+h,[(0,.202,None),(.104,.235,'reed'),
                                     (.253,.198,'reed')],6,1.172)
            k.box((a,-.926,h+.254),(.056,.053,.218),'oxblood')
    if n%2:
        sack(k,x-.258,-1.329,.14,.161,.498,'straw')
    elif n%4:
        barrel(k,x+.166,-1.313,.14)
    else:
        barrel(k,x-.327,-1.315,.14)
