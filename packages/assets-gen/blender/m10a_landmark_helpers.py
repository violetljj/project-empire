"""Architecture for the Castle Age and the imperial military landmark."""

from math import cos, pi, sin, sqrt, tau
from mathutils import Vector
from building_craft import Joinery
from royal_masonry import clipped, place, spun


# Castle Age

from building_craft import doorway
from gen_guilds import panel
from gen_m9c_eco_tech_buildings import street_arch
from landmark6_carving import cloth, hoop, stairs
from m9c_eco_helpers import _belfry, _civic_cross, _civic_stone, _civic_window
from royal_masonry import opening

CASTLE_COLORS={'lapis':('405976','shingle'),'roofsun':('536e88','shingle'),
               'roofshadow':('34465b','shingle'),'plaza':('cbb89c','stone'),'goldthread':('ffd27a','cloth')}


def nave(g,x,y,eave,w,d,rise):
    """Curved slate courses with broken bond and an individually capped ridge."""
    g.front([(x-w/2,eave-.095),(x+w/2,eave-.095),(x,eave+rise-.018)],y-d/2,d,'honeyash')
    for s in (-1,1):
        def point(t,u,lift):
            return (x+s*(w*.5+.035)*t,y+u*(d+.092)/2,eave+rise*(1-t)+lift)
        plane=[point(0,-1,0),point(0,1,0),point(1,1,0),point(1,-1,0)]
        g.solid(plane+[(a,b,c-.046) for a,b,c in plane],[(0,1,2,3),(0,4,5,1),(1,5,6,2),(2,6,7,3),(3,7,4,0)],'roofshadow')
        for i in range(5):
            cuts=[-1]+[-1+2*(k+.5*(i%2))/13 for k in range(14) if 0<k+.5*(i%2)<13]+[1]
            for j,(a,b) in enumerate(zip(cuts,cuts[1:])):
                t=(i+1)/5
                pts=[point(i/5,a,.009),point(i/5,b,.009),point(t,b,.024),
                     point(t+.012,(a+b)/2,.026),point(t,a,.024)]
                panel(g,pts,(s,0,1),('lapis','lapis','roofsun','lapis','roofshadow')[(j*3+i)%5])
        for u in (-1,1):
            g.stick(point(0,u,.015),point(1,u,.015),.045,'giltshade',n=4)
    g.stick((x,y-d/2-.048,eave+rise+.02),(x,y+d/2+.048,eave+rise+.02),.034,'gilt',n=6)


def rose_light(g,x,y,z,r):
    """Two concentric trefoils around a golden sun; lead cames separate the glass."""
    pts=lambda a,k:(x+r*k*cos(a),y,z+r*k*sin(a))
    g.stick((x,y+.017,z),(x,y+.042,z),r*2.10,'dusk',n=28)
    for j in range(14):
        a=j*tau/14
        p=lambda u,v:pts(a+v*tau/14,u)
        panel(g,[p(.19,0),p(.34,-.37),p(.59,-.28),p(.69,0),p(.52,.29),p(.34,.37)],
              (0,-1,0),'glasshoney' if j%3==0 else 'glassruby')
        panel(g,[p(.61,.36),p(.76,.05),p(.93,.08),p(.966,.42),p(.86,.73)],
              (0,-1,0),'glassblue' if j%2 else 'glasshoney')
        panel(g,[p(.25,.45),p(.53,.33),p(.65,.59),p(.46,.68)],
              (0,-1,0),'glasshoney' if j%2 else 'glassruby')
    panel(g,[pts(tau*j/20,.174) for j in range(20)],(0,-1,0),'firegold')
    for scale,wire,mat in ((.195,.011,'brass'),(.69,.009,'brass'),(1,.021,'gilt'),(1.10,.027,'suncut')):
        hoop(g,(x,y-.008,z),(1,0,0),(0,0,1),r*scale,wire,mat,28)


