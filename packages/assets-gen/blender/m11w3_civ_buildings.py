"""Eight M11-W3 civic landmarks. Geometry stays in a single painted mesh per building."""

from math import cos, pi, sin, tau
from mathutils import Vector
from building_craft import Joinery, barrel, pennant, shield
from civ6_details import face
from gen_courts import bulb, grid_face, silk, tile_base, tube
from gen_guilds import wheel
from gen_guilds import awning
from gen_m10_domed_courts import PAINT as COURT_PAINT, arch
from gen_m9d_civ_towns import horsehair_standard, woven_runner
from gen_steppe import DYES as FELT, wool_tent
from gen_wave5_highlands import fire
from m10_ordo_craft import wolf_standard
from m9c_eco_helpers import verge
from royal_masonry import battlement, clipped, crest_banner, opening, place, spun


PAINT = {k: COURT_PAINT[k] for k in
         ('jasper', 'lime', 'tufa', 'goldleaf', 'chalkband', 'lapis', 'redbrick', 'russet')}
PAINT.update({k: (v, 'fleece' if k in ('felt', 'fleck', 'wool', 'seam') else
                       'wood' if k == 'mahogany' else 'cloth') for k, v in FELT.items()})
PAINT.update({
    'gilt': ('dbab48', 'gold'), 'oldgold': ('ae793d', 'bronze'),
    'gold': ('ebba53', 'gold'), 'lacquer': ('a64232', 'wood'),
    'celadon': ('487977', 'shingle'), 'deepjade': ('254e52', 'shingle'),
    'jadeglint': ('609493', 'shingle'), 'plum': ('6f3852', 'cloth'),
    'glaze': ('297f9c', 'marble'), 'enamel': ('216789', 'marble'),
    'ocean': ('224968', 'marble'), 'basalt': ('44454a', 'granite'),
    'flame': ('ff9835', 'firegold'), 'coal': ('462b29', 'stone'),
    'obsidian': ('343844', 'marble'), 'knapped': ('535867', 'marble'),
    'jade': ('388576', 'marble'), 'turquo': ('67b8aa', 'marble'),
    'forgebrick': ('9e5040', 'masonry'), 'riveted': ('404a51', 'armour'),
    'verdigris': ('658a83', 'bronze'), 'copperpipe': ('c78152', 'bronze'),
    'ash': ('777569', 'granite'), 'marble': ('b6aa90', 'marble'),
    'cedar': ('835838', 'wood'), 'rune': ('cd9e78', 'stone'),
})


def steps(g, x, front, z, width, tread, height, count, tag):
    for k in range(count):
        g.box(x, front+(k+.5)*tread, z, width, tread+.002, (k+1)*height, tag)


def diamond(g, x, y, z, w, h, tag):
    face(g, [(x-w,y,z), (x,y,z+h), (x+w,y,z), (x,y,z-h)], tag, (0,-1,0))


def draped_pole(g, x, y, top, w, h):
    spun(g,x,y,[(.085,.075),(.14,.075),(.17,.049),(top-.09,.024),(top,.040),
               (top+.12,.003)],8,['stone','oldgold','wood','gilt','gilt'])
    crest_banner(g,x,y-.02,top-.10,w,h)


def arc_wall(g, x, y, z, radius, jamb, rise, band, depth, yaw=0):
    portal=Joinery()
    arch(portal,0,0,0,radius,jamb,rise,band,depth,horseshoe=True)
    place(g,portal,x,y,z,yaw)


def story_base(g,x,y,z,w,d,h,wall,belt):
    clipped(g,x,y,z,w,d,h,wall)
    clipped(g,x,y,z+h-.062,w+.045,d+.045,.082,belt,.037)


