"""A treadwheel lifting a tender, a river caravan and a shielded sea road."""
from math import cos, sin, tau

from bastion_standards import standard
from dock_boats import paddle, slip
from dock_tackle import bale, barrel, coil, post, signal, slings, windlass
from works import spindle, wheel


def bond(k):
    """Norman bonded store. Plaster above the jetty, shuttered freight door below."""
    x, y = -.739, .93
    k.box((x, y, .968), (1.189, .914, .179), 'stone')
    k.box((x, y, 1.484), (1.139, .879, .918), 'plaster')
    for s in (-1, 1):
        for t in (-1, 1):
            k.box((x+.555*s, y+.429*t, 1.499), (.091, .092, 1.022), 'tar')
        k.box((x, y+s*.43, 1.89), (1.266, .112, .124), 'oak')
        k.beam((x+s*.54, y-.449, 1.058), (x, y-.45, 1.873), .064, .07, 'oak')
        k.beam((x-.576, y+.399*s, 1.073), (x-.58, y, 1.619), .057, .064, 'oak')
        k.box((x+.57*s, y, 1.897), (.114, .948, .106), 'tar')
        k.box((x+.571*s, y, 1.502), (.073, .938, .069), 'oak')
    k.door(x+.121, .408, .937, .593, .797)
    k.box((x+.118, .399, .937), (.717, .138, .121), 'sill')
    k.box((x+.122, .418, 1.753), (.708, .146, .091), 'tar')
    # Striped stone ends and visible timber truss at the gable.
    # Courses lap at the drip lines; the two ends of each verge cover
    # the pale wall panels that sit under them.
    for s in (-1, 1):
        def eave(t,v):
            return (x+.691*t*s,v,2.675-.693*t-.107*t*(1-t))
        for j in range(4):
            a,b=j/4,(j+1)/4
            k.extrude([eave(a,.213),eave(b,.213),eave(b,1.451),eave(a,1.451)][::s],
                      (s*.018,0.,.037),'coal')
            k.beam(eave(b,.192),eave(b,1.469),.062,.058,'tar' if j==3 else 'slate')
        for v in (.219,1.454):
            k.beam(eave(0,v),eave(.5,v),.064+.004*s,.074,'oak')
            k.beam(eave(.5,v),eave(1.,v),.063,.078,'tar')
    k.box((x,.833,2.69),(.104,1.314,.091),'tar')
    k.box((x,1.37,1.511),(1.136,.067,.094),'oak')
    for u in (x-.283,x+.283):
        k.box((u,1.363,1.477),(.067,.069,.932),'tar')
    for t in (.326, 1.398):
        k.extrude([(x-.639,t,1.915), (x+.639,t,1.915), (x,t,2.654)], (0.,-.067,0.), 'plaster')
        k.box((x, t-.066, 1.957), (1.284,.077,.094), 'oak')
        k.box((x, t-.067, 2.282), (.081,.073,.708), 'tar')
        for s in (-1, 1):
            k.beam((x+.648*s,t-.069,1.966),(x,t-.069,2.647),.056,.079,'oak')
            k.beam((x,t-.068,1.972),(x+.276*s,t-.068,2.327),.057,.059,'oak')
    k.box((x-.592, y, 1.811), (.093, .932, .095), 'tar')
    standard(k, 'west_europe', (x-.69, y, 1.811), .642, .737, (0., -1.))


def treadwheel(k, eyes):
    """A broad drum drives the tackle through a braced kingpost."""
    x, y = .914, .219
    post(k, x, y, 2.657)
    k.beam((x, y+.71, .878), (x, y, 2.301), .121, .138, 'oak', True)
    k.beam((x, y, 1.102), (x, y, 2.589), .17, .167, 'oak', True)
    k.box((x, y, 2.475), (.218,.217,.091), 'iron')
    for v in (-.091, -.285):
        wheel(k, (x,v,1.536), .442, .047, 14, 'oak', 'cut')
    for i in range(14):
        a = tau*i/14
        k.beam((x+.394*cos(a),-.281,1.536+.394*sin(a)),
               (x+.394*cos(a),-.092,1.536+.394*sin(a)),.057,.053,'tar')
    spindle(k, (x,.01,1.536), .072, .761, 'tar', 'y', 'gold', 8)
    k.box((x, -.417, 1.268), (.106, .092, .774), 'oak')
    tip = (-.003, -.624, 2.427)
    k.beam((x, y, 1.928), tip, .103, .135, 'oak', True)
    k.beam((x, y, 1.531), (.255, -.386, 2.293), .076, .082, 'tar')
    k.beam((x, y, 2.615), tip, .032, .032, 'reed')
    k.beam((x+.073, y-.145, 1.567), tip, .023, .024, 'reed')
    spindle(k, tip, .088, .157, 'iron', 'x', 'gold', 8)
    slings(k, eyes, tip, 1.913)
    k.drum((x,y,2.611),.041,.034,.263,7,'oak')
    signal(k,x,y,2.872)


