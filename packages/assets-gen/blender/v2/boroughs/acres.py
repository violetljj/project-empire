"""Harvest on the watersheds. Dense, warm middle values do the work of
thousands of stalks. At the skyline the grains hang, they do not point.
All plants, stone, channels and stakes are inside a single cutout atlas."""
from math import sin, cos, pi
from random import Random


def courses(k, y, z, length, start, n, offset, light=False):
    # Two slipped faces and two courses. Cut broken joints across the cap.
    for row in range(2):
        size = length/(n + row)
        for i in range(n + row):
            x = start + size*(i+.5)
            sway = .023*sin(i*4.19 + row)
            bottom = .038 + row*(z-.042)*.49
            top = .042 + (row+1)*(z-.042)*.49 + sway*.55
            palette = ['sill','stone','quarry','sill'] if row == 0 else (
                ['chalk','quarry','fossil','lime'] if light else ['stone','quarry','quarry','sill'])
            k.box((x,y+offset(x)+sway,(top+bottom)/2), (size*.995,.138-sway,top-bottom),
                  palette[i % 4])


def fan(k,x,y,z,radius,height,angle,lean,rise,mat):
    # Lean outwards enough to carry the silhouette at the RTS camera angle.
    u,v = cos(angle)*radius,sin(angle)*radius
    def point(a,b):
        # Outer plants hang back onto their own bank.
        f = lambda c: max(-1.47,min(1.47,c))
        return (f(x+a*u+lean*b*v), f(y+a*v-lean*b*u), z+(height+rise*a)*b)
    k.sheet([point(-1,0),point(1,0),point(1,1),point(-1,1)],mat)


def grain(k, seed, x, y, z, height, fresh, kind='rye'):
    phase = seed.random()*pi
    wind = .21+.20*sin(x*2.1 + y*3.4 + phase*.4)
    first = 1 if fresh or seed.random()<.27 else 0
    for i in (0,1):
        angle = phase + i*1.48
        radius = seed.uniform(.186,.253)
        h = height*seed.uniform(1.09,1.49)
        shade = 'green' if fresh and (i or seed.random()<.4) else ('sun' if i==first else 'gold')
        # In a crossed pair a slight height offset keeps the grain irregular.
        fan(k,x,y,z-.013,radius,h,angle,(1 if i else -1)*wind,seed.uniform(-.043,.044),
            kind+'_'+shade)


def marker(k, x, y, z, s=1.):
    k.beam((x,y,z),(x+.031,y,z+.89*s),.046,.047,'tar')
    k.beam((x-.123,y,z+.83*s),(x+.179,y,z+.83*s),.037,.042,'cut')
    for j in range(3):
        m = -.104+.088*j
        def pt(d, t):
            return (x+d,y-.032-.063*t+.018*sin(d*19),z+.819*s-t*(.32+.067*cos(d*26))*s)
        k.sheet([pt(m,0),pt(m,.84),pt(m+.088,.84),pt(m+.088,0)],'team')
        k.sheet([pt(m,.84),pt(m,1),pt(m+.088,1),pt(m+.088,.84)],'linen')


def earthen(k, start, end, y, offset, depth, z, water=False):
    n = 10
    for i in range(n):
        a = start+(end-start)*i/n
        b = start+(end-start)*(i+1)/n
        h, t = y+offset(a), y+offset(b)
        xyz = [(a,h,z),(b,t,z),(b,t+depth,z),(a,h+depth,z)]
        k.extrude([(x,r,.037) for x,r,_ in xyz], (0,0,z-.037), 'loam')
        if water:
            k.panel([(x,r,p+.007) for x,r,p in xyz], ['copper','smoke','smoke','copper'][i%4])
            if i%3:
                k.panel([(a,h+.22,z+.011),(b,t+.191,z+.011),(b,t+.23,z+.011)],'porcelain')


