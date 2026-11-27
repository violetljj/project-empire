"""Three Jiangnan and Japanese timber landmarks, authored in metres with Z up."""

from math import cos, pi, sin, tau
from mathutils import Vector

from building_craft import Joinery
from m9c_eco_helpers import finish_building
from royal_masonry import spun


PAINT = {
    'cinnabar': ('b64029', 'wood'), 'lacquer': ('8d2c22', 'wood'),
    'persimmon': ('db5431', 'wood'), 'ox': ('642b27', 'wood'),
    'ink': ('292f35', 'wood'), 'inklight': ('444e53', 'wood'),
    'celadon': ('446e68', 'shingle'), 'glaze': ('61847c', 'shingle'),
    'jadeblack': ('354f51', 'shingle'), 'oyster': ('cbbfa9', 'stone'),
    'patina': ('93968a', 'granite'), 'graniteblue': ('697773', 'granite'),
    'gilt': ('d4a657', 'bronze'), 'ochre': ('b08044', 'wood'),
    'bamboo': ('a1aa6b', 'wood'), 'reedgreen': ('66845b', 'wood'),
    'honey': ('c99c5c', 'wood'), 'worn': ('d8b478', 'wood'),
    'bound': ('66533c', 'rope'), 'hemp': ('b89862', 'rope'),
}


def square_turn(g, x, y, rings, pigments):
    """A single dressed post. Distinct bands share edges at their mouldings."""
    loops = [[(x + side*a, y + side*b, z) for a,b in ((-1,-1),(1,-1),(1,1),(-1,1))]
             for z,side in rings]
    g.rings(loops, [pigments[0]] + [m for m in pigments for _ in range(4)] + [pigments[-1]])


def inlay(g,xz,y,side,mat):
    """Flush stone, lacquer or fibre inlay. Its reverse is inside the support."""
    start=len(g.verts)
    g.verts.extend(Vector((x,y,z)) for x,z in xz)
    ids=tuple(range(start,start+len(xz)))
    g.faces.append(ids if side<0 else ids[::-1])
    g.materials.append(mat)