def ferry(k):
    """A folded felt cabin and two lashed spars for transferring wool bales."""
    from steppe_nomad import _fly
    x, y = -.683, .919
    corners = [(-1.381,.48,1.871),(-.112,.356,1.853),(.052,1.021,1.882),
               (-.207,1.418,1.914),(-1.18,1.428,1.902),(-1.411,.988,1.857)]
    _fly(k, (x,y,2.529), corners, braid='madder', simple=True)
    for i, (u,v,h) in enumerate(corners):
        k.beam((u,v,.878), (u,v,h+.034), .077, .077, 'oak')
        k.drum((u,v,h-.12), .058,.058,.041,6,'gold')
        if i in (0,1):
            continue
        a,b,c = corners[(i+1)%6]
        k.beam((u,v,.933),(a,b,c-.093),.053,.041,'tar')
        k.beam((u,v,h-.098),(a,b,.937),.056,.035,'oak')
        for lo,hi,tone in ((.05,.222,'tar'),(.222,.295,'bluecloth'),(.295,.82,'felt')):
            def pt(m,n):
                return (m+.018*(x-m),n+.018*(y-n))
            k.sheet([(*pt(u,v),.889+lo),(*pt(a,b),.889+lo),
                     (*pt(a,b),.889+hi),(*pt(u,v),.889+hi)],tone)
    k.box((-.693,.41,1.693),(1.311,.118,.093),'oak')
    k.beam((-.714,.351,1.694),(-.721,.351,1.927),.081,.074,'tar')
    standard(k, 'steppe_nomad', (-.936, .288, 1.693), .542, .671)
    bale(k, -.472, .688, skin='madder')
    bale(k, -.467, .689, 1.11, .416, .309)
    # Run a double purchase from the apex of the shear legs.
    apex = (.944,-.204,2.599)
    for u,v in ((.676,.257), (1.224,.246), (.914,-.682)):
        k.beam((u,v,.874),apex,.103,.093,'oak',True)
        k.drum((u,v,.88),.091,.088,.106,6,'iron')
    k.beam((1.136,.323,1.53),(.469,-1.04,2.379),.093,.092,'cut',True)
    k.beam((.469,-1.04,2.379),apex,.031,.033,'reed')
    k.beam((1.136,.323,1.53),apex,.037,.034,'tar')
    k.beam((1.136,.323,1.53),(.916,.363,.882),.032,.031,'reed')
    bale(k, .469,-1.04,1.412,.393,.323,.241,'felt')
    for s in (-1,1):
        k.beam((.469,-1.04,2.379),(.469+.121*s,-1.04,1.658),.018,.017,'reed')
    k.drum((.944,-.204,2.518),.109,.098,.092,8,'gold')
    k.beam((.951,-.205,2.58),(.99,-.205,2.939),.043,.041,'tar')
    for i in range(2):
        z=2.91-.111*i
        k.sheet([(.975,-.206,z),(.967,-.206,z-.086),(1.429,-.116,z-.084)],'team' if i==0 else 'madder')
    barrel(k,-.872,-.279,.178)
    bale(k,.956,.746,w=.579,d=.421,h=.317,skin='felt')
    bale(k,.952,.731,1.204,.463,.364,.217,'madder')
    coil(k,.962,-.978)


def shipyard(k):
    """Clinker boathouse. A yard of striped wool is reefed for the return crossing."""
    from nordic_viking_keel import fish, keel, shield
    x,y = -.733,.897
    for j in range(5):
        k.box((x, y+.399, .955+.14*j),(1.103,.111,.134),'oak')
    for s in (-1,1):
        for j in range(5):
            k.box((x+.55*s, y, .963+.14*j),(.115,.947+.052*(j%2),.136),
                  'tar' if j%3==1 else 'oak')
        for v in (.441,1.328):
            k.box((x+.55*s,v,1.299),(.135,.134,.838),'tar')
        k.box((x+.55*s,y,1.661),(.122,1.092,.133),'cut')
    k.box((x,.419,1.622),(1.27,.139,.136),'oak')
    keel(k,(x,y,1.706),1.083,1.402,.636,.099,north=True,beast=.44,
         tail=False,courses=2,boards=4,plain=True)
    k.box((x,y,2.383),(.099,.113,.105),'iron')
    for s in (-1,1):
        for dx,v,h in ((.1,.331,2.095),(.318,.304,1.862)):
            k.beam((x+s*dx,v+.103,h),(x+s*dx,v-.021,h),.036,.031,'tar')
    for j in range(2):
        shield(k,-1.334,.653+j*.461,1.317,.183,('madder','bluecloth')[j],west=True)
    shield(k,x,1.35,1.343,.204,'madder')
    standard(k,'nordic_viking',(x-.158,.292,1.619),.513,.621)
    k.beam((-.595,.492,1.146),(-.153,.492,1.146),.059,.065,'oak')
    # Yoke, reefed wool and stays. The lifted ends point away from the berth.
    x,y = .941,.168
    post(k,x,y,2.785)
    def p(t,v):
        return x+.394*t, y-.804*t-.134*v, 2.456+.135*t-.182*v-.082*v*(1.-t*t)
    k.beam(p(-1,0),p(1,0),.076,.088,'cut')
    for i in range(9):
        a,b=i*2/9-1,(i+1)*2/9-1
        k.sheet([p(a,0),p(b,0),p(b,1),p(a,1)],'madder' if i%2 else 'linen')
    for s in (-1,1):
        k.beam((x,y,2.746),p(s,0),.021,.024,'reed')
        k.beam((x,y,2.709),(x+.239*s,y+1.008*s,.882),.024,.028,'tar')
    windlass(k,.872,-.952)
    barrel(k,.899,.875,.231)
    barrel(k,1.204,1.17,.174)
    k.box((-.977,-.167,1.303),(.759,.043,.053),'cut')
    for s in (-1,1):
        k.box((-.977+s*.334,-.167,1.159),(.055,.061,.567),'oak')
    for i in range(4):
        fish(k,-1.21+.152*i,-.179,1.318,.623)
    paddle(k,(-.935,-.955,.904),(-.826,-.25,.885))


def quay(k, style):
    eyes = slip(k, style)
    if style == 'west_europe':
        bond(k)
        treadwheel(k, eyes)
        barrel(k, -.819, -.064, .191)
        barrel(k, -1.074, -.314, .161)
        coil(k, .937, -1.115)
    elif style == 'steppe_nomad':
        ferry(k)
    else:
        shipyard(k)