def radiant_abbey(g):
    g.box(0,.012,.078,1.233,2.19,1.505,'honeyash')
    for level in (1.233,1.553):
        g.box(0,.012,level,1.27,2.221,.036,'carved')
    nave(g,0,.012,1.588,1.236,2.197,.578)
    fy=-1.095
    for s in (-1,1):
        tx=s*.805
        _civic_stone(g,tx,-.915,.083,.401,.566,1.655)
        for z,sz in ((.247,.47),(.907,.435),(1.685,.474)):
            clipped(g,tx,-.915,z,sz,.603,.050,'suncut',.018)
        for a in (-1,1):
            g.box(tx+a*.179,-1.181,.086,.060,.086,1.61,'carved')
        _civic_window(g,tx,-1.206,1.039,.153,.457,0,('glasshoney','glassruby'))
        _belfry(g,tx,-.918,1.733,.447,.455,.674,True)
        for a in (-1,1):
            for b in (-1,1):
                g.pillar(tx+a*.216,-.918+b*.216,2.112,.049,.036,.132,'suncut',4,pi/4)
                g.pillar(tx+a*.216,-.918+b*.216,2.244,.050,.003,.204,'carved',4,pi/4)
        cloth(g,tx,-1.231,.23,.251,.72)
        _civic_window(g,tx+s*.206,-.914,.947,.186,.527,s*pi/2,('glasshoney',))
        wing=Joinery()
        for k in range(4):
            street_arch(wing,(k-1.5)*.463,0,.13,.463,.098,.633,.165,.223,.948,
                        ('honeyash','suncut','ashlar'))
        place(g,wing,s*.991,.171,yaw=s*pi/2)
        g.box(s*.808,.171,.078,.429,1.868,.096,'creamstone')
        pts=[(s*u,v,w) for u,v,w in ((.623,-.755,1.233),(.994,-.755,.953),(.994,1.105,.953),(.623,1.105,1.233))]
        panel(g,pts,(s,0,1),'lapis')
        for k in range(5):
            yy=-.753+.463*k
            clipped(g,s*1.033,yy,.079,.169,.139,.269,'coldash',.016)
            g.box(s*1.031,yy,.297,.132,.107,.706,'carved')
            g.pillar(s*1.034,yy,.981,.092,.008,.237,'suncut',4,pi/4)
            rib=[(.604,1.50),(.623,1.574),(1.052,1.103),(1.052,1.015),(.956,1.128),
                 (.848,1.263),(.722,1.402),(.652,1.441)]
            g.front([(s*u,v) for u,v in rib],yy-.037,.074,'suncut')
            if k<4:
                _civic_window(g,s*.617,yy+.22,.309,.240,.472,s*pi/2,('glassruby','glasshoney'))
                _civic_window(g,s*.617,yy+.22,1.265,.211,.263,s*pi/2,('glasshoney','glassblue'))
    doorway(g,0,fy-.012,.197,.455,.698)
    for j in range(3):
        opening(g,0,fy-.045-.032*j,.194,.247+.044*j,.396,.35+.048*j,.043,.052,True)
    stairs(g,0,-1.356,.073,.868,4,.053,.034)
    rose_light(g,0,fy-.074,1.465,.362)
    for s in (-1,1):
        g.stick((s*.587,fy-.042,1.611),(0,fy-.043,2.193),.052,'suncut')
    _civic_cross(g,0,fy,2.168,.171)
    # A short polygonal chevet leaves windows and sloping leadwork visible from behind.
    apse=[(-.49,.891),(.49,.891),(.49,1.112),(.271,1.330),(-.271,1.330),(-.49,1.112)]
    g.horizontal(apse,.079,1.146,'honeyash')
    for j in range(1,5):
        a,b=apse[j],apse[(j+1)%len(apse)]
        panel(g,[(*a,1.225),(*b,1.225),(0,.928,1.649)],(0,0,1),'lapis' if j%2 else 'roofsun')
        if j>1:
            phi=(pi*.75,pi,-pi*.75)[j-2]
            _civic_window(g,(a[0]+b[0])/2,(a[1]+b[1])/2,.348,.184,.654,phi,('glassruby','glasshoney'))
    _civic_cross(g,0,1.118,2.159,.127)


