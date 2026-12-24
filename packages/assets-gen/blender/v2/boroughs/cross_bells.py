"""A bridge, not a shop in the middle of a road. The garden of the bell
keeper needs soil, while the river guild wants the whole balcony for lanterns.
The girders start above a mounted standard. Feet never enter the public lane.
"""
from math import cos, sin, pi
from random import Random


def merchant(k, s, east):
    x = 1.498*s
    wood = 'oxblood' if east else 'oak'
    for i in range(5):
        k.box((x,-1.015+i*.536,.114),(.942,.501,.143),
              ['stone','sill','quarry'][i%3])
    k.box((x,.203,.845),(.718,1.353,1.424),'tar' if east else 'stone')
    k.door(x,-.487,.169,.456,1.123)
    k.box((x,1.189,.53),(.821,.45,.76),'shade')
    k.box((x,1.196,.928),(.87,.51,.072),'cut')
    for i in range(4):
        b = x-.257+.169*i
        k.drum((b,1.211,.949),.072,.078,.191+.046*sin(i*5.),7,
               ('porcelain','clay','copper','reed')[i])
    # The little front shop has a shutter which is also the counter.
    k.box((x,-1.18,.369),(.854,.408,.413),'oak')
    for u in [-1.,0.,1.]:
        k.box((x+.369*u,-1.40,.387),(.057,.047,.436),'cut')
    k.box((x,-1.166,.607),(.91,.49,.082),'cut')
    if s<0:
        k.pot(x-.196,-1.21,.65,.133,.219,'porcelain' if east else 'jade')
        for i in range(3):
            k.drum((x+.083+.054*i,-1.21+.079*i,.65),.092,.094,.166,7,'clay' if i else 'gold')
    else:
        for i in range(4):
            u=x-.248+i*.162
            k.drum((u,-1.18-.097*cos(i*4.),.654),.061,.073,.26-.051*cos(i*3.3),7,
                   ['spice','turquoise','linen','madder'][i])
    for y in (-1.02,.519,1.307):
        for a in [-.378,.378]:
            xx = x+a
            k.box((xx,y,1.194),(.119,.127,2.113),wood)
            k.box((xx,y,.242),(.193,.191,.21),'sill' if east else 'quarry')
            k.box((xx,y,2.09),(.159,.217,.164),'cut' if east else 'chalk')
    k.box((x,.098,2.174),(.95,2.707,.134),'tar' if east else 'sill')
    k.box((x,-1.174,1.949),(.902,.12,.27),'cut' if east else 'shade')
    for i in [-1,0,1]:
        k.box((x+.164*i,-1.241,1.969),(.077,.024,.09+.077*(i!=0)), 'gold')
    if east:
        k.roof((x,-.948,1.608),.876,.87,.211,'jade',trim='gold',hip=.124)
    else:
        from guild_canvas import canvas
        canvas(k,x,.902,-.716,-1.46,1.786,1.354+.042*s,7)
        for end in (-1,1):
            a=x+end*.37
            k.beam((a,-1.01,1.052),(a,-1.441,1.354+.042*s),.047,.038,'oak')
    # Narrow cloth at the outer edge. Never standing in the street.
    for i in range(4):
        y = -.846+i*.441
        h = .52+.16*cos(i*2.73)
        k.box((x+s*.413,y,.76+h*.51),(.067,.392,h),'team' if i<2 else wood)
        k.box((x+s*.428,y,.76),(.074,.409,.058),'gold')
    k.box((x,.973,1.81),(.761,.59,.24),'team')
    k.box((x,.984,1.662),(.796,.637,.065),'cut')


def raceme(k, x, y, top, span, fall, yaw):
    # Foliage hangs towards the street; upper shoots sit back on the rail.
    u, v = .5*span*cos(yaw), .5*span*sin(yaw)
    k.sheet([(x-u, y-v, top-fall), (x+u,y+v,top-fall*.93),
             (x+u-.096*sin(yaw),y+v+.096*cos(yaw),top+.077),
             (x-u-.096*sin(yaw),y-v+.096*cos(yaw),top)], 'wreath_violet')


def canopy(k, rng):
    # A single bowed trunk, then sparse radial branches with interlocking sprays.
    k.beam((1.615,.278,2.897), (1.53,.23,3.44), .133,.114,'tar')
    k.beam((1.53,.23,3.43),(1.67,.19,3.91), .099,.081,'tar')
    for i in range(13):
        a = i*2.371
        r = .422*(1.-i/17.)
        x = 1.548+cos(a)*r
        y = .162+sin(a)*r*1.53
        z = 3.936+.037*i+rng.uniform(-.137,.109)
        k.beam((1.596,.204,3.636),(x,y,z-.022),.047,.039,'oak')
        for j in (0,1):
            t = a+1.57*j
            w = rng.uniform(.25,.358)
            u, v = w*cos(t), w*sin(t)
            dx, dy = (v*.68,-u*.68) if j else (-v*.37,u*.37)
            h = .298 if j else .319
            k.sheet([(x-u-dx,y-v-dy,z-.21), (x+u-dx,y+v-dy,z-.21),
                     (x+u+dx,y+v+dy,z+h), (x-u+dx,y-v+dy,z+h+.052)],'wreath_pearl')


