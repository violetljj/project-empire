"""Foot and bridle approaches to the granary, terraced fields and the crofts."""
from math import sin, cos, tau, pi, hypot
from random import Random
from ford_river_kit import roof, sheaf, cask
from ford_elm_grove import spray


def approach(k, which):
    # Follow a centreline, using shared mitres at the bend. A strip of
    # cobbles, two coping stones and all the roof courses share stations.
    covered=which in ('cloister','infirmary')
    east=which in ('east','infirmary')
    spine={
        'west':[(-7.73,-1.928),(-8.79,-2.20),(-9.69,-2.23),(-10.56,-1.92),
                (-11.37,-1.26),(-11.82,-.39),(-11.97,.74),(-11.95,1.91),(-11.74,3.25)],
        'east':[(7.73,1.928),(8.77,2.19),(9.89,2.35),(11.07,2.39),(12.23,2.37),
                (13.36,2.53),(14.24,3.02),(14.77,3.76),(14.91,4.65),(14.83,5.59)],
        'cloister':[(-7.73,-1.928),(-8.55,-2.13),(-9.05,-2.56),(-9.04,-3.24),
                    (-8.46,-3.85),(-7.64,-4.24),(-6.89,-4.83),(-6.53,-5.65),
                    (-6.38,-6.54),(-6.11,-7.26),(-5.36,-7.86),(-4.43,-8.14),(-4.19,-8.74)]
        }['east' if east else which]
    end=len(spine)-1
    half=.491 if covered else .699
    def point(i,r=0,h=0):
        x,y=spine[i]
        a,b=spine[max(i-1,0)]
        c,d=spine[min(i+1,end)]
        f=r/hypot(c-a,d-b)
        return x+(b-d)*f,y+(c-a)*f,h+2.603-(2.58 if not covered else 2.536)*i/end
    def strip(i,r0,h0,r1,h1,mat):
        k.panel([point(i,r0,h0),point(i+1,r0,h0),point(i+1,r1,h1),point(i,r1,h1)],mat)
    for i in range(end):
        strip(i,-half,0,half,0,'chalk' if covered else 'sand')
        strip(i,half,-.21,-half,-.21,'stone')
        for s in (-1,1):
            d=s*half
            strip(i,d,-.105*s-.105,d,.105*s-.105,'stone')
            k.beam(point(i,d,.036),point(i+1,d,.036),.143,.109,'chalk')
            k.beam(point(i,d,.325),point(i+1,d,.325),.079,.068,'cut')
            x,y,z=point(i,d*.81,-.166)
            if z>.09:
                k.box((x,y,z/2-.035),(.305,.305,z+.081),'stone')
                k.box((x,y,.156),(.384,.384,.312),'stone')
                k.box((x,y,z-.069),(.39,.39,.183),'chalk')
                for j in (i-1,i+1):
                    if 0<=j<=end and z>.52:
                        u,v,w=point(j,d*.81,-.144)
                        k.beam((x,y,z-.438),((x+u)/2,(y+v)/2,(z+w)/2),.137,.163,'oak')
            k.box(point(i,d,.165),(.116,.126,.369),'cut' if i%2 else 'chalk')
            if covered and i<end-1:
                k.beam(point(i,d,.29),point(i,d,1.345),.102,.107,'chalk')
                k.box(point(i,d,1.068),(.187,.197,.089),'gold')
                k.beam(point(i,d,1.219),point(i+1,d,1.219),.139,.123,'oak')
                k.beam(point(i,d,1.01),point(i,0,1.412),.068,.105,'cut')
                k.beam(point(i,1.30*d,1.296),point(i+1,1.30*d,1.296),.058,.055,'gold')
                for a,b in ((0,.42),(.42,.83),(.83,1.31)):
                    lo,hi=(a,b) if s>0 else (b,a)
                    strip(i,d*lo,1.673-.361*lo**.68,d*hi,1.673-.361*hi**.68,'copper')
        if covered and i<end-1:
            k.beam(point(i,0,1.685),point(i+1,0,1.685),.067,.058,'gold')
    if covered:
        # A short transverse ridge closes the gap at the end of the long arcade.
        x,y=spine[0]
        sign=1 if east else -1
        roof(k,x-sign*.114,y+.576,4.255,.655,.609,.305,'copper',
             turned=True,sections=3,courses=3)
        for s in (-1,1):
            k.beam(point(end-1,s*half),point(end-1,s*half,1.339),.118,.118,'chalk')