def lion_device(g,x,y,z,w,h,floor=False):
    """Embroidered rampant lion: mane, muzzle, raised forepaws, two feet and a curled tail."""
    shapes=[[(.02,.72),(-.07,.81),(-.18,.82),(-.21,.88),(-.27,.84),(-.25,.78),(-.37,.73),(-.36,.68),(-.24,.67),(-.29,.61),(-.18,.63),(-.21,.54),(-.11,.57),(-.08,.46),(.06,.35),(.18,.37),(.13,.51),(.05,.61)],
            [(-.11,.62),(-.24,.59),(-.31,.76),(-.38,.78),(-.42,.73),(-.36,.68),(-.32,.53),(-.14,.51)],
            [(-.08,.54),(-.21,.46),(-.37,.49),(-.41,.55),(-.43,.48),(-.38,.43),(-.18,.40),(.02,.46)],
            [(.08,.43),(-.01,.35),(-.13,.30),(-.17,.19),(-.28,.17),(-.25,.12),(-.10,.14),(-.08,.24),(.08,.28),(.16,.38)],
            [(.16,.41),(.24,.34),(.20,.22),(.28,.11),(.16,.10),(.12,.13),(.12,.19),(.12,.29),(.04,.35)],
            [(.10,.45),(.25,.48),(.30,.57),(.27,.68),(.31,.79),(.38,.83),(.37,.90),(.29,.87),(.24,.80),(.23,.68),(.26,.56),(.23,.51),(.10,.49)]]
    for poly in shapes:
        verts=[(x+u*w,y+(v-.5)*h,z) if floor else (x+u*w,y,z+(v-.5)*h) for u,v in poly]
        panel(g,verts,(0,0,1) if floor else (0,-1,0),'goldthread')


def academy_banner(g,x,y,z,w,h):
    cloth(g,x,y,z,w,h,False)
    lion_device(g,x,y-.060,z+h*.52,w*.86,h*.83)