def roof_tile_shell(g, cx, width, depth, eave, rise, pairs):
    # Barrel-tile pleats, the lifted corner fans and the ridge are a shared skin.
    # One vertex row per change in the roof's pitch avoids hundreds of tile solids.
    half, half_d = width/2, depth/2
    count = pairs*2
    rows = (0, .46, 1)
    def tile(i, t, side):
        u = (i/count)*2-1
        tuck = (.89-.235*t) if t else 1
        flute = (.023 if i % 2 else 0) * (1-.76*t)
        turn = abs(u)**4 * (.105*(1-t)**1.45 + .037*t)
        return (cx+half*u*tuck, side*(half_d*(1-t)+.012*t),
                eave + rise*(.48*t+.52*t*t) + turn + flute)
    skins = []
    for side in (-1,1):
        skin = [[tile(i,t,side) for i in range(count+1)] for t in rows]
        offset = len(g.verts)
        g.verts.extend(Vector(p) for row in skin for p in row)
        for j in range(len(rows)-1):
            for i in range(count):
                a=offset+j*(count+1)+i
                f=(a,a+1,a+count+2,a+count+1)
                g.faces.append(f if side==-1 else f[::-1])
                g.materials.append(('celadon','glaze','celadon','jadeblack')[(i//2+i%2)%4])
        skins.append(skin)
        # Give each eave a dark timber soffit with a fine warm lower lip.
        profile = [(x, y, z-.032) for x,y,z in skin[0]]
        for i in range(count):
            ids = len(g.verts)
            points = (skin[0][i], profile[i], profile[i+1], skin[0][i+1])
            g.verts.extend(Vector(p) for p in points)
            order = (0,1,2,3) if side<0 else (3,2,1,0)
            g.faces.append(tuple(ids+k for k in order))
            g.materials.append('ochre')
    for i in (0,count):
        # Hip end closes the lateral silhouette; a curved crest sweeps up at its tip.
        front,back=skins
        outline=[front[0][i],front[1][i],front[2][i],back[2][i],back[1][i],back[0][i]]
        off=len(g.verts)
        g.verts.extend(Vector(v) for v in outline)
        for j in range(2):
            f = (off+j,off+j+1,off+4-j,off+5-j)
            g.faces.append(f if i==0 else f[::-1]); g.materials.append('celadon')
        sign = 1 if i==count else -1
        for side in (-1,1):
            x,y,z=tile(i,0,side)
            g.front([(x-sign*.070,z-.025),(x+sign*.029,z+.008),(x+sign*.055,z+.095),
                     (x+sign*.015,z+.069),(x-sign*.037,z+.060)],y-.011,.022,'jadeblack')
    for i in range(0,count,2):
        a,b=skins[0][0][i],skins[0][0][i+2]
        c,d=skins[1][0][i+2],skins[1][0][i]
        start=len(g.verts)
        g.verts.extend(Vector((x,y,z-.031)) for x,y,z in (d,c,b,a))
        g.faces.append(tuple(start+k for k in range(4))); g.materials.append('ox')
    rw = half*.655
    g.stick((cx-rw-.02,0,eave+rise+.038),(cx+rw+.02,0,eave+rise+.038),.042,'glaze',n=6)
    for sign in (-1,1):
        x=cx+sign*rw
        g.front([(x-sign*.050,eave+rise+.020),(x+sign*.040,eave+rise+.032),
                 (x+sign*.075,eave+rise+.122),(x+sign*.026,eave+rise+.097),
                 (x-sign*.012,eave+rise+.109)],-.022,.044,'jadeblack')


def stone_pier(g, x, h):
    square_turn(g,x,0,[(0,.134),(.036,.136),(.063,.115),(.093,.119),(.113,.107),
                        (.333,.103),(.352,.118),(.389,.117),(.413,.083),(h,.068)],
                ['patina','oyster','patina','oyster','patina','oyster','patina','oyster','oyster'])
    # A deeply relieved lozenge catches light on either face of the plinth.
    for s in (-1,1):
        y=s*.107
        inlay(g,[(x-.067,.213),(x,.137),(x+.067,.213),(x,.294)],y+s*.004,s,'oyster')
        inlay(g,[(x-.041,.214),(x,.167),(x+.041,.214),(x,.261)],y+s*.006,s,'graniteblue')


def fret_window(g, x, width, z):
    # Bring the pierced transoms forward to the face of the brackets. A single
    # deep, pierced lattice reads from either approach under the wing's shade.
    g.box(x,0,z,width,.343,.075,'persimmon')
    g.box(x,0,z+.227,width,.356,.063,'cinnabar')
    w = (width-.09)/3
    for i in range(3):
        mid = x + (i-1)*w
        corners = ((mid-w*.53,0,z+.148),(mid,0,z+.238),(mid+w*.53,0,z+.148),(mid,0,z+.065))
        for j,a in enumerate(corners):
            start=len(g.verts)
            g.stick(a,corners[(j+1)%4],.028,'ochre')
            for v in g.verts[start:]:
                v.y*=10


def dougong(g,x,z,span):
    # Stepped bracket arms with an overhanging end block, front and back.
    g.box(x,0,z,.117,.172,.070,'ox')
    w=span/2
    g.front([(x-w,z+.112),(x-w+.008,z+.045),(x-.063,z+.045),(x-.048,z+.006),
             (x+.048,z+.006),(x+.063,z+.045),(x+w-.008,z+.045),(x+w,z+.112)],
            -.119,.238,'cinnabar')
    g.box(x,0,z+.111,.112,.272,.052,'persimmon')


def chinese_archway():
    g=Joinery()
    for x in (-.994,-.446,.446,.994):
        inner=abs(x)<.7
        z=1.188 if inner else 1.030
        stone_pier(g,x,z)
        square_turn(g,x,0,[(z-.016,.083),(z+.045,.088),(z+.071,.075),
                            (2.207 if inner else 1.823,.073)], ['ox','ochre','cinnabar'])
        dougong(g,x,2.06 if inner else 1.69,.255)
    for side in (-1,1):
        x=side*.732
        fret_window(g,x,.563,1.206)
        roof_tile_shell(g,x,.896,.59,1.837,.204,5)
        for post in (side*.48,side*.96):
            dx=1 if post<x else -1
            g.front([(post,1.228),(post+dx*.157,1.228),(post+dx*.115,1.183),
                     (post+dx*.064,1.174),(post+dx*.046,1.141),(post,1.090)],-.084,.168,'ochre')
    g.box(0,0,1.430,1.004,.383,.100,'persimmon')
    g.box(0,0,1.730,.997,.403,.104,'cinnabar')
    g.box(0,0,1.525,.918,.330,.209,'lacquer')
    # Deep inset gilt border and a central floral device, seen from both approaches.
    g.box(0,0,1.495,.739,.417,.286,'gilt')
    g.box(0,0,1.518,.686,.426,.240,'ink')
    for s in (-1,1):
        y=s*.215
        for j in range(7):
            x=(j-3)*.081
            h=.077 if j%2 else .039
            inlay(g,[(x-.039,1.632),(x,1.632-h),(x+.039,1.632),(x,1.632+h)],y,s,'gilt')
    for x in (-.225,0,.225):
        dougong(g,x,2.064,.192)
    roof_tile_shell(g,0,1.295,.79,2.235,.297,9)
    for s in (-1,1):
        # A small gabled pediment interrupts the long central slope.
        y=s*.294
        g.front([(-.185,2.354),(0,2.494),(.185,2.354)],y-.022,.044,'lacquer')
        for a in (-1,1):
            g.stick((a*.19,y,2.352),(0,y,2.497),.026,'gilt')
    return finish_building(g,'Jiangnan Pailou',PAINT)


def gilt_stroke(g, a, b, width, plane):
    dx,dz=b[0]-a[0],b[1]-a[1]
    k=.5*width/max((dx*dx+dz*dz)**.5,.0001)
    ux,uz=-dz*k,dx*k
    g.front([(a[0]+ux,a[1]+uz),(b[0]+ux,b[1]+uz),(b[0]-ux,b[1]-uz),(a[0]-ux,a[1]-uz)],
            plane,.004,'gilt')


def votive_tablet(g):
    z=1.888
    def tablet(w,h,pigment,y):
        b=.016
        g.front([(-w+b,z-h),(-w,z-h+b),(-w,z+h-b),(-w+b,z+h),(w-b,z+h),
                 (w,z+h-b),(w,z-h+b),(w-b,z-h)],-y,2*y,pigment)
    tablet(.153,.237,'gilt',.094)
    tablet(.139,.222,'ink',.099)
    # The hanging Myojin plaque is cast bronze with a chrysanthemum and 明神.
    # Angular engraved strokes remain legible in the close portrait.
    for i in range(12):
        a=tau*i/12
        def petal(r,t):
            return (r*cos(a)-t*sin(a),2.017+r*sin(a)+t*cos(a))
        g.front([petal(.014,0),petal(.036,.010),petal(.059,0),petal(.036,-.010)],-.104,.006,'gilt')
    glyphs = [
        ((-.057,.042),(-.057,-.038)),((-.057,.042),(-.016,.042)),((-.016,.042),(-.016,-.035)),
        ((-.053,.003),(-.020,.003)),((-.054,-.034),(-.020,-.034)),((.013,.045),(.057,.045)),
        ((.057,.045),(.057,-.042)),((.057,-.042),(.038,-.048)),((.014,.045),(.011,-.012)),
        ((.011,-.012),(-.005,-.043)),((.013,.015),(.054,.015)),((.012,-.010),(.054,-.010)),
    ]
    shrine = [
        ((-.052,.048),(-.037,.030)),((-.066,.020),(-.024,.020)),((-.024,.020),(-.069,-.020)),
        ((-.044,-.001),(-.044,-.052)),((-.043,-.002),(-.022,-.014)),
        ((.001,.030),(.001,-.021)),((.001,.030),(.058,.030)),((.058,.030),(.058,-.021)),
        ((.001,-.021),(.058,-.021)),((.001,.004),(.058,.004)),((.030,.052),(.030,-.051)),
    ]
    for baseline,strokes in ((1.918,glyphs),(1.786,shrine)):
        for (x1,z1),(x2,z2) in strokes:
            gilt_stroke(g,(x1,baseline+z1),(x2,baseline+z2),.009,-.105)
    for x in (-.078,.078):
        g.stick((x,-.068,2.115),(x,-.068,2.196),.018,'gilt',n=6)


def top_beam(g, half, z, h, d, bow, pigment):
    loops=[]
    # The black cap widens toward the sky, and its ends rake out beyond the red shimaki.
    for i in range(13):
        t=i/6-1
        lift=bow*(.22*t*t+.78*t**4)
        loops.append([(t*half,-d*.42,z+lift),(t*half,d*.42,z+lift),
                      (t*(half+.023),d*.50,z+lift+h-.016),(t*(half+.029),d*.42,z+lift+h),
                      (t*(half+.029),-d*.42,z+lift+h),(t*(half+.023),-d*.50,z+lift+h-.016)])
    g.rings(loops,pigment)


def torii_gate():
    g=Joinery()
    for s in (-1,1):
        x=s*.744
        rings=[(.0,.226),(.024,.230),(.156,.197),(.166,.192),(.170,.163),(.243,.144)]
        spun(g,x,0,rings,10,['graniteblue','ink','patina','ink','graniteblue'],pi/10)
        g.stick((x,0,.215),(s*.591,0,2.184),.212,'cinnabar',.162,n=16)
        g.stick((s*.604,0,2.078),(s*.596,0,2.139),.206,'lacquer',.206,n=16)
        for j in (0,2,5,7):
            a=pi/10+j*tau/10
            # Short mineral seams on alternating facets of the basalt pedestal.
            ax,ay=cos(a),sin(a)
            g.stick((x+.216*ax,.216*ay,.035),(x+.187*ax+.014*ay,.187*ay-.014*ax,.135),
                    .008,'patina',n=3)
    g.box(0,0,1.848,1.824,.122,.108,'cinnabar')
    for x in (-.782,.782):
        g.front([(x-.031,1.935),(x+.036,1.935),(x+.026,1.982),(x-.022,1.977)],
                -.083,.166,'lacquer')
    top_beam(g,.916,2.128,.115,.236,.069,'cinnabar')
    top_beam(g,1.015,2.236,.103,.302,.141,'ink')
    top_beam(g,1.035,2.332,.021,.285,.143,'inklight')
    votive_tablet(g)
    return finish_building(g,'Myojin Torii',PAINT)


def arch_z(x):
    return .232+.443*(1-(abs(x)/1.28)**1.82)


def bamboo_rib(g,y,radius,level,mat,span=1.25,points=15,sides=6):
    loops=[]
    for i in range(points):
        x=span*(i/(points-1)*2-1)
        derivative=(arch_z(x+.001)-arch_z(x-.001))/.002
        k=1/(1+derivative*derivative)**.5
        loops.append([(x-radius*sin(a)*derivative*k,y+radius*cos(a),arch_z(x)+level+radius*sin(a)*k)
                      for a in (tau*(j+.5)/sides for j in range(sides))])
    g.rings(loops,mat)


def bamboo_bridge():
    g=Joinery()
    def dressed_block(x,y,z,w,d,h,mat):
        rings=[[(x+a*wx,y+b*dy,level) for a,b in ((-1,-1),(1,-1),(1,1),(-1,1))]
               for wx,dy,level in ((w/2,d/2,z),(w/2,d/2,z+h-.023),(w/2-.016,d/2-.016,z+h))]
        g.rings(rings,mat)
    for s in (-1,1):
        x=s*1.147
        # Each of the two masonry abutments spans the full crossing width.
        for j,(y,w) in enumerate(((-.407,.387),(0,.417),(.411,.385))):
            dressed_block(x,y,0,.448,w,.161,'graniteblue' if j%2 else 'patina')
        for y in (-.311,.311):
            dressed_block(x,y,.155,.466,.607,.135,'patina')
    # Slightly irregular, split bamboo deck crowns; the worn flat sides face upwards.
    boards=25
    for i in range(boards):
        x=(i-(boards-1)/2)*.098
        pitch=(arch_z(x+.001)-arch_z(x-.001))/.002
        loops=[]
        for y in (-.585,.585):
            ring=[(-.047,-.050),(.047,-.050),(.048,.004),(.029,.017),(-.030,.017),(-.048,.004)]
            loops.append([(x+u,y,arch_z(x)+v+u*pitch) for u,v in ring])
        g.rings(loops,('honey','worn','honey','ochre','worn','honey','worn')[i%7])
    for s in (-1,1):
        y=s*.527
        bamboo_rib(g,y,.081,-.098,'ochre',span=1.23,points=11)
        for z,r in ((.248,.025),(.408,.034)):
            bamboo_rib(g,y,r,z,'reedgreen' if z<.3 else 'bamboo',points=9,sides=5)
        for x in (-1.20,-.64,0,.64,1.20):
            z=arch_z(x)
            spun(g,x,y,[(z-.054,.053),(z+.435,.047),(z+.449,.057),(z+.476,.046)],
                 6,['cinnabar','ox','persimmon'])
            # Lashings make the rail joints readable at both ends of the span.
            spun(g,x,y,[(z+.349,.052),(z+.373,.053)],6,['hemp'])
            for angle in (-1,1):
                peak=z+.319+angle*.066
                inlay(g,[(x-.033,z+.310),(x+.032,peak-.008),(x+.032,peak+.008),
                         (x-.033,z+.327)],y+s*.048,s,'hemp')
        # Pale bamboo nodes interrupt the length of each green handrail.
        for x in (-.91,-.34,.34,.91):
            z=arch_z(x)+.408
            slope=(arch_z(x+.01)-arch_z(x-.01))/.02
            g.stick((x-.016,y,z-.016*slope),(x+.016,y,z+.016*slope),.075,'reedgreen',n=6)
    return finish_building(g,'Jiangnan Bamboo Crossing',PAINT)


BUILDERS = {'prop_chinese_archway': chinese_archway, 'prop_torii_gate': torii_gate,
            'prop_bamboo_bridge': bamboo_bridge}
