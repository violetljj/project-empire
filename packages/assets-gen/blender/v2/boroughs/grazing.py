"""A rope-gated summer fold and two wind racks for the steppe.

The turf and the dry yard both start on the common rubbed earth at z=.037.
No stock here: the simulation, not the pasture mesh, supplies the flock.
"""
from math import cos, pi, sin, tau

from works import boulder


def _place(k,start,x,y,angle):
    c,s = cos(angle),sin(angle)
    for i in range(start,len(k.verts)):
        u,v,z = k.verts[i]
        k.verts[i] = x+c*u-s*v,y+s*u+c*v,z


def _rope(k,a,b,slack,mat='reed',w=.019):
    last = a
    for t in [.33,.67,1.]:
        x,y,z = (u+t*(v-u) for u,v in zip(a,b))
        p = x,y,z-4*t*(1-t)*slack
        k.beam(last,p,w,w,mat)
        last = p


def _pennon(k,x,y,z,w):
    # A clan knot and split, wind-combed tails, not a solid painted rail.
    k.drum((x,y,z-.03),.055,.051,.057,7,'team')
    for i in [0,1]:
        def pt(t,d):
            return (x+w*sin(t*1.334)+.021*d,
                    y-.027-.073*t-.036*i+.026*sin(t*7),
                    z-.052*i-.019*d-.065*d*(1-t)+.049*sin(5*t)-.032*i*t)
        for j in range(5):
            a,b = j/5,(j+1)/5
            k.sheet([pt(a,0),pt(b,0),pt(b,1),pt(a,1)],'team' if not i else 'linen')


def _tuft(k,x,y,h,seed,flower=False):
    # Arrow-shaped leaves turn into the same wind as the cloth. A few
    # dry tips and pale flowers collect in the lee of the posts.
    for i in range(5):
        a = seed*1.33+i*2.4
        u,v = cos(a)*h,sin(a)*h
        def pt(t,r):
            return (x+u*(.11+.448*t)+v*r+t*t*h*.191,
                    y+v*(.11+.448*t)-u*r,
                    .041+t*h*(.769+.224*sin(a)))
        mat = ('leaf','sage','reed','turf','sage')[(seed+i*2)%5]
        k.sheet([pt(0,-.217),pt(0,.215),pt(1,0)],mat)
        if flower and i%2==1:
            k.drum(pt(.984,0),h*.131,0,h*.147,5,'blossom' if i==1 else 'straw')


def _sward(k):
    outer,inner = [],[]
    for i in range(47):
        a = tau*i/47
        u,v = cos(a),sin(a)
        scale = (.914+.028*sin(13*a)+.035*sin(9*a))/(u**4+v**4)**.25
        x,y = u*scale,v*scale
        outer.append((x,y,.038))
        r = .864-.066*sin(4*a)-.057*cos(9*a)
        inner.append((x*r,y*r,.051+.004*sin(7*a)))
    centre = -.107,.068,.057
    k.join(outer,inner,'turf')
    for i,p in enumerate(inner):
        k.panel([inner[i-1],p,centre],'turf')
    # Two zones of worn ground: the narrowing entrance and the water's edge.
    path = [(-.138,-.902,.164),(-.111,-.721,.183),(-.087,-.593,.129),
            (.027,-.487,.147),(.103,-.436,.088),(.181,-.384,.048)]
    for (x,y,r),(u,v,t) in zip(path,path[1:]):
        k.panel([(x-r,y,.059),(x+r,y,.059),(u+t,v,.059),(u-t,v,.059)],'loam')
    for i in range(32):
        a = i*2.4
        r = .496+.317*(.5+.5*sin(8*a))
        u,v = r*cos(a),r*sin(a)
        for j in [0,1]:
            x,y = u+.082*j,v+.066*j
            if (.372<x<.765 and -.489<y<.317) or (x<-.121 and y>.194):
                continue
            _tuft(k,x,y,.076+.044*sin(i*.61+j),i+j,i%9==1 and not j)
    for i in range(11):
        x,y = .346*sin(i*2.53),.333*cos(i*2.016)
        _tuft(k,x,y,.054+.017*sin(i),i)


