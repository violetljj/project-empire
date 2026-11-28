"""A sewn field pavilion and a battered-ashlar bastion from their M18 elevations."""
from math import cos, pi, sin, tau
from mathutils import Vector
from gen_courts import grid_face, tube
from royal_masonry import spun


PAINT = {
    'team': ('ffffff', 'team'), 'canvas': ('dfc99f', 'cloth'), 'bleach': ('f0dbad', 'cloth'),
    'hemp': ('bba476', 'rope'), 'trim': ('c39750', 'silk'),
    'brass': ('dfaf54', 'gilt_bronze'), 'oak': ('926540', 'wood'), 'waxoak': ('ab8052', 'wood'),
    'darkwood': ('584133', 'wood'), 'iron': ('545656', 'cast_iron'), 'hide': ('aa6451', 'leather'),
    'chalk': ('c4b398', 'stone'), 'ash': ('9a9384', 'stone'), 'sandstone': ('ac9b84', 'stone'),
    'brownstone': ('978570', 'granite'), 'mortar': ('82796c', 'masonry'),
    'slate': ('62666a', 'shingle'), 'lead': ('737574', 'steel'), 'yard': ('a09683', 'earth'),
    'shadow': ('3b342e', 'wood'), 'lining': ('504a43', 'cloth'),
}


def panel(g, point, nx, ny, tag, normal):
    points = [point(i/nx, j/ny) for j in range(ny+1) for i in range(nx+1)]
    stride = nx+1
    faces = [(k,k+1,k+1+stride,k+stride) for j in range(ny) for i in range(nx)
             for k in (j*stride+i,)]
    grid_face(g, points, faces, tag, Vector(normal))


def marquee(sector, u, height):
    # A stadium-shaped footprint wraps two mast heads and a catenary ridgeline.
    if sector < 6 or 13 <= sector < 19:
        front = sector < 6
        v = ((sector if front else sector-13)+u)/6
        spine = .68*(v-.5)*(1 if front else -1)
        radial = (0, -1 if front else 1)
        ridge = 1.43-.19*sin(pi*v)
    else:
        right = sector < 13
        angle = ((sector-(6 if right else 19)+u)/7)*pi + (-pi/2 if right else pi/2)
        spine = .34 if right else -.34
        radial = (cos(angle), sin(angle))
        ridge = 1.43
    radius = .012+.428*(1-height)
    fold = .011*sin(pi*u)*(1-height)*sin(pi*height)
    return Vector((spine+radial[0]*(radius+fold), .12+radial[1]*(radius+fold),
                   .735+(ridge-.735)*height-.105*sin(pi*height)-.023*sin(pi*u)*(1-height)))


def cloth_wall(sector, u, v):
    top = marquee(sector,u,0)
    radial = Vector((top.x*.06,(top.y-.12)*.16,0))
    ruffle = .012*cos(tau*(2*u+.13*sin(pi*v)))*sin(pi*v)
    return Vector((top.x,top.y,.022+v*(top.z-.022))) + radial*(1-v+ruffle*8)


def guy(g, start, end):
    a,b = Vector(start),Vector(end)
    delta = (b-a).normalized()
    axis = delta.cross(Vector((0,0,1))).normalized()
    lift = delta.cross(axis)
    for strand in (0,1):
        pts = []
        for i in range(25):
            t = i/24
            angle = 7*tau*t+pi*strand
            p = a.lerp(b,t)+.0027*(axis*cos(angle)+lift*sin(angle))
            p.z -= .013*sin(pi*t)
            pts.append(p)
        tube(g,pts,.004,'hemp',4)
    x,y,z=b
    spun(g,x,y,[(0,.018),(.078,.018),(.083,.024),(.103,.019)],8,
         ['darkwood','brass','waxoak'])


def finial(g,x,y,z,h):
    profile=[(0,.024),(.08,.036),(.19,.023),(.29,.039),(.38,.044),(.49,.024),(.60,.014),
             (.66,.018),(.90,.010),(1,0.002)]
    spun(g,x,y,[(z+h*a,b*h/.25) for a,b in profile],12,
         ['brass','brass','oak','brass','brass','oak','brass','oak','brass'])


