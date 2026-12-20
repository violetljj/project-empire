"""Cold-knapped glass, the sun backplate and the knapper's tools."""
from math import cos, sin, tau

from meso_sun_stone import taper


def _knife(k,x,y,z,w,h,angle,*,flat=False,large=False):
    """Two scalloped edges flake away from a pair of unbroken ridges.

    Width never repeats from one flute to the next. The bright facets are
    tiny; the black silhouette, not a painted zigzag, defines the cutting edge.
    """
    c,s = cos(angle),sin(angle)

    def point(t,u,d):
        along = t*h
        a = w*(u+.096*t*t)
        b = w*d
        if flat:
            return x+a*c-along*s,y+a*s+along*c,z+b
        return x+a*c+b*s,y+a*s-b*c,z+along

    cuts = [(0.,.286),(.116,.391),(.236,.478),(.351,.502),(.494,.461),
            (.628,.372),(.726,.283),(.827,.207),(.917,.109)]
    if not large:
        cuts = [(0.,.271),(.229,.502),(.576,.382),(.832,.172)]
    tip = point(1.,0.,0.)
    for sign in (-1,1):
        for face in (-1,1):
            def lay(pts,mat):
                k.panel(pts if sign==face else pts[::-1],mat)

            def rib(t,r):
                return (point(t,.031*sin(10*t),r*.458*face),
                        point(t+.014*sign,r*.591*sign,r*.344*face),
                        point(t+.006*sign,r*sign,0.))

            for i,((t,r),(v,p)) in enumerate(zip(cuts,cuts[1:])):
                a,b,d = rib(t,r)
                e,f,g = rib(v,p)
                # Shallow pressure scars on alternating sides of the blade.
                facet = (i*3+2*sign+face)%7
                lay([a,b,f,e],'obsidian')
                chip = point(.54*t+.46*v,(r+p)*sign*(.454+.026*cos(23*i)),0.)
                lay([b,d,chip],'slate' if facet==1 else 'obsidian')
                lay([b,chip,f],'iron' if facet in (2,5) else 'obsidian')
                lay([f,chip,g],'iron' if facet==4 else 'obsidian')
            a,b,d = rib(*cuts[-1])
            lay([a,b,tip],'obsidian')
            lay([b,d,tip],'slate' if sign<0 else 'obsidian')


def great_blade(k):
    """The altar's single votive knife eclipses the hammered solar mirror."""
    x,y,z = .389,.511,1.205
    angle = .329
    c,s = cos(angle),sin(angle)

    def point(u,d,v):
        return x+u*c+d*s,y+u*s-d*c,z+v

    def ring(r,d):
        return [point(r*cos(i*tau/20),d,r*sin(i*tau/20)) for i in range(20)]

    band = ring(.427,-.111)
    for r,d,mat in [(.443,-.046,'sill'),(.419,-.022,'gold'),(.364,-.023,'sand'),
                    (.349,-.047,'clay'),(.351,-.117,'stone'),(.427,-.111,'sill')]:
        inner = ring(r,d)
        k.join(band,inner,mat)
        band = inner
    # Pairs of beaten clasps carry the flared ends of the solar mirror.
    # The metal turns over the rim; there is no square finial at the tip.
    for u in (-1,1):
        def metal(a,b,d):
            return point(u*a,d,u*b)
        for side in (-1,1):
            clasp = [metal(a,b*side,d) for a,b,d in
                     ((.349,0.,-.015),(.477,0.,.014),(.443,.048,-.026),
                      (.397,.072,-.018),(.356,.058,-.016))]
            k.panel(clasp[::side],'gold' if side>0 else 'sand')
            back = [metal(a,b*side,-.098) for a,b in
                    ((.359,0.),(.461,0.),(.434,.048),(.397,.072),(.36,.058))]
            k.panel(back[::-side],'clay')
            for i in range(1,len(back)):
                j = (i+1)%len(back)
                k.panel([back[i],back[j],clasp[j],clasp[i]][::side],'sand')
        for i in (-1,0,1):
            a = .528-.039*abs(i)
            b = .062*i
            stem = [metal(r,b+t,d) for r,t,d in
                    ((.423,-.019,-.042),(.485-.023*abs(i),-.032,-.031),
                     (a,.011*i,-.053),(.448,.021,-.038),(.414,.024,-.046))]
            k.extrude(stem,(.028*s,-.028*c,0.),'gold' if i==0 else 'sand')
    for sign in (-1,1):
        k.beam(point(sign*.281,-.114,-.433),point(sign*.339,-.09,-.183),
               .109,.116,'stone',bevel=True)
        k.beam(point(sign*.082,.077,-.435),point(sign*.119,.063,-.257),
               .049,.066,'gold')
    at = point(0,.084,-.419)
    _knife(k,*at,.448,1.165,angle,large=True)
    k.beam(point(-.224,.127,-.316),point(.224,.127,-.316),
           .107,.073,'cut',bevel=True)
    for sign in (-1,1):
        k.beam(point(sign*.168,.034,-.316),point(sign*.168,.218,-.316),
               .028,.088,'gold')


