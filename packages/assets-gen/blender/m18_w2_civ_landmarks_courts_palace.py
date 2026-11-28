"""Keyhole portals, a tiled drum, and the caravan court's shaded galleries."""
from math import cos, pi, sin, tau
from mathutils import Vector
from building_craft import Joinery
from royal_masonry import place, spun
from m18_w2_civ_landmarks_courts_carving import arch, arc_point, courses, curve, flag, panel, star, tiles


def frieze(g,x,y,z,w,n):
    g.box(x,y,z,w,.030,.084,'ca_lapis')
    for i in range(n):
        u=x+w*((i+.5)/n-.5)
        r=w/n*.455
        g.front([(u-r,z+.042),(u,z+.077),(u+r,z+.042),(u,z+.007)],y-.021,.010,'ca_turq')
        g.front([(u-r*.57,z+.042),(u,z+.063),(u+r*.57,z+.042),(u,z+.020)],y-.028,.009,'ca_gilt')
    for h in (z-.008,z+.081): g.box(x,y-.006,h,w,.032,.010,'ca_honey')


def shade(g,x,y,z,w,depth):
    # Loose canvas is belayed to two freestanding posts and droops between them.
    for j in range(10):
        a,b=j/10,(j+1)/10
        def p(t,v):
            return (x+w*(t-.5),y-depth*v,z-.115*v-.070*sin(pi*t)*v-.034*sin(pi*v))
        rim=[p(a,0),p(b,0),p(b,1),p(a,1)]
        panel(g,[(xx,yy,zz-.014) for xx,yy,zz in rim],rim,'ca_canvas')
        p1,p2=p(a,1),p(b,1)
        g.front([(p1[0],p1[2]),(p2[0],p2[2]),(p2[0],p2[2]-.026),
                 ((p1[0]+p2[0])/2,(p1[2]+p2[2])/2-.055),(p1[0],p1[2]-.026)],
                y-depth-.001,.010,'ca_canvas')
    for s in (-1,1):
        px=x+s*w*.50
        g.stick((px,y-depth,.055),(px,y-depth,z-.075),.019,'ca_oak',n=8)
        g.pillar(px,y-depth,z-.084,.023,.003,.072,'ca_gilt',8)


def tower(g,x,y):
    profile=[(.042,.205),(.108,.215),(.16,.190),(.96,.166),(1.013,.191),(1.050,.187),
             (1.102,.154),(1.316,.154),(1.335,.193),(1.357,.199),(1.543,.035)]
    spun(g,x,y,profile[:7],12,['ca_ash','ca_pale','ca_sand','ca_gilt','ca_ash','ca_honey'],pi/12)
    for j in range(8):
        a=tau*j/8
        u,v=.147*cos(a),.147*sin(a)
        g.pillar(x+u,y+v,1.089,.025,.021,.233,'ca_pale',8)
        g.pillar(x+u,y+v,1.274,.031,.036,.047,'ca_honey',8)
    spun(g,x,y,profile[7:],12,['ca_pale','ca_gilt','ca_lapis'],pi/12)
    for j in range(12):
        a=(j+.5)*tau/12
        g.stick((x+.198*cos(a),y+.198*sin(a),1.358),(x+.027*cos(a),y+.027*sin(a),1.54),
                .011,'ca_gilt',n=5)
    spun(g,x,y,[(1.534,.024),(1.563,.026),(1.583,.013),(1.621,.002)],10,
         ['ca_gilt','ca_gilt','ca_gilt'])


