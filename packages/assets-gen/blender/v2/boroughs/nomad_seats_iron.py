"""Iron Anvil: a stretched smith's fly, hearth and a shield muster rack."""
from math import sin, cos, pi, tau
from nomad_rites import grass, sward
from nomad_seats_lash import chain, hem, lathe, silk, stake

CX = -.251


def scissors(k):
    # A scissored ash frame, the ridge sunk between the two taller forks.
    def cover(i,j):
        u,v = i/6, j/12
        curve = .189*u*u-.143*abs(u)
        z = 2.123-.943*abs(u)+curve+.159*(2.*v-1.)**2
        z -= .069*sin(pi*j/4)**2+.044*sin(pi*i/3)**2
        return CX+(.958 if u<0. else .74)*u, -.469+1.572*v, z

    for i in range(-6,6):
        for j in range(12):
            band = min(j,11-j)
            mat = ['madder','linen','honey','felt','felt','linen'][band]
            k.sheet([cover(i,j),cover(i+1,j),cover(i+1,j+1),cover(i,j+1)],mat)
    chain(k,[cover(0,j) for j in range(13)],.053,'tar')
    for s in (-1,1):
        hem(k,lambda j: cover(6*s,j),12,.139,'wine')
        chain(k,[cover(i*s,0) for i in range(7)], .052,'cut')
        for j in (0,4,8,12):
            x,y,z = cover(s*6,j)
            stake(k,(x*.948,y,.012),(x,y,z+.032),.074,'honey')
            chain(k,[cover(i*s,j) for i in (0,2,4,6)],.024,'oak')
            k.beam((x,y,z-.032),cover(0,j),.055,.061,'tar')
        for j in (0,12):
            x,y,z = cover(0,j)
            x1 = CX+s*.769
            k.beam((x1,y,.018),(x1,y,1.341),.096,.099,'tar',True)
            k.beam((x1,y,.998),(x-s*.141,y,z+.231),.092,.103,'oak',True)
            k.drum((x1,y,1.012),.083,.083,.113,7,'gold')
        k.beam((CX+s*.827,-.51,.696), (CX+s*.792,-.51,1.274),.052,.06,'cut')
    silk(k,CX-.736,-.573,1.509,.449,.709)
    k.beam((CX-.772,-.472,1.288),(CX-.733,-.566,1.527),.074,.064,'tar')

    # Darkened clinker and hides close the windward end only.
    for i in range(-5,5):
        p,q = cover(i,12),cover(i+1,12)
        k.sheet([(p[0],1.061,.032),(q[0],1.061,.032),q,p],'oxblood' if i%2 else 'tar')
    for z in (.366,.919):
        k.beam((-1.159,1.12,z),(.544,1.12,z),.091,.068,'cut')
    for x in (-1.039,.444):
        k.beam((x,1.131,.189),(CX,1.121,1.117),.072,.084,'oak')


def hearth(k):
    # A hand-daubed, asymmetrical stack. Keep a real black recess under the
    # hood and over the coals. Separate bands carry the hot iron from below.
    x,y = .831,.351
    section = [(.445,.014),(.423,.241),(.438,.381),(.393,.441),
               (.364,.857),(.379,.961),(.338,1.128),(.197,1.599),
               (.17,2.071),(.186,2.268),(.213,2.316),(.203,2.429),
               (.131,2.416),(.126,2.129)]

    def pt(i,j):
        r,z = section[j]
        a = i*tau/16
        d = r*(1.+.053*cos(3.*a+z)+.014*sin(5.*a))
        return (x+d*sin(a)+.054*z,y-d*cos(a)+.031*sin(z),
                z+(.011 if j else .004)*sin(2.*a+z))

    materials = ['sill','quarry','sill','clay','tar','oxblood','clay','clay',
                 'oxblood','iron','soot','iron','shade']
    for j,mat in enumerate(materials):
        for i in range(16):
            if j == 3 and i in (0,1,2,13,14,15):
                continue
            k.panel([pt(i,j),pt(i+1,j),pt(i+1,j+1),pt(i,j+1)],mat)
    k.panel([pt(i,13) for i in range(16)],'shade')
    k.drum((x+.029,y-.032,.414),.387,.39,.059,12,'shade')
    k.drum((x+.039,y-.069,.455),.332,.325,.038,12,'banked_coal')
    k.drum((x+.051,y,.838),.35,.354,.061,12,'shade')
    k.beam((.504,.32,.629),(1.253,.32,.629),.088,.457,'shade')
    for i in range(13):
        a = i*2.398
        d = .044+.263*(i/13)**.58
        k.drum((x+.036+d*cos(a),y-.141+d*sin(a),.461),.064,.046,
               .065+.053*cos(i*2.3)**2,5,('iron','banked_coal','live_coal','iron')[i%4])
    for j in (6,8):
        chain(k,[pt(i,j) for i in range(17)], .028, 'iron')
    k.beam((.501,-.081,.398),(1.239,-.081,.398),.261,.09,'tar',True)


def anvil(k):
    x,y = -.197,-.805
    lathe(k,(x,y,.02),(0,0,1),[(0.,.271),(.121,.239),(.304,.243),(.389,.211)],
          ['tar','oak','cut'],10)
    for z in (.109,.304):
        k.drum((x,y,z),.254,.252,.043,10,'iron')
    k.beam((x-.189,y,.449),(x+.183,y,.449),.29,.089,'iron',True)
    k.beam((x-.106,y,.537),(x+.114,y,.537),.203,.173,'iron',True)
    k.beam((x-.251,y,.667),(x+.182,y,.667),.277,.156,'iron',True)
    lathe(k,(x+.135,y,.672),(1,0,.061),[(0.,.108),(.094,.113),(.265,.07),(.406,.018)],
          ['iron','iron','iron'],8)
    k.beam((x-.24,y-.043,.767),(x+.019,y-.434,.359),.041,.045,'cut',True)
    k.beam((x-.336,y-.117,.749),(x-.088,y+.041,.782),.114,.107,'tar',True)
    # Small cooling tub near the post.
    lathe(k,(-.975,-.923,.014),(0,0,1),
          [(0.,.161),(.071,.187),(.107,.191),(.306,.212),(.347,.214),(.35,.171),(.101,.154)],
          ['oak','iron','cut','iron','oak','tar'],11)
    k.drum((-.975,-.923,.178),.174,.183,.069,10,'pool')


def muster(k):
    for i in range(3):
        x,z = .624+.235*i,1.106+.168*sin(2.67*i)
        offset = (i-1)*.14
        k.beam((x,-.628,.028),(x+offset,-.524,z),.036,.046,'cut')
        k.drum((x+offset,-.524,z-.043),.047,.044,.081,6,'madder')
        k.drum((x+offset,-.524,z+.019),.056,0.,.221,5,'iron')
    for x in (.563,1.173):
        stake(k,(x,-.672,.018),(x,-.59,.656),.051)
    k.beam((.479,-.597,.574),(1.239,-.597,.574),.087,.071,'tar')
    for i in range(2):
        k.beam((.667+.384*i,-.583,.587),(.667+.384*i,-.678-.112*i,.379),.048,.057,'oak')
        lathe(k,(.667+.384*i,-.678-.112*i,.363),(0,-1,.16),
              [(-.086,.226),(.0,.253),(.036,.232),(.036,.197),(.073,.112),(.082,.077),(.137,.037)],
              ['oak','iron','gold','team','cut','iron'],13)


def forge(k):
    scissors(k)
    hearth(k)
    anvil(k)
    muster(k)
    sward(k,.933,.879,.304,.23,.02,'turf')
    grass(k,1.104,.879,.214)
