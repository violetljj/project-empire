"""Bronze Age stonework and steppe textile architecture for the eastern wonders."""
from math import cos, pi, sin, tau
from building_craft import Joinery
from royal_masonry import clipped, place, spun
from m10_ordo_craft import piping, skin

STEPPE_COLORS = {
    'or_basalt': ('70695c','granite'), 'or_slab': ('b0a18a','masonry'),
    'or_edge': ('dcc9a4','stone'), 'or_wood': ('633c24','wood'),
    'or_gold': ('dfae54','silk'), 'or_gore': ('f6cb71','silk'),
    'or_gilt': ('eab957','gilt_bronze'), 'or_braid': ('fbd084','silk'),
    'or_blue': ('294a79','silk'), 'or_deep': ('162a47','cloth'),
    'or_ivory': ('f1dfb8','fleece'), 'or_cream': ('d9c29b','cloth'),
    'or_bronze': ('b79560','bronze'), 'or_pat': ('6c6049','bronze'),
}

def ordo_deck(g):
    from mathutils import Vector
    footprint = [(-2.38,-2.64),(2.38,-2.64),(3.45,-1.64),(3.45,2.12),
                 (2.40,3.48),(-2.40,3.48),(-3.45,2.12),(-3.45,-1.64)]
    for z,h,s,mat in [(0,.09,1,'or_basalt'),(.09,.41,.985,'or_slab'),
                      (.50,.08,1,'or_edge'),(.58,.026,.985,'or_slab')]:
        g.horizontal([(x*s,y*s) for x,y in footprint],z,h,mat)
    for i,(x,y) in enumerate(footprint):
        a,b=Vector((x,y,0)),Vector((*footprint[(i+1)%8],0))
        d=b-a; length=d.length; d.normalize(); n=Vector((d.y,-d.x,0))
        for band in range(3):
            count=round(length/.47); width=length/count; h=.115
            for k in range(count):
                p=a+d*(k+.5)*width - n*.03
                g.stick(p-d*(width-.014)/2+Vector((0,0,.145+band*.123)),
                        p+d*(width-.014)/2+Vector((0,0,.145+band*.123)),h,
                        'or_slab' if (k+band)%4 else 'or_basalt',squash=.27)
        for t in (0,.5):
            p=a.lerp(b,t)
            clipped(g,p.x*.987,p.y*.987,.075,.135,.135,.446,'or_edge',.015)
            clipped(g,p.x*.987,p.y*.987,.435,.157,.157,.058,'or_gilt',.016)
    for y,dy,top,width in [(-3.46,1,.605,1.32),(3.45,-1,.605,1.15)]:
        for j in range(10):
            g.box(0,y+dy*(j+.5)*.099,0,width,.102,top*(j+1)/10,'or_edge' if j%3==0 else 'or_slab')
        for s in (-1,1):
            g.stick((s*(width/2+.041),y,.075),(s*(width/2+.041),y+dy*.985,top+.07),.115,'or_edge')
            if dy>0:
                # Continuous wheel tracks flanking the central processional stair.
                track=Joinery()
                track.front([(0,0),(.99,0),(.99,top+.035),(0,.035)],-.145,.29,'or_slab')
                place(g,track,s*(width/2+.25),y,0,pi/2)