def khan_ger_fort(g):
    g.pillar(0,0,0,1.39,1.43,.081,'soil',36)
    g.pillar(0,0,.08,1.43,1.38,.084,'mossstone',36)
    for n in range(34):
        a=tau*(n+.5)/34
        if cos(a)>.92:
            continue
        x,y=1.34*sin(a),-1.34*cos(a)
        spun(g,x,y,[(.142,.069),(.24,.073),(.47,.059),(.54,.053),(.60,.005)],
             6,['stone','cedar','team','sap'],a)
        if n%5==0:
            part=Joinery()
            crest_banner(part,0,0,.45,.40,.20)
            place(g,part,x,y,0,a)
    for x,y,r,royal in ((0,.26,.94,True),(-.925,-.25,.349,False),(.925,-.25,.349,False)):
        part=Joinery()
        if royal:
            wool_tent(part,0,0,r,True)
        else:
            spun(part,0,0,[(.094,r),(.161,r),(.32,r*.96),(.37,r*.98),(.39,r),
                 (.43,r*.90),(.52,r*.60),(.58,r*.23),(.60,r*.20),(.61,r*.12)],
                 16,['felt','wool','team','gilt','felt','felt','wool','oldgold','dark'])
            for j in range(8):
                a=j*pi/4
                tube(part,[(f*r*cos(a),f*r*sin(a),h) for f,h in
                     ((.985,.39),(.905,.434),(.605,.524),(.226,.584))],.009,'mahogany',4)
            part.box(0,-r+.014,.094,.151,.038,.211,'mahogany')
            silk(part,0,-r-.012,.35,.174,.089)
        place(g,part,x,y,.066)
    cy=.26
    spun(g,0,cy,[(1.18,.64),(1.30,.53),(1.35,.52),(1.40,.41),(1.50,.28),
                 (1.55,.29),(1.64,.10),(1.69,.043)],28,
         ['oldgold','gilt','bronze','gilt','gilt','oldgold','gilt'])
    for s in (-1,1):
        horsehair_standard(g,s*.76,-.90,.16,1.52 if s<0 else 1.62)
    awning(g,0,-.75,.75,.54,.76,.20,6,('team','team','gilt'))
    steps(g,0,-1.39,.015,.65,.091,.039,4,'oak')
    woven_runner(g,.50,-1.37,-.99,.060,.188,4)


def madrasa_dome(g):
    tile_base(g,3,'tufa','ashlar')
    story_base(g,0,.43,.092,1.98,1.62,1.04,'tufa','lime')
    story_base(g,0,.55,1.13,1.63,1.36,.255,'lime','goldleaf')
    spun(g,0,.51,[(1.37,.73),(1.50,.73),(1.55,.76),(1.65,.73)],24,
         ['lapis','goldleaf','enamel'])
    bulb(g,0,.51,1.63,.81,.89)
    # A large recessed iwan stands proud of the hall, framing a shaded triple arcade.
    portal=Joinery()
    arc_wall(portal,0,-.028,.092,.46,.71,.49,.092,.31)
    for s in (-1,1):
        portal.box(s*.592,.13,.092,.18,.32,1.39,'lapis')
        for j in range(6):
            diamond(portal,s*.591,-.037,.22+j*.218,.064,.079,'gilt' if j%2 else 'glaze')
    portal.box(0,.12,1.41,1.39,.36,.145,'enamel')
    for j in range(10):
        diamond(portal,(j-4.5)*.13,-.064,1.482,.05,.046,'goldleaf')
    place(g,portal,0,-.58)
    for k in (-1,0,1):
        arc_wall(g,k*.29,-.419,.092,.108,.32,.14,.036,.06)
    for s in (-1,1):
        colonnade=Joinery()
        for k in (-1,0,1):
            arc_wall(colonnade,k*.37,0,.09,.141,.40,.17,.042,.105)
        story_base(colonnade,0,.11,.70,1.20,.36,.090,'lime','goldleaf')
        awning(colonnade,0,-.06,1.12,.37,.79,.08,5,('team','lapis'))
        place(g,colonnade,s*1.135,-.60,0,-s*pi/2)
        x,y=s*1.14,-1.04
        spun(g,x,y,[(.09,.215),(.23,.224),(.27,.19),(.94,.179),(.99,.206),
                    (1.06,.187),(1.13,.127),(1.80,.109),(1.85,.155),(1.94,.160),
                    (1.98,.107),(2.14,.102),(2.18,.136)],12,
             ['tufa','lime','tufa','goldleaf','lime','tufa','lime','goldleaf','tufa','goldleaf','lapis','lime'])
        bulb(g,x,y,2.17,.134,.17,False)
        silk(g,x,y-.193,.89,.287,.58)
    spun(g,0,-.93,[(.092,.27),(.134,.29),(.176,.27),(.18,.225)],10,['lime','goldleaf','lime'])
    g.pillar(0,-.93,.180,.217,.211,.006,'glaze',10)
    spun(g,0,-.93,[(.182,.062),(.23,.059),(.27,.025),(.31,.091)],10,['lime','goldleaf','lime'])


