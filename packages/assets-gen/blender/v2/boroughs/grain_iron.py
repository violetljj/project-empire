"""The iron charter: the Rams' breach-house and its hoop-bound seed lift.
Plot metres, +Z up. The street is south; the training rack faces the lane.
"""
from math import cos, pi, sin, tau

from book import plus
from works import spindle, wheel

def turn(k, first, x, y, a):
    c, s = cos(a), sin(a)
    k.verts[first:] = [(x+u*c-v*s, y+u*s+v*c, z) for u, v, z in k.verts[first:]]

def bronze(k, x):
    # A lost-wax ram with a blunt striking nose.
    def face(z, y, w, d):
        return [(x+w*u, y+d*v, z) for u, v in
                [(-.55,-1), (.55,-1), (1,-.42), (.92,.6), (0,1), (-.92,.6), (-1,-.42)]]

    skull = [face(*p) for p in [(1.714,-1.496,.079,.076), (1.786,-1.533,.116,.113),
                                (2.015,-1.413,.179,.155), (2.181,-1.355,.225,.16),
                                (2.281,-1.284,.151,.116)]]
    k.panel(skull[0][::-1], 'cut')
    for a, b in zip(skull, skull[1:]):
        k.join(a, b, 'gold')
    k.panel(skull[-1], 'gold')
    for s in (-1, 1):
        def p(u, v, z):
            return x+s*u, v, z

        k.beam(p(.036,-1.647,1.771), p(.084,-1.632,1.809), .024, .027, 'shade')
        k.beam(p(.081,-1.561,2.004), p(.184,-1.521,2.063), .035, .044, 'shade')
        k.beam(p(.074,-1.578,2.039), p(.205,-1.497,2.129), .066, .07, 'gold', True)
        k.beam(p(.017,-1.518,2.164), p(.126,-1.423,2.265), .044, .044, 'gold')
        # Rolled horns sweep up and away from the crown, then come round
        # the ears and forward again. Taper along the curl, not in screen space.
        prev = None
        for i in range(17):
            t = i/16
            a = 2.75-6.65*t
            r = .262-.191*t
            centre = p(.369+r*cos(a), -1.371-.126*t, 2.062+r*sin(a))
            gauge = .097-.071*t
            ring = [plus(centre, (s*gauge*cos(a)*cos(j*tau/6), gauge*sin(j*tau/6),
                                  gauge*sin(a)*cos(j*tau/6))) for j in range(6)][::-s]
            if prev:
                k.join(prev, ring, 'gold' if i not in (1, 4, 7) else 'cut')
            else:
                k.panel(ring[::-1], 'gold')
            prev = ring
        k.panel(prev, 'gold')

def chain(k, x):
    for i in range(8):
        z = .252+i*.164
        a = (-.38, .98)[i % 2]
        def link(j, w, h):
            t = tau*j/6
            return x+w*cos(t)*cos(a), -1.244+w*cos(t)*sin(a), z+h*sin(t)
        for j in range(6):
            k.sheet([link(j,.049,.102), link(j+1,.049,.102),
                     link(j+1,.021,.074), link(j,.021,.074)], 'sill')