def ordo_tent(g,x,y,z,r,royal):
    bays=12 if royal else 9
    wall=r*(.64 if royal else .72); roof=r*(.69 if royal else .62)
    eave=z+wall; wall_r=.955*r
    def point(a,rad,h): return (x+rad*cos(a),y+rad*sin(a),h)
    for k in range(bays):
        mid=-pi/2+k*tau/bays; span=pi/bays
        def wallpt(u,v,offset=0):
            a=mid+span*u
            return point(a,wall_r+r*(.012*cos(pi*u*2)*sin(v*pi))+offset,z+v*wall)
        if k or not royal:
            skin(g,[[wallpt(-1+i/8,j/6) for i in range(17)] for j in range(7)],
                 'or_blue' if royal else 'or_ivory')
            if royal:
                for s in (-1,1):
                    # Appliqué ram horns with raised, tapering spiral borders on each felt panel.
                    path=[]
                    for i in range(35):
                        t=i/34; a=1.08*pi+t*1.72*pi; d=(1-.78*t)
                        path.append(wallpt(s*(.40+.55*d*cos(a)),.50+.27*d*sin(a),.025))
                    piping(g,path,.022,'or_braid',7)
                for v in (.13,.86):
                    piping(g,[wallpt(-1+i/16,v+.033*cos(i*pi/4),.019) for i in range(33)],.011,'or_gilt',5)
            else:
                for s in (-1,1):
                    piping(g,[wallpt(s*(-1+i*.25),.08+.82*i/8,.008) for i in range(9)],.008,'or_wood',5)
        g.stick(wallpt(-1,0,.012),wallpt(-1,1,.012),r*.035,'or_wood',n=8)
        for v in (.05,.96):
            piping(g,[wallpt(-1+i/8,v,.015) for i in range(17)],r*.018,'or_gilt' if royal else 'or_wood',6)
    gores=40 if royal else 14; levels=13 if royal else 6; across=9 if royal else 4
    def canopy(k,u,t):
        a=-pi/2+tau*(k+u)/gores; puff=sin(pi*u)**2*sin(pi*t)
        rad=r*(1-.84*t+.008*puff)
        return point(a,rad,eave+roof*(.67*t+.33*t*t+.012*puff))
    for k in range(gores):
        skin(g,[[canopy(k,i/across,j/levels) for i in range(across+1)] for j in range(levels+1)],
             ('or_gold' if k%3==0 else 'or_gore') if royal else ('or_ivory' if k%3 else 'or_cream'))
        piping(g,[canopy(k,0,j/levels) for j in range(levels+1)],.016 if royal else .009,
               'or_gilt' if royal else 'or_wood',6)
        if royal:
            for i in range(3):
                a=-pi/2+tau*(k+(i+.5)/3)/gores
                g.stick(point(a,r,eave+.015),point(a,r*1.006,eave-.08-.026*cos(pi*i)),.046,'or_gilt',.021,n=6)
    spun(g,x,y,[(eave+roof-.015,.168*r),(eave+roof+.035,.163*r),
                (eave+roof+.09,.119*r),(eave+roof+.12,.071*r)],24,
         ['or_gilt','or_gold' if royal else 'or_wood','or_gilt'])
    return eave+roof+.12

def ordo_curtain(g,cy):
    for s in (-1,1):
        def cloth(u,v):
            # Velvet drawn back through a tie below mid-height, then fanned onto the threshold.
            gather=sin(v*pi)**.8
            span=.16+.35*(v**2)+.055*(1-v)**7
            return (s*(.51-span*u+.035*gather),cy-1.87-.042*cos(tau*u*3)-.036*gather,.608+1.25*v)
        skin(g,[[cloth(i/20,j/14) for i in range(21)] for j in range(15)],'team',s>0)
        piping(g,[cloth(1,j/16) for j in range(17)],.016,'or_gilt',6)
        piping(g,[cloth(i/16,.26+.025*sin(i*pi/16)) for i in range(17)],.020,'or_gilt',6)
        g.pillar(s*.55,cy-1.85,.603,.046,.046,1.30,'or_wood',12)
        for h in (.63,1.78): g.pillar(s*.55,cy-1.85,h,.069,.069,.07,'or_gilt',12)
    g.box(0,cy-1.35,.605,.99,.07,1.23,'or_deep')
    for i in range(5):
        g.box(0,cy-1.61+i*.14,.607,.96,.139,.013,'or_wood')
    g.box(0,cy-1.83,1.835,1.23,.13,.092,'or_gilt')

