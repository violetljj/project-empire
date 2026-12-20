"""The turf cutters' bank and the sail lofts on the outer quay."""
from math import cos, sin, tau

from nordic_lane import doorway, light, lodge, pier, tun
from nordic_lane_trades import firewood, horn
from nordic_viking import _flue, _pennant, _steps
from nordic_viking_keel import fish, net, shield, timber


def _bank(k, level):
    # The stone shell is banked up in staggered courses and covered with
    # thick overlapping sods. The windward shoulder slopes to the ground.
    eye = (.633,.818,1.009)[level]
    depth = (.471,.602,.737)[level]
    x,y = -.046,.198
    def pt(i,r,z):
        a = i*tau/20
        return (x+.881*r*sin(a), y-.699*r*cos(a),
                z+r*(.046*sin(3*a)+.039*sin(a))*min(z/.36,1.))
    def ring(r,z):
        return [pt(i,r,z) for i in range(20)]
    k.drum((x,y,.03),.652,.619,eye,16,'sill')
    for j in range(4+level):
        t = j/(4+level)
        for i in range(20):
            l = i+.5*(j%2)
            r = .957-.057*t+.022*sin(i*11+j*13)
            clr = ('sill','quarry','stone','sill','stone')[(i*7+j*11)%5]
            base = [pt(l,r,.024+t*eye),pt(l+1,r,.024+t*eye),
                    pt(l+1,r-.107,.024+t*eye),pt(l,r-.107,.024+t*eye)]
            k.extrude(base,(0,0,eye/(4+level)+.013),clr)
    prev = ring(.869,eye-.041)
    for r,t,m in [(1.016,0,'tar'),(1.013,.179,'moss_tile'),(.907,.51,'leaf'),
                  (.712,.83,'moss_tile'),(.437,1.,'sage'),(.13,1.05,'turf')]:
        upper = ring(r,eye+t*depth)
        k.join(prev,upper,m)
        prev = upper
    k.panel(prev,'sage')
    for i in range(20):
        a,b = i+.014,i+.987
        edge = .157+.057*sin(i*7)
        k.panel([pt(a,1.023,eye+edge*depth),pt(b,1.023,eye+edge*depth),
                 pt(b,.911,eye+.519*depth),pt(a,.911,eye+.519*depth)],
                'leaf' if i%3 else 'moss_tile')
        if i%3==0:
            k.shrub(*pt(a,.737,eye+.777*depth),.119+.033*cos(i),'straw' if i%2 else None)
    for i in (4,5,9,14,15,17):
        k.shrub(*pt(i,.402,eye+.991*depth),.086+.015*cos(i),'straw' if i%3 else None)
    for i in (3,6,12,14,17):
        a,b = pt(i,.943,.064),pt(i,.939,eye)
        timber(k,(a[0],a[1],.034),b,.071,'tar')
    # A barrel-vaulted stone mouth rather than another carved gable.
    door = (-.114,-.102,-.078)[level]
    base = (.075,.121,.171)[level]
    spring = eye+.032
    k.box((door,-.522,(spring+.045)*.5),(.741,.399,spring-.045),'oak')
    k.arch((door,-.525,spring),.329,.105,.487,'quarry',n=11)
    k.sheet([(door+.337*cos(i*tau/22),-.73,spring+.337*sin(i*tau/22)) for i in range(12)],'tar')
    for i in range(11):
        def edge(j,r):
            return door+r*cos(j*tau/22),-.766,spring+r*sin(j*tau/22)
        k.extrude([edge(i+.044,.33),edge(i+.044,.438),edge(i+.947,.438),edge(i+.947,.33)],
                  (0.,-.042,0.),'sill' if i%3==0 else 'stone')
    timber(k,(door-.352,-.777,spring),(door+.352,-.777,spring),.057,'cut')
    for s in (-1,1):
        u = door+s*.382
        k.box((u,-.59,.022+spring*.5),(.116,.369,spring-.036),'sill')
        k.box((u,-.59,spring-.027),(.158,.407,.079),'quarry')
    doorway(k,door,-.749,base,.403,spring-base-.036)
    _steps(k,door,-.815,.469,base,2)
    if level:
        shield(k,door,-.769,spring+.159,.109,'wine')
    timber(k,(door+.397,-.716,spring),(door+.397,-.839,spring),.048,'cut')
    _pennant(k,door+.397,-.832,spring,.211,.342)
    top = (1.468,1.845,2.189)[level]
    # Smoke rises through the thick turf on the lee side of the bank.
    k.box((.258,.283,top-.471),(.28,.267,.441),'sill')
    _flue(k,.258,.283,top,.202)
    if level==0:
        firewood(k,.649,-.467,.034)
        k.pot(-.759,-.557,.034,.139,.241,'clay')
    else:
        for x0 in (.491,.845):
            pier(k,x0,-.69,.087,.75,.062)
            timber(k,(x0,-.69,.724),(x0,-.144,eye+.148),.063,'oak')
        for j in range(6):
            u = .438+.091*j
            k.beam((u,-.761,.712),(u,-.131,eye+.186),.089,.058,'cut' if j%3 else 'oak')
        tun(k,.643,-.517,.037,.151)
        k.pot(-.746,-.592,.034,.15,.274,'celadon')
        if level==2:
            horn(k,door,-.807,spring+.274)
            light(k,-.884,.205,.371,.283,.317,True)