def gables(k, bx, rng):
    # Hand-cut blue-grey slates, stockier on the damp lower course.
    for sign in (-1,1):
        for i in range(8):
            for j in range(10):
                t=(i+.63)/8.
                v=-.982+j*.215+(.028 if i%2 else .009)
                d=t+.059+rng.uniform(-.014,.018)
                def p(b, a):
                    return (bx+sign*.695*b, a, 4.63-.837*b)
                face = [p(t-.07, v),p(d,v),p(d,v+.201),p(t-.07,v+.209)]
                k.panel(face if sign>0 else face[::-1], rng.choice(
                    ['slate','slate','moss_tile','slate','slate','moss_tile']))
    for s in (-1,1):
        # The long timber braces actually meet an upright.
        for y in (-.805,.872):
            k.beam((bx+s*.54,.027,2.97),(bx+s*.54,y,3.586),.058,.065,'oak')
        k.beam((bx+s*.397,-.88,3.848),(bx,-.88,4.276),.064,.058,'cut')
    for s in (-1,0,1):
        k.box((bx+.209*s,-.885,3.351),(.025,.033,.558),'cut')
    k.box((bx,-.891,3.357),(.656,.035,.029),'cut')
    k.box((bx,-.951,3.056),(.859,.178,.084),'cut')