def blue_pavilion(g,x,y,z,w,d,rise):
    for k in range(4):
        a,b=k/4,(k+1)/4
        lo=[(x+u*w*(1-a),y+v*d*(1-a),z+rise*a) for u,v in ((-.5,-.5),(.5,-.5),(.5,.5),(-.5,.5))]
        hi=[(x+u*w*(1-b),y+v*d*(1-b),z+rise*b+.008) for u,v in ((-.5,-.5),(.5,-.5),(.5,.5),(-.5,.5))]
        for j in range(4):
            use=[lo[j],lo[(j+1)%4],hi[(j+1)%4]]+([hi[j]] if k<3 else [])
            panel(g,use,(0,0,1),('lapis','roofsun','lapis','roofshadow')[(j+k//3)%4])
    for u,v in ((-.5,-.5),(.5,-.5),(.5,.5),(-.5,.5)):
        g.stick((x+u*w,y+v*d,z),(x,y,z+rise+.025),.019,'giltshade',.009)
    g.pillar(x,y,z+rise,.033,.006,.10,'gilt',7)


def drill_court(g):
    from gen_royal import square_flag
    from royal_masonry import battlement
    # The raised earthwork is battered from all sides. Blocks follow the sloping apron.
    base=((-1.29,-1.075),(1.29,-1.075),(1.29,1.205),(-1.29,1.205))
    g.rings([[(x,y,.071) for x,y in base],[(x*.916,y*.939,.456) for x,y in base]],'coldash')
    for face in range(4):
        a,b=base[face],base[(face+1)%4]
        def apron(u,t):
            return ((a[0]*(1-u)+b[0]*u)*(1.002-.084*t),(a[1]*(1-u)+b[1]*u)*(1.002-.061*t),.074+.382*t)
        for k in range(3):
            edges=[0]+[(j+.5*(k%2))/10 for j in range(11) if 0<j+.5*(k%2)<10]+[1]
            for j,(u,v) in enumerate(zip(edges,edges[1:])):
                p=[apron(u+.002,k/3+.01),apron(v-.002,k/3+.01),apron(v-.002,(k+1)/3-.01),apron(u+.002,(k+1)/3-.01)]
                panel(g,p,((0,-1,0),(1,0,0),(0,1,0),(-1,0,0))[face],
                      ('coldash','stone','mossstone','ashlar')[(k*3+j)%4])
    clipped(g,0,.060,.445,2.44,2.165,.061,'creamstone',.069)
    g.box(0,-.228,.505,1.527,1.477,.015,'plaza')
    for j in range(6):
        for k in range(7):
            x=(k-3)*.218; y=-.84+j*.244
            panel(g,[(x+u,y+v,.521) for u,v in ((-.107,-.120),(.107,-.120),(.107,.120),(-.107,.120))],
                  (0,0,1),('plaza','creamstone','ashlar')[(j+2*k)%3])
    g.box(0,-.266,.523,.424,.446,.009,'gilt')
    g.box(0,-.266,.532,.385,.409,.005,'team')
    lion_device(g,0,-.266,.539,.35,.406,True)
    stairs(g,0,-1.365,.073,1.146,8,.050,.056)
    for s in (-1,1):
        tx,ty=s*.916,-.735
        _civic_stone(g,tx,ty,.497,.531,.548,.713)
        g.box(tx,ty,1.197,.605,.622,.065,'suncut')
        blue_pavilion(g,tx,ty,1.254,.583,.600,.315)
        academy_banner(g,tx,ty-.286,.562,.291,.558)
        street_arch(g,s*.628,-.990,.502,.277,.143,.774,.092,.116,.980,
                    ('honeyash','suncut','ashlar'))
        g.box(s*.628,-.916,.976,.299,.171,.040,'carved')
        for u in (-.085,.085):
            g.box(s*.628+u,-.916,1.011,.056,.130,.075,'suncut')
        _civic_window(g,tx+s*.27,ty,.720,.147,.294,s*pi/2)
        # A vaulted gallery frames each long edge of the open parade court.
        colonnade=Joinery()
        for j in range(4):
            street_arch(colonnade,(j-1.5)*.412,0,.51,.412,.106,.826,.137,.151,1.067,
                        ('honeyash','suncut','ashlar'))
        place(g,colonnade,s*.688,.183,yaw=-s*pi/2)
        _civic_stone(g,s*1.128,.185,.494,.121,1.665,.514)
        g.box(s*.913,.185,1.019,.553,1.704,.056,'creamstone')
        nave(g,s*.914,.185,1.085,.492,1.636,.233)
        for j in range(4):
            _civic_window(g,s*1.191,-.429+j*.411,.653,.109,.226,s*pi/2)
        for k in range(2):
            street_arch(g,s*(.493+.335*k),.703,.515,.332,.131,.905,.115,.14,1.118,
                        ('honeyash','suncut','ashlar'))
        g.box(s*.722,.922,1.103,.835,.470,.056,'suncut')
        for yy in (.733,1.098):
            for xx in (.405,.730,1.04):
                g.stick((s*xx,yy,1.153),(s*xx,yy,1.417),.044,'wood')
        roof=Joinery()
        nave(roof,0,0,1.416,.471,.756,.201)
        place(g,roof,s*.724,.921,yaw=pi/2)
        g.box(s*.925,-.989,.476,.597,.116,.179,'ashlar')
        battlement(g,s*.935,-.989,.649,.565,.116,4)
    _civic_stone(g,0,.767,.51,.635,.613,1.464)
    for z,w in ((.535,.690),(1.063,.667),(1.905,.702),(1.994,.768)):
        g.box(0,.767,z,w,w*.98,.063,'suncut')
    doorway(g,0,.450,.523,.208,.376)
    academy_banner(g,0,.439,1.135,.361,.692)
    for s in (-1,1):
        for z in (1.148,1.586):
            _civic_window(g,s*.320,.766,z,.124,.248,s*pi/2)
        _civic_window(g,s*.144,1.082,1.339,.104,.308,pi)
    for x in (-.28,-.14,0,.14,.28):
        g.box(x,.402,2.052,.069,.105,.079,'carved')
        g.box(x,1.122,2.052,.069,.105,.079,'carved')
    blue_pavilion(g,0,.767,2.058,.681,.689,.484)
    square_flag(g,0,.767,2.531,.215,.316)


def castle(g,route):
    if route=='eco':
        radiant_abbey(g)
    else:
        drill_court(g)


# End Castle Age


# Imperial command

COMMAND_COLORS={'kiln':('a45b47','masonry'),'kilnshade':('8e493a','masonry'),
                'kilnlit':('bc7158','masonry'),'gunmetal':('ba9358','bronze'),
                'blackbronze':('635336','bronze'),'paving76':('aca18a','stone'),
                'smokeash':('6d6e6d','masonry'),'ordslate':('49576a','shingle'),
                'ordslate_lit':('546174','shingle'),'ordslate_shade':('414d60','shingle')}


def revetment(g, plan, center, height, quay=False):
    """Sloping red brick escarp with a dark stone toe, pale cordon and corner dressings."""
    from gen_guilds import panel
    origin=Vector((*center,0))
    feet=[Vector((*p,0)) for p in plan]
    def level(p,z,k):
        q=origin+(p-origin)*k
        return (q.x,q.y,z)
    courses=[(.074,1),(.210,.975),(.233,.956),(height-.078,.83 if not quay else .95),
             (height-.048,.86 if not quay else .97),(height,.86 if not quay else .97)]
    masonry=['mortar','smokeash','ashlar','kilnshade','creamstone','ashlar']
    g.rings([[level(p,z,k) for p in feet] for z,k in courses],
            [masonry[0]]+[mat for mat in masonry[1:] for _ in plan]+['paving76'])
    for i,l in enumerate(feet):
        r=feet[(i+1)%len(feet)]
        # The outward normal comes from the face midpoint for either winding of the bastion.
        tangent=(r-l).normalized()
        normal=Vector((tangent.y,-tangent.x,0))
        if normal.dot((l+r)/2-origin)<0: normal.negate()
        def brick(t,v):
            a=l.lerp(r,t)+normal*.006
            return level(a,.233+v*(height-.311),.956+v*(courses[3][1]-.956))
        columns=max(2,round((r-l).length/.195))
        for row in range(3):
            cuts=[0]+[(j+.5*(row%2))/columns for j in range(columns+1) if 0<j+.5*(row%2)<columns]+[1]
            for j,(a,b) in enumerate(zip(cuts,cuts[1:])):
                low,high=row/3+.019,(row+1)/3-.018
                points=[brick(a+.004,low),brick(b-.004,low),brick(b-.004,high),brick(a+.004,high)]
                mat=('kiln','kilnlit','kilnshade','kiln')[(i+2*row+j*7)%4]
                panel(g,points,normal,mat)
        for a,b in ((0,.042),(.958,1)):
            panel(g,[brick(a,0),brick(b,0),brick(b,1),brick(a,1)],normal,'shell')


def bronze_roundel(g,x,y,heading):
    """The four bastion ornaments share a taper, gilded bands and a shadow in the flared lip."""
    p=Joinery()
    p.box(0,.005,.570,.240,.325,.066,'oak')
    for side in (-1,1):
        p.front([(-.135,.624),(.14,.624),(.123,.708),(.057,.767),(-.071,.749)],
                side*.088-.020,.040,'gunmetal')
    def ring(y,r):
        return [(1.12*r*cos(a),y*1.39,.784-.24*y+1.12*r*sin(a)) for a in [i*tau/12 for i in range(12)]]
    rings=[(.137,.049),(.105,.076),(.047,.081),(.036,.092),(.014,.092),
           (.007,.072),(-.164,.056),(-.190,.075),(-.226,.080),(-.233,.055),(-.208,.046)]
    tones=['blackbronze','gunmetal','gilt','gunmetal','gilt','gunmetal','gunmetal','gilt','giltlit','blackbronze']
    p.rings([ring(y,r) for y,r in rings],[tones[0]]+[t for t in tones for _ in range(12)]+['dusk'])
    place(g,p,x,y,yaw=heading)


def arsenal_window(g,x,y,z,w,h,yaw=0):
    """Arched warm panes, radial fanlight and wide iron transom, visible at game scale."""
    from gen_guilds import panel
    p=Joinery()
    def arch(w,z0,top):
        spring=top-w/2
        return [(-w/2,z0),(w/2,z0)]+[(w/2*cos(i*pi/8),spring+w/2*sin(i*pi/8)) for i in range(9)]
    for width,bottom,top,offset,tag in ((w,z,z+h,0,'shell'),(w*.77,z+.026,z+h-.037,-.012,'dusk'),
                                        (w*.66,z+.047,z+h-.052,-.021,'amber')):
        panel(p,[(u,offset,v) for u,v in arch(width,bottom,top)],(0,-1,0),tag)
    ys=-.030
    spring=z+h-.052-w*.33
    for u in (-.104*w,.104*w):
        p.box(u,ys,z+.045,.012,.012,spring-z-.044,'iron')
    for v in (z+h*.34,spring):
        p.box(0,ys,v,w*.66,.014,.017,'iron')
    for a in (pi*.25,pi*.5,pi*.75):
        p.stick((0,ys,spring),(w*.32*cos(a),ys,spring+w*.32*sin(a)),.010,'iron')
    p.box(0,-.015,z-.016,w+.054,.058,.038,'shell')
    place(g,p,x,y,yaw=yaw)


def imperial_command(g):
    from building_craft import doorway, shield
    from royal_masonry import battlement, crest_banner, opening, roof_panels
    from gen_m9c_eco_tech_buildings import painted_courses
    revetment(g,[(-1.43,-1.23),(1.43,-1.23),(1.43,1.24),(-1.43,1.24)],(0,0),.575,True)
    for sx in (-1,1):
        for sy in (-1,1):
            plan=[(sx*x,sy*y) for x,y in ((.92,.94),(1.50,.91),(1.80,1.22),(1.81,1.74),
                                          (1.66,1.82),(1.22,1.78),(.91,1.49))]
            center=(1.36*sx,1.35*sy)
            revetment(g,plan,center,.578)
            bronze_roundel(g,*center,sx*(3 if sy>0 else 1)*pi/4)
            for j in (1,2,3,4):
                a,b=plan[j],plan[j+1]
                aa,bb=[(center[0]+(pt[0]-center[0])*.81,center[1]+(pt[1]-center[1])*.81,.604) for pt in (a,b)]
                g.stick(aa,bb,.053,'shell')
        crest_banner(g,sx*.72,-1.184,.555,.235,.324)
    for i in range(9):
        g.box(0,-1.740+i*.077,.073,.728,.083,(i+1)*.056,'suncut' if i%3 else 'ashlar')
    for s in (-1,1):
        g.stick((s*.395,-1.77,.175),(s*.395,-1.09,.684),.072,'creamstone')
        for i in range(3):
            y=-1.71+i*.303
            clipped(g,s*.395,y,.076,.102,.100,.104+.231*i,'ashlar',.014)
    # A projecting portal and corner turrets divide the long brick wings.
    g.box(0,.145,.569,2.28,1.60,.777,'kiln')
    for z,w,d,h,tag in ((.567,2.35,1.66,.089,'ashlar'),(.753,2.31,1.633,.039,'shell'),
                         (1.304,2.34,1.657,.048,'creamstone'),(1.354,2.38,1.68,.044,'suncut')):
        g.box(0,.145,z,w,d,h,tag)
    roof_start=len(g.materials)
    roof_panels(g,0,.145,1.393,2.45,1.76,.509,'slate')
    roof_tints={'slateblue':'ordslate','lead':'ordslate_shade','shale':'ordslate_lit'}
    for i in range(roof_start,len(g.materials)):
        g.materials[i]=roof_tints.get(g.materials[i],g.materials[i])
    for yaw,w,xy in ((0,2.27,(0,-.656)),(pi,2.27,(0,.946)),(pi/2,1.59,(1.142,.145)),(-pi/2,1.59,(-1.142,.145))):
        wall=Joinery()
        painted_courses(wall,0,-.002,.669,w,.626,('kiln','kilnlit','kilnshade','kiln'),6)
        count=4 if w>2 else 3
        for i in range(count):
            xx=(i-(count-1)/2)*(.415 if count==4 else .413)
            arsenal_window(wall,xx,-.012,.804,.245,.437)
        for xx in (-.46*w,0,.46*w):
            for j in range(5):
                wall.box(xx,-.012,.669+j*.12,.096+.041*(j%2),.032,.115,'ashlar')
        place(g,wall,*xy,yaw=yaw)
    for s in (-1,1):
        for j in (-1,1):
            x,y=s*1.056,.145+j*.726
            spun(g,x,y,[(.584,.214),(.676,.208),(.703,.185),(1.343,.184),(1.383,.208)],
                 8,['mossstone','shell','kilnshade','shell'],pi/8)
            spun(g,x,y,[(1.379,.228),(1.410,.221),(1.621,.075),(1.716,.012),(1.75,.004)],8,
                 ['lead','slateblue','shale','giltlit'],pi/8)
            if j==-1: crest_banner(g,x,y-.181,1.317,.148,.369)
        for y in (-.445,.740):
            x=s*.721
            g.box(x,y,1.528,.153,.182,.148,'shell')
            arsenal_window(g,x,y-.095,1.542,.076,.119)
            g.front([(x-.103,1.674),(x+.103,1.674),(x,1.778)],y-.118,.23,'slateblue')
    # Openwork stair portal, navy shield and upright flanking pinnacles.
    g.front([(-.345,.572),(.345,.572),(.345,1.390),(0,1.648),(-.345,1.390)],-.769,.273,'kilnshade')
    doorway(g,0,-.78,.584,.390,.566)
    opening(g,0,-.852,.582,.217,.353,.222,.053,.081)
    for x in (-.30,.30):
        g.box(x,-.754,.607,.085,.154,.708,'ashlar')
        g.pillar(x,-.753,1.314,.069,.008,.149,'giltshade',4,pi/4)
    shield(g,0,-.796,1.193,.266,.314)
    # Corbelled crown and bright paired arch-lights on all four faces of the signal tower.
    tx,ty=0,.215
    g.box(tx,ty,1.653,.529,.501,.839,'kilnshade')
    for angle,dx,dy in ((0,0,-.252),(pi/2,.266,0),(pi,0,.252),(-pi/2,-.266,0)):
        face=Joinery()
        painted_courses(face,0,-.003,1.851,.529,.596,('kiln','kilnlit','kilnshade','kiln'),7)
        for x in (-.092,.092): arsenal_window(face,x,-.011,2.067,.125,.272)
        for x in (-.244,.244):
            for j in range(6):
                face.box(x,-.012,1.861+j*.096,.043+.022*(j%2),.033,.092,'shell')
        place(g,face,tx+dx,ty+dy,yaw=angle)
    for w,z,h,tone in ((.555,2.442,.043,'shell'),(.588,2.484,.037,'ashlar'),
                        (.618,2.521,.043,'shell'),(.561,2.560,.083,'kiln')):
        g.box(tx,ty,z,w,w,h,tone)
    for s in (-1,1):
        battlement(g,tx,ty+s*.275,2.637,.594,.069,4)
        battlement(g,tx+s*.275,ty,2.637,.457,.069,3,axis='y')
    # The forked blue standard peels away from the tower in two offset waves.
    g.stick((tx,ty,2.64),(tx,ty,3.155),.031,'oak',n=7)
    spun(g,tx,ty,[(3.136,.023),(3.165,.036),(3.219,.003)],7,['gilt','giltlit'])
    def silk(u,t):
        gap=max(0,(u-.63)/.37)
        return (tx+.942*u,ty+.065*sin(8*u)-.025*t,
                3.134-.098*u+.034*sin(7*u)-(.275-.062*u)*t-.051*gap*t)
    for strip in range(2):
        for a,b in zip((0,.20,.42,.63,.82),(.20,.42,.63,.82,1)):
            def bounds(u):
                cut=.37*max(0,(u-.63)/.37)
                return (0,.50-cut) if strip==0 else (.50+cut,1)
            a0,a1=bounds(a); b0,b1=bounds(b)
            face=[silk(a,a0),silk(b,b0),silk(b,b1),silk(a,a1)]
            g.rings([face,[(x,y+.006,z) for x,y,z in face]],'team')
    # A gilt field star on each side remains readable in the overhead play camera.
    for s in (-1,1):
        line=[]
        for k in range(10):
            r=.106 if k%2==0 else .043
            x,y,z=silk(.19+r*sin(k*pi/5),.46-.42*(r/.106)*cos(k*pi/5))
            line.append((x,y+s*.013,z))
        g.solid(line,[tuple(range(10))],'giltlit')


# End imperial command
