"""The levy meets under a single deep-voiced muster bell. Opposing galleries
are a lance rack and a shield walk rather than two more residential gables.
The gable may reach past the party line; every stone is inside the plot."""
from math import cos, pi, sin


def escutcheon(k, x, y, z, r, colour):
    # A slightly convex kite shield, turned frame, split field and brass boss.
    shape = [(-.91, .85), (0., 1.14), (.91, .85), (.75, -.22), (0., -1.18), (-.75, -.22)]
    def rim(a, dy):
        return [(x+r*w*a, y+r*dy, z+r*h*a) for w, h in shape]
    lip = rim(1., -.11)
    edge = rim(.86, -.16)
    hub = (x, y-.37*r, z)
    for i in range(6):
        a = rim(.99, .09)
        k.panel([a[i-1], a[i], lip[i], lip[i-1]], 'tar')
        k.panel([edge[i-1], edge[i], lip[i], lip[i-1]], 'cut' if i in (0, 3) else 'gold')
        k.panel([edge[i-1], hub, edge[i]], colour if i in (1, 2, 5, 0) else 'indigo')
    k.beam((x, y-.3*r, z), (x, y-.5*r, z), r*.41, r*.40, 'gold', True)


def bell(k):
    x, y = 0., -1.345
    start = len(k.verts)
    # The mouth stays hollow. Crown, shoulder, waist, sound bow, turned rim.
    steps = [(.039, 2.855), (.14, 2.812), (.194, 2.74), (.232, 2.49),
             (.329, 2.345), (.354, 2.318), (.35, 2.269), (.309, 2.253),
             (.278, 2.30), (.19, 2.43)]
    def ring(r, z):
        return [(x + r*cos(i*pi/7), y+r*sin(i*pi/7), z) for i in range(14)]
    for i, (a,b) in enumerate(zip(steps, steps[1:])):
        k.join(ring(*b), ring(*a), ['oak', 'gold', 'gold', 'gold', 'cut', 'gold', 'gold', 'tar', 'shade'][i])
    k.drum((x, y, 2.428), .193, .19, .02, 12, 'shade')
    k.drum((x, y, 2.112), .04, .033, .36, 7, 'iron')
    k.drum((x, y, 2.139), .08, .073, .119, 8, 'cut')
    k.drum((x, y, 2.405), .301, .277, .033, 14, 'cut')
    k.drum((x, y, 2.744), .207, .182, .042, 14, 'cut')
    for i in range(start,len(k.verts)):
        a,b,h = k.verts[i]
        k.verts[i] = a*1.192,y+(b-y)*1.192,h-.031
    k.box((0, y, 2.873), (1.188, .139, .12), 'tar')
    for s in (-1, 1):
        k.box((.122*s, y, 2.84), (.053, .174, .21), 'iron')
        k.beam((.568*s, y, 2.48), (.298*s, y, 2.867), .076, .082, 'oak')
    k.beam((.45, -1.342, 2.90), (.45, -1.429, 2.04), .027, .026, 'cut')