def ordo_bronze_horse():
    from gen_mounted_elites import PaintedMount
    from m9_cavalry_helpers import warhorse
    horse=PaintedMount('Ordo bronze master'); horse.bone('Root',(0,0,0))
    warhorse(horse,'scout_cavalry')
    out=Joinery(); out.verts.extend(horse.vertices); out.faces.extend(horse.faces)
    out.materials.extend('or_gilt' if t in ('gilt','bridle_tan') else 'or_bronze' if
                         t in ('sienna_coat','blaze_white') else 'or_pat' for t in horse.face_materials)
    return out


def ordo_standard(g,x,y,h):
    base=.605
    g.pillar(x,y,base,.045,.025,h-base,'or_wood',10)
    spun(g,x,y,[(h-.12,.095),(h-.06,.128),(h,.094),(h+.07,.035),(h+.145,.006)],16,
         ['or_gilt','or_gold','or_gilt','or_gilt'])
    for k in range(12):
        a=tau*k/12; loops=[]; length=.47+.12*cos(k*2.17)
        for j,(rr,width) in enumerate(((.063,.033),(.077,.050),(.081,.053),(.086,.040),(.07,.016),(.08,.002))):
            t=j/5; cx=x+rr*cos(a)+.040*t*t; cy=y+rr*sin(a)
            loops.append([(cx+width*cos(tau*i/5),cy+width*sin(tau*i/5),h-.085-length*t) for i in range(5)])
        g.rings(loops,'or_ivory' if k%3 else 'or_cream')


def steppe(g):
    cy=.32; ordo_deck(g)
    crown=ordo_tent(g,0,cy,.605,1.98,True); ordo_curtain(g,cy)
    horse=ordo_bronze_horse()
    for s in (-1,1):
        clipped(g,s*1.22,-1.99,.604,.67,.85,.14,'or_basalt')
        clipped(g,s*1.22,-1.99,.744,.66,.84,.06,'or_edge')
        place(g,horse,s*1.22,-1.99,.804,s*.91)
        x=s*.78;y=-2.09
        spun(g,x,y,[(.604,.15),(.655,.14),(.73,.071),(.78,.086),(.83,.17),(.92,.19),
                    (.946,.20),(.953,.171)],24,['or_pat','or_bronze','or_gilt','or_bronze','or_bronze','or_gilt','or_pat'])
        for j in range(5):
            a=j*tau/5
            g.stick((x+.060*cos(a),y+.060*sin(a),.926),(x+.081*cos(a+.36),y+.081*sin(a+.36),1.02+.042*(j%2)),
                    .075,'amber',.006,n=6)
    g.wind_regions=[(0,cy-1.86,.55,.605,1.86)]
    for x in (-2.56,2.56):
        for y in (-1.33,1.72):
            tip=ordo_tent(g,x,y,.605,.68,False)
            g.pillar(x,y,tip,.018,.013,.39,'or_gilt',8)
            skin(g,[[(x+.017+.23*i/12,y+.025*sin(i*pi/6),tip+.24+.018*sin(i*pi/6)+j*.13)
                     for i in range(13)] for j in (0,1)],'team')
            g.wind_regions.append((x+.14,y,.16,tip+.20,tip+.40))
            g.box(x,y-.65,.654,.22,.037,.36,'or_blue')
    for j in range(9):
        a=pi*(.03+.94*j/8)
        ordo_standard(g,2.75*cos(a),cy+2.37*sin(a),2.90+.98*sin(a))
    spun(g,0,cy,[(crown-.03,.18),(crown+.025,.196),(crown+.100,.167),(crown+.127,.12)],24,
         ['or_gilt','or_gold','or_gilt'])
    crest=Joinery(); crest.verts.extend(p*.36 for p in horse.verts); crest.faces.extend(horse.faces)
    crest.materials.extend(['or_gilt']*len(horse.faces)); place(g,crest,0,cy,crown+.126,pi/2)
    # Pierced crescent above the animal totem; broad enough to read against the sky.
    cz=crown+.70
    outer=[(.325*cos(pi+t*pi/32),cz+.265*sin(pi+t*pi/32)) for t in range(33)]
    inner=[(.325*cos(pi+t*pi/32),cz+.153*sin(pi+t*pi/32)) for t in range(32,-1,-1)]
    g.front(outer+inner[1:-1],cy-.034,.068,'or_gilt')