def cask(g,x,y,r,h,drum=False):
    n = 18
    height = [(0,.84),(.12,.91),(.42,1),(.65,.992),(.9,.91),(1,.85)]
    if drum:
        height = [(0,.94),(.08,1),(.92,.99),(1,.96)]
    for i in range(n):
        a,b = tau*(i+.045)/n,tau*(i+.955)/n
        rows = [[(x+r*s*f*cos(v),y+r*s*f*sin(v),h*z) for v,f in
                 ((a,1),(b,1),(b,.90),(a,.90))] for z,s in height]
        g.rings(rows, 'hide' if drum else ('oak','waxoak','oak','darkwood')[i%4])
    for z,radius in ((.055,.90),(.22,.97),(.77,.97),(.94,.90)):
        if drum and .10 < z < .90:
            continue
        g.pillar(x,y,z*h,r*(1.05 if drum else radius),r*(1.05 if drum else radius),.012,
                 'brass' if drum else 'iron',n)
    g.pillar(x,y,h-.003,r*.87,r*.87,.009,'bleach' if drum else 'waxoak',n)
    if drum:
        for i in range(n):
            a=tau*i/n; b=tau*(i+1)/n
            g.stick((x+r*cos(a),y+r*sin(a),h*(.89 if i%2 else .11)),
                    (x+r*cos(b),y+r*sin(b),h*(.11 if i%2 else .89)),.008,'hemp',n=5)
    else:
        for i in (-2,-1,0,1,2):
            dx=i*r*.29; extent=((r*.84)**2-dx*dx)**.5
            g.box(x+dx,y,h+.006,.003,extent*2,.002,'darkwood')


def packing_case(g,x,y,z,s):
    g.box(x,y,z,s*.92,s*.84,s*.84,'darkwood')
    for i in range(5):
        g.bevel_box(x+(i-2)*s*.194,y,z+.004,s*.19,s*.88,s*.84,
                    'waxoak' if i%3==1 else 'oak',.004)
    for by in (-1,1):
        yy=y+by*s*.457
        for side in (-1,1):
            g.box(x+side*.45*s,yy,z,.08*s,.047*s,s*.90,'waxoak')
            g.stick((x-side*.40*s,yy-by*.002,z+.08*s),(x+side*.4*s,yy-by*.002,z+.82*s),
                    s*.055,'waxoak')
        for zz in (.045,.86):
            g.box(x,yy,z+zz*s,s,.059*s,.065*s,'waxoak')
    for side in (-1,1):
        g.box(x+side*s*.405,y,z+s*.85,s*.08,.91*s,.035*s,'iron')


