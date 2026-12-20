"""Black glass altar: a solar shrine and an open-air blade workshop.

Two distinct working heights leave a clear lane from the landing. The
knapping bench sits under a tensioned cotton shade; the open fire and
votive blade stand in daylight. This is not a metal-smelting chimney.
"""
from math import cos, pi, sin, tau

from fortress_relief import standard
from glass_forge_blades import blade_bench, great_blade, weapon_stand
from meso_sun_gardens import tuft
from meso_sun_masons import cornice, staircase, talud
from meso_sun_stone import taper


def _platform(k):
    talud(k,0,.124,.031,1.793,1.528,.101,.026,bands=1,pitch=.353)
    cornice(k,0,.124,.127,1.807,1.538,.062,'quarry','stone')
    staircase(k,-.017,-.958,.031,.364,.331,.158,3,.071)
    taper(k,.387,.549,.177,.916,.611,.373,'stone',.071,.068)
    taper(k,.387,.536,.536,.807,.519,.207,'lime',.026,.041)
    # A fire-darkened shelf; the flared cradle is open to the sky behind.
    cornice(k,.387,.528,.711,.922,.617,.123,'quarry','stone','brick')
    for s in (-1,1):
        x = .39+.31*s
        taper(k,x,.487,.829,.211,.304,.144,'stone',.031,.031)
        taper(k,x,.512,.955,.151,.242,.082,'quarry',-.016,.019)
    tuft(k,-.739,-.719,.031,.117,'straw')


def _coals(k,x,y,z,r):
    k.drum((x,y,z),r,.93*r,.048,10,'brick')
    for j in range(8):
        a = tau*j/8
        k.drum((x+r*.684*cos(a),y+r*.621*sin(a),z+.037),r*.341,r*.228,
               (.311+.074*sin(17*j))*r,5,'spice' if j%2 else 'tar')
    # Broad, bent tongues of amber, not a solid yellow cone.
    for i in range(6):
        a = i*2.4
        u,v = cos(a),sin(a)
        rx = x+.367*r*u
        ry = y+.386*r*v
        low = [(rx+r*.349*cos(t*tau/4),ry+r*.34*sin(t*tau/4),z+.045)
               for t in range(4)]
        flare = [(rx+r*(.273*cos(t*tau/4)-u*.182),
                  ry+r*(.29*sin(t*tau/4)-v*.23),z+.119+.029*cos(11*i))
                 for t in range(4)]
        tip = (rx+r*(.221*u+.07),ry+.149*r*v,z+.248+.09*sin(5*i))
        k.join(low,flare,'amber' if i%2 else 'spice')
        for j in range(4):
            k.panel([flare[j-1],flare[j],tip],'spice' if j%3 else 'amber')


def _mouth(k,low,high,loop):
    """Cut a vaulted opening through the clay, with soot on the underside."""
    bottom = loop(.102,.094)
    ceiling = loop(.224,.091)
    for i in range(2,len(low)-2):
        k.panel([low[i],low[i+1],high[i+1],high[i]],'unglazed')
    for i in (-2,2):
        side = [low[i],bottom[i],ceiling[i],high[i]]
        k.panel(side if i<0 else side[::-1],'potsherd')
    for i in range(-2,2):
        j = i+1
        k.panel([low[i],low[j],bottom[j],bottom[i]],'tar')
        k.panel([high[i],ceiling[i],ceiling[j],high[j]],'shade')
        k.panel([bottom[i],bottom[j],ceiling[j],ceiling[i]],'shade')

    # Pressed clay lip. The inner edge exactly follows the opening's crown.
    spring = loop(.101,.339)
    crest = loop(.224,.323)
    return_lip = loop(.224,.264)
    def raised(points,index):
        x,y,z = points[index]
        return x,y,z+.033

    for i in range(-2,2):
        j = i+1
        k.panel([high[i],high[j],crest[j],crest[i]],'potsherd')
        k.panel([crest[i],crest[j],raised(crest,j),raised(crest,i)],'clay')
        k.panel([raised(crest,i),raised(crest,j),raised(return_lip,j),
                 raised(return_lip,i)],'unglazed')
    for i in (-2,2):
        s = 1 if i>0 else -1
        a,b = low[i],high[i]
        u,v = spring[i],raised(crest,i)
        p,q = low[i+s],high[i+s]
        def extend(t,r):
            return tuple(.62*x+.38*y for x,y in zip(t,r))
        for face in ([a,u,crest[i],b],[u,extend(a,p),extend(b,q),v],
                     [v,extend(b,q),raised(return_lip,i)]):
            k.panel(face if i>0 else face[::-1],'clay')