# The serpent carvings share the city's lapidary vocabulary with its castle-age court.
from gen_m10_sun_court import disk, face_block, frieze, leaf, serpent

MESO_COLORS = {
    'coping': ('e6c99e', 'stone'), 'ivory': ('f1dcb0', 'stone'),
    'serpent': ('c3af83', 'stone'), 'grout': ('967f67', 'masonry'),
    'tufa': ('bdab88', 'masonry'), 'tufalight': ('d8c4a0', 'masonry'),
    'tufacool': ('acaa92', 'masonry'), 'tufadark': ('aa936f', 'masonry'),
    'jade': ('237775', 'glazed_tile'), 'lightfeather': ('67c4aa', 'silk'),
    'greenfeather': ('21857d', 'silk'), 'night': ('272634', 'obsidian'),
    'cochineal': ('ba5342', 'porphyry'), 'madder': ('913d39', 'porphyry'),
    'shadowgold': ('9c652e', 'gilt_bronze'), 'leaf': ('dfa33d', 'gilt_bronze'),
    'honey': ('ffe3a2', 'gilt_bronze'), 'malachite': ('369487', 'porphyry'),
    'muraljade': ('6cb2a2', 'glazed_tile'), 'jadepale': ('a2dbbf', 'stone'),
}


def solar_tiers(g):
    # Four independent battered corners leave actual wells for the four flights.
    # Their top landings meet a continuous square inner sanctuary.
    clipped(g, 0, 0, 0, 6.97, 6.97, .105, 'tufadark', .19)
    clipped(g, 0, 0, .10, 6.86, 6.86, .063, 'coping', .14)
    z0, rise = .157, .310
    clipped(g, 0, 0, z0, 2.93, 2.93, 9*rise, 'tufa', .08)
    for k in range(9):
        z, r, gap = z0+k*rise, 3.24-k*.208, .662
        face = Joinery()
        width = r-gap
        for s in (-1,1):
            for q in (-1,1):
                center = (r+gap)/2
                clipped(g, s*center, q*center, z, width, width, rise, 'grout', .031)
        for s in (-1,1):
            n = max(3, round(width/.31))
            # Each course staggers the dressed faces. The cap projects over a
            # painted talud-tablero frieze of alternating step frets and jade lozenges.
            for row in range(2):
                for j in range(n):
                    edges = [gap+width*(a + (.18 if row and 0<a<n else 0))/n for a in (j,j+1)]
                    a,b = edges
                    tone = ('tufa','tufalight','tufa','tufacool','tufadark')[(2*row+j+2*k)%5]
                    face_block(face, s*(a+b)/2, -r-.013, z+.003+row*.086,
                               b-a-.005, .083, .095, tone)
            span=s*(gap+width/2)
            face.box(span,-r-.007,z+.172,width,.042,.117,'jade' if k%3!=1 else 'madder')
            face.box(span,-r-.022,z+.173,width,.021,.017,'leaf' if k%3==2 else 'cochineal')
            for j in range(n):
                u=s*(gap+width*(j+.5)/n)
                if (j+k)%2:
                    frieze(face,u,-r-.033,z+.233,.107,'honey')
                else:
                    face.front([(u-.066,z+.226),(u,z+.270),(u+.066,z+.226),(u,z+.194)],
                               -r-.036,.012,'muraljade')
                    face.front([(u-.026,z+.226),(u,z+.245),(u+.026,z+.226),(u,z+.210)],
                               -r-.040,.006,'night')
                face_block(face,u,-r-.037,z+.278,width/n-.005,.032,.08,'coping',.073)
                face.box(u,-r+.067,z+.290,width/n-.006,.20,.024,'tufalight')
        for side in range(4):
            place(g,face,0,0,0,side*pi/2)
    return z0+9*rise