def gate(k):
    for i in range(4):
        k.box((0, -1.371+i*.146, .076+.084*i),
              (1.284-.048*i, .208, .081+i*.008), ['sill','stone','quarry','sill'][i])
    # Stepped back a bay so the doors sit in real shade.
    k.box((0, .175, .925), (1.43, 1.66, 1.78), 'stone')
    k.box((0, -.680, .924), (1.108, .084, 1.456), 'shade')
    for i in range(-5, 5):
        x = .094*i+.047
        ht = .82+.30*(1.-(x/.48)**2)**.5
        k.box((x, -.741, .358+ht*.5), (.089, .045, ht), ['tar','oak','tar'][i%3])
    for s in (-1, 1):
        for z in (.51, .875, 1.131):
            k.box((s*.255, -.778, z), (.382, .032, .04), 'iron')
        k.box((s*.09, -.805, .88), (.065, .052, .072), 'gold')
        k.box((s*.624, -.824, .645), (.243, .473, 1.209), 'stone')
        for j in range(6):
            k.box((s*.634, -1.055, .151+j*.185), (.264+.022*(j % 2), .118, .171),
                  ['quarry','sill','quarry','stone'][j%4])
        k.box((s*.636, -.974, 1.193), (.32, .375, .093), 'chalk')
        k.box((s*.678, -.894, 1.451), (.177, .39, .443), 'quarry')
    k.arch((0, -.89, 1.21), .477, .17, .365, 'sill', 13, .31)
    def joint(t, r, y=-1.046):
        a = t*pi/11
        return ((.48+r)*cos(a), y, 1.209+(.313+r)*sin(a))
    for i in range(11):
        step = .037 if i==5 else 0.
        k.extrude([joint(i+.017, -step), joint(i+.017, .179+step),
                   joint(i+.983, .179+step), joint(i+.983, -step)],
                  (0, -.104-step, 0), ('quarry','chalk','quarry','fossil')[i%4])
    k.box((0, -.885, 1.779), (1.585,.674,.155), 'stone')
    k.box((0, -.873, 1.857), (1.724,.809,.095), 'sill')
    # An iron-banded bridge carries the load of the ringing gallery.
    for i in range(7):
        k.box(((i-3)*.235, -1.198, 1.804), (.087, .19, .148), 'tar')
    for s in (-1,1):
        k.beam((.64*s, -1.061, 1.458), (.64*s, -1.248, 1.843), .122, .12, 'oak')


def belfry(k):
    k.box((0, .053, 2.228), (1.214, 1.74, 1.179), 'shade')
    k.box((0, -.251, 1.946), (1.649, 2.246, .135), 'oak')
    k.box((0, -.259, 2.013), (1.684, 2.271, .038), 'cut')
    for s in (-1, 1):
        for y in (-1.22, -.587, .144, .798):
            k.box((s*.655, y, 2.396), (.131,.159,.856), 'oak')
            k.box((s*.655, y, 2.106), (.156,.177,.084), 'gold')
        k.box((s*.631, -.099, 2.411), (.063,1.675,.764), 'plaster')
        k.box((s*.687, -.213, 2.76), (.155,2.327,.166), 'tar')
        for j in range(3):
            k.beam((s*.705, -.623+j*.476, 2.079), (s*.705, -.16+j*.476, 2.743),
                   .064,.073,'oak')
        k.beam((s*.689, -.677, 2.076), (s*.689, -1.278, 2.72), .094, .081, 'cut')
    for y,s in ((-1.36,-1),(.911,1)):
        # White triangle with an openwork louver in the apex.
        k.sheet([(-.73,y,2.831),(.73,y,2.831),(0,y,3.612)], 'plaster')
        k.box((0, y, 2.862), (1.571,.154,.119), 'tar')
        k.box((0, y+s*.038, 3.164), (.157,.121,.637), 'oak')
        for d in (-1, 1):
            k.beam((d*.876, y, 2.724), (0.,y,3.65), .11, .117, 'oak',True)
            k.beam((d*.442,y+.048*s,2.881), (.051*d,y+.048*s,3.238),.075,.059,'cut')
            k.box((d*.257, y+s*.064, 3.085), (.07,.053,.408), 'tar')
    k.roof((0, -.26, 2.757), 1.924, 2.783, .998, 'slate', trim='oak', axis='y')
    # Metal capping on the verge; two lifted tips at either end of the ridge.
    for y in (-1.65,1.13):
        for d in (-1, 1):
            k.beam((d*.964, y, 2.761), (0,y,3.769),.092,.103,'cut')
        k.box((0,y,3.755),(.102,.121,.272),'gold')
    k.beam((0,-1.67,3.793), (0,1.18,3.793), .113,.091,'tar')
    for x in (-.639,.639):
        k.box((x,-1.334,2.447), (.097,.097,.861),'cut')
        k.box((x,-1.382,2.244), (.104,.046,.098),'gold')
    k.box((0,.942,2.235), (1.441,.15,.981),'stone')
    for s in (-1,1):
        k.box((s*.405, 1.044, 2.217), (.135,.069, 1.081),'oak')
        k.box((s*.225, 1.048, 2.161), (.223,.068, .514),'shade')
        k.arch((s*.225, 1.103, 2.411),.119,.057,.068,'quarry',7)
    # Both verges rise in three stepped stone shoulders. Each shoe returns
    # over the rake and sits on it, rather than hanging off the gable.
    for y in (-1.633,1.105):
        for side in (-1,1):
            for i in range(3):
                x=.759-i*.269
                h=3.756-1.038*x
                k.box((x*side,y,h+.045),(.273,.184,.327),'quarry')
                k.box((x*side,y,h+.202),(.29,.202,.063),'chalk')
            # A course of lead let into the steps, resting on the slate
            # rather than standing proud of the stone silhouette.
            inner=y+(.109 if y<0 else -.109)
            k.beam((side*.903,inner,2.842),(side*.075,inner,3.704),
                   .096,.054,'iron')
        k.box((0,y,3.678),(.186,.189,.372),'sill')
    # A large oxhide escutcheon: ivory chevron below the ridge, sharing
    # the central post with the bell yoke, held by a crosspiece.
    k.box((0,-1.453,3.157),(.739,.117,.084),'tar')
    escutcheon(k,0,-1.517,3.191,.289,'wine')
    for s in (-1,1):
        k.beam((0,-1.624,3.266),(s*.208,-1.578,3.136),.035,.052,'chalk')
    for i in range(7):
        y=-1.342+.376*i
        k.beam((0,y,3.79),(0,y+.037,3.79),.153,.131,'gold' if i in (0,6) else 'cut')
    bell(k)


