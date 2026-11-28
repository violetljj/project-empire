"""Sun-forge corbel masonry and the Iron Empire's railhead, built from their turnarounds."""

from math import cos, pi, sin, sqrt, tau
from building_craft import Joinery
from royal_masonry import place, spun


PAINT = {
    'lava_ash': ('565151', 'granite'), 'lava_dark': ('413d3e', 'granite'),
    'lava_lit': ('68605b', 'granite'), 'oven_reveal': ('35251e', 'masonry'),
    'flake': ('293344', 'obsidian'), 'flake_edge': ('4e5560', 'obsidian'),
    'sun_alloy': ('e2a744', 'gilt_bronze'), 'sun_edge': ('ffc563', 'gold'),
    'jade_deep': ('337764', 'marble'), 'jade_carved': ('629b7d', 'marble'),
    'blue_tessera': ('47b1aa', 'glazed_tile'), 'ochre_tessera': ('c58a3f', 'glazed_tile'),
    'depot_brick': ('94563f', 'masonry'), 'depot_soot': ('744534', 'masonry'),
    'depot_rose': ('af694b', 'masonry'), 'arch_lime': ('d1ab76', 'stone'),
    'arch_shade': ('b08b61', 'stone'), 'engine_iron': ('434952', 'cast_iron'),
    'hoist_oxide': ('ac5440', 'cast_iron'), 'machined': ('abb2b0', 'steel'),
    'water_copper': ('b9784e', 'bronze'), 'copper_roof': ('568678', 'bronze'),
    'copper_fold': ('73a28b', 'bronze'), 'work_timber': ('98704c', 'wood'),
    'tie_wood': ('64513f', 'wood'), 'soot': ('322d2a', 'cast_iron'),
}
LAVA = ('lava_ash', 'lava_lit', 'lava_dark', 'lava_ash')
BRICK = ('depot_soot', 'depot_brick', 'depot_rose', 'depot_brick')


def coursed(g, lo, hi, y, z, height, courses, bond, depth, tags, opening=None):
    """Stagger dressed blocks on a facade, cutting each course around its actual opening."""
    for row in range(courses):
        bottom = z + height * row / courses
        spans = [(lo, hi)]
        half = opening(bottom) if opening else 0
        if half > 0:
            spans = [(lo, -half), (half, hi)]
        for start, end in spans:
            if end - start <= .012:
                continue
            edges = [start]
            x = lo + (.5 if row % 2 else 1) * bond
            while x < end - .015:
                if x > start + .015:
                    edges.append(x)
                x += bond
            edges.append(end)
            for i, (a, b) in enumerate(zip(edges, edges[1:])):
                g.bevel_box((a+b)/2, y, bottom, b-a-.003, depth, height/courses-.003,
                            tags[(i+3*row) % len(tags)], .006)


def banner(g, x, y, top, w, h):
    g.stick((x-w*.62,y,top),(x+w*.62,y,top),.027,'sun_alloy',n=12)
    loops = []
    for i in range(9):
        u = i/8
        xx = x + (u-.5)*w
        waves = .014*cos(4*pi*u)
        low = top-h + (.045*abs(u-.5))
        loops.append([(xx,y-.012,top-.006),(xx,y+.002,top-.006),
                      (xx,y+waves,low),(xx,y+waves-.014,low)])
    g.rings(loops,'team')
    for i in range(8):
        ends = [(x+(u-.5)*w,y+.014*cos(4*pi*u)-.016,top-h+.045*abs(u-.5)+.026)
                for u in (i/8,(i+1)/8)]
        g.stick(*ends,.012,'sun_alloy',n=6)