def solar_flight(g, summit):
    front, rear, base = -3.42, -1.45, .163
    run, h = rear-front, summit-base
    steps = 36
    for j in range(steps):
        z = base+h*j/steps
        y = front+run*j/steps
        # Closed tread and riser, supported by continuous sloping cheek walls.
        cuts=[-.546,-.23+.058*(j%3),.13+.063*((j+1)%3),.546]
        for i,(a,b) in enumerate(zip(cuts,cuts[1:])):
            g.bevel_box((a+b)/2,y+run/(2*steps),z-.067,b-a-.004,run/steps+.004,.067+h/steps,
                        ('coping','tufalight','ivory','coping')[(i+j)%4],.004)
    for s in (-1,1):
        x = .605*s
        loops=[]
        for t in (0,1):
            y,z=front+run*t,base+h*t
            loops.append([(x-.086,y,.16),(x+.086,y,.16),(x+.086,y,z+.111),
                          (x+.061,y,z+.145),(x-.061,y,z+.145),(x-.086,y,z+.111)])
        g.rings(loops,'coping')
        for j in range(4,24):
            lo,hi=(j+.03)/24,(j+.95)/24
            path=[(x,front+t*run-.009,base+t*h+.152) for t in (lo,hi)]
            g.stick(*path,.066,'malachite' if j%3 else 'leaf',squash=.42)
        head=Joinery()
        serpent(head,0,s)
        for v in head.verts:
            v.x*=1.64
            v.y=front+.015+(v.y+1.90)*1.48
            v.z=.163+(v.z-.103)*1.52
        cheek=s*.88
        clipped(g,cheek,-3.22,.16,.61,.61,.19,'coping')
        place(g,head,cheek,-.054,.185)
        for j in range(7):
            a=.12+j*.208
            tip=(cheek+s*(.15+.52*sin(a)),-3.03+.08*sin(a),.62+.79*cos(a))
            leaf(g,(cheek+s*.11,-3.08,.56),tip,(s*cos(a),.08,-sin(a)),.093,
                 ('malachite','lightfeather','cochineal')[j%3],'honey')


def solar_house(g,x,z,pigment):
    house=Joinery()
    for base,w,d,h,tint in [(0,.94,1.15,.11,'coping'),(.10,.88,1.09,.10,'night')]:
        clipped(house,0,0,base,w,d,h,tint,.037)
    house.box(0,.30,.20,.77,.39,.56,pigment)
    house.box(0,.092,.21,.56,.035,.52,'night')
    for s in (-1,1):
        house.box(s*.34,-.02,.20,.115,.61,.56,pigment)
        for b,w,h,tag in [(.20,.19,.09,'leaf'),(.29,.135,.38,pigment),(.67,.18,.08,'honey')]:
            clipped(house,s*.31,-.37,b,w,w,h,tag,.018)
    for b,w,d,h,tag in [(.74,.88,1.04,.065,'coping'),(.805,.95,1.11,.065,'jade'),
                         (.87,.88,1.05,.122,pigment),(.992,1,1.14,.066,'coping')]:
        clipped(house,0,0,b,w,d,h,tag,.030)
    for j in range(5):
        u=(j-2)*.161
        frieze(house,u,-.529,.929,.135,'honey')
        disk(house,u,.516,.938,.048,.018,'jade',8)
    clipped(house,0,0,1.056,.92,1.055,.023,'madder',.027)
    for j in range(11):
        for s in (-1,1):
            clipped(house,(j-5)*.083,s*.512,1.077,.065,.04,.032,'leaf',.008)
    for s in (-1,1):
        medallion=Joinery()
        medallion.box(0,0,.34,.30,.03,.28,'shadowgold')
        frieze(medallion,0,-.022,.49,.25,'honey')
        place(house,medallion,s*.401,.22,0,s*pi/2)
    place(g,house,x,.10,z)