def gallery(k, s):
    x = s*1.29
    k.box((x,.412,.847), (1.014, 1.372, 1.622), 'stone')
    k.box((x,.165,.18), (1.186, 2.053, .259),'sill')
    k.box((x,.104,1.609), (1.226, 2.158, .269),'plaster')
    k.box((x,-.291,.843), (1.021,.114,1.21), 'tar')
    k.box((x,-.779,.34), (1.225,.422,.102), 'quarry')
    for a in (.839, 1.804):
        for b in (-.738,.13,1.06):
            k.box((s*a,b,.897),(.134,.151,1.689),'oak')
            k.box((s*a,b,.332),(.233,.261,.448),'stone')
            k.box((s*a,b,.562),(.241,.271,.083),'quarry')
            k.box((s*a,b,1.492),(.201,.184,.12),'cut')
    k.arch((x,-.723,1.188), .393,.114,.173,'oak',8,.241)
    k.box((x,-.969,1.594), (1.369,.143,.119), 'oak')
    k.box((x,-1.026,1.519), (1.396,.105,.063), 'cut')
    for a in (-.474, -.236, 0., .236, .474):
        k.box((x+a,-.961,1.761),(.085,.194,.283),'oak')
    # Short dormitories with shallow hipped outer ends.
    k.roof((s*1.225,.10,1.792), 1.848, 2.594, .869, 'umber_tile',
           trim='oak', hip=.324)
    for q in (-1, 1):
        k.beam((s*2.15,.10+q*1.294,1.83), (s*1.825,.1,2.714),.073,.079,'cut')
    k.box((s*1.308,.105,2.68),(1.166,.11,.078),'tar')
    # Stepped lead flashing at the valley where a low dormitory dies
    # into the belfry. The two eaves meet the upright posts on knees.
    for sign in (-1,1):
        k.beam((s*.814,.1,2.69),(s*.814,.10+sign*1.294,1.823),.108,.049,'iron')
        k.beam((x+sign*.475,-.78,1.323),(x+sign*.475,-1.158,1.763),.087,.073,'oak')
    # Recessed timber loft inside the hipped end.
    k.box((s*1.473,.17,2.013), (.554,1.254,.51),'shade')
    k.box((s*1.64,.123,2.346),(.343,.633,.194),'oak')
    k.beam((s*1.945,.126,1.642),(s*1.822,.113,2.627),.086,.123,'tar')
    # Deep crevices in the buttresses, repeated on the reverse elevations.
    for y in (-.703, .99):
        for i in range(6):
            k.box((1.832*s, y, .151+.216*i),
                  (.231-.012*i,.254+.028*(i%2),.204),('quarry','sill','stone')[i%3])
        k.beam((1.86*s,y,1.29),(1.77*s,y,1.718),.163,.148,'cut')
    for q in (-1,1):
        y = .532*q+.163
        k.box((s*1.819,y,1.009),(.092,.329,.741),'oak')
        k.box((s*1.837,y,1.025),(.085,.238,.628),'shade')
        for z in (.771, .948, 1.156):
            k.box((s*1.884,y,z),(.035,.26,.039),'cut')
    # A painted wall shield on the returning pilaster.
    start = len(k.verts)
    escutcheon(k, 0., 0., .986, .257, 'team' if s<0 else 'wine')
    for i in range(start, len(k.verts)):
        a,b,z = k.verts[i]
        k.verts[i] = s*(1.853-b), .126+s*a, z
    k.box((s*1.854,.18,1.553),(.139,2.151,.097),'tar')
    for j in range(5):
        k.box((s*1.828,-.324+j*.26,.298),(.116,.24,.276),'quarry' if j%2 else 'sill')
    k.box((s*1.369,1.137,.934),(.871,.123,1.049),'plaster')
    k.box((s*1.389,1.139,.429),(.952,.162,.091),'oak')
    k.beam((.96*s,1.183,.424), (1.691*s,1.183,1.436),.088,.095,'oak')
    k.box((s*1.308, -.883,.428),(.852,.122,.143),'cut')
    # The sworn shields hang in front of, rather than on, the plaster wall.
    for j in range(8):
        k.beam((x-.346+j*.098,-.413,.33),(x-.357+j*.099,-.537,1.45-.118*(j%2)),.031,.029,'cut')
    k.box((x,-.877,.864),(.936,.116,.099),'oak')
    escutcheon(k,x,-.946,.926,.33,'team' if s<0 else 'wine')