def war_camp(g):
    for k in range(26):
        pigment = 'team' if k in (0,5,8,11,13,18,21,24) else 'canvas'
        normal = marquee(k,.5,0) - marquee(k,.5,1)
        normal.z = .9
        panel(g,lambda u,v: marquee(k,u,v),5,14,pigment,normal)
        tube(g,[marquee(k,0,j/12) for j in range(13)],.005,'trim',5)
        wall_normal=(normal.x,normal.y,0)
        if k not in (1,2,3,4):
            panel(g,lambda u,v: cloth_wall(k,u,v),8,8,pigment,wall_normal)
        def valance(u,v):
            p = marquee(k,u,0)
            p.x*=1.009; p.y=.12+(p.y-.12)*1.014
            p.z-= v*(.025+.060*sin(pi*u)**.82)
            return p
        panel(g,valance,10,2,'bleach',wall_normal)
        tube(g,[valance(i/10,1) for i in range(11)],.004,'trim',5)
        if k%2==0 and k not in (2,4):
            p = marquee(k,0,0)
            outward = Vector((p.x,p.y-.12,0)).normalized()
            guy(g,p,p+outward*.17-Vector((0,0,p.z-.075)))
    for side in (-1,1):
        x=side*.34
        finial(g,x,.12,1.405,.235)
        def flag(u,v):
            notch = .22*(1-abs(v-.5)*2)
            return (x+u*.21*(1-notch), .12+.015*sin(2*pi*u)*u,
                    1.606-.067*v-.025*u+.012*sin(pi*u))
        panel(g,flag,12,3,'team',(0,-1,0))
        tube(g,[flag(j/12,0) for j in range(13)],.003,'brass',4)
        def drape(u,v):
            span = .076+.062*cos(pi*(v-.43))**10+.012*sin(pi*v)
            x0 = .188+.077*sin(pi*v)**3
            return (side*(x0+span*(u-.5)), -.337+.022*sin(3*tau*u)*(.4+abs(v-.47)),
                    .019+.795*v+.013*sin(pi*u)*(1-v))
        panel(g,drape,20,12,'bleach',(0,-1,0))
        for v in (.405,.43,.455):
            tube(g,[drape(j/12,v) for j in range(13)],.007,'trim',5)
        cord=Vector(drape(.32,.43))
        tube(g,[cord,cord+Vector((-.019,-.014,-.065)),cord+Vector((.008,-.022,-.13))],.006,'trim')
        spun(g,cord.x+.008,cord.y-.022,[(cord.z-.18,.017),(cord.z-.132,.005),
             (cord.z-.123,.008)],8,['trim','brass'])
        g.stick((side*.28,-.64,.005),(side*.28,-.64,.734),.029,'waxoak',n=10)
        finial(g,side*.28,-.64,.722,.105)
        g.pillar(side*.28,-.64,.015,.032,.024,.072,'brass',10)
    for k in range(7):
        def fly(u,v):
            x=(k+u-3.5)*.081
            return (x,-.321-.32*v,.856-.124*v-.033*sin(pi*v)+.012*cos(pi*x/.275))
        panel(g,fly,6,10,'team' if k in (1,5) else 'canvas',(0,-.3,1))
        tube(g,[fly(0,i/10) for i in range(11)],.003,'trim',4)
    tube(g,[(i*.057-.285,-.641,.732+.012*cos(pi*(i*.057-.285)/.275)) for i in range(11)],
         .010,'trim',8)
    for x,y,z,s in ((-.56,-.414,0,.19),(-.72,-.30,0,.15),(-.56,-.399,.178,.126),
                     (.67,-.30,0,.17)):
        packing_case(g,x,y,z,s)
    cask(g,-.422,-.46,.074,.16)
    cask(g,.495,-.376,.098,.216)
    cask(g,.397,-.559,.088,.145,True)
    for i in (-1,1):
        g.stick((.40+i*.052,-.56,.157),(.39-i*.05,-.60,.162),.009,'waxoak',n=6)
    # At the steep HUD camera angle the doorway frames the ground and inner partition.
    floor = [(marquee(k,0,0).x,marquee(k,0,0).y) for k in range(26)]
    g.horizontal(floor,.001,.008,'lining')
    def lining(u,v):
        return ((u-.5)*1.08,.104+.023*cos(6*tau*u)*(.3+.7*v),.008+.755*v)
    panel(g,lining,24,5,'lining',(0,-1,0))
    g.bevel_box(0,-.255,.010,.322,.65,.012,'hide',.005)
    for side in (-1,1):
        g.box(side*.143,-.255,.022,.006,.633,.002,'trim')
        g.box(side*.124,-.04,.018,.027,.123,.205,'darkwood')
    for j in range(11):
        g.stick(((j-5)*.026,-.579,.021),((j-5)*.026,-.597,.006),.004,'hemp',n=4)
    g.bevel_box(0,-.046,.215,.342,.158,.022,'waxoak',.005)
    g.box(.012,-.055,.237,.151,.104,.004,'bleach')
    g.stick((-.055,-.105,.244),(-.055,-.005,.244),.011,'canvas',n=8)
    spun(g,.121,-.042,[(.239,.016),(.249,.023),(.281,.015),(.295,.006)],
         8,['brass','trim','brass'])


def block_course(g,a,b,z,h,t0,t1,depth,tag,divisions,offset,lip=.011):
    """Chamfered ashlar on a battered line. Offset beds break the vertical mortar joints."""
    a,b=Vector(a),Vector(b)
    line=(b-a).normalized()
    normal=Vector((line.y,-line.x))
    cuts=[0]+[(i+offset)/divisions for i in range(divisions+1) if 0<(i+offset)/divisions<1]+[1]
    for i,(u,v) in enumerate(zip(cuts,cuts[1:])):
        start=a.lerp(b,u)+line*.002; end=a.lerp(b,v)-line*.002
        cut=min(lip,(end-start).length*.13,h*.22)
        loops=[]
        for dz,inset in ((0,cut),(.95*cut,0),(h-cut,0),(h,cut)):
            scale=t0+(t1-t0)*dz/h
            lo=start*scale+line*inset
            hi=end*scale-line*inset
            front=.014-inset
            loops.append([(p.x,p.y,z+dz) for p in
                          (lo+normal*front,hi+normal*front,hi-normal*depth,lo-normal*depth)])
        g.rings(loops,tag if isinstance(tag,str) else tag[i%len(tag)])