def _paddock(k):
    # Posts follow the fall of the ground. Keep a real opening between
    # the two gate standards, without even a low rope across the approach.
    line = [(-.419,-.807,.619),(-.689,-.693,.421),(-.813,-.391,.383),
            (-.868,.061,.494),(-.782,.501,.446),(-.524,.742,.398),
            (-.081,.834,.46),(.408,.796,.419),(.775,.616,.481),
            (.898,.231,.404),(.834,-.213,.438),(.674,-.604,.394),
            (.441,-.756,.44),(.14,-.794,.523)]
    last = None
    for i,(x,y,h) in enumerate(line):
        u,v = x+.029*sin(5*i),y+.026*cos(i*1.63)
        k.beam((x,y,.041),(u,v,h),.067,.069,'oak' if i%3 else 'tar',True)
        k.drum((u,v,h-.076),.049,.049,.041,6,'cut')
        k.drum((u,v,h-.006),.039,.041,.017,6,'cut')
        high = u,v,h-.059
        low = x,y,.165+.024*sin(i)
        if last:
            a,b = last
            if i in (3,5,7,8,10):
                k.beam(a,high,.034,.047,'oak')
            else:
                _rope(k,a,high,.056+.023*cos(i),'cut',.024)
            if i in (1,2,4,9,11,12,13):
                _rope(k,b,low,.038,'reed',.016)
            elif i in (3,6,8):
                k.beam(b,low,.031,.041,'cut')
        last = high,low
        _tuft(k,x-.034,y-.026,.125+.017*(i%3),i,i%4==2)
        if i in (0,2,6,9,12):
            boulder(k,(x-.044,y+.038,.041),.067+.014*(i%3),'quarry' if i%2 else 'stone')
    _pennon(k,-.419,-.781,.574,-.243)


def _trough(k):
    # Split timber, flared sides, dark end-grain and a low water level.
    def rim(w,d,z):
        return [(a*w,b*d,z) for a,b in [(-1,-1),(1,-1),(1,1),(-1,1)]]
    top = rim(.139,.341,.272)
    bottom = rim(.095,.309,.126)
    inner = rim(.107,.315,.272)
    wet = rim(.098,.307,.222)
    k.panel(bottom[::-1],'tar')
    k.join(bottom,top,'oak')
    k.join(top,inner,'cut')
    k.join(inner,wet,'tar')
    k.panel(wet,'copper')
    for s in [-1,1]:
        y = s*.22
        k.box((0,y,.086),(.293,.087,.096),'tar')
        for p in [-1,1]:
            k.beam((p*.092,y,.119),(p*.145,y,.272),.033,.022,'iron')
        k.box((0,y+.018,.224),(.102,.009,.004),'chalk')
    for i in range(15):
        def worn(j):
            a = tau*j/15
            return (.237+.031*sin(a*4))*cos(a),.402*sin(a),.059
        k.panel([worn(i),worn(i+1),(0,0,.062)],'loam')


def _fodder(k):
    # A tied, bell-shaped haycock, open on one side above the feed rack.
    rings = []
    for r,z in [(.222,.049),(.266,.311),(.228,.519),(.128,.703),(.033,.799)]:
        ring = []
        for j in range(14):
            a = tau*j/14
            reach = r*(1+.048*sin(3*a+z*9))
            ring.append((reach*cos(a)+.046*z,reach*sin(a),z+.012*sin(a*5)))
        rings.append(ring)
    for a,b in zip(rings,rings[1:]):
        k.join(a,b,'reed')
    k.drum((.021,0,.044),.029,.021,.842,7,'oak')
    for layer in [2,3]:
        edge = rings[layer]
        for i,p in enumerate(edge):
            x,y,z = p
            u,v,_ = edge[i-1]
            a = (x*1.169,y*1.169,z-.111)
            b = (u*1.162,v*1.162,z-.117)
            tip = ((x+u)*.61,(y+v)*.61,z-.159-(i%3)*.027)
            mat = 'straw' if (i+layer)%4==0 else 'reed'
            k.sheet([b,a,p,edge[i-1]],mat)
            k.sheet([b,tip,a],mat)
            k.beam(p,edge[i-1],.019,.022,'cut')
    for x in [-.267,.267]:
        k.box((x,-.237,.213),(.056,.056,.346),'oak')
        k.box((x,-.062,.114),(.062,.425,.076),'cut')
    for i in [8,13]:
        last = (.018,0,.791)
        for j in [3,2,1,0]:
            x,y,z = rings[j][i]
            end = (x*1.075,y*1.075,z)
            k.beam(last,end,.021,.018,'cut')
            last = end
    for z in [.179,.339]:
        k.box((0,-.237,z),(.594,.049,.042),'cut')