def west(k):
    rng = Random(9821)
    for s in (-1,1):
        x = 1.50*s
        merchant(k,s,False)
        # Weather-cut stone piers. Front and back return into the arch.
        for i in range(6):
            for y in (-.708,.911):
                k.box((1.217*s,y,.318+i*.34),(.403+.014*(i%2),.353+.062*(i%2),.329),
                      ['quarry','stone','sill','quarry','lime','quarry'][i])
            k.box((x, .112,1.586+i*.108),(.878,1.981,.102),'sill' if i in (0,5) else 'quarry')
        k.box((x,.04,2.366),(.935,2.227,.36),'stone')
        k.box((x,.041,2.566),(1.007,2.279,.169),'chalk')
    for y in [-.906,.988]:
        k.arch((0.,y,2.251),1.083,.183,.34,'quarry',11,.374)
        k.arch((0.,y-.031,2.246),1.052,.074,.417,'fossil',11,.349)
        # Individual wedge stones run radially into the arch, with a
        # thicker centre key. Leave the opening at its surveyed clearance.
        for j in range(15):
            a,b = (j+.036)*pi/15,(j+.969)*pi/15
            face = y + (.214 if y>0 else -.233) + rng.uniform(-.012,.012)
            index = j if j<8 else 14-j
            def jamb(t, v):
                radius = 1.074+v*(.225 if index==7 else .154)
                return (radius*cos(t),face,2.247+(.365+v*.163)*sin(t))
            points = [jamb(a,0), jamb(a,1), jamb(b,1), jamb(b,0)]
            k.extrude(points[::-1] if y<0 else points,
                      (0.,.085 if y<0 else -.085,0.),
                      ('stone','quarry','chalk','fossil','quarry','lime','quarry','fossil')[index])
        k.box((0.,y,2.675),(.221,.47,.239),'lime')
    k.arch((0.,0.,2.24),1.114,.173,1.651,'stone',9,.389)
    k.box((0.,.047,2.762),(3.961,2.23,.187),'stone')
    k.box((.046,.067,2.883),(4.077,2.334,.079),'chalk')
    k.box((0.,.88,3.024),(3.957,.194,.277),'quarry')
    # Slender half-timbered loft. Open underneath the bell.
    bx=-1.356
    k.box((bx,.076,3.358),(1.061,1.774,.903),'plaster')
    k.extrude([(bx-.522,-.827,3.787),(bx+.522,-.827,3.787),(bx,-.827,4.539)],
              (0.,1.802,0.),'lime')
    k.roof((bx,.092,3.76),1.39,2.161,.837,'slate',axis='y')
    gables(k,bx,rng)
    for s in [-1,1]:
        k.beam((bx+s*.65,-.96,3.729),(bx,-.96,4.585),.075,.064,'cut')
        k.box((bx+s*.498,.067,3.308),(.075,1.857,.904),'oak')
        for t in [-1,1]:
            k.box((bx+s*.521,t*.795+.066,3.386),(.107,.137,.972),'tar')
    k.box((bx,-.876,3.812),(1.232,.104,.118),'cut')
    k.box((bx,-.856,4.12),(.093,.091,.651),'oak')
    k.window(bx,-.835,3.073,.663,.576)
    for i in range(4):
        k.box((-1.918,-.659+.469*i,3.29),(.051,.081,.763),'gold' if i==1 else 'cut')
    # Tiled pergola; the last bay belongs to a flowering tree.
    for x in (-.697,.042,.731,1.473):
        for y in (.69,-.548):
            k.box((x,y,3.341),(.079,.078,.873),'oak')
            k.beam((x,y,3.453),(x-.211,y,3.723),.061,.063,'cut')
    for y in (-.535,.693):
        k.box((.461,y,3.715),(2.58,.098,.117),'oak')
    k.roof((.207,.089,3.736),2.234,1.726,.282,'umber_tile',trim='oak')
    for j in range(5):
        k.box((1.294+.121*j,.029,3.77),(.062,1.523,.086),'cut')
    for i in range(11):
        x = -.833+i*.198
        k.beam((x,-.857,3.668),(x,-.578,3.787),.054,.056,'cut')
    # A street-side pentice with real end brackets and a continuous
    # support behind the hem; below the eave, above the public road.
    from guild_canvas import canvas
    canvas(k,.501,1.684,-.694,-1.272,3.682,3.486,11)
    for x in (-.302,1.292):
        k.beam((x,-1.037,3.236),(x,-1.257,3.49),.058,.064,'oak')
    k.box((.501,-1.253,3.466),(1.706,.064,.052),'tar')
    for x in (-1.883, -1.223, 1.259, 1.89):
        k.beam((x,-1.12,2.219),(x,-.944,2.438),.079,.067,'oak')
    for x in (-1.895,-.987,1.023,1.895):
        k.box((x,-1.098,2.684),(.143,.18,.249),'quarry')
        k.box((x,-1.062,2.532),(.126,.113,.082),'cut')
    k.beam((-.902,-.793,4.12),(-.12,-.793,4.12),.088,.096,'tar')
    k.beam((-.736,-.793,3.796),(-.447,-.793,4.109),.063,.06,'cut')
    k.beam((-.201,-.793,4.12),(-.201,-.793,3.895),.034,.043,'iron')
    k.drum((-.201,-.793,3.773),.158,.067,.208,9,'gold')
    k.drum((-.201,-.793,3.741),.165,.164,.043,9,'cut')
    k.drum((-.201,-.793,3.714),.044,.059,.06,6,'gold')
    for i in range(14):
        x=-.777+i*.203
        k.box((x,-1.039,3.101),(.094,.128,.353),'chalk')
    k.box((.55,-1.039,3.249),(2.83,.192,.088),'lime')
    # Keep the historic flowering tree and trailing vines independent of
    # the 11 x 4 random loose slates replaced by the merchant's canopy.
    for _ in range(11*4):
        rng.randrange(3)
    canopy(k,rng)
    for x,span,length in [(-1.599,.42,.343),(-.901,.57,.397),(-.526,.472,.729),
                          (.254,.664,.481),(.787,.49,.473),(1.039,.703,.701),
                          (1.579,.684,1.091),(1.993,.537,.856)]:
        raceme(k,x,-1.21+rng.uniform(-.067,.046),3.515,span,length,rng.uniform(-.219,.29))
    for d in (-1.,1.):
        for j in range(4):
            raceme(k,d*2.135,-.823+j*.572,3.193+.189*sin(j),.641,rng.uniform(.471,.852),d*1.57)
        raceme(k,d*1.325,1.149,3.328,.987,.468,3.04)
    # Recessed bays, angled braces and a stone key under the balcony.
    for x in (-1.52, 1.52):
        for i in (-1, 1):
            k.beam((x+.387*i,-1.15,1.807),(x+.116*i,-1.155,2.092),.067,.079,'oak')
        k.box((x,-1.131,2.332),(.821,.069,.201),'sill')
    for s in (-1,1):
        # Recessed shelf, weathered corner keys and a rooted window box.
        k.box((1.989*s,.053,3.001),(.142,2.127,.193),'quarry')
        for j in range(5):
            k.box((1.967*s,-.896+j*.457,2.56),(.147,.396,.156),
                  ('stone','chalk','sill','quarry','stone')[j])

def lamp(k,x,y,top,span):
    # Folded oiled paper with bamboo hoops and a bead.
    k.box((x,y,top-.092),(.029,.028,.178),'tar')
    z = top-.256
    k.drum((x,y,z),span,span*.916,.151,8,'amber')
    k.drum((x,y,z-.102),span*.61,span,.102,8,'honey')
    for h in [-.117,.146]:
        k.drum((x,y,z+h),span*.714,span*.71,.035,7,'gold')
    k.box((x,y,z-.167),(.028,.027,.123),'madder')