def _canvas(k, level):
    # The bolt rope carries a patchwork square sail under repair. Its belly
    # projects beyond the two yards; it is not a flat sign on the facade.
    top = (1.508,1.899,2.203)[level]
    def p(i,j):
        u,v = i/7,j/6
        billow = sin(v*tau*.5)
        return (-.916+.761*u+.083*billow,
                -.208-.477*u-.183*billow-.061*sin(tau*u),
                top-.101-.089*u-(top-.687)*v-.415*u*(1-u))
    for i in range(7):
        m = ('reed','madder','oxblood')[level] if i%3!=1 else 'snow'
        for j in range(6):
            k.sheet([p(i,j),p(i+1,j),p(i+1,j+1),p(i,j+1)],
                    'oxblood' if j==5 else m)
        for j in (0,6):
            timber(k,p(i,j),p(i+1,j),.045 if not j else .03,'cut')
    for i in (0,7):
        x,y,z = p(i,0)
        timber(k,(x,y,.034),(x,y,z+.091),.063,'tar')
        k.drum((x,y,z+.044),.047,.025,.062,7,'cut')
        for j in range(6):
            timber(k,p(i,j),p(i,j+1),.021,'reed')
    net(k,-.54,-.624,.504,.656,.289)
    timber(k,(-.866,-.637,.023),(-.866,-.637,.554),.047,'cut')
    timber(k,(-.218,-.623,.505),(-.154,-.685,.528),.025,'reed')


def _loft(k, level):
    # Raised gallery wrapped around a compact square room. Short hipped
    # roof, exposed trestles and a rake of fish under the outside rail.
    x,y = .304,.283
    floor = (.125,.235,.331)[level]
    head = (.846,1.094,1.305)[level]
    width = (.991,1.092,1.169)[level]
    rise = (.384,.51,.622)[level]
    lodge(k,x-.432,x+.433,-.168,.711,floor,head,'oxblood' if level else 'oak')
    doorway(k,.269,-.226,floor,.394,head-floor-.14)
    light(k,x-.483,.294,floor+.168,.309,.26,True)
    for i in range(5):
        k.box((.363,-.229-.068*i,floor-.039),(.988,.066,.078),'oak' if i%3 else 'cut')
    _steps(k,.269,-.597,.462,floor,3+int(level==2))
    for u in (-.054,.774):
        pier(k,u,-.466,floor,head,.072)
        timber(k,(u,-.469,head-.227),(u,-.229,head-.024),.056,'cut')
        timber(k,(u,-.57,head-.033),(u,.643,head-.033),.071,'tar')
    timber(k,(-.124,-.484,head-.057),(.824,-.484,head-.057),.062,'cut')
    _pennant(k,.72,-.526,head-.059,.217,.365)
    # A hip has four courses, independently cut to fit each corner rafter.
    def roof(side,t,r):
        a,b,c,d = [(-1,-1,1,-1),(1,-1,1,1),(1,1,-1,1),(-1,1,-1,-1)][side]
        w = width*.5*(1.-.81*r)
        h = (.732-.454*r)
        return x+w*(a+(c-a)*t),.159+h*(b+(d-b)*t),head+rise*r
    for side in range(4):
        for j in range(4):
            a,b = j/4,(j+1)/4
            for i in range(6):
                l,r = i/6,(i+1)/6
                k.sheet([roof(side,l,a),roof(side,r,a),roof(side,r,b),roof(side,l,b)],
                        'slate' if (i*5+j*7)%9>4 else 'coal')
            timber(k,roof(side,0,a),roof(side,1,a),.039,'oak' if not j else 'iron')
        timber(k,roof(side,0,0),roof(side,0,1),.058,'cut')
        timber(k,roof(side,0,1),roof(side,1,1),.041,'tar')
    k.sheet([roof(s,0,1) for s in range(4)],'slate')
    _canvas(k,level)
    if level:
        for v in (-.061,.693):
            pier(k,-.731,v,floor,head-.204,.066)
            timber(k,(-.731,v,floor),(-.136,v,floor),.088,'oak')
        k.box((-.469,.325,floor),(.602,.852,.042),'cut')
        timber(k,(-.742,-.121,head-.232),(-.742,.739,head-.232),.067,'oak')
        for i in range(4):
            fish(k,-.737,.031+.181*i,head-.244,.803,True)
    if level==2:
        timber(k,(.284,-.461,head-.043),(.284,-.593,head-.043),.104,'tar')
        shield(k,.29,-.596,head-.043,.135,'smoke')
        for i in range(7):
            v = .014+i*.114
            k.beam((-.794,v,head-.219),(-.103,v,head+.19),.11,.046,'slate' if i%2 else 'coal')
        timber(k,(-.793,-.058,head-.221),(-.793,.78,head-.221),.058,'cut')
        _flue(k,.483,.377,2.136,.163)
    tun(k,.726,-.743,.037,.17)


def build(k,variant):
    level, family = divmod(('tier1e','tier1f','v5','v6','tier3e','tier3f').index(variant),2)
    (_bank,_loft)[family](k,level)
