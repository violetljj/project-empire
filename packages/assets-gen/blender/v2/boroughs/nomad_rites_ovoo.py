"""Pasture and ovoo. Irregular fieldstones shoulder a bundle of willow
staves. Silk offerings stream to leeward over the open stock enclosure.
"""
from math import cos, sin, tau
from random import Random
from nomad_rites import pole, pennon, sward, grass

X, Y = -.153, .166


def fieldstone(k, x, y, z, a, b, height, yaw, mat, seed):
    """Three different fractures; a steep shoulder under a flat, tilted face."""
    n = 5+seed%3
    base, side, ridge = [], [], []
    for i in range(n):
        t = tau*i/n + .148*sin(4.7*i+seed)
        radius = .913+.086*cos(seed*.93+i*5.31)
        u, v = a*cos(t)*radius, b*sin(t)*radius

        def point(s, h):
            slip = .22*h
            du = u*s+a*slip*cos(seed)
            dv = v*s+b*slip*sin(2.3*seed)
            return x+du*cos(yaw)-dv*sin(yaw), y+du*sin(yaw)+dv*cos(yaw), z+height*h

        base.append(point(.782+.177*sin(t+seed), .02))
        side.append(point(1.09,.391+.156*cos(t*2.+seed)))
        ridge.append(point(.658+.239*sin(t+seed), .803+.144*sin(t+seed*.98)))
    k.panel(base[::-1], mat)
    k.join(base, side, mat)
    k.join(side, ridge, mat)
    for i, v in enumerate(ridge):
        k.panel([ridge[i-1], v, (x+a*.133, y-b*.102, z+height)], mat)


def cairn(k):
    # Gravel fills the hidden core, not a tower of repeated stone courses.
    core = [(.391,.018), (.343,.248), (.25,.427), (.118,.628), (.055,.729)]
    rings = [[(X+r*cos(tau*i/13), Y+r*sin(tau*i/13), z) for i in range(13)]
             for r,z in core]
    for low, high in zip(rings, rings[1:]):
        k.join(low, high, 'sill')
    k.panel(rings[-1], 'quarry')

    rng = Random(1594)
    seed = 0
    for count, r, z, h in [(14,.402,.021,.209), (12,.351,.132,.214),
                            (10,.277,.265,.211), (8,.19,.39,.189),
                            (6,.128,.513,.168), (4,.081,.625,.129)]:
        turn = rng.uniform(0.,tau)
        for i in range(count):
            seed += 1
            a = turn+tau*(i+rng.uniform(-.113,.11))/count
            d = r+rng.uniform(-.035,.023)
            w = tau*r/count*rng.uniform(.538,.867)
            drop = rng.uniform(-.045,.046)
            material = rng.choice(['sill','quarry','sill','quarry','fossil','chalk'])
            fieldstone(k, X+d*cos(a), Y+d*sin(a), max(.012,z+drop),
                       w, h*rng.uniform(.498,.828), h*rng.uniform(.78,1.388),
                       a+1.57+rng.uniform(-.44,.44), material, seed)
    for i in range(8):
        a = i*.773-.72
        d = rng.uniform(.492,.586)
        fieldstone(k,X+d*cos(a),Y+d*sin(a),.016,.073,.053,.079,a,'sill' if i%2 else 'quarry',78+i)


def staves(k):
    # The saplings still have their crooks. Smaller ones brace the large staff
    # and form forks for the scarves. Their lower ends are sunk in the stones.
    pole(k,[(X,Y,.15,.087), (X+.019,Y,.793,.072), (X-.033,Y+.013,1.21,.061),
            (X-.006,Y,1.483,.043), (X+.012,Y,1.887,.033)],'tar')
    pole(k,[(X+.126,Y+.043,.294,.048),(X-.057,Y-.016,1.035,.039),
            (X-.153,Y-.036,1.358,.038), (X-.235,Y-.014,1.73,.019)], 'oak',6)
    pole(k,[(X-.215,Y-.008,.258,.046),(X+.048,Y-.039,1.137,.041),
            (X+.183,Y-.077,1.381,.033),(X+.204,Y-.089,1.593,.025)], 'cut',6)
    k.beam((X-.187,Y-.022,1.506), (X-.34,Y-.03,1.604), .035,.034, 'tar')
    k.beam((X+.189,Y-.081,1.432), (X+.302,Y-.05,1.57), .035,.029,'tar')

    for z, r, mat in [(.717,.129,'indigo'),(.803,.113,'honey'),(.88,.125,'team'),
                      (.966,.123,'madder'),(1.051,.115,'honey'),(1.584,.058,'team'),
                      (1.754,.053,'cut')]:
        k.drum((X,Y-.008,z), r, r*.923, .092, 8, mat)

    # The long votive silk is reserved for player colour. One milk-white
    # streamer and a short madder tie lift clear of it in the same wind.
    pennon(k,(X,Y,1.741),(.831,.143,-.327),.216,'team',.37,'linen')
    pennon(k,(X+.019,Y-.011,1.593),(.739,.043,-.487),.127,'linen',1.829,'honey')
    pennon(k,(X-.221,Y-.031,1.659),(.411,.056,-.29),.098,'madder',2.322,'honey')