def sun_face(g, x, y, z, radius):
    for r, step, mat in ((1.,0,'lava_dark'),(.82,.018,'sun_alloy'),(.74,.032,'sun_edge'),
                         (.68,.042,'sun_alloy'),(.56,.052,'sun_edge'),(.49,.064,'sun_alloy')):
        g.stick((x,y-step,z),(x,y-step-.018,z),radius*r*2,mat,n=36)
    for i in range(24):
        a = tau*i/24
        def point(r, off):
            return (x+radius*r*cos(a+off), z+radius*r*sin(a+off))
        g.front([point(.82,-.057),point(1.14,-.072),point(1.14,.072),point(.82,.057)],
                y-.03,.019,'sun_edge' if i%3==0 else 'sun_alloy')
        g.stick((x+radius*.63*cos(a),y-.057,z+radius*.63*sin(a)),
                (x+radius*.63*cos(a),y-.066,z+radius*.63*sin(a)),.012,'sun_edge',n=7)


def obsidian_shard(g, x, y, z, r, height, turn):
    loops = []
    for level, scale, shift in ((0,.65,0),(.24,1,0),(.54,.84,.10),(.76,.52,.18),(1,.014,.29)):
        loops.append([(x+r*(scale*cos(turn+i*tau/5+level*.28)+shift),
                       y+.64*r*scale*sin(turn+i*tau/5+level*.28),z+height*level) for i in range(5)])
    g.rings(loops,['flake']+['flake_edge' if i%5==2 else 'flake' for i in range(20)]+['flake'])


def obsidian_forge(g):
    g.bevel_box(0,0,0,1.90,1.78,.075,'lava_dark')
    for row in range(7):
        for col in range(8):
            g.bevel_box((col-3.5)*.233,(row-3)*.25,.05,.231,.248,.078,LAVA[(row+3*col)%4],.012)
    # The corbel chamber stays hollow through the lintel, framing the live bed of coals.
    for tier,(w,d,z,h) in enumerate(((1.26,1.38,.128,.46),(1.16,1.27,.588,.23),
                                     (.96,1.06,.818,.20),(.76,.84,1.018,.175),(.56,.64,1.193,.16))):
        for side in range(4):
            panel = Joinery()
            span, depth = (w,d) if side%2==0 else (d,w)
            gap = (lambda zz: max(.075,.275-.39*(zz-.128))) if side==0 and tier==0 else None
            coursed(panel,-span/2,span/2,0,z,h,3 if tier==0 else 2,.175,.101,LAVA,gap)
            if tier and tier!=3:
                for i in range(round(span/.083)):
                    n=round(span/.083); u=(i+.5)/n
                    panel.box((u-.5)*span,-.058,z+.016,span/n-.003,.016,.041,
                              ('jade_deep','jade_carved','ochre_tessera','ochre_tessera')[(i+tier)%4])
            n=max(4,round(span/.055))
            for i in range(n):
                panel.box(span*((i+.5)/n-.5),-.060,z+h-.041,span/n-.003,.026,.033,
                          'blue_tessera' if (i+side)%5 else 'jade_carved')
            a=side*pi/2
            place(g,panel,depth*.5*sin(a),.075-depth*.5*cos(a),0,a)
        if tier:
            g.bevel_box(0,.075,z+h-.025,w+.105,d+.105,.033,'lava_dark',.009)
    # Recessed tapered furnace reveal and fire, with stairs and knapped blades.
    for s in (-1,1):
        g.front([(s*.265,.128),(s*.322,.128),(s*.18,.624),(s*.097,.624)],-.708,.31,'oven_reveal')
        for i in range(5):
            z=.14+i*.096; xx=s*(.302-.28*(z-.14))
            g.bevel_box(xx,-.705,z,.086,.113,.095,LAVA[i%4],.011)
        for j in range(3):
            obsidian_shard(g,s*(.315+.037*j),-.71+j*.043,.157+.065*j,.042,.18+j*.045,j*.9+s)
        banner(g,s*.442,-.649,.814,.18,.394)
    g.box(0,-.345,.128,.52,.085,.48,'oven_reveal')
    for j in range(13):
        x=.19*cos(j*2.4)*sqrt((j+.5)/13); y=-.537+.081*sin(j*2.4)
        g.pillar(x,y,.139,.051,.038,.045,'coalglow' if j%3 else 'firegold',8,j)
        if j%3==0:
            obsidian_shard(g,x,y,.165,.024,.072,1.2*j)
    for i in range(3):
        g.bevel_box(0,-.84+i*.062,.068,.56-i*.012,.076,.038+i*.044,'lava_lit',.009)
    sun_face(g,0,-.642,.807,.212)
    # A carved jade mask crowns the furnace. Eyes, nose, ear plugs and lip cast distinct shadows.
    g.bevel_box(0,.065,1.35,.405,.38,.277,'lava_dark')
    for s in (-1,1):
        g.bevel_box(s*.18,.055,1.35,.048,.425,.281,'sun_alloy',.009)
        g.stick((s*.133,-.137,1.456),(s*.133,-.173,1.456),.077,'jade_carved',n=12)
        g.bevel_box(s*.066,-.157,1.52,.103,.035,.042,'jade_carved',.009)
        g.bevel_box(s*.064,-.169,1.489,.054,.023,.024,'jade_deep',.006)
    g.bevel_box(0,-.159,1.451,.044,.055,.059,'jade_carved',.01)
    g.bevel_box(0,-.161,1.412,.126,.042,.028,'jade_carved',.009)
    # Low side porticos, stone worktables, hand tools and tied roof poles.
    for s in (-1,1):
        for yy in (-.53,.035,.59):
            for xx in (.61,.87):
                top=.543-(xx-.61)*.36
                g.pillar(s*xx,yy,.125,.024,.021,top-.125,'work_timber',10)
                for zz in (.16,top-.045):
                    g.pillar(s*xx,yy,zz,.029,.029,.021,'tie_wood',10)
            g.stick((s*.575,yy,.559),(s*.917,yy,.444),.043,'work_timber',n=9)
        for i in range(26):
            yy=-.58+i*.048
            g.stick((s*.574,yy,.57),(s*(.924+.008*sin(i)),yy,.459),.051,
                    'work_timber' if i%3 else 'tie_wood',n=7)
        g.bevel_box(s*.743,-.689,.128,.264,.143,.113,'lava_ash')
        g.bevel_box(s*.743,-.689,.236,.302,.168,.045,'lava_lit',.007)
        for i in range(4):
            obsidian_shard(g,s*(.646+i*.056),-.674,.281,.024,.093+.023*(i%2),i*.73)
        for i in range(6):
            yy=-.39+i*.157
            g.stick((s*.865,yy,.444),(s*.865,yy,.33),.012,'work_timber',n=7)
            g.stick((s*.865,yy,.333),(s*.862,yy,.28),.024,'water_copper',n=7)