def croft(k,cover='reed'):
    k.box((0,0,.54),(1.873,1.37,1.08),'plaster')
    k.box((0,0,.122),(1.97,1.472,.244),'stone')
    for x in (-.93,.08,.94):
        k.box((x,-.692,.58),(.104,.12,1.079),'oak')
        if abs(x)>.5:
            k.box((x,.657,.607),(.102,.132,1.111),'oak')
            k.extrude([(x,-.69,1.078),(x,.69,1.078),(x,0,1.723)],(.037,0,0),'cut')
            k.beam((x,-.675,.266),(x,.467,.99),.092,.106,'oak')
    k.box((-.396,-.713,.476),(.536,.084,.91),'shade')
    for i in range(5):
        k.box((-.565+.085*i,-.76,.417),(.079,.032,.805),'oak' if i!=2 else 'cut')
    k.box((.497,-.714,.668),(.397,.093,.381),'shade')
    k.box((.497,-.766,.466),(.493,.176,.054),'cut')
    for i in range(3):
        k.box((.39+.107*i,-.773,.641),(.03,.038,.348),'oak')
    k.box((0,-.723,.991),(1.998,.097,.083),'oak')
    if cover=='reed':
        from ford_thatch import canopy
        canopy(k)
    else:
        roof(k,0,0,1.736,1.201,.972,.717,cover,sections=4,courses=4)
    k.box((.639,.289,1.571),(.245,.281,1.029),'stone')
    k.box((.639,.289,2.059),(.293,.316,.097),'clay')
    k.box((.639,.289,2.111),(.182,.176,.016),'shade')
    for y in (-.64,.633):
        k.beam((-1.277,y,.01),(-1.277,y,.699),.074,.074,'oak')
        k.beam((-.89,y,.993),(-1.353,y,.671),.081,.088,'cut')
    for i in range(9):
        y=(i-4)*.171
        k.beam((-.91,y,.97),(-1.375,y,.676+.013*sin(i)),.164,.067,'oak' if i%4 else 'cut')
    sheaf(k,-1.05,-.932,.004,.94,'reed')
    cask(k,.766,-.932,.009,.873)


def field(k,garden):
    """Bend the beds along a contour, then cross sprays along each furrow."""
    from ford_botany import card
    rng=Random(84)
    lines=9 if garden else 11
    sep=4.34/lines
    for i in range(lines):
        x=(i-(lines-1)/2)*sep
        start=-2.11+.08*sin(i*1.87)+.018*i
        steps=12 if garden else 15
        def p(t,w,h):
            y=start+t*(4.32-.026*i)
            bend=.49*sin(t*3.25+i*.033)+.033*sin(i*79+t*23)
            return x+bend+w*sep,y,h
        for j in range(steps):
            a,b=j/steps,(j+1)/steps
            k.panel([p(a,-.446,.009),p(a,.446,.009),p(b,.446,.009),p(b,-.446,.009)],'loam')
            q=p((a+b)*.5,rng.uniform(-.12,.12),-.019)
            wind=sin(.94*j-.671*i)+.42*sin(.578*i+.49*j)
            size=rng.uniform(.51,.615)+wind*.054
            pivot=rng.uniform(-1.43,1.43)
            for s in (pivot,pivot+1.56 if pivot<0 else pivot-1.56):
                if garden:
                    card(k,q,.644,size*.882,s,(6,4,6,7,4)[i%5],.021)
                else:
                    card(k,q,rng.uniform(.581,.724),size,s,rng.randrange(4),
                         .081+.051*wind,rng.uniform(.8,.99))


def hedgerow(k):
    rng=Random(61)
    for i in range(29):
        x=(i-14)*.157
        y=.144*sin(x*2.33)+rng.uniform(-.143,.143)
        r=.127+.148*rng.random()
        spray(k,rng,(x,y,.081),r,r*1.27,'leaf','sage' if i%5==0 else 'turf',2)
        spray(k,rng,(x+.017,y-.101,.04),r*.67,.111,'leaf','leaf',1)
        if i%3:
            spray(k,rng,(x,y,.065+r*.83),.068,.078,'turf','blossom' if i%4 else 'herb',2)
    for i in range(5):
        x=i*1.07-2.14
        k.beam((x,.02,0),(x+.035*sin(i),.028,.443+.038*cos(i)),.069,.064,'oak')
        if i<4:k.beam((x,.02,.324),(x+1.07,.02,.347),.056,.044,'cut')


def furnish(emit):
    from ford_crossing import crossing,wares,meadow,mill_house,sails
    emit('tools','mill-house',mill_house)
    emit('tools','sails',sails)
    emit('lane','bell-bridge',crossing)
    emit('tools','apothecary',wares,True)
    emit('tools','stalls',wares,False)
    emit('crop','meadow',meadow)
    for name in ('west','east','cloister','infirmary'):
        emit('bank','way-'+name,approach,name)
    emit('cottage','croft',croft)
    emit('crop','rye',field,False)
    emit('crop','herbs',field,True)
    emit('crop','hedge',hedgerow)