def blade_bench(k):
    """A chip-strewn cutting bed with a hammerstone, punches and two billets."""
    for x in (-.741,-.296):
        taper(k,x,-.428,.182,.169,.284,.221,'stone',.029,.036)
    k.beam((-.839,-.431,.391),(-.182,-.431,.391),.329,.097,'oak',bevel=True)
    k.box((-.492,-.432,.442),(.467,.295,.036),'cut')
    for x,r in ((-.644,-.178),(-.405,.475)):
        _knife(k,x,-.536,.475,.096,.211,r,flat=True)
    k.drum((-.266,-.478,.436),.062,.077,.068,7,'stone')
    k.drum((-.266,-.478,.501),.075,.045,.042,7,'quarry')
    k.beam((-.761,-.527,.452),(-.694,-.381,.493),.036,.037,'chalk')
    for i in range(8):
        a = i*2.399
        x = -.509+.224*cos(a)
        y = -.439+.113*sin(a)
        k.extrude([(x-.023,y,.458),(x+.031,y-.026,.458),
                   (x+.011,y+.016,.458)],(.004,.006,.019),'obsidian' if i%3 else 'slate')


def weapon_stand(k):
    """Completed war clubs: black cutting flakes set into a wood spine."""
    # The rear rails are pegged to the shade's slanting corner post.
    k.box((-.758,.101,.516),(.107,.103,.666),'oak')
    for z in (.374,.743):
        k.beam((-.792,.055,z),(-.792,.614,z),.068,.068,'cut')
    for j in range(2):
        y = .184+j*.266
        k.beam((-.831,y,.185),(-.883,y,.978+.046*j),.092,.079,'oak',bevel=True)
        k.beam((-.849,y,.504+.028*j),(-.882,y,.96+.045*j),.123,.096,'cut',bevel=True)
        for sign in (-1,1):
            a = y+.048*sign
            b = a+.058*sign
            for i in range(4):
                z = .533+.097*i+.031*j
                x = -.857-.007*i
                # Each inset tooth thins to one chipped, dark cutting edge.
                edge = [(x,a,z),(x,b,z+.013),(x,b,z+.076),(x,a,z+.091)]
                def tooth(side):
                    scale = (.038,.006,.004,.036)
                    pts = [(u+side*r,v,w) for (u,v,w),r in zip(edge,scale)]
                    return pts if sign>0 else pts[::-1]
                back,front = tooth(-1),tooth(1)
                k.panel(back[::-1],'obsidian')
                k.panel(front,'obsidian')
                k.join(back,front,'obsidian')
        k.box((-.851,y,.485+.028*j),(.129,.143,.061),'reed')