def bastion_flag(g,x,y,top,w,h):
    def face(u,v):
        return (x+(u-.5)*w,y-.012*cos(tau*u+.6*v)-.02*v,
                top-h*v*(1-.16*(1-abs(2*u-1))))
    panel(g,face,10,8,'team',(0,-1,0))
    for u in (.025,.976):
        tube(g,[face(u,k/8) for k in range(9)],.005,'brass',5)
    tube(g,[face(i/10,1) for i in range(11)],.005,'brass',5)
    g.stick((x-w*.65,y,top+.013),(x+w*.65,y,top+.013),.020,'brass',n=8)
    # Raised three petals, a bound stem and two leaves form the field captain's lily.
    cx,cy,cz=face(.5,.49)
    for s in (-1,1):
        petals=[(0,-.16),(.04,.06),(.19,.21),(.31,.17),(.32,.05),(.19,.10),(.09,.04)]
        g.front([(cx+s*w*px,cz+w*pz) for px,pz in petals],cy-.023,.008,'brass')
    g.front([(cx,cz+w*.41),(cx+w*.085,cz+w*.22),(cx+w*.031,cz+w*.04),
             (cx+w*.046,cz-w*.20),(cx,cz-w*.31),(cx-w*.046,cz-w*.20),
             (cx-w*.031,cz+w*.04),(cx-w*.085,cz+w*.22)],cy-.025,.009,'brass')
    g.box(cx,cy-.026,cz-w*.105,w*.225,.009,w*.048,'brass')


def guardhouse(g):
    cy=.58; base=.704; eave=1.215; half=.322
    g.bevel_box(0,cy,base,.60,.50,.17,'sandstone',.011)
    g.box(0,cy,.859,.49,.40,.316,'shadow')
    for x in (-.267,0,.267):
        for y in (cy-.219,cy+.219):
            g.box(x,y,.858,.045,.052,.333,'oak')
    for s in (-1,1):
        g.box(s*.265,cy,.858,.050,.44,.045,'waxoak')
        g.box(s*.265,cy,1.166,.052,.44,.045,'waxoak')
        for j in (-1,1):
            g.stick((s*.265,cy+j*.185,.885),(s*.265,cy+j*.03,1.14),.028,'waxoak')
        g.box(0,cy+s*.222,.952,.568,.034,.037,'waxoak')
    g.box(0,cy,1.173,.62,.50,.054,'darkwood')
    roofh=.263
    for q in range(4):
        a=Vector((cos(pi*(q+.5)/2)*half*1.43,sin(pi*(q+.5)/2)*half*1.43))
        b=Vector((-a.y,a.x))
        def surface(u,v):
            xy=a.lerp(b,u)*(1-v*.987)
            return (xy.x,cy+xy.y*.85,eave+roofh*v)
        panel(g,surface,7,5,'slate',(a.x+b.x,a.y+b.y,1))
        for i in range(4):
            tube(g,[surface(i/4,j/4) for j in range(5)],.007,'lead',6)
        for j in (1,2,3):
            tube(g,[surface(i/4,j/4) for i in range(5)],.003,'iron',4)
        tube(g,[surface(0,0),surface(1,0)],.014,'darkwood',6)
    finial(g,0,cy,eave+roofh-.012,.105)