def delta(k):
    rng = Random(218)
    wave = lambda x: .101*sin(x*2.67+.32) - .016*x
    for b in range(3):
        z = .092+.091*b
        y = -1.232+.817*b
        earthen(k,-1.338,1.321,y,wave,.788,z,True)
        courses(k,y+.017,z+.042,2.599,-1.298,10,wave)
        for row in range(4):
            for i in range(15):
                x = -1.154+i*.158+rng.uniform(-.043,.043)
                r = y+wave(x)+.142+.162*row+rng.uniform(-.037,.039)
                if (b==0 and i>10-row) or (b==2 and i==0) or (b==1 and i==7):
                    continue
                ripe = i*.66+row+b*.8+.68*sin(x*7.) > 3.2
                h = (.383+.047*cos(i*.44+2*b)+.059*sin(3.*x+5.*r)) * rng.uniform(.80,1.26)
                grain(k,rng,x,r,z+.003,h,not ripe,'rice')
    # A sluice leaves the last bay exposed; a few cut tufts by the baskets.
    for i in range(29):
        x,y = rng.uniform(.653,1.207),rng.uniform(-1.02,-.647)
        k.sheet([(x-.035,y,.1),(x+.034,y,.1),(x+.059,y+.029,.192)],'straw')
    for x in (-1.382,-.951):
        k.box((x,1.001,.374),(.065,.083,.677),'tar')
    for z in (.295,.395,.51):
        k.box((-1.17,1.029,z),(.52,.044,.095),'oak')
    k.beam((-1.399,1.042,.623),(-.899,.978,.683),.043,.071,'cut')
    for x in (-1.422,-1.318):
        k.beam((x,-1.015,.152),(x,1.172,.412),.038,.115,'oak')
    k.beam((-1.37,-1.015,.138),(-1.37,1.172,.398),.086,.062,'jade')
    for j in range(7):
        k.box((-1.39,-.9+j*.326,.133+j*.017),(.148,.072,.187+j*.031),'sill')
    for i in range(3):
        x,y = .74+i*.184,-.857+.149*(i%2)
        k.drum((x,y,.101),.111,.057,.266,7,'reed')
        k.drum((x,y,.268),.091,.079,.042,7,'oak')
        k.drum((x,y,.358),.071,.113,.099,7,'straw')
    marker(k,1.298,.069,.242,.79)


def roots(k, x, y, z, t):
    # Cabbage head and the four lifted leaves around it.
    k.drum((x,y,z+.027),.097,.082,.128,6,'sage')
    for i in range(4):
        a=t+1.57*i
        def p(r, w, h):
            return (x+r*cos(a)-w*sin(a), y+r*sin(a)+w*cos(a), z+h)
        k.sheet([p(0,0,.0),p(.097,-.09,.053),p(.155,0,.113),p(.092,.081,.098)],
                'leaf' if i%2 else 'turf')