def shield(k, x, y, z, angle, field):
    # Pointed heater with diagonally opposed quartering.
    start = len(k.verts)
    rim = [(0,-.326), (.129,-.209), (.193,-.037), (.192,.203),
           (0,.269), (-.192,.203), (-.193,-.037), (-.129,-.209)]
    def point(i, r):
        u, v = rim[i]
        return u*r, -.032-.057*(1-r), z+v*r

    for i in range(8):
        k.panel([point(i-1,1), point(i,1), point(i,.853), point(i-1,.853)], 'sill')
        k.panel([point(i-1,.853), point(i,.853), point(0,0)],
                'felt' if (i-1)//2 % 2 else field)
        a, b = point(i-1,1), point(i,1)
        k.panel([(a[0],.017,a[2]), (b[0],.017,b[2]), b, a], 'iron')
    spindle(k, (0,-.09,z), .052, .037, 'iron', 'y', 'gold', 7)
    turn(k, start, x, y, angle)

def plates(k, x, y0, y1, w, eave, rise, sides, count):
    gap = (y1-y0)/count
    for s in sides:
        def pt(t, i, extra=0.):
            return x+s*t*w, y0+gap*i, eave+rise*(1-t)+extra

        for j in range(count):
            corners = [pt(0,j), pt(1,j), pt(1,j+1), pt(0,j+1)]
            k.panel(corners[::s], 'iron' if (j+s)%4 == 0 else 'coal')
            k.panel(corners[::-s], 'tar')
        for j in range(count+1):
            outside = j in (0, count)
            k.beam(pt(0,j), pt(1,j), .064 if outside else .026, .058 if outside else .036,
                   'iron' if outside else 'sill')
            k.box(pt(.82,j,.019), (.045,.049,.041), 'cut')
        k.beam(pt(1,0), pt(1,count), .082, .078, 'tar')
        k.beam(pt(.82,0,.008), pt(.82,count,.008), .033, .038, 'iron')
    if len(sides) == 1:
        return
    if count > 4:
        for s in sides:
            x1, h = x+s*w*.447, eave+rise*.553
            k.beam((x1,y0,h), (x1,y1,h), .036,.043,'iron')
            for j in range(1,count,2):
                k.box((x1,y0+gap*j,h+.02), (.048,.054,.047),'sill')
    for u in (y0, y1):
        k.box((x,u,eave+rise), (.139,.068,.104), 'sill')
    k.beam((x,y0-.038,eave+rise), (x,y1+.038,eave+rise), .108, .09, 'iron', True)

def portal(k, x):
    # Both chains hang clear of the splayed jambs, well ahead of the grille.
    k.box((x,-.624,.971), (1.177,.154,1.782), 'shade')
    for i in range(-3,4):
        k.box((x+i*.148,-.721,.908), (.038,.049,1.548), 'iron')
    for i in range(3):
        k.box((x,-.739,.421+.469*i), (1.057,.04,.054), 'tar')
    for i in range(3):
        k.box((x,-1.344+.238*i,.066+.042*i), (1.216-.072*i,.248,.06+.058*i),
              ('sill','stone','quarry')[i])
    for s in (-1, 1):
        u = x+s*.626
        k.box((u,-.889,.701), (.26,.566,1.038), 'brick')
        k.box((u,-.92,.184), (.351,.63,.295), 'sill')
        k.box((u,-.92,.332), (.326,.61,.069), 'quarry')
        k.beam((u,-1.179,.337), (u,-1.139,1.15), .162,.095,'iron')
        k.box((u,-.897,1.17), (.308,.613,.11), 'sill')
        k.box((u,-1.17,1.438), (.212,.194,.144), 'iron')
        chain(k, u)

    def edge(t):
        return x+.507*cos(pi*t/10), -.592, 1.158+.565*sin(pi*t/10)

    for j in range(10):
        a, b = edge(j), edge(j+1)
        k.extrude([a, (a[0],-.592,2.613-1.045*abs(a[0]-x)),
                   (b[0],-.592,2.613-1.045*abs(b[0]-x)), b], (0,-.579,0), 'brick')
    k.arch((x,-1.186,1.158), .495,.11,.105,'sill', n=10, rise=.558)
    for s in (-1,1):
        k.extrude([(x+s*.507,-.596,1.191), (x+s*.754,-.596,1.191),
                   (x+s*.754,-.596,1.832), (x+s*.507,-.596,2.083)][::s], (0,-.575,0), 'brick')
        k.box((x+s*.628,-1.162,.397), (.206,.12,.089), 'sill')
    plates(k, x, -1.348, -.358, .868, 1.734, .885, [-1,1], 3)
    bronze(k, x)

def stack(k, x, y, floor, lip):
    """Open-topped stepped flue, lip is the exhaust anchor."""
    def ring(z,r):
        return [(x+u*r,y+v*r,z) for u,v in ((-1,-1),(1,-1),(1,1),(-1,1))]
    k.join(ring(floor,.196),ring(floor+.337,.136),'brick')
    k.join(ring(floor+.337,.136),ring(lip-.094,.116),'brick')
    for z, w, h, mat in [(floor+.337,.31,.06,'sill'), (lip-.18,.277,.056,'iron'),
                          (lip-.098,.327,.108,'sill')]:
        k.box((x,y,z), (w,w,h), mat)
    k.join(ring(lip-.065,.162),ring(lip,.156),'iron')
    k.join(ring(lip,.156),ring(lip,.092),'sill')
    k.join(ring(lip,.092),ring(lip-.061,.088),'iron')
    k.panel(ring(lip-.041,.093),'shade')

def standard(k):
    x, y = 1.865, -.809
    k.drum((x,y,.038), .105,.089,.19,7,'sill')
    k.drum((x,y,.211), .049,.04,2.455,7,'tar')
    k.drum((x,y,2.63), .069,0,.214,6,'gold')
    k.box((x-.191,y,2.545), (.627,.068,.057), 'iron')
    def hem(i, z, offset=0.):
        return x-.451+i*.107, y+.048*sin(1.32*i)-offset, z+.021*cos(1.41*i)

    for i in range(4):
        a, b = hem(i,2.526), hem(i+1,2.526)
        p, q = hem(i,1.771), hem(i+1,1.771)
        k.sheet([p,q,b,a], 'team')
        k.sheet([p,hem(i+.45,1.643+.026*(i%2)),q], 'madder')
        for z in (1.93, 2.228):
            def stripe(u):
                return hem(i,z+.083*abs(i-2)+u,.015), hem(i+1,z+.083*abs(i-1)+u,.015)
            a, b = stripe(0)
            c, d = stripe(.085)
            k.sheet([a,b,d,c], 'linen')

def armoury(k):
    # Three practice pollaxes lean on a trestle.
    for s in (-1,1):
        u = -1.543+s*.266
        k.box((u,-1.006,.357), (.072,.078,.634), 'tar')
        k.beam((u,-1.245,.061), (u,-1.012,.574), .052,.056,'oak')
    k.box((-1.543,-1.021,.563), (.628,.105,.094), 'cut')
    k.box((-1.543,-1.111,.112), (.62,.184,.087), 'oak')
    for j in (-1,0,1):
        x, z = -1.544+j*.168, (1.138, 1.275, 1.194)[j+1]
        k.beam((x,-1.179,.096), (x,-.964,z), .044,.052,'cut')
        k.box((x,-.978,z-.092), (.064,.067,.178), 'iron')
        k.drum((x,-.963,z-.008), .066,0,.205,5,'quarry')
        blade = [(x-.027,-.951,z-.12), (x-.155,-.951,z-.19),
                 (x-.134,-.951,z-.032), (x-.026,-.951,z-.038)]
        k.extrude(blade[::-1], (0,-.066,0), 'sill')
        k.beam(blade[1], blade[2], .081,.022,'quarry')

def arcade(k, step, spring, rise, tall):
    """Two loading mouths. Each pier is shared, not a pair of touching arches."""
    r = step*.5-.069
    for x in (-step,0.,step):
        k.box((x,0,.5*spring+.056),(.162,.159,spring-.106),'brick')
        k.box((x,0,.163),(.192,.206,.239),'sill')
        k.box((x,0,spring),(.198,.186,.069),'quarry')
    for u in (-step*.5,step*.5):
        # Keep the haunch and lintel one continuous voussoir course.
        def point(i, off=.0, y=-.078):
            a = i*pi/8
            return u+(r+off)*cos(a), y, spring+(rise+off)*sin(a)

        for j in range(8):
            a,b = point(j),point(j+1)
            k.panel([a,(a[0],-.078,tall),(b[0],-.078,tall),b], 'brick')
            k.panel([(p,.078,z) for p,y,z in (b,(b[0],0,tall),(a[0],0,tall),a)], 'brick')
            k.panel([a,b,point(j+1,0,.078),point(j,0,.078)], 'sill')
            k.panel([point(j,0,-.082),point(j,.074,-.082),point(j+1,.074,-.082),
                     point(j+1,0,-.082)], 'sill' if j%3 else 'quarry')
    for x in (-step,0.,step):
        k.box((x,0,(tall+spring)*.5),(.139,.154,tall-spring),'brick')
    k.box((0,0,tall), (step*2+.242,.208,.081), 'tar')

def loading(k):
    # Stock stays in the shade of the low western arcade.
    mark = len(k.verts)
    arcade(k,.782,.742,.334,1.196)
    turn(k,mark,-1.811,.286,-pi/2)
    k.box((-1.658,.286,.107), (.55,1.784,.118), 'sill')
    k.box((-1.651,.286,.188), (.45,1.695,.066), 'oak')
    k.box((-1.472,.286,.677),(.103,1.655,.957),'shade')
    plates(k,-1.297,-.653,1.287,.625,1.198,.344,[-1],5)
    for i in (-1,0,1):
        v = .286+i*.782
        k.beam((-1.872,v,1.139), (-1.43,v,1.404),.075,.074,'cut')
        shield(k,-1.869,v,.617,-pi/2,'team' if i==0 else 'oxblood')
    k.crate(-1.651,.674,.218,.236,.421,.251)
    for u,h in ((-.217,.32),(.018,.32),(-.098,.498)):
        spindle(k,(-1.685,u,h),.111,.351,'tar','x','cut',8)
        spindle(k,(-1.87,u,h),.067,.028,'iron','x','shade',6)

def furnace(k):
    # The kinked transverse roof drops to the charging floor.
    roof = [(-.782,1.12),(-.151,1.476),(.556,2.154),(1.392,1.293)]
    for i,(v,w) in enumerate(zip(roof,roof[1:])):
        a,b = v
        c,d = w
        p = [(.169,a,b),(1.94,a,b),(1.94,c,d),(.169,c,d)]
        k.panel(p,'coal')
        k.panel(p[::-1],'tar')
        for j in range(6):
            u = .169+j*.354
            k.beam((u,a,b),(u,c,d),.036,.046,'sill' if j not in (0,5) else 'iron')
        k.beam(p[0],p[1],.065,.074,'iron' if i else 'tar')
    k.beam((.169,1.392,1.293),(1.94,1.392,1.293),.065,.074,'tar')
    # Behind the flames is masonry; the lobby cannot be mistaken for a path.
    k.box((.249,-.218,.934),(.378,.813,1.768),'brick')
    k.box((1.069,.671,.165),(1.592,1.184,.255),'stone')
    k.box((1.069,.671,.806),(1.529,1.138,1.218),'brick')
    k.extrude([(.284,-.103,1.394),(.284,1.24,1.394),(.284,.556,2.089)],
              (1.564,0,0),'brick')
    k.box((1.056,.668,1.332), (1.605,1.184,.082),'sill')
    mark = len(k.verts)
    arcade(k,.614,.781,.285,1.17)
    turn(k,mark,1.135,-.547,0)
    k.box((1.128,-.221,.095),(1.504,.82,.113),'sill')
    for u in (.828,1.442):
        k.box((u,1.248,.786), (.284,.065,.471),'iron')
        for j in range(3):
            k.box((u,1.277,.631+j*.136), (.34,.117,.048),'sill')
        k.box((u,.057,.611),(.482,.119,.817),'shade')
        k.arch((u,-.025,.566),.168,.058,.082,'sill',n=6,rise=.145)
        k.box((u,-.026,.448),(.342,.064,.161),'spice')
        for j in (-1,0,1):
            k.drum((u+.092*j,-.072,.369),.068,0,.311-.126*abs(j),5,'amber')
        k.box((u,-.032,.341),(.538,.34,.085),'iron')
        for t in (-1,1):
            k.box((u+t*.116,-.089,.482), (.033,.043,.243),'tar')
    # Cooling block and horned anvil in the forecourt; leave the far bay open.
    k.drum((.884,-.918,.038), .208,.179,.324,8,'oak')
    k.drum((.884,-.918,.293), .195,.192,.047,8,'iron')
    k.box((.884,-.918,.385),(.29,.187,.061),'iron')
    k.box((.884,-.918,.464),(.154,.122,.144),'iron')
    k.box((.858,-.918,.548),(.345,.163,.078),'iron')
    k.extrude([(1.026,-.981,.588),(1.026,-.853,.588),(1.235,-.917,.595)], (0,0,-.062),'sill')
    for s in (-1,1):
        shield(k,1.842,.662+s*.315,.763,pi/2,'oxblood')
    stack(k,.714,.687,1.853,3.334)
    stack(k,1.571,.069,1.519,2.668)

def barracks(k):
    # The ram projects beyond the loading eaves, towards the furnace.
    x = -.555
    k.box((x,.284,.174),(1.872,1.886,.274),'stone')
    k.box((x,.284,.994),(1.796,1.803,1.586),'brick')
    k.box((x,.284,1.737),(1.864,1.865,.085),'iron')
    k.extrude([(x-.909,1.189,1.761),(x+.909,1.189,1.761),(x,1.189,2.975)],
              (0,-1.812,0),'brick')
    plates(k,x,-.81,1.493,1.04,1.691,1.342,[-1,1],6)
    for i in range(3):
        u = x-.329+i*.131
        k.box((u,-.636,2.344),(.078,.055,.263),'shade')
        spindle(k,(u,-.636,2.476),.039,.054,'shade','y',n=6)
    k.box((x-.194,-.672,2.19),(.527,.11,.051),'sill')
    for i in (-1,1):
        u = x+i*.396
        first = len(k.verts)
        k.window(0,0,.791,.289,.66,'sill')
        turn(k,first,u,1.193,pi)
        k.box((u,1.232,.811),(.385,.111,.073),'quarry')
    for u in (x-.749,x,x+.749,1.098,1.719):
        top = 1.564 if u<.3 else 1.258
        k.beam((u,1.322,.188), (u,1.181,top), .175,.173,'brick')
        k.box((u,1.313,.165),(.237,.243,.247),'sill')
    for i in range(3):
        k.box((x,1.188,2.081+i*.118), (.69-.123*i,.053,.067), 'shade')
    furnace(k)
    loading(k)
    portal(k,-.292)
    standard(k)
    armoury(k)


def hoop(k, x, y, bottom, r, h):
    # Open hoop profile. There is no hidden disc cutting through the corn.
    def ring(z, radius):
        return [(x+radius*cos(i*pi/8), y+radius*sin(i*pi/8), z) for i in range(16)]
    k.join(ring(bottom,r), ring(bottom+h,r), 'iron')
    k.join(ring(bottom+h,r), ring(bottom+h,r-.035), 'sill')


def barrel(k, x, y):
    # Individually fitted staves. The belly swells by three fingers between
    # the ties; the hammered straps continue under the lip of the umbrella.
    levels = [(.557,.701), (.895,.734), (1.235,.732), (1.571,.702)]
    for j, (z, r) in enumerate(levels):
        hoop(k, x, y, z-.023, r+.025, .057 if j in (0,3) else .046)
        if j == 3:
            break
        def stave(u, q):
            h, radius = levels[q]
            return x+radius*cos(tau*u/16), y+radius*sin(tau*u/16), h
        for i in range(16):
            for t in (0, .5):
                inset = .475 if t else .5
                a = i+t
                side = [stave(a,j),stave(a+inset,j),stave(a+inset,j+1),stave(a,j+1)]
                mat = 'oak' if (7*i+5*j+4*t)%9 < 2 else 'cut'
                k.panel(side, mat)
            k.panel([stave(i+.975,j),stave(i+1,j),stave(i+1,j+1),stave(i+.975,j+1)],'tar')
            if i%2 == 0:
                k.beam(stave(i,j),stave(i,j+1),.036,.04,'iron')
                k.box(stave(i,j),(.071,.072,.061),'sill')
    k.drum((x,y,.549), .702,.701,.033,16,'tar')
    # A vented, riveted weather cap; the little louvred cupola is open, not a spike.
    k.drum((x,y,1.597), .804,.804,.051,16,'iron')
    k.drum((x,y,1.646), .801,.143,.334,16,'coal')
    for i in range(16):
        a = i*tau/16
        c, s = cos(a), sin(a)
        k.beam((x+.8*c,y+.8*s,1.646), (x+.128*c,y+.128*s,1.994), .028,.035,'sill')
    k.box((x,y,1.982),(.238,.237,.044),'iron')
    for s in (-1,1):
        for u in (-1,1):
            k.box((x+u*.082,y+s*.08,2.063), (.036,.032,.145), 'oak')
    k.box((x,y,2.147), (.26,.252,.051), 'iron')
    k.box((x,y,2.175), (.237,.231,.021), 'sill')


def gate(k, x, y):
    # Grain slides out the lower cone through a crank-operated tongue.
    k.drum((x,y,.294), .175,.649,.266,12,'oak')
    k.drum((x,y,.278), .201,.204,.048,12,'iron')
    run = [(x-.134,y-.174,.313), (x-.134,y-.861,.271),
           (x+.134,y-.861,.271), (x+.134,y-.174,.313)]
    k.extrude(run,(0,0,.029),'cut')
    for s in (-1,1):
        k.beam((x+s*.133,y-.146,.357), (x+s*.133,y-.867,.315),.032,.091,'tar')
    k.box((x,y-.496,.452), (.335,.048,.221), 'iron')
    k.box((x-.19,y-.485,.473), (.092,.107,.129), 'tar')
    wheel(k, (x-.25,y-.484,.466), .118,.043,8,'iron','cut',axis='x')
    for i in range(8):
        a = (i+.5)*pi/4
        c, s = cos(a),sin(a)
        u,v = x+.654*c, y+.654*s
        k.box((u,v,.093), (.143,.137,.114), 'stone')
        k.beam((u,v,.118), (x+.6*c,y+.6*s,.566),.09,.079,'oak')
        k.box((u,v,.151), (.115,.114,.049), 'iron')
        k.beam((u,v,.243), (u-.126*s-.035*c,v+.126*c-.035*s,.556),.045,.049,'cut')
        k.beam((u,v,.243), (u+.126*s-.035*c,v-.126*c-.035*s,.556),.045,.049,'cut')


def ladder(k, x, y):
    # Access ladder on the cool face. A field mark hangs between the iron
    # ribs like a sack label; its pointed end carries a warm stitched hem.
    for s in (-1,1):
        v = y+s*.113
        k.beam((x-.92,v,.044), (x-.748,v,1.631), .045,.04,'oak')
        for h in (.609,1.466):
            k.box((x-.736,v,h),(.252,.044,.037),'iron')
    for j in range(9):
        h = .161+j*.166
        k.box((x-.92+.108*h,y,h),(.048,.286,.042),'cut')
    mark = len(k.verts)
    for s in (-1,1):
        k.sheet([(0,-.082,1.097),(.17*s,-.022,1.196),(.17*s,-.012,1.518),
                 (0,-.041,1.518)], 'team')
        k.sheet([(0,-.091,1.096),(.17*s,-.034,1.195),(.17*s,-.034,1.226),
                 (0,-.091,1.127)], 'gold')
        for j in range(3):
            z = 1.207+j*.069
            k.panel([(0,-.085,z),(.081*s,-.061,z+.031),(.096*s,-.06,z+.102),
                     (0,-.085,z+.06)][::s], 'felt')
    k.box((0,-.032,1.528), (.413,.044,.034),'gold')
    turn(k,mark,x-.274,y-.672,-pi/8)


def cart(k, x, y):
    # The head of the handcart fits under the chute; sacks are loaded off
    # the other side. Two small wheels leave the pivoting handles free.
    for s in (-1,1):
        k.beam((x+.275,y+s*.082,.156), (x-.619,y+s*.119,.258),.033,.043,'oak')
        spindle(k,(x-.059,y+s*.172,.155),.115,.048,'iron','y','cut',9)
        spindle(k,(x-.059,y+s*.172,.155),.041,.072,'tar','y','iron',7)
        k.box((x+.213,y+s*.085,.119),(.041,.044,.158),'tar')
        k.box((x,y+s*.115,.213),(.545,.039,.091),'oak')
        k.box((x+s*.256,y,.214),(.034,.215,.092),'cut')
    k.box((x,y,.178), (.516,.231,.049),'tar')
    k.box((x,y,.23),(.463,.211,.023),'straw')
    for i in range(3):
        k.dome((x-.143+.141*i,y,.24),.104,.043+.011*(i%2),7,'straw',2)


def granary(k):
    x, y = .034, .097
    gate(k,x,y)
    barrel(k,x,y)
    ladder(k,x,y)
    cart(k,x+.096,-.783)
    for a,b,r in [(.585,-.772,.135),(.787,-.664,.12),(.537,-.504,.107)]:
        k.drum((a,b,.036),r*.79,r,.178,8,'felt')
        k.drum((a,b,.214),r,r*.32,.069,8,'linen')
        k.drum((a,b,.28),r*.34,r*.34,.023,8,'oak')
        k.drum((a,b,.303),r*.31,r*.57,.034,8,'felt')


def build(k, style, role):
    (barracks if role == 'barracks' else granary)(k)