def solar_calendar(g,z):
    """Two embossed faces share a cast rim. Alternating flutes catch the grazing light."""
    center_y=.71
    for s in (-1,1):
        face=Joinery()
        for y,r,depth,tag in [(0,.81,.077,'shadowgold'),(-.020,.799,.024,'honey'),
                              (-.034,.770,.020,'leaf'),(-.047,.733,.017,'shadowgold'),
                              (-.060,.711,.021,'leaf')]:
            disk(face,0,y,0,r,depth,tag,72)
        for j in range(24):
            a=j*tau/24
            def polar(r,da,depth):
                return (r*cos(a+da),depth,r*sin(a+da))
            points=[polar(.33,-.095,-.059),polar(.700,0,-.063),polar(.33,.095,-.059),
                    polar(.39,0,-.119),polar(.37,0,-.051)]
            face.solid(points,[(0,1,3),(1,2,3),(2,0,3),(0,4,1),(1,4,2),(2,4,0)],
                       ['honey','leaf','shadowgold','leaf','shadowgold','shadowgold'])
            disk(face,.778*cos(a),-.040,.778*sin(a),.012,.018,'honey',8)
        for y,r,tag in [(-.086,.378,'shadowgold'),(-.106,.360,'honey'),(-.126,.334,'leaf'),
                        (-.140,.289,'shadowgold'),(-.152,.269,'leaf')]:
            disk(face,0,y,0,r,.025,tag,48)
        for j in range(16):
            a=j*tau/16
            disk(face,.311*cos(a),-.138,.311*sin(a),.019,.013,'honey',8)
        for sign in (-1,1):
            eye=sign*.115
            face.stick((sign*.046,-.170,.102),(sign*.191,-.170,.125),.043,'honey',n=6)
            for width,height,depth,color in [(.070,.041,-.177,'shadowgold'),(.045,.021,-.181,'honey')]:
                face.front([(eye-width,.060),(eye-width*.48,.060+height),(eye+width*.45,.060+height),
                            (eye+width,.060),(eye+width*.41,.060-height),(eye-width*.38,.060-height)],depth,.016,color)
            disk(face,eye,-.190,.064,.016,.015,'night',10)
            disk(face,sign*.211,-.170,-.045,.045,.015,'shadowgold',16)
            disk(face,sign*.212,-.185,-.045,.029,.021,'honey',12)
        face.solid([(-.058,-.158,-.03),(.052,-.158,-.03),(0,-.162,.116),(0,-.238,-.04)],
                   [(0,1,2),(0,3,1),(0,2,3),(1,3,2)],['leaf','shadowgold','honey','leaf'])
        face.front([(-.122,-.105),(-.082,-.078),(.077,-.078),(.122,-.105),(.084,-.160),(-.076,-.16)],-.177,.014,'honey')
        face.front([(-.091,-.108),(-.063,-.096),(.061,-.096),(.092,-.108),(.065,-.137),(-.058,-.137)],-.186,.012,'shadowgold')
        place(g,face,0,center_y+.077*s,z,0 if s<0 else pi)


def solar_brazier(g,x,y,z):
    spun(g,x,y,[(z,.14),(z+.06,.16),(z+.094,.084),(z+.166,.095),(z+.22,.225),
                (z+.272,.24),(z+.294,.204)],16,['night','leaf','shadowgold','leaf','night','honey'])
    for j in range(7):
        a=j*tau/7
        r=.07 if j else 0
        height=.30 if not j else .20+.048*cos(a)
        loops=[]
        for t,rad in [(0,.068),(.25,.082),(.63,.046),(1,.002)]:
            loops.append([(x+r*cos(a)+t*t*.051+rad*cos(i*tau/7),
                           y+r*sin(a)+.025*t*t+rad*sin(i*tau/7),z+.288+t*height) for i in range(7)])
        g.rings(loops,'amber')