def standard(k):
    x,y=1.802,-1.314
    k.drum((x,y,.045),.137,.099,.299,8,'stone')
    k.drum((x,y,.313),.054,.036,2.635,7,'oak')
    k.drum((x,y,2.87),.082,.0,.293,7,'gold')
    k.box((1.519,y,2.812),(.734,.063,.074),'gold')
    for j in range(5):
        a,b=j/5,(j+1)/5
        def v(t,h):
            return (x-.073-.508*t,y-.012-.114*sin(4*t+h),2.79-h*(.947+.16*(1.-abs(2*t-1))))
        for h,g,m in ((0,.06,'gold'),(.06,.898,'team'),(.898,1.,'cut')):
            k.sheet([v(a,h),v(b,h),v(b,g),v(a,g)],m)


def build(k, style, role):
    gate(k)
    for side in (-1,1):
        gallery(k,side)
    belfry(k)
    standard(k)
    # One open stand of lances with forged collars and waxed leather grips.
    k.box((-1.524,-1.093,.151),(.664,.237,.224),'tar')
    k.box((-1.556,-1.096,.238),(.608,.284,.063),'cut')
    k.box((-1.522,-1.271,.768),(.653,.053,.073),'oak')
    for i in range(5):
        x, y = -1.771+.127*i, -1.166
        h = 1.296-.194*abs(i-2)/2
        k.beam((x,-1.116,.123),(x,y,h),.037,.035,'cut')
        k.drum((x,y,h-.084),.027,.029,.117,5,'gold')
        k.drum((x,y,h+.033),.06,.0,.213,5,'iron')
    for s in (-1,1):
        k.beam((-1.55+s*.25,-1.134,.146),(-1.544+s*.25,-1.272,.808),.057,.06,'oak')
    k.crate(1.188,-1.132,.047,.431,.319,.289)
    k.shrub(-1.78,.4,.121,.161,None)
    k.shrub(1.626,1.118,.062,.257,'straw')