# A broad gate leaves room for live animals, and for the old stockyard alias
# whose side rails used to attach at +/- .826. Front is -Y in the kit.
PEN = [(-.657,-.528,.617),(-.712,-.172,.393),(-.691,.394,.46),
       (-.487,.701,.432),(-.13,.814,.471),(.226,.767,.398),
       (.593,.619,.569),(.706,.227,.447),(.684,-.217,.431),
       (.537,-.538,.414),(.304,-.698,.494)]


def hurdle(k):
    """A low arc of split posts, bent rails and willow windbreak at the back."""
    for j,(x,y,h) in enumerate(PEN):
        pole(k,[(x*.947,y*.941,.016,.051), (x*.987,y*.988,.292,.042),
                (x,y,h,.036)], 'tar' if j%3 else 'oak', 6)
        for z in (.117,.299):
            k.drum((x*.981,y*.971,z), .052,.051,.042,6,'cut')
        if j:
            a,b,c = PEN[j-1]
            for z in (.129,.322):
                k.beam((a*.979,b*.977,z+.023*sin(j*.93)),(x*.979,y*.977,z+.023*sin((j+1)*.93)),
                       .042,.057,'oak' if z<.2 else 'cut',True)
        if j in (0,6,10):
            k.drum((x,y,h-.163),.05,.049,.093,6,'wine')

    # Weave in front of one stake, behind the next. No solid fence boxes.
    for i in range(2,6):
        a,b,_ = PEN[i]
        x,y,_ = PEN[i+1]
        for j in range(3):
            z = .166+j*.039

            def stitch(t, dz):
                turn = .0 if i+t in (2., 6.) else .079*cos((i+j+t)*tau*.5)
                r = .979+turn
                return (a+(x-a)*t)*r, (b+(y-b)*t)*r, z+dz+.013*sin(i+t)

            for l in range(3):
                u,v = l/3,(l+1)/3
                k.sheet([stitch(u,0),stitch(v,0),stitch(v,.034),stitch(u,.034)],
                        'cut' if j==1 else 'oak')


def cord(k, start, post, colours):
    """Each short gift drapes over the line, then curls away from it."""
    x,y,z = start
    a,b,c = PEN[post]
    n = len(colours)*2

    def knot(t):
        return x+(a-x)*t, y+(b-y)*t, z+(c-.081-z)*t-.278*t*(1-t)

    for i in range(n):
        k.beam(knot(i/n), knot((i+1)/n), .012,.014, 'cut')
    for i,mat in enumerate(colours):
        h = .132+.045*sin(2.891*i+post)

        def pt(u, v):
            x0,y0,z0 = knot((2*i+1+.249*u)/n)
            return (x0+.103*v*v+.021*v*sin(2.27*i+u),
                    y0+.019*v*cos(2.14*i+v), z0-h*v-.013*v*sin(u+i))
        for j in range(3):
            s,t = j/3,(j+1)/3
            k.sheet([pt(-1,s),pt(-1,t),pt(1,t),pt(1,s)],mat)


def manger(k):
    """A hollow split-log feeder with a small armful of cut steppe grasses."""
    def pt(i,v):
        a = i*tau/16
        return .489+.105*cos(a)+.283*v, -.318+.049*cos(a)-.904*v, .192-.107*sin(a)

    for i in range(8):
        k.sheet([pt(i,-.203),pt(i+1,-.203),pt(i+1,.203),pt(i,.203)],'cut' if i%3 else 'oak')
    for s in (-1,1):
        k.beam(pt(0,s*.134), (.413+.044*s,-.318-.127*s,.021), .045,.052,'tar')
        k.beam(pt(8,s*.134), (.551+.044*s,-.318-.127*s,.021), .045,.052,'tar')
        k.sheet([pt(i,s*.203) for i in range(9)], 'oak')
        k.beam(pt(s*4+4,-.203),pt(s*4+4,.203), .037,.033,'oak')

    def hay(i, j):
        u, v = i/3, j/4
        z = .19+.093*(1.-u*u)*(1.-v*v)+.014*sin(i*3.36+j*4.531)
        return .489+.104*u-.057*v, -.318+.049*u+.183*v, z

    for i in range(-3,3):
        for j in range(-4,4):
            k.panel([hay(i,j),hay(i+1,j),hay(i+1,j+1),hay(i,j+1)],'reed')
    for j in range(-3,4):
        i = j%3-1
        x,y,z = hay(i,j)
        k.sheet([(x,y,z), hay(i+1,j), (x+.087,y+.08*sin(j*5.),z+.079+.02*cos(2.2*j))],
                'straw')


def pasture(k):
    for p in [(-.586,.407,.298,.422), (-.586,-.282,.25,.374),
              (.509,.306,.346,.485),(.532,-.413,.268,.359),(.129,.632,.43,.216)]:
        sward(k,*p,.034,'turf')
    for i,(x,y) in enumerate([(-.61,.544), (-.57,.491), (-.739,-.126), (-.675,-.263),
                              (-.482,-.379), (.628,.044), (.585,.387), (.344,.59),
                              (.61,-.587), (.229,-.586), (.584,.708), (-.153,.684)]):
        grass(k,x,y,.159+.043*cos(i*1.417))
    cairn(k)
    staves(k)
    hurdle(k)
    cord(k,(X-.194,Y-.017,1.548),0,['honey','wine','linen','team'])
    cord(k,(X+.172,Y-.071,1.369),6,['indigo','madder','linen','honey'])
    manger(k)