def dome(g,x,y):
    base=1.17
    spun(g,x,y,[(base,.399),(1.23,.394),(1.269,.410),(1.489,.406),(1.527,.436)],
         32,['ca_pale','ca_turq','ca_honey','ca_lapis'])
    for j in range(16):
        a=tau*j/16
        module=Joinery()
        arch(module,0,-.005,1.291,.044,.064,.057,.014,.025,['ca_lapis','ca_turq'],True,8)
        place(g,module,x+.4*sin(a),y-.4*cos(a),0,a)
    outline=[(1.517,.417),(1.565,.450),(1.635,.473),(1.723,.479),(1.825,.444),
             (1.932,.373),(2.026,.272),(2.097,.166),(2.146,.077),(2.178,.016)]
    # Individual gores curve both along their meridian and across the bulb.
    for j in range(24):
        loops=[]
        for z,radius in outline:
            loops.append([(x+r*cos(a),y+r*sin(a),z)
                          for k in range(5) for t in [k/4] for a in [tau*(j+t)/24]
                          for r in [radius*(1+.045*sin(pi*t))]])
        start=len(g.verts)
        g.verts.extend(Vector(p) for loop in loops for p in loop)
        for row in range(len(loops)-1):
            for k in range(4):
                i=start+5*row+k
                g.faces.append((i,i+1,i+6,i+5))
                g.materials.append(('ca_turq','ca_turq','ca_aqua','ca_turq')[j%4])
        curve(g,[loop[0] for loop in loops],.008,'ca_gilt',6)
    spun(g,x,y,[(2.168,.051),(2.19,.051),(2.213,.029),(2.232,.020),(2.248,.033),
                (2.276,.021),(2.319,.005)],14,['ca_gilt']*6)


def facade(g,w,rows):
    courses(g,0,0,.068,w,.926,7,rows,('ca_sand','ca_honey','ca_sand','ca_ash'))
    frieze(g,0,-.006,.915,w,round(w*8))
    for i in range(round(w*7)):
        u=w*((i+.5)/round(w*7)-.5)
        g.front([(u-.053,1.006),(u+.053,1.006),(u+.049,1.065),(u,1.109),(u-.049,1.065)],
                -.038,.075,'ca_honey')


def inner_arcade(g,x,y,span,bays,angle):
    court=Joinery()
    for i in range(bays):
        r=span/bays
        cx=span*((i+.5)/bays-.5)
        arch(court,cx,-.048,.063,.410*r,.515,.239,.09*r,.097,
             ['ca_pale','ca_honey','ca_pale','ca_clay'],True,12,(.932,'ca_sand'))
        gable=Joinery()
        for k in range(5):
            gable.box(cx-.164+k*.082,-.046,.093,.08,.052,.16,'ca_oak')
        place(court,gable,0,.266)
    frieze(court,0,-.039,.859,span,round(span*8))
    place(g,court,x,y,0,angle)


def iwan(g,cx,cy):
    z=.068
    # Towering glazed portal frame: inner reveal steps down into the actual passage.
    arch(g,cx,cy,z,.377,.596,.558,.108,.37,['ca_turq','ca_turq','ca_lapis'],True,24,(1.57,'ca_lapis'))
    for s in (-1,1):
        x=cx+s*.523
        g.box(x,cy+.183,z,.093,.38,1.509,'ca_honey')
        g.box(x,cy-.012,.116,.044,.033,1.438,'ca_turq')
        for j in range(22):
            zz=.13+j*.063
            g.front([(x-.018,zz+.026),(x,zz+.05),(x+.019,zz+.026),(x,zz+.003)],
                    cy-.036,.012,'ca_gilt')
    for row in range(3):
        arch(g,cx,cy+.026+row*.048,z,.357-row*.019,.586,.540-row*.037,.025,.044,
             ['ca_gilt','ca_honey'] if row%2 else ['ca_turq'],True,22)
    for i in range(29):
        t=i/28
        xx,zz=arc_point(t,.438,.603,True)
        g.front([(cx+xx-.013,z+.596+zz),(cx+xx,z+.596+zz+.015),
                 (cx+xx+.013,z+.596+zz),(cx+xx,z+.596+zz-.014)],cy-.023,.012,'ca_gilt')
    # Mosaic sunburst over the crown, two foliate spandrels, and a ceramic inscription band.
    star(g,cx,cy-.026,1.427,.098,'ca_gilt',12)
    for side in (-1,1):
        for k in range(5):
            xx=cx+side*(.105+.077*k)
            star(g,xx,cy-.022,1.434-.010*k,.034,'ca_turq',8)
            star(g,xx,cy-.023,1.305-.043*k,.027,'ca_gilt',6)
    frieze(g,cx,cy-.008,1.555,1.14,15)
    g.bevel_box(cx,cy+.168,1.643,1.20,.42,.040,'ca_pale',.011)