def north(k, iron):
    rng = Random(112+iron)
    wave = lambda x: .047*cos(x*3.31)
    y = -1.277
    earthen(k,-1.294,1.292,y,wave,2.538,.084)
    courses(k,y,.177 if iron else .13,2.602,-1.281,10,wave)
    for i in range(11):
        x = -.90+i*.19
        k.box((x,1.245+.02*cos(i*.8),.088), (.185,.133,.092), 'quarry' if iron else 'stone')
    for j in range(14):
        for i in range(12):
            x = -1.077+.19*i+rng.uniform(-.028,.028)
            y = -1.046+.158*j+.043*sin(i*.66)+rng.uniform(-.036,.036)
            if (x>.532 and y>.254) or (not iron and x<-.758 and y>.487): continue
            if iron and j < 4:
                if j%2==0:
                    if i % 3: roots(k,x,y+.089,.086,i*2.35)
            else:
                h = (.477 if iron else .446)+rng.uniform(-.079,.073)+.072*sin(x*3.98+y*1.64)+.039*cos(y*4.11-x*4.24)
                grain(k,rng,x,y,.083,h,(i+j//2<4 or j>11))
    for x in (.592,1.242):
        k.beam((x,.938,.037),(x-.038,.963,1.195),.073,.071,'tar')
        k.beam((x,.782,.08),(x-.029,.965,.72),.07,.064,'oak')
    k.beam((.441,.935,1.113),(1.346,.955,1.136),.072,.078,'cut')
    k.beam((.496,.953,.383),(1.336,.977,.327),.038,.067,'oak')
    if iron:
        # Ribbed canopy and a market-ready crate by the allotment.
        k.roof((.887,.916,1.084),1.099,.658,.218,'coal',trim='iron')
        k.crate(.868,.685,.081,.411,.296,.213)
        roots(k,.889,.667,.279,.387)
    else:
        # A hazel drying rack, never a row of identical spears.
        for i in range(6):
            x = .607+.114*i
            h = 1.02+.057*sin(i*8.2)
            k.beam((x,.887,h),(x,.984,1.143),.027,.032,'oak')
            k.drum((x,.852,h-.342),.079,.036,.383,6,'cut' if i%2 else 'straw')
            k.drum((x,.852,h-.024),.062,.056,.047,6,'tar')
        k.shrub(-1.032,1.039,.054,.37,'straw')
    marker(k,1.263,-.85,.068,.838)
    for j in range(3):
        x = .76+j*.153
        k.drum((x,.346+j*.047,.071),.125,.061,.291,7,'reed')
        k.drum((x,.346+j*.047,.267),.092,.081,.045,7,'tar')
        k.drum((x,.346+j*.047,.349),.069,.127,.128,7,'straw')
    # Leave a break in the banking at the headland.
    for i in range(9):
        h=.109+.019*sin(i*72.4)
        k.box((-1.298,-.894+.251*i,h),(.165,.237,h*1.18),['quarry','stone','sill'][i%3])


def vineyard(k):
    rng = Random(460)
    wave = lambda x: .068*cos(x*2.89)
    for n in range(3):
        y = -1.293 + n*.857
        z = .116+n*.16
        earthen(k,-1.322,1.208,y,wave,.841,z)
        courses(k,y+.025,z+.061,2.375,-1.284,10,wave,True)
        # Outside faces, stair landings and short walls below the next bed.
        for j in range(4):
            k.box((-1.315,y+.111+j*.189,(z+.029)*.5),(.14,.186,z+.018),
                  ['quarry','stone','lime','chalk'][j])
            k.box((1.232,y+.129+j*.192,(z-.067+.037*j)*.5+.032),
                  (.362,.188,z-.067+.037*j),'quarry' if j%2 else 'lime')
        for x in (-1.141,-.046,.959):
            k.box((x,y+.41,z+.296),(.064,.077,.65),'tar')
        k.beam((-1.24,y+.41,z+.579),(1.065,y+.41,z+.597),.041,.049,'cut')
        for j in range(8):
            x = -1.083+j*.277+rng.uniform(-.034,.034)
            d = y+.358+rng.uniform(-.056,.047)
            k.beam((x,d,z-.01),(x-.104,d+.065,z+.517),.047,.053,'oak')
            k.beam((x-.092,d+.067,z+.381),(x+.14,d+.019,z+.588),.046,.038,'oak')
            colour = 'vine_ochre' if n==0 and j<4 else 'vine_green'
            for angle in [rng.uniform(-.37,.37), 1.4+rng.random()*.43]:
                fan(k,x,d,z+.131,.244+rng.uniform(-.019,.016),rng.uniform(.62,.79),angle,
                    rng.uniform(-.23,.37),rng.uniform(-.062,.041),colour)
            # Cover the wire from above; hanging bunches get rounded volumes
            # only at the outer fringe, the rest are on the leaf cards.
            fan(k,x,d+.077,z+.361,.209,.346,3.19,.96,.057,'vine_ochre' if j%3==2 else colour)
            if rng.randrange(3):
                for i in range(2):
                    u = x+i*.079-.057
                    h = z+.295+rng.uniform(-.092,.053)
                    k.drum((u,d-.116,h),.029,.068,.134,6,'wine' if j%2 else 'herb')
                    k.drum((u,d-.116,h+.134),.068,.023,.036,5,'wine')
    marker(k,-1.207,-.948,.132,1.)
    for i in range(2):
        k.pot(.785+i*.173,-1.119,.125,.124,.241,'clay')
    k.crate(.75,.211,.267,.306,.269,.209)


def build(k, style, role):
    if role != 'farm':
        import grazing
        grazing.build(k, style, role)
    elif style == 'east_asia':
        delta(k)
    elif style in ('meso_sun','desert_oasis'):
        import arid
        arid.build(k, style)
    elif style == 'byzantine_med':
        vineyard(k)
    else:
        north(k, style == 'ironforge_guild')