def arch_window(g, x, y, z, r, jamb):
    crown=z+jamb
    contour=[(x-r,z),(x+r,z)]+[(x+r*cos(pi*i/10),crown+r*sin(pi*i/10)) for i in range(11)]
    g.front(contour,y,.027,'soot')
    for i in range(9):
        a=pi*(i+.035)/9; b=pi*(i+.965)/9
        g.front([(x+rr*cos(angle),crown+rr*sin(angle)) for rr,angle in
                 ((r,a),(r+.026,a),(r+.026,b),(r,b))],y-.015,.042,'arch_lime')
    for s in (-1,1):
        g.box(x+s*(r+.012),y+.002,z,.024,.04,jamb,'arch_shade')
    g.bevel_box(x,y,z-.023,r*2+.083,.075,.031,'arch_lime',.005)
    for k in (-.5,0,.5):
        g.box(x+k*r,y-.014,z,.012,.014,jamb+r*sqrt(1-k*k),'machined')
    for i in range(1,4):
        g.box(x,y-.015,z+jamb*i/3,2*r,.015,.012,'engine_iron')


def depot_body(g, x, y, width, length, z, eave, rise, doorway):
    """Front and back gables with modeled brick, standing seams and a clear-span track portal."""
    for side in range(4):
        panel=Joinery(); span,depth=(width,length) if side%2==0 else (length,width)
        opening=None
        if doorway and side==0:
            def opening(zz):
                if zz < .66: return .474
                return sqrt(max(0,.474**2-(zz-.66)**2))
        coursed(panel,-span/2,span/2,0,z,eave-z,8 if doorway else 3,.197,.081,BRICK,opening)
        if side%2 and doorway:
            for yy in (-span*.30,0,span*.30):
                arch_window(panel,yy,-.063,.652,.127,.208)
        a=side*pi/2
        place(g,panel,x+depth*.5*sin(a),y-depth*.5*cos(a),0,a)
    for s in (-1,1):
        yy=y+s*length/2
        g.front([(x-width/2,eave-.01),(x+width/2,eave-.01),(x,eave+rise)],yy-.04,.08,'depot_brick')
        g.bevel_box(x,yy,eave-.025,width+.09,.11,.064,'engine_iron',.008)
        arch_window(g,x,yy-(.073 if s<0 else -.059),eave+.042,width*.085,rise*.23)
        for sign in (-1,1):
            g.stick((x+sign*width/2,yy,eave),(x,yy,eave+rise),.055,'tie_wood')
    for s in (-1,1):
        for i in range(13):
            ya=y-length/2-.055+(length+.11)*i/13
            slope=[(x,eave+rise+.029),(x+s*(width/2+.061),eave-.007),
                   (x+s*(width/2+.061),eave-.041),(x,eave+rise-.009)]
            g.front(slope,ya,(length+.11)/13-.002,'copper_roof' if i%4 else 'copper_fold')
            g.stick((x,ya,eave+rise+.037),(x+s*(width/2+.06),ya,eave),.018,'copper_fold',n=6)
    g.stick((x,y-length/2-.064,eave+rise+.044),(x,y+length/2+.064,eave+rise+.044),.055,'copper_fold',n=10)