def _pasture(k):
    _sward(k)
    _paddock(k)
    start = len(k.verts)
    _fodder(k)
    _place(k,start,-.399,.471,.473)
    start = len(k.verts)
    _trough(k)
    _place(k,start,.553,-.098,-.136)


def _frame(k,span,h,slope,foot):
    # Two pairs of crossed legs and one crooked rail keep the ends in tension.
    for s in [-1,1]:
        x = span*s
        top = h+slope*x
        for t in [-1,1]:
            k.beam((x*1.082,t*foot,.058),(x,-.013*t,top+.114),.063,.067,'oak',True)
        k.drum((x,0,top-.063),.068,.069,.052,7,'reed')
        k.drum((x,0,top+.042),.06,.062,.029,7,'cut')
        k.beam((x,-foot,.095),(x,foot,.095),.044,.069,'tar')
    u = span+.1
    k.beam((-u,0,h-u*slope),(u,0,h+u*slope),.075,.074,'cut',True)


def _pelt(k,x,top,w,drop,phase,mat):
    # Raised ears and stretched corners, scooped flanks and a fuller belly.
    # The grain side falls away from the stretched perimeter between its ties.
    widths = [1.,.649,.731,.849,.736,.654,1.]
    head = [0,.075,.139,.084,.047,.081,.131,.066,0]
    foot = [0,.076,.135,.118,.043,.096,.139,.082,0]
    def point(i,j):
        u,t = i/4-1,j/6
        xoff = u*w*widths[j]/2+.018*sin(pi*t+phase)*sin(pi*t)
        z = top-drop*(t+head[i]*(1-t)**3-foot[i]*t**3)+u*.017
        bow = (.031+.094*(1-u*u))*sin(t*pi)
        y = -.042-bow+.027*sin(8*u+phase+t*1.56)*(.336+sin(pi*t))
        return x+xoff,y,z
    for i in range(8):
        for j in range(6):
            a,b = point(i,j),point(i+1,j)
            c,d = point(i+1,j+1),point(i,j+1)
            k.sheet([a,b,c],mat)
            k.sheet([a,c,d],mat)
    for i in [0,4,8]:
        a = point(i,0)
        u = a[0]+.016*(i//4-1)
        k.beam(a,(u,0,1.381+.091*u),.014,.018,'reed')
    for i in [0,8]:
        a = point(i,6)
        k.beam(a,(a[0]+.024*(i//4-1),-.021,.251),.014,.015,'cut')
        for j in range(6):
            k.beam(point(i,j),point(i,j+1),.009,.011,'cut' if mat!='cut' else 'reed')


def _high_rail(k):
    _frame(k,.739,1.381,.091,.203)
    k.beam((-.767,-.019,.248),(.767,-.019,.248),.046,.046,'oak')
    _pelt(k,-.464,1.197,.416,.763,.12,'cut')
    _pelt(k,-.006,1.314,.444,.914,1.3,'felt')
    _pelt(k,.461,1.227,.395,.763,2.82,'oak')
    for x in [-.739,.739]:
        k.beam((x,0,1.403+.091*x),(x*.555,.243,.116),.021,.021,'reed')
        k.beam((x*.555,.243,.041),(x*.555,.243,.177),.057,.047,'tar')
    _pennon(k,-.738,0,1.393,.353)


def _low_rail(k):
    # Folded strips of russet and honey-brown jerky. Turn the ends on the
    # breeze, with a short return over the rail visible from behind.
    _frame(k,.347,.957,-.101,.17)
    for i in range(6):
        x = -.266+.102*i
        h = .957-.101*x
        def pt(j,t):
            a = t*(.214+1.132*sin(i*1.87))
            w = (.032+.007*cos(i+t*7))*j
            return (x+.021*sin(t*6+i)*t+w*cos(a),-.051-.037*t+w*sin(a),
                    h-(.453+.095*sin(i*3.42))*t)
        mat = ('oak','cut','oxblood','reed')[i%4]
        k.sheet([pt(-1,0),pt(1,0),(x+.029,-.037,h+.049),(x-.031,-.037,h+.049)],mat)
        k.sheet([(x-.031,-.037,h+.049),(x+.029,-.037,h+.049),
                 (x+.029,.073,h+.056),(x-.031,.073,h+.056)],mat)
        k.sheet([(x+.029,.073,h+.056),(x-.031,.073,h+.056),
                 (x-.036,.061,h-.241),(x+.019,.074,h-.219)],mat)
        for j in range(5):
            a,b = j/5,(j+1)/5
            k.sheet([pt(-1,a),pt(1,a),pt(1,b),pt(-1,b)],mat)
    _rope(k,(-.351,0,.602),(.348,0,.577),.071)


def _straw_roof(k):
    # Bundles break the windward eave into warm straw, dark wet edge and
    # amber tips. The top course is caught under two cords across the ridge.
    for s in [-1,1]:
        def pt(i,t,z=0):
            u = i/5-1
            return (.408*u,s*(.356+.038*cos(i*6.9))*t,
                    1.171-.354*t-.033*(1-u*u)+.076*t*t-.028*sin(8*i)*t+z)
        for i in range(10):
            for a,b,mat in [(0,.732,'reed'),(.732,1.,'cut')]:
                k.sheet([pt(i,a),pt(i+1,a),pt(i+1,b),pt(i,b)],mat)
            p,q = pt(i,.719,.017),pt(i+1,.719,.017)
            end = 1.105+.051*sin(i*2.24)
            k.sheet([p,q,pt(i+.78,end,-.063),pt(i+.08,end-.039,-.09)],
                    'straw' if i%4==1 else 'reed')
        for i in [2,8]:
            for a,b in [(0,.48),(.48,1.037)]:
                k.beam(pt(i,a,.034),pt(i,b,.026),.016,.016,'tar')
    k.beam((-.433,0,1.17),(.426,0,1.168),.092,.079,'cut',True)
    for x in [-.319,.311]:
        for s in [-1,1]:
            k.beam((x,s*.261,.05),(x,s*.261,.953),.054,.06,'oak')
            k.beam((x,s*.375,.829),(x,-s*.053,1.184),.051,.049,'oak')
            k.drum((x,s*.261,.813),.046,.041,.055,6,'madder')
        k.beam((x,-.292,.856),(x,.293,.856),.046,.047,'cut')
    for s in [-1,1]:
        k.box((0,s*.263,.889),(.739,.062,.041),'oak')


def _counter(k):
    _straw_roof(k)
    for x in [-.262,.257]:
        k.box((x,-.156,.213),(.078,.26,.346),'tar')
    k.box((0,-.173,.397),(.651,.292,.056),'cut')
    k.drum((-.139,-.178,.424),.132,.116,.069,10,'oak')
    k.drum((-.139,-.178,.492),.116,.114,.023,10,'cut')
    for i in range(3):
        k.box((.132+.011*i,-.164,.456+.052*i),(.213,.128,.057),
              ['reed','linen','felt'][i])
    for x in [.077,.186]:
        k.box((x,-.174,.501),(.018,.149,.172),'oak')
    k.pot(.081,.149,.125,.087,.186,'clay')
    k.box((0,.197,.082),(.561,.179,.087),'cut')


def _curing(k):
    for fn,x,y,a in [(_high_rail,-.021,.527,.178),(_low_rail,-.604,-.408,-1.254),
                     (_counter,.496,-.304,-.119)]:
        start = len(k.verts)
        fn(k)
        _place(k,start,x,y,a)
    k.drum((.041,-.723,.038),.094,.134,.168,10,'reed')
    for z in [.097,.193]:
        k.drum((.041,-.723,z),.141 if z>.15 else .122,.142 if z>.15 else .123,.024,10,'oak')
    k.dome((.041,-.723,.211),.128,.079,10,'straw',3)
    k.pot(.706,.241,.037,.123,.227,'clay')
    for i,(x,y) in enumerate([(-.807,-.339),(-.724,.166),(-.306,.81),(.344,.856),
                              (.811,.745),(.872,.05),(.703,-.709),(-.124,-.68)]):
        _tuft(k,x,y,.119+.038*cos(i*5),i,i%3==0)
        _tuft(k,x-.061,y+.052,.087,i+1)


def build(k,style,role):
    if role=='steppe_pasture':
        _pasture(k)
    else:
        _curing(k)