def runestone_circle(g):
    g.pillar(0,0,0,.89,.945,.046,'soil',19)
    g.pillar(0,0,.044,.945,.87,.062,'lichen',19)
    heights=(.82,1.10,1.38,1.68,1.33,1.09,.84)
    for k,h in enumerate(heights):
        a=pi+(k-3)*.71
        x,y=.72*sin(a),-.72*cos(a)
        slab=Joinery()
        w=.19 if k==3 else .12+.017*(k%3)
        d=.10+.015*(k%2)
        outline=[(-w,0),(w*.88,0),(w,.27*h),(.83*w,.76*h),(.64*w,.95*h),
                 (-.05*w,h),(-.69*w,.94*h),(-w,.63*h)]
        layers=[[(u*scale+(z/h)*.031,v,z*.97+lift) for u,z in outline]
                for scale,v,lift in ((.91,-d,0),(1,-d*.42,.018),(.88,d,.035))]
        slab.rings(layers,['basalt']+['ash','stone','mossstone','slate']*4+['slate'])
        # Twin serpents braid across the incised face; the ogival border follows its broken crown.
        for sign in (-1,1):
            path=[(sign*w*.64*sin(t*tau*1.48),-d-.008,.155+h*.74*t) for t in (j/12 for j in range(13))]
            tube(slab,path,.016 if k==3 else .010,'rune' if sign==1 else 'dark',4)
        tube(slab,[(u*.77,-d-.004,z*.76+.12) for u,z in outline[2:]],.013,'mossstone',4)
        yaw=.41*sin(a)
        place(g,slab,x,y,.104,yaw)
        for j in (-1,1):
            g.pillar(x+j*w*.72,y-.053,.10,.075,.048,.073,'mossstone',5,j+k)
    spun(g,0,-.035,[(.106,.40),(.16,.40),(.19,.35),(.265,.34)],14,['stone','mossstone','stone'])
    fire(g,0,-.035,.263,.259,True)
    for s in (-1,1):
        wolf_standard(g,s*.56,-.46,1.27,s)
    for j in range(3):
        clipped(g,.012*cos(j),-.82+j*.129,.099,.32+j*.048,.119,.034,'stone',.032)


def banded_tower(g,x,y,z,r,h):
    spun(g,x,y,[(z,r*1.08),(z+h*.23,r),(z+h*.27,r*.93),(z+h*.93,r*.91),
                (z+h*.98,r*1.04),(z+h*1.02,r*1.04)],12,
         ['ash','ashlar','russet','chalkband','creamstone'],pi/12)
    for f in (.35,.53,.71,.86):
        g.pillar(x,y,z+h*f,r*.942,r*.927,h*.052,'chalkband',12,pi/12)
    for j in range(8):
        t=tau*j/8
        g.pillar(x+.87*r*cos(t),y+.87*r*sin(t),z+h*1.015,.075,.067,.116,'lightstone',5,t)