def _fire(k):
    """An open, hand-pressed receiver. Its upper bowl has a rolled rim."""
    x,y,z = .441,-.024,.182
    # More samples around the mouth than the back of the firebox.
    angles = [0.,.27]+[.514+i*(tau-1.028)/14 for i in range(15)]+[tau-.27]
    def loop(t,r):
        out = []
        for i,theta in enumerate(angles):
            a = theta-1.11
            b = r*(1.+.017*sin(4*a+3*t)+.024*cos(3*a-2*t))
            h = z+t+.006*sin(3*a+7*t)
            if t==.224:
                h += .094*max(0.,1.-(min(i,len(angles)-i)/2)**2)**.5
            out.append((x+b*cos(a)+.009*t,y+b*sin(a),h))
        return out

    low = loop(0.,.296)
    for height,r,m in [(.071,.316,'sill'),(.101,.307,'stone'),(.224,.297,'unglazed'),
                       (.347,.271,'unglazed'),(.383,.232,'clay'),(.413,.199,'potsherd'),
                       (.479,.242,'potsherd'),(.543,.297,'unglazed'),(.595,.317,'unglazed'),
                       (.624,.336,'clay'),(.655,.319,'clay'),(.66,.289,'unglazed'),
                       (.647,.257,'potsherd'),(.556,.217,'shade'),(.48,.185,'shade')]:
        high = loop(height,r)
        if height==.224:
            _mouth(k,low,high,loop)
        else:
            k.join(low,high,m)
        low = high
    k.panel(low,'shade')
    _coals(k,x,y,z+.481,.184)
    # The stoking sticks rest on a stone ledge and disappear into the opening.
    taper(k,.527,-.348,.184,.343,.28,.104,'stone',.027,.045)
    for j in range(3):
        k.beam((.45+j*.046,-.434,.302),(.487+j*.037,-.144,.331),
               .043,.044,'tar' if j%2 else 'oak',bevel=True)
        # The charred ends, not floating lumps of gold, catch the fire.
        x = .479+j*.041
        bed = [(x-.025,-.276,.341),(x+.019,-.268,.342),
               (x+.034,-.213,.348),(x-.012,-.206,.346)]
        tip = (x+.013,-.218,.398+.018*sin(j*5))
        for i in range(4):
            k.panel([bed[i-1],bed[i],tip],('tar','spice','amber','brick')[(i+j)%4])


def _cloth(k):
    """A slanting sunshade, pegged at four uneven heights. A soft valley
    between the poles catches a broad shadow above the working surface.
    """
    def point(u,t):
        a = -.888+(.789-.103*t)*u-.039*sin(t*pi)
        b = -.377+(1.023+.058*u)*t-.061*sin(u*pi)
        h = 1.078+.136*t+.097*u+.031*u*t
        sag = .128*sin(t*pi)+.086*sin(u*pi)
        return a,b,h-sag+.017*cos(u*16.+t*1.15)

    for u in (0.,1.):
        for t in (0.,1.):
            a,b,c = point(u,t)
            x = a+.087-.169*u
            y = b+.093-.193*t
            k.beam((x,y,.167),(a,b,c+.051),.069,.078,'oak',bevel=True)
            taper(k,x,y,.182,.138,.15,.13,'stone',.021,.023)
            frac = (c-.453)/(c-.116)
            start = x+(a-x)*frac,y+(b-y)*frac,c-.286
            k.beam(start,point(.293+.431*u,t),.052,.053,'cut')
            k.beam((a,b,c-.024),(a,b,c+.047),.095,.092,'reed')
        # A bent edge pole and a separate cloth selvage at each long side.
        for i in range(3):
            k.beam(point(u,i/3),point(u,(i+1)/3),.043,.048,'cut')
    for t in (0.,1.):
        # Short battens follow the bowed fabric down from the lashings.
        def batten(u):
            a,b,c = point(u,t)
            return a,b,c-.026
        for j in range(4):
            k.beam(batten(j*.25),batten((j+1)*.25),.039,.04,'oak')

    rows = [0.,.065,.101,.288,.516,.774,.926,1.]
    for i in range(10):
        u,v = i*.1,(i+1)*.1
        for j,(a,b) in enumerate(zip(rows,rows[1:])):
            mat = 'brick' if j in (1,6) else 'linen' if i<4 else 'felt'
            if i in (0,9):
                mat='madder'
            k.sheet([point(u,a),point(v,a),point(v,b),point(u,b)],mat)
        # The dyed zigzag follows the folds in the woven cloth.
        a,b = point(u,.103),point(v,.103)
        tip = point((u+v)*.5,.179 if i%2 else .213)
        k.panel([(x,y,z+.012) for x,y,z in (a,b,tip)],'madder')
        a,b = point(u,0.),point(v,0.)
        def hem(p,n):
            return (p[0]-.019,p[1]-.038,p[2]-.103+.03*cos(n*5))
        k.sheet([a,hem(a,i),hem(b,i+1),b],'honey' if i%2 else 'madder')
        for j in range(2):
            t = u+.025+j*.05
            a,b,c = hem(point(t,0.),i+j)
            k.sheet([(a-.014,b+.015,c+.047),(a-.009,b-.023,c-.038-.023*sin(i+j)),
                     (a+.015,b+.008,c+.042)],'reed')
    k.beam((-.841,-.337,.974),(-.846,-.463,.977),.038,.035,'oak')
    standard(k,'meso_sun',(-.738,-.456,.971),.253,.369)


def _receiving_tray(k):
    """Small strapped carriers of picked stone beside the open drop-off lane."""
    x,y = .671,-.766
    for sign in (-1,1):
        k.beam((x+sign*.126,y-.179,.059),(x+sign*.126,y+.181,.096),
               .042,.051,'cut')
        k.box((x+sign*.154,y,.185),(.042,.29,.123),'oak')
        k.box((x,y+.149*sign,.163),(.329,.033,.157),'cut')
    k.box((x,y,.136),(.298,.281,.073),'sill')
    # Roughly cut billets rather than an ore deposit on the building plot.
    for j in range(3):
        xc = x+(j-1)*.082
        taper(k,xc,y,.167,.111,.223,.1+.013*j,
              'stone' if j!=1 else 'quarry',.016,.026)
        taper(k,xc,y+.022*(j-1),.265+.013*j,.091,.169,.052,
              'gold' if j!=2 else 'sand',.012,.021)
    for s in (-1,1):
        v = y+s*.051
        k.beam((x-.167,v,.226),(x-.086,v,.33),.023,.026,'reed')
        k.beam((x-.086,v,.33),(x+.101,v,.353),.024,.023,'reed')
        k.beam((x+.101,v,.353),(x+.183,v,.213),.023,.022,'reed')


def build(k,style,role):
    _platform(k)
    great_blade(k)
    _fire(k)
    _cloth(k)
    blade_bench(k)
    weapon_stand(k)
    _receiving_tray(k)