def bracket(k,x,y,z,direction):
    # Each step doubles back in the shade of the one above it.
    for n in range(3):
        s=direction*(.036+.086*n)
        k.box((x,y+s,z+n*.087),(.259+.119*n,.213+.168*n,.074),
              ['oxblood','cut','madder'][n])
        for i in [-1,1]:
            k.box((x+i*(.081+.062*n),y+2.34*s,z+n*.087),(.052,.068,.097),'gold')


def east(k):
    for s in [-1,1]:
        merchant(k,s,True)
        # Weave the red piers through a walk-in timber screen.
        k.box((1.876*s,.034,1.441),(.091,2.317,.106),'gold')
        k.box((1.868*s,.043,1.638),(.083,2.317,.294),'plaster')
        for i in range(7):
            k.box((1.917*s,-1.018+i*.342,1.734),(.061,.059,.652),'madder')
        for i in range(3):
            k.box((1.491*s,-.946+i*.976,2.312),(.924,.203,.209),'oxblood')
        # Small decoupled side roofs over the ends of the ground shops.
        k.roof((1.638*s,-.064,2.251),1.179,2.981,.428,'slate',
               'gold',hip=.232,sweep=.212,axis='y')
        for x in (1.11*s,1.891*s):
            k.box((x,-1.128,1.162),(.121,.128,2.116),'madder')
            k.box((x,-1.128,.439),(.153,.163,.188),'chalk')
        for y in [-.769,.764]:
            k.box((1.167*s,y,1.467),(.163,.172,2.029),'oxblood')
            k.box((1.168*s,y,2.138),(.191,.216,.162),'gold')
            k.beam((1.169*s,y,2.271),(.728*s,y,2.639),.101,.139,'oxblood')
            k.beam((1.121*s,y,2.293),(1.608*s,y,2.644),.078,.117,'tar')
    # Keep the middle open to the sky between merchants. Paired fascia beams
    # reach the tiled ends, framing the tall silhouettes of passing cavalry.
    for y in [-.827,.856]:
        k.box((0.,y,2.589),(3.976,.184,.211),'oxblood')
        k.box((0.,y,2.482),(3.85,.207,.044),'gold')
    k.box((0.,.014,2.731),(3.996,1.927,.109),'madder')
    k.box((0.,.014,2.801),(4.021,1.93,.056),'cut')
    for i in range(7):
        k.box((-1.416+.47*i,.026,2.555),(.098,1.942,.078),'tar')
    for i in range(5):
        x=-1.699+i*.85
        for s in (-1,1):
            k.box((x,.65*s,3.338),(.13,.14,1.072),'madder')
            k.box((x,.65*s,2.93),(.154,.163,.121),'gold')
            k.box((x,.649*s,3.714),(.147,.181,.223),'oxblood')
            if i in (0,2,4) and s<0:
                bracket(k,x,.727*s,3.733,s)
    for y in [-.846,.875]:
        for z in [2.909,3.136,3.674]:
            k.box((0.,y,z),(3.674,.077,.073),'cut' if z==3.136 else 'oxblood')
        for i in range(14 if y<0 else 8):
            x = -1.763+i*(.271 if y<0 else .502)
            k.box((x,y,3.021),(.052,.057,.237),'madder')
    for x in [-1.733,1.743]:
        k.box((x,0,3.318),(.107,1.26,.656),'plaster')
        for i in range(4):
            k.box((x*1.046,-.478+i*.322,3.336),(.042,.048,.826),'cut')
        k.box((x,.031,3.118),(.136,1.361,.076),'gold')
        # Hanging silk tapes at the gable.
        for y in [-.41,.39]:
            k.box((x*1.058,y,3.155),(.039,.257,.566),'team')
    k.box((0.,-.812,3.641),(.681,.091,.308),'gold')
    k.box((0.,-.87,3.639),(.584,.045,.237),'indigo')
    for i in range(3):
        k.box((-.166+i*.166,-.899,3.635),(.082,.019,.107),'gold')
    # Alternating ochre lanterns, and bells hung clear of both gable returns.
    for x in (-1.71,-.886,.868,1.71):
        lamp(k,x,-1.066,3.661,.107)
    k.roof((0,.012,3.926),4.442,2.598,.506,'jade','gold',hip=.499,sweep=.266)
    for s in (-1,1):
        k.beam((1.386*s,0.,4.49),(1.965*s,.012,4.584),.077,.083,'gold')
        k.beam((1.937*s,.014,4.542),(2.08*s,.018,4.746),.079,.066,'cut')


def build(k,style):
    if style=='west_europe':
        west(k)
    else:
        east(k)