def theodosian_bastion(g):
    tile_base(g,3,'ashlar','mortar')
    for level,(z,w,d,h,cy) in enumerate(((.09,2.40,2.20,1.34,.03),(1.41,1.79,1.62,.83,.20),
                                         (2.24,1.30,1.19,.55,.26))):
        story_base(g,0,cy,z,w,d,h,'russet','chalkband')
        for band in range(3 if level==0 else 2):
            zz=z+.18+band*h*.29
            clipped(g,0,cy,zz,w+.025,d+.025,.064,'chalkband',.032)
        if level==0:
            clipped(g,0,cy,z,w+.10,d+.10,.41,'ash',.095)
        for s in (-1,1):
            battlement(g,0,cy+s*d*.49,z+h,w,.12,8-level*2)
            battlement(g,s*w*.49,cy,z+h,d-.12,.12,7-level,'y')
    for s in (-1,1):
        for y in (-.97,.98):
            banded_tower(g,s*1.03,y,.09,.32,1.41)
        silk(g,s*1.03,-1.277,1.41,.30,.67)
        banded_tower(g,s*.74,-.47,1.44,.173,.95)
        for x in (-.45,0,.45):
            g.box(x,.20+s*.822,1.53,.252,.036,.47,'dusk')
            opening(g,x,.20+s*.822-.049,1.54,.106,.27,.16,.045,.05)
    fy=-1.293
    g.front([(-.36,.09),(.36,.09),(.36,.50),(.28,.66),(0,.76),(-.28,.66),(-.36,.50)],
            fy+.062,.08,'dark')
    opening(g,0,fy,.09,.37,.45,.28,.092,.16,True)
    for k in range(7):
        g.box((k-3)*.097,fy+.045,.10,.085,.035,.55-.021*abs(k-3),'oak')
    crest_banner(g,0,fy-.007,1.59,.46,.58)
    cy=.26
    spun(g,0,cy,[(2.77,.61),(2.83,.66),(3.19,.62),(3.24,.66)],16,['creamstone','russet','chalkband'])
    for j in range(8):
        a=tau*j/8
        part=Joinery()
        part.box(0,0,0,.214,.033,.259,'dusk')
        opening(part,0,-.04,0,.097,.150,.095,.040,.055)
        place(g,part,.613*cos(a),cy+.613*sin(a),2.86,a+pi/2)
    prof=[(3.235+.40*sin(j*pi/12),max(.017,.67*cos(j*pi/12))) for j in range(7)]
    spun(g,0,cy,prof,24,['slateblue']*6)
    for j in range(8):
        a=tau*j/8
        tube(g,[(r*cos(a),cy+r*sin(a),z+.01) for z,r in prof],.014,'gilt',5)
    spun(g,0,cy,[(3.62,.048),(3.70,.063),(3.72,.030),(3.92,.016)],8,['gilt','oldgold','gilt'])
    g.stick((-.079,cy,3.847),(.079,cy,3.847),.035,'gilt',n=6)