def bastion_gate(g):
    # Individual voussoirs, arched door planks and a heraldic gate under the curtain.
    y=-.988; r=.178; spring=.471; sill=.159
    arch=[(-r,sill),(r,sill)]+[(r*cos(pi*i/16),spring+r*sin(pi*i/16)) for i in range(17)]
    g.front(arch,y+.006,.051,'shadow')
    for i in range(10):
        l=-r+i*2*r/10+.001; h=l+2*r/10-.003
        top=lambda x:spring+(r*r-x*x)**.5
        g.front([(l,sill),(h,sill),(h,top(h)),(l,top(l))],y-.001,.028,
                'darkwood' if i%3==0 else 'oak')
    for side in (-1,1):
        for j in range(4):
            g.bevel_box(side*(r+.037),y-.01,sill+j*.076,.07,.098,.074,'chalk',.009)
        for z in (.249,.423):
            g.box(side*.105,y-.010,z,.116,.012,.021,'iron')
            for k in (-1,0,1):
                g.stick((side*.105+k*.036,y-.022,z+.01),(side*.105+k*.036,y-.026,z+.01),
                        .008,'brass',n=6)
    for i in range(13):
        a=pi*i/13+.008; b=pi*(i+1)/13-.008
        outer=r+(.103 if i==6 else .079)
        g.front([(rr*cos(t),spring+rr*sin(t)) for t,rr in ((a,r),(b,r),(b,outer),(a,outer))],
                y-.071-(.009 if i==6 else 0),.115,'chalk' if i%3 else 'sandstone')
    for i in range(6):
        for j in range(5):
            g.bevel_box((j-2)*.075,-1.306+i*.052,0,.074,.056,.016+(i+1)*.021,
                        ('sandstone','ash','chalk')[(i+j*2)%3],.004)
    for x in (-.211,.211):
        g.stick((x,-1.332,.025),(x,-1.006,.155),.050,'chalk')


def stone_bastion(g):
    # Four clipped spurs, connected by recessed curtains, form a single continuous wall.
    outline=[]
    for side in range(4):
        a=side*pi/2
        for x,y in ((-.60,-.88),(.60,-.88),(.67,-1.01),(1.11,-1.15),(1.15,-1.11),(1.01,-.67)):
            outline.append(Vector((x*cos(a)-y*sin(a),x*sin(a)+y*cos(a))))
    def at(z):
        return 1+max(0,.72-z)*.18
    g.rings([[(p.x*scale,p.y*scale,z) for p in outline] for scale,z in
             ((at(0)*.993,0),(.996,.72))],'mortar')
    g.horizontal([(p.x*.977,p.y*.977) for p in outline],.717,.017,'yard')
    colors=('sandstone','ash','brownstone','sandstone','ash','chalk','sandstone')
    for k,a in enumerate(outline):
        b=outline[(k+1)%len(outline)]
        length=(b-a).length
        segments=max(1,round(length/.162))
        plain=k%6==0
        for j in range(8):
            z=j*.089
            shades=colors[(j+2*k)%7:]+colors[:(j+2*k)%7]
            block_course(g,a,b,z,.087,at(z),at(z+.087),.052,
                         shades if length>.16 else 'chalk',segments,.5 if j%2 else 0)
        block_course(g,a*1.011,b*1.011,.711,.067,1,1,.122,'chalk',max(1,segments-1),0)
        block_course(g,a,b,.776,.056,1,1,.106,'sandstone',max(1,segments-1),.5)
        # Paired capstones remain visible around the walks, particularly at the spur tips.
        count=max(1,round(length/.171))
        for q in range(count):
            left=(q+.14)/count; right=(q+.80)/count
            l=a.lerp(b,left); h=a.lerp(b,right)
            block_course(g,l,h,.831,.097,1,1,.104,'sandstone',1,0)
            block_course(g,l*1.003,h*1.003,.927,.029,1,1,.111,'chalk',1,0,.005)
        if length<.23 or k==0:
            continue
        line=(b-a).normalized(); normal=Vector((line.y,-line.x))
        for i in range(3 if plain else 1):
            center=a.lerp(b,(i+1)/(4 if plain else 2))
            def slit(u,v):
                z=.385+.185*v
                pos=center*at(z)+normal*.021+line*((u-.5)*(.025+.012*(1-v)))
                return (pos.x,pos.y,z)
            panel(g,slit,1,1,'shadow',(normal.x,normal.y,0))
            for u in (-.10,1.10):
                tube(g,[slit(u,j/4) for j in range(5)],.003,'chalk',4)
    # Herringbone courtyard border and the narrow flight up to the timber lookout.
    for i in range(18):
        for x in (-.666,.666):
            g.bevel_box(x,-.65+i*.076,.736,.105,.073,.013,'ash' if i%3 else 'sandstone',.004)
    for i in range(13):
        g.bevel_box((i-6)*.095,-.658,.736,.092,.090,.014,'sandstone',.005)
    for i in range(5):
        g.bevel_box(0,.205+i*.04,.738,.267,.040,(i+1)*.027,'chalk',.004)
    guardhouse(g)
    bastion_gate(g)
    for x in (-.43,.43):
        bastion_flag(g,x,-.95,.78,.140,.42)
    bastion_flag(g,0,-.934,.91,.095,.137)