def meso(g):
    summit=solar_tiers(g)
    flight=Joinery()
    solar_flight(flight,summit)
    for i in range(4):
        place(g,flight,0,0,0,pi*i/2)
    clipped(g,0,0,summit,2.94,2.94,.073,'coping',.075)
    z=summit+.073
    for j in range(10):
        for i in range(10):
            g.bevel_box((i-4.5)*.282,(j-4.5)*.282,z,.277,.277,.018,
                        ('tufa','tufalight','coping')[(i*5+j*7)%3],.004)
    z+=.018
    solar_house(g,-.68,z,'cochineal')
    solar_house(g,.68,z,'madder')
    clipped(g,0,.71,z,.70,.50,.18,'shadowgold',.055)
    clipped(g,0,.71,z+.17,.52,.31,1.10,'leaf',.048)
    solar_calendar(g,z+1.36)
    g.wind_regions=[]
    for s in (-1,1):
        for q in (-1,1):
            solar_brazier(g,s*1.16,q*1.115,z)
            x,y=s*1.27,q*.55
            g.pillar(x,y,z,.024,.016,.95,'shadowgold',8)
            for j in range(7):
                a=(j-3)*.23
                tip=(x+.35*sin(a),y+q*.032,z+.94+(.37+.12*cos(a))*cos(a))
                leaf(g,(x,y,z+.92),tip,(1,0,0),.042,
                     'team' if j in (1,3,5) else 'greenfeather','lightfeather')
            for offset in (-.05,.05):
                leaf(g,(x+offset,y,z+.92),(x+offset*1.6,y+q*.044,z+.57),
                     (1,0,0),.030,'cochineal','leaf')
            disk(g,x,y-.025,z+.93,.078,.046,'honey',16)
            g.wind_regions.append((x,y,.32,z+.94,z+1.43))


def _weave_idle(model, names):
    import bpy
    import bmesh
    bpy.context.view_layer.objects.active = model
    model.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_mode(type='FACE')
    bpy.ops.mesh.select_all(action='DESELECT')
    bm = bmesh.from_edit_mesh(model.data)
    weights = bm.verts.layers.deform.active
    anchor = model.vertex_groups['Warp anchors'].index
    team = model.data.materials.find('MAT_TEAM_COLOR')
    for face in bm.faces:
        if face.material_index == team and all(anchor in v[weights] for v in face.verts):
            face.select_set(True)
    bmesh.update_edit_mesh(model.data)
    bpy.ops.mesh.separate(type='SELECTED')
    bpy.ops.object.mode_set(mode='OBJECT')
    cloth = next(obj for obj in bpy.context.selected_objects if obj != model)
    cloth.name = 'Windborne silk'
    model.vertex_groups.clear()
    arm = bpy.data.armatures.new('Loom')
    rig = bpy.data.objects.new('Processional breeze', arm)
    bpy.context.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    for name in ['Warp anchors', *names]:
        bone = arm.edit_bones.new(name)
        bone.head, bone.tail = (0,0,0), (0,0,.25)
        if name != 'Warp anchors':
            bone.parent = arm.edit_bones['Warp anchors']
    bpy.ops.object.mode_set(mode='OBJECT')
    cloth.parent = rig
    cloth.modifiers.new('Textile wind', 'ARMATURE').object = rig
    for i, name in enumerate(names):
        bone = rig.pose.bones[name]
        for frame in range(1, 98, 12):
            t, phase = (frame-1)*tau/96, i*1.74
            bone.location = (.027*(sin(t+phase)-sin(phase)), .005*sin(2*t), .022*sin(t))
            bone.keyframe_insert(data_path='location', frame=frame)
    rig.animation_data.action.name = 'idle'
    bpy.context.scene.frame_end = 97
    bpy.context.scene.frame_set(1)


def marble_spouts(g,top,r):
    from gen_m10_eastern_courts import guardian
    dragon=Joinery()
    guardian(dragon,0,0,0,1)
    dragon.materials=['lotus' if k=='gilt' else 'shadowstone' for k in dragon.materials]
    for i in range(16):
        a=(i+.5)*tau/16
        place(g,dragon,r*cos(a),r*sin(a),top-.17,a)