def iron_rail_depot(g):
    tile_base(g,3,'path','ash')
    x,y=-.46,.10
    story_base(g,x,y,.09,1.56,2.13,1.14,'forgebrick','riveted')
    clipped(g,x,y,.09,1.58,2.15,.21,'ash')
    for ey in (-.972,1.17):
        g.front([(x-.78,1.21),(x+.78,1.21),(x,1.70)],ey,.032,'forgebrick')
    for s in (-1,1):
        a=x+s*.83
        g.front([(x,1.76),(a,1.257),(a,1.207),(x,1.704)],-1.05,2.31,'riveted')
        for j in range(9):
            yy=-1.04+j*.284
            g.stick((a,yy,1.269),(x,yy,1.765),.022,'metal')
        g.stick((a,-1.068,1.232),(x,-1.068,1.73),.067,'oak')
        for xx in (x-.72,x+.72):
            g.box(xx,.098+s*1.084,.275,.076,.067,.95,'wood')
            for zz in (.43,.87,1.14):
                g.stick((xx,.10+s*1.11,zz),(xx,.10+s*1.131,zz),.027,'metal',n=6)
    for z,w,h,mat in ((.10,.72,.78,'dark'),(.90,.56,.23,'glasshoney')):
        g.box(x,-.997,z,w,.05,h,mat)
        opening(g,x,-1.058,z,w*.5,h*.66,h*.34,.061,.082)
        for xx in (-.2,0,.2):
            g.box(x+xx,-1.022,z+.005,.019,.035,h-.02,'iron')
    silk(g,x-.57,-1.04,1.15,.24,.60)
    silk(g,x+.57,-1.04,1.15,.24,.60)
    for xx in (x+.807,x-.807):
        for yy in (-.53,.12,.78):
            panel=Joinery()
            panel.box(0,0,.45,.33,.038,.45,'glasshoney')
            opening(panel,0,-.026,.45,.159,.27,.18,.051,.05)
            for k in (-.084,.084): panel.box(k,-.025,.45,.021,.021,.376,'iron')
            place(g,panel,xx,yy,0,pi/2 if xx>0 else -pi/2)
    awning(g,.875,-.31,.93,1.18,1.02,.14,6,('team','team','riveted'))
    for yy in (-.99,-.51,-.03,.45,.93):
        g.box(.86,yy,.091,.65,.12,.055,'oak')
    for xx in (.65,1.07): g.box(xx,-.05,.139,.042,2.55,.072,'riveted')
    for xx in (.65,1.07):
        for yy in (-.82,-.48): wheel(g,xx,yy,.319,.113,n=8)
    g.box(.86,-.65,.337,.46,.54,.060,'iron')
    g.rings([[(.86+i*w,-.65+j*d,z) for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))]
             for w,d,z in ((.203,.255,.39),(.266,.306,.68))],'oak')
    for i in range(9):
        g.pillar(.86+.135*sin(i*2),-.65+.19*cos(i*2.4),.665,.10,.04,.065+.05*sin(i)**2,'coal',6,i)
    cx,cy=.55,.71
    spun(g,cx,cy,[(.09,.22),(.35,.23),(.43,.18),(1.22,.167),(1.26,.19),
                  (1.31,.164),(2.04,.139),(2.08,.157),(2.12,.135),(2.37,.134),(2.40,.16),
                  (2.48,.16),(2.49,.11)],16,['ash','iron','riveted','iron','metal','riveted',
                                               'iron','metal','riveted','iron','riveted','iron'])
    for dx,yy in ((0,.26),(.27,.57)):
        tube(g,[(.34,yy,.56+dx),(.52,yy,.56+dx),(.57,yy,.62+dx),(.57,yy,1.43+dx),
                (.53,yy,1.51+dx),(.36,yy,1.51+dx),(.27,yy,1.44+dx)],.062,'copperpipe',8)
        for zz in (.83+dx,1.31+dx): g.pillar(.57,yy,zz,.076,.076,.05,'iron',10)
    spun(g,.69,.14,[(.09,.172),(.18,.199),(.70,.20),(.74,.206),(.78,.202),(1.02,.184),
                    (1.10,.129),(1.15,.054),(1.21,.042)],14,
         ['ash','copperpipe','iron','gilt','copperpipe','copperpipe','oldgold','iron'])
    barrel(g,-1.19,-1.08,.09,.102,.25)