def caravanserai_palace(g):
    g.bevel_box(0,0,0,2.84,2.84,.064,'ca_pale',.024)
    tiles(g,0,0,.064,2.74,2.73,16,16,('ca_clay','ca_rose','ca_clay','ca_clay'))
    inner_arcade(g,-.933,.02,2.25,4,pi/2)
    inner_arcade(g,.933,.02,2.25,4,-pi/2)
    inner_arcade(g,0,1.01,1.88,3,0)
    for x in (-1.255,1.255):
        g.box(x,0,.064,.18,2.55,.946,'ca_sand')
        g.box(x+(-.115 if x>0 else .115),.045,.921,.42,2.35,.075,'ca_pale')
        wall=Joinery()
        facade(wall,2.49,13)
        # Recessed lattices divide the long exterior and echo the courtyard arches.
        for u in (-.77,-.235,.30,.835):
            window=Joinery()
            window.front([(-.089,0),(.089,0),(.089,.139),(0,.211),(-.089,.139)],-.008,.014,'ca_shadow')
            arch(window,0,-.039,0,.093,.120,.099,.024,.027,['ca_pale','ca_honey'],True,10)
            for j in (-2,-1,0,1,2):
                window.stick((j*.029,-.028,.014),(j*.029,-.028,.148-.011*abs(j)),.010,'ca_gilt',n=5)
            place(wall,window,u,-.010,.49)
        place(g,wall,x+(.09 if x>0 else -.09),0,0,pi/2 if x>0 else -pi/2)
    for sign in (-1,1):
        gx=sign*.94
        g.box(gx,-1.093,.066,.80,.214,.95,'ca_sand')
        face=Joinery()
        facade(face,.75,4)
        place(g,face,gx,-1.201)
        shade(g,gx,-1.211,.470,.54,.205)
        flag(g,gx,-1.222,.934,.114,.31)
        # Stoneware trade jars with small neck and collar.
        for k in range(3):
            xx=gx-.165+k*.129
            spun(g,xx,-1.329,[(.068,.045),(.094,.062),(.162,.067),(.211,.052),(.225,.029),(.238,.033)],
                 12,['ca_clay','ca_honey','ca_honey','ca_clay','ca_honey'])
        for yy in (-.61,.60):
            awn=Joinery()
            shade(awn,0,0,1.153,.66,.264)
            place(g,awn,sign*.973,yy,0,-sign*pi/2)
    g.box(0,1.257,.062,2.55,.215,.947,'ca_sand')
    back=Joinery(); facade(back,2.50,14)
    place(g,back,0,1.366,0,pi)
    iwan(g,0,-1.321)
    sanctuary=Joinery()
    iwan(sanctuary,0,0)
    for v in sanctuary.verts: v*=.788
    place(g,sanctuary,0,.51,.072)
    g.bevel_box(0,.932,.948,1.02,.846,.232,'ca_honey',.02)
    g.box(0,1.038,.082,.778,.17,.887,'ca_oak')
    for k in range(13): g.box((k-6)*.051,.945,.088,.006,.017,.802,'ca_shadow')
    for z in (.264,.634):
        for s in (-1,1): g.box(s*.16,.938,z,.27,.026,.025,'ca_gilt')
    dome(g,0,.921)
    for x in (-1.227,1.227):
        for y in (-1.225,1.225): tower(g,x,y)
    # Eight-lobed tile medallion lies flush with the pavement at the court centre.
    for j in range(16):
        a=j*tau/16
        r=.248 if j%2 else .352
        b=(j+1)*tau/16
        s=.352 if j%2 else .248
        p=(r*cos(a),-.15+r*sin(a)); q=(s*cos(b),-.15+s*sin(b))
        for t,u,mat in ((1,.90,'ca_gilt'),(.90,.62,'ca_turq'),(.62,.23,'ca_lapis')):
            g.horizontal([(t*p[0],-.15+(p[1]+.15)*t),(t*q[0],-.15+(q[1]+.15)*t),
                          (u*q[0],-.15+(q[1]+.15)*u),(u*p[0],-.15+(p[1]+.15)*u)],.074,.008,mat)