def wheel_on_wall(g,x,y,z,r):
    for i in range(20):
        a,b=tau*i/20,tau*(i+1)/20
        g.stick((x,y+r*cos(a),z+r*sin(a)),(x,y+r*cos(b),z+r*sin(b)),.034,'sun_alloy',n=8)
        if i%2==0:
            g.stick((x,y,z),(x,y+r*cos(a),z+r*sin(a)),.027,'sun_alloy')
    g.stick((x-.06,y,z),(x+.065,y,z),.12,'engine_iron',n=18)
    g.stick((x+.064,y,z),(x+.08,y,z),.075,'sun_edge',n=12)


def iron_rail_depot(g):
    x,y=-.40,.265; width,length=1.49,1.78
    g.bevel_box(x,y,0,1.70,1.97,.106,'arch_shade')
    depot_body(g,x,y,width,length,.10,1.255,.52,True)
    depot_body(g,x,.63,.92,.99,1.46,1.786,.31,False)
    fy=y-length/2-.072
    for i in range(15):
        a,b=pi*(i+.022)/15,pi*(i+.978)/15
        band=.138 if i==7 else .111
        g.front([(x+r*cos(ang),.66+r*sin(ang)) for r,ang in
                 ((.46,a),(.46+band,a),(.46+band,b),(.46,b))],fy-.018,.14,
                'arch_lime' if i%4 else 'arch_shade')
    for s in (-1,1):
        for j in range(4):
            g.bevel_box(x+s*.514,fy+.04,.104+j*.139,.109,.15,.136,'arch_lime',.008)
        for yy in (y-length/2,y+.02,y+length/2):
            xx=x+s*width/2
            g.bevel_box(xx,yy,.09,.115,.115,1.195,'engine_iron',.014)
            for zz in (.14,.46,.83,1.205):
                g.bevel_box(xx,yy,zz,.138,.14,.063,'engine_iron',.008)
                g.stick((xx+s*.062,yy,zz+.03),(xx+s*.079,yy,zz+.03),.03,'sun_alloy',n=8)
                g.stick((xx,yy-.062,zz+.03),(xx,yy-.079,zz+.03),.03,'sun_alloy',n=8)
    # Two functional tracks. Sectional rails sit on sleeper plates with paired spikes.
    for track in (-.204,.204):
        xx=x+track
        for i in range(15):
            yy=-1.37+i*.163
            g.bevel_box(xx,yy,.059,.34,.076,.053,'tie_wood',.007)
            for s in (-1,1):
                rail=xx+s*.111
                g.box(rail,yy,.112,.075,.064,.009,'engine_iron')
                for k in (-1,1):
                    g.pillar(rail+k*.026,yy,.12,.007,.007,.012,'machined',6)
        for s in (-1,1):
            for zz,w,h,tag in ((.12,.048,.014,'engine_iron'),(.134,.016,.027,'engine_iron'),
                               (.161,.029,.014,'machined')):
                g.box(xx+s*.111,-.224,zz,w,2.40,h,tag)
    # Open loading dock, with deck gaps and diagonal timber bracing.
    for yy in (-.784,.02,.836):
        for xx in (.48,1.238):
            g.bevel_box(xx,yy,.027,.105,.112,.359,'work_timber',.012)
        g.stick((.48,yy,.073),(1.238,yy,.343),.065,'work_timber')
        g.bevel_box(.859,yy,.292,.865,.125,.091,'tie_wood',.012)
    for i in range(18):
        g.bevel_box(.859,-.832+i*.101,.382,.91,.099,.051,'work_timber',.008)
    for i in range(4):
        g.bevel_box(1.118,-1.24+i*.098,.05,.36,.114,.076+i*.078,'work_timber',.009)
    # Cantilever goods crane. The mast, lacing, hoist axle, hook and hanging livery are readable.
    xx,yy=.548,-.592
    for sx in (-1,1):
        for sy in (-1,1):
            g.bevel_box(xx+sx*.085,yy+sy*.085,.431,.044,.044,1.157,'hoist_oxide',.008)
        for j in range(5):
            zz=.455+j*.216
            for k in (-1,1):
                g.stick((xx+sx*.083,yy+k*.083,zz),(xx+sx*.083,yy-k*.083,zz+.214),.026,'hoist_oxide')
                g.stick((xx+k*.083,yy+sx*.083,zz),(xx-k*.083,yy+sx*.083,zz+.214),.026,'hoist_oxide')
        g.bevel_box(.842,yy+sx*.085,1.493,.91,.039,.036,'hoist_oxide',.006)
        g.bevel_box(.842,yy+sx*.085,1.612,.91,.039,.046,'hoist_oxide',.006)
        for j in range(7):
            xa=.405+j*.124
            g.stick((xa,yy+sx*.085,1.508),(xa+.124,yy+sx*.085,1.628),.019,'hoist_oxide')
            g.stick((xa,yy+sx*.085,1.628),(xa+.124,yy+sx*.085,1.508),.019,'hoist_oxide')
    g.stick((xx,yy-.14,1.71),(xx,yy+.14,1.71),.185,'engine_iron',n=20)
    for i in range(13):
        g.stick((xx,yy-.115+i*.017,1.71),(xx,yy-.104+i*.017,1.71),.195,'sun_alloy',n=18)
    g.stick((1.241,yy,1.61),(1.241,yy,.983),.016,'tie_wood',n=7)
    for i in range(9):
        a,b=i*pi/7,(i+1)*pi/7
        g.stick((1.21+.032*cos(a),yy,.983-.05*sin(a)),(1.21+.032*cos(b),yy,.983-.05*sin(b)),.017,'machined',n=7)
    banner(g,.91,yy-.099,1.486,.242,.422)
    # Copper pressure vessel, insulated line and belt drive along the working elevation.
    px=.511; pz=.665
    wheel_on_wall(g,px,-.103,pz,.213)
    g.stick((px,.26,pz),(px,.89,pz),.244,'water_copper',n=24)
    for off in (.254,.29,.46,.625,.864,.892):
        g.stick((px,off,pz),(px,off+.021,pz),.26,'sun_alloy',n=24)
        for i in range(12):
            a=tau*i/12
            g.pillar(px+.132*cos(a),off+.01,pz+.123*sin(a),.009,.008,.011,'engine_iron',6)
    for off in (.335,.80):
        g.pillar(px,off,pz+.10,.031,.031,.134,'water_copper',12)
    g.stick((px,.335,pz+.235),(px,.80,pz+.235),.053,'water_copper',n=14)