def pagoda_roof(g,z,r,neck,rise):
    """Eight tiled hips. A hanging mid-eave and lifted corner run into a concave pitch."""
    for j in range(8):
        a=pi/8+j*pi/4
        def p(u,t,lift=0):
            v=Vector((cos(a)*(1-u)+cos(a+pi/4)*u,sin(a)*(1-u)+sin(a+pi/4)*u))
            span=r*(1-t)+neck*t
            curl=abs(2*u-1)**2.8 * r*.17*(1-t)**2.7
            return (*tuple(v*span),z+rise*t**1.72+curl+lift)
        underside=[p(u/4,t/4,-.052) for t in range(5) for u in range(5)]
        quads=[(i,i+1,i+6,i+5) for i in range(20) if i%5!=4]
        grid_face(g,underside,quads,'lacquer',Vector((0,0,-1)))
        for k in range(5):
            us=(k/5,(k+.5)/5,(k+1)/5)
            fascia=[p(u,0,offset) for offset in (-.052,.017) for u in us]
            grid_face(g,fascia,[(0,1,4,3),(1,2,5,4)],'oldgold',Vector((cos(a),sin(a),0)))
            for row in range(3):
                t=row/3
                pts=[p(u,h,.017+(.012 if i==1 else 0)+(.012 if h==t else 0))
                     for h in (t,t+1/3) for i,u in enumerate(us)]
                grid_face(g,pts,[(0,1,4,3),(1,2,5,4)],
                          ('celadon','deepjade','celadon','jadeglint')[(k+row//2+j)%4],
                          Vector((0,0,1)))
        ridge=[p(0,i/6,.036) for i in range(7)]
        tube(g,ridge,.021,'gilt',6)
        lip=p(0,0,.03)
        tube(g,[lip,(lip[0]*1.038,lip[1]*1.038,lip[2]+.031),
                (lip[0]*1.055,lip[1]*1.055,lip[2]+.08)],.017,'oldgold',5)


def pagoda_beacon(g):
    phase=pi/8
    spun(g,0,0,[(0,.89),(.12,.90),(.135,.873),(.29,.847),(.32,.86)],8,
         ['ash','mortar','ashlar','creamstone'],phase)
    steps(g,0,-.952,0,.38,.078,.061,5,'lightstone')
    for level,(floor,eave,rad,r,neck,rise) in enumerate(((.32,1.24,.665,1.01,.43,.47),
                     (1.67,2.28,.475,.82,.33,.40),(2.65,3.19,.36,.67,.07,.45))):
        spun(g,0,0,[(floor-.032,rad+.045),(floor+.04,rad+.05),(floor+.073,rad)],8,
             ['lacquer','gilt'],phase)
        for j in range(8):
            a=phase+j*pi/4
            x,y=rad*cos(a),rad*sin(a)
            spun(g,x,y,[(floor+.012,.064),(floor+.09,.064),(eave-.13,.046),(eave-.07,.067),
                        (eave,.078)],8,['brass','lacquer','oldgold','lacquer'])
            mid=a+pi/8
            part=Joinery()
            w=2*rad*sin(pi/8)
            if level<2:
                part.box(0,0,0,w-.07,.043,eave-floor-.06,'dusk' if j==5 and level==0 else 'plaster')
                if (j%2==0)==(level==0):
                    silk(part,0,-.046,eave-floor-.10,w*.65,(eave-floor)*.68)
            else:
                part.box(0,0,.065,w,.035,.038,'lacquer')
            for t in (-1,1):
                part.stick((t*(w*.46-.065),0,eave-floor-.145),(t*w*.48,-.047,eave-floor-.03),
                           .059,'oldgold')
            place(g,part,rad*cos(pi/8)*cos(mid),rad*cos(pi/8)*sin(mid),floor,mid+pi/2)
        if level==2: fire(g,0,0,floor+.046,.122)
        pagoda_roof(g,eave,r,neck,rise)
    spun(g,0,0,[(3.61,.105),(3.65,.135),(3.68,.082),(3.72,.11),(3.77,.114),
                (3.81,.062),(3.85,.077),(3.88,.042),(3.978,.004)],14,
         ['oldgold','gilt','bronze','gilt','bronze','gilt','oldgold','gilt'])


def jousting_arena(g):
    from gen_wave4_civic import canopy
    tile_base(g,3,'path','ashlar')
    for s in (-1,1):
        g.box(0,s*1.31,.09,2.63,.075,.072,'stone')
        for axis in (0,1):
            for k in range(7):
                u=(k-3)*.43
                x,y=(u,s*1.30) if axis==0 else (s*1.30,u)
                spun(g,x,y,[(.092,.040),(.30,.040),(.34,.057),(.39,.048),(.427,.010)],6,
                     ['oak','oldgold','oak','sap'])
                if k==6: continue
                end=(x+.43,y) if axis==0 else (x,y+.43)
                g.stick((x,y,.31),(*end,.31),.038,'oak')
                rail=Joinery()
                for i in range(4):
                    a,b=i/4,(i+1)/4
                    top=lambda t: .30-.058*sin(pi*t)
                    rail.front([(.43*a,top(a)),(.43*b,top(b)),(.43*b,top(b)-.037),
                                (.43*a,top(a)-.037)],-.018,.014,'team')
                place(g,rail,x,y,0,axis*pi/2)
    for j in range(3):
        clipped(g,0,.64+j*.12,.092,1.89,.88-j*.22,.19+j*.14,'oak')
    canopy(g,0,.84,1.14,1.99,.94,.39,['team','team','team','lapis','team','team','team'])
    for x in (-.88,0,.88): pennant(g,x,.84,1.35,.30,.176)
    for x in (-.78,-.42,.42,.78):
        g.stick((x,.22,.30),(x,.22,.57),.037,'oldgold')
        shield(g,x,.19,.30,.136,.21)
    for s in (-1,1):
        draped_pole(g,s*1.21,.33,1.80,.331,.62)
        for k in range(4):
            x=s*(1.17-.034*k)
            g.stick((x,-.61+.065*k,.12),(x-.08*s,-.58+.065*k,1.00-.075*k),.025,
                    'oxblood' if k%2 else 'lapis',.008,n=6)
    steps(g,0,.065,.092,.32,.065,.077,6,'sap')
    g.stick((-1.01,-.51,.31),(1.01,-.51,.31),.065,'oak')
    for k in range(-2,3):
        x=k*.47
        g.pillar(x,-.51,.092,.031,.026,.25,'wood',6)
        shield(g,x,-.54,.163,.118,.117)


def obsidian_forge(g):
    from gen_m10_sun_court import batter, leaf
    tile_base(g,2,'basalt','knapped')
    for i in range(3):
        z=.09+i*.22
        width=1.69-i*.32
        batter(g,0,.055,z,width,width*.83,.195,.068,'obsidian' if i%2==0 else 'knapped')
        clipped(g,0,.055,z+.16,width-.045,width*.83-.045,.078,'oldgold')
        for s in (-1,1):
            for j in range(5-i):
                x=(j-(4-i)/2)*width/(6-i)
                g.box(x,.055+s*(width*.415-.018),z+.075,width/(8-i),.044,.073,'knapped')
        for side in range(4):
            frieze=Joinery()
            span=width*.70 if side%2 else width*.88
            for j in range(5-i):
                u=(j-(4-i)/2)*span/(5-i)
                fret=[(u+x*.080,-.005,z+.175+h*.043) for x,h in
                      ((-1,0),(-1,1),(1,1),(1,0),(-.15,0),(-.15,.59),(.44,.59))]
                tube(frieze,fret,.008,'gilt',4)
            a=side*pi*.5
            depth=width*(.50 if side%2 else .415)-.024
            place(g,frieze,depth*sin(a),.055-depth*cos(a),0,a)
    steps(g,0,-.914,.086,.42,.083,.089,7,'knapped')
    for s in (-1,1):
        g.stick((s*.231,-.895,.125),(s*.231,-.32,.733),.068,'gilt')
        silk(g,s*.57,-.503,.54,.235,.33)
    fire(g,0,-.098,.736,.207)
    # The furnace hood is the serpent's open upper jaw. Its crown of folded quills fans radially.
    for s in (-1,1):
        clipped(g,s*.22,.23,.742,.14,.24,.32,'obsidian')
    clipped(g,0,.153,1.033,.64,.48,.225,'obsidian')
    clipped(g,0,-.060,1.07,.51,.36,.142,'oldgold')
    for s in (-1,1):
        g.pillar(s*.18,-.20,.963,.004,.043,.116,'ivory',6)
        diamond(g,s*.189,-.242,1.153,.036,.026,'obsidian')
        g.front([(s*.098,1.177),(s*.125,1.247),(s*.287,1.256),(s*.305,1.199),
                 (s*.196,1.174)],-.093,.099,'knapped')
    for j in range(11):
        a=(j-5)*.213
        end=(.69*sin(a),.23+.034*cos(3*a),1.17+.62*cos(a))
        leaf(g,(.225*sin(a),.225,1.177),end,(cos(a),0,-sin(a)),.072,
             ('jade','turquo','team')[j%3],'gilt' if j%4==1 else 'jade')
    for s in (-1,1):
        x=s*.67
        draped_pole(g,x,.12,1.07,.20,.31)
        for j in (-1,0,1):
            leaf(g,(x,.12,1.08),(x+.07*j,.13,1.30-.035*abs(j)),(1,0,0),.029,'jade','turquo')


BUILDERS = {builder.__name__: builder for builder in (
    jousting_arena, khan_ger_fort, pagoda_beacon, madrasa_dome, runestone_circle,
    theodosian_bastion, obsidian_forge, iron_rail_depot)}
