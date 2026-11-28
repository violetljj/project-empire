"""Surface anatomy, eyelids and directional coarse pelage of the four frontier mammals."""

from math import cos, exp, pi, sin, tau
from mathutils import Vector
from gen_wave4_animals import tube


def clamp(x):
    return min(1., max(0., x))


def smooth_profile(stations, y):
    """Cubic Hermite interpolation through measured transverse sections."""
    i = next((j for j in range(len(stations)-1) if y >= stations[j+1][0]), len(stations)-2)
    a, b = stations[i:i+2]
    prev, after = stations[max(0,i-1)], stations[min(i+2,len(stations)-1)]
    span = b[0]-a[0]
    t = clamp((y-a[0])/span)
    row = []
    for j in range(1,len(a)):
        d0 = (b[j]-prev[j])*span/(b[0]-prev[0])
        d1 = (after[j]-a[j])*span/(after[0]-a[0])
        row.append((1-t)**2*((1+2*t)*a[j]+t*d0)+t*t*((3-2*t)*b[j]+(t-1)*d1))
    return row


def eye_level(kind):
    return {'wild_boar':-.492, 'brown_bear':-.553, 'gray_wolf':-.531, 'desert_lion':-.551}[kind]


def studied_surface(kind, stations, y, angle):
    width, belly, center, back = smooth_profile(stations, y)
    h, across = sin(angle), cos(angle)
    def hill(v, span):
        return exp(-(v/span)**2)
    # The scapular spine runs obliquely above triceps. A shallow costal arch
    # gives way to a tighter flank and two separate hip and thigh prominences.
    side = abs(across)**1.2
    relief = (.021*hill(y+.19+.08*h,.068)*hill(h-.22,.57)
              +.018*hill(y+.12-.08*h,.075)*hill(h+.30,.40)
              +.014*hill(y-.30-.10*h,.073)*hill(h-.02,.78)
              -.011*hill(y-.125-.055*h,.080)*hill(h+.14,.55))
    # A recessed orbit beneath the zygomatic shelf permits a very shallow eye.
    dy = y-eye_level(kind)
    relief += (.010*hill(dy,.044)*hill(h-.57,.20) -.011*hill(dy,.025)*hill(h-.30,.15)
               +.010*hill(dy-.014,.052)*hill(h+.01,.21))
    if kind == 'brown_bear':
        relief += .015*hill(y+.13,.19)*hill(h-.70,.42)
    x = across*(width + relief*side)
    z = center+(back-center if h>=0 else center-belly)*h
    return Vector((x,y,z))


def weight_neck(weights, index, y):
    if y < -.34:
        weights[index] = ('Neck','Head',clamp((-.34-y)/.13))
    else:
        weights[index] = ('Spine','Neck',clamp((-.13-y)/.21))


def sculpt_hide(mesh, kind, stations, weights, charts):
    n, divisions = 38, 3
    ys = [a[0]+(b[0]-a[0])*i/divisions for a,b in zip(stations,stations[1:]) for i in range(divisions)]
    ys.append(stations[-1][0])
    rows = []
    for j,y in enumerate(ys):
        row = []
        for k in range(n):
            a = tau*k/n
            vertex = studied_surface(kind, stations, y, a)
            index = j*n+k
            weight_neck(weights,index,y)
            charts[index] = ((y-stations[-1][0])/(stations[0][0]-stations[-1][0]), (1+sin(a))*.5)
            row.append(vertex)
        rows.append(row)
    mesh.brush('Spine').sections(rows, 'coat')


def brows_and_ears(mesh, kind, stations, profile):
    head = mesh.brush('Head')
    y = eye_level(kind)
    widths = {'wild_boar':.0155, 'gray_wolf':.018, 'brown_bear':.0135, 'desert_lion':.020}
    for side, suffix in ((-1,'L'), (1,'R')):
        def face_point(dy, dh, lift=0):
            angle = .31+dh
            a = angle if side>0 else pi-angle
            p = studied_surface(kind,stations,y+dy,a)
            p.x += side*lift
            return p
        width = widths[kind]
        # Eyelids follow the underlying mask. The aperture is pigmented rather
        # than a globe resting on the cheek; its outer ends taper into fur.
        for aperture, half_height, lift, mat in (
                (1.18,.108,.003,'saddle'), (1,.079,.0042,'mouth'),
                (.62,.055,.0050,'iris'), (.30,.049,.0058,'pupil')):
            rim = []
            for i in range(16):
                a = i*tau/16
                dy = width*aperture*cos(a)
                dh = half_height*sin(a)*(1-.48*abs(cos(a)))+.034*cos(a)
                rim.append(face_point(dy,dh,lift))
            center = face_point(0,0,lift+.0008)
            head.surface(rim+[center],[(i,(i+1)%16,16)[::side] for i in range(16)],mat)
        # A gently raised fur brow and upper eyelid sit above the inset eye.
        curve = []
        for i in range(7):
            t = i/6
            p = face_point(width*(2*t-1)*1.27,.13*sin(pi*t)+.06*(2*t-1),.001)
            r = .00055+.0035*sin(pi*t)
            curve.append((*p,r,r*.64))
        tube(head,curve,'saddle',6)
        ey = -.409 if kind in ('wild_boar','gray_wolf') else -.438
        w,_,mid,top = profile(stations,ey)
        base = Vector((side*w*.68,ey,mid+(top-mid)*.73))
        mesh.bone('Ear'+suffix,base,'Head')
        ear = mesh.brush('Ear'+suffix)
        pointed = kind in ('wild_boar','gray_wolf')
        length = .145 if kind=='gray_wolf' else .118 if pointed else .075
        rim = []
        for i in range(18):
            a = tau*i/18
            height = (1+sin(a))*.5
            reach = (.052*cos(a)*(1-.62*height)) if pointed else .048*cos(a)
            rim.append(base+Vector((side*(reach+.045*height),.026*height,length*height)))
        center = base+Vector((side*.016,-.002,length*.47))
        bands = [[center+(p-center)*radius+Vector((0,depth,0)) for p in rim]
                 for radius,depth in ((.20,.030),(.78,.021),(1.,0),(.88,-.007),(.65,-.005),(.26,.003))]
        ear.sections(bands[:4],'coat',(True,False))
        ear.sections(bands[3:],'saddle' if kind in ('brown_bear','desert_lion') else 'ear_in',(False,True))


def lock(brush, spine, breadth, lift, mat):
    """An overlapping pointed fur lock with a convex midrib and buried root."""
    width_axis = Vector(breadth)
    normal = Vector(lift)
    rows = []
    for t,fac,tip in ((0,.60,-.004),(.28,1,.0025),(.64,.73,.0045),(1,.025,.001)):
        p = spine(t)
        rows.append([p+width_axis*(w*fac)+normal*(tip*(1-.80*abs(w))) for w in (-1,-.48,0,.48,1)])
    points = [p for row in rows for p in row]
    faces = []
    for j in range(3):
        for i in range(4):
            k=j*5+i
            face = (k,k+1,k+6,k+5)
            if (points[k+1]-points[k]).cross(points[k+6]-points[k]).dot(normal)<0:
                face = face[::-1]
            faces.append(face)
    brush.surface(points,faces,mat)


def lion_mane(mesh):
    brush = mesh.brush('Neck')
    levels = [(-.534,.598,.082,.079),(-.497,.596,.143,.148),(-.449,.574,.179,.195),
              (-.377,.548,.200,.226),(-.302,.525,.206,.246),(-.226,.524,.185,.21),(-.148,.513,.147,.142)]
    def point(t,a):
        j=min(len(levels)-2,int(t*(len(levels)-1)))
        d=t*(len(levels)-1)-j
        y,z,w,h=[l+(r-l)*d for l,r in zip(levels[j],levels[j+1])]
        aa=a+.29*t*sin(a)
        fold=1+.027*cos(12*aa+.7)+.017*cos(19*aa-3.2*t)
        return Vector((w*fold*cos(a),y+.003*sin(11*aa+3*t),z+h*fold*sin(a)))
    n=44
    brush.sections([[point(j/14,tau*k/n) for k in range(n)] for j in range(15)],'mane')
    # Three staggered tiers sweep from the face down the shoulder and bib.
    # The deepest throat locks are umber. Crown guard hairs catch ochre light.
    for row,count in enumerate((16,19,17)):
        for i in range(count):
            a=tau*(i+.47*(row%2))/count
            if row==0 and sin(a)<-.92:
                continue
            normal=Vector((cos(a),0,sin(a)))
            start=.068+.243*row+.031*sin(i*5+row)
            def path(t):
                sweep=cos(a)*.54+.105*sin(a*3+row)
                arc=a-sweep*t
                p=point(start+(.27+.035*sin(i*3))*t,arc)
                p+=Vector((cos(arc),0,sin(arc)))*(-.003+.006*t)
                p.z-=(.011+.018*max(0,-sin(a)))*t*t
                return p
            mat='mane_gold' if sin(a)>.45 and i%3 else 'mane_dark' if sin(a)<-.24 else 'mane'
            lock(brush,path,(-sin(a)*.011,.010,cos(a)*.011),normal,mat)


def fur_contours(mesh,kind,stations):
    if kind=='desert_lion':
        lion_mane(mesh)
        return
    if kind=='wild_boar':
        brush=mesh.brush('Spine')
        for j in range(18):
            y=-.355+j*.033
            env=.20+.80*sin(pi*(j+.5)/18)**.7
            for bank in (-1,0,1):
                a=pi/2+bank*(.19+.038*sin(j*1.9))
                def path(t):
                    p=studied_surface(kind,stations,y+t*(.054+.014*env),a+.04*t*sin(j))
                    p.z+=(-.006+.041*env*t)*(1-.32*abs(bank))
                    return p
                lock(brush,path,(.0145,.003,0),(cos(a),0,sin(a)),'mane_gold' if not bank and j%4==0 else 'mane')
    else:
        # The wolf's ruff fans down the jaw; the bear has shorter guards over
        # the neck, chest and heavy shoulders. Rounded locks do not resemble spines.
        for s in (-1,1):
            for row,y0 in enumerate((-.44,-.32,-.19) if kind=='brown_bear' else (-.47,-.39,-.30)):
                brush=mesh.brush('Neck' if row<2 else 'Spine')
                for i in range(8):
                    a=.93-i*.21
                    y=y0+.012*sin(i*4.4+row)
                    normal=Vector((s*cos(a),0,sin(a)))
                    def path(t):
                        arc=a-.23*t
                        p=studied_surface(kind,stations,y+.096*t,arc if s>0 else pi-arc)
                        p+=normal*(-.003+.017*t)
                        p.z-=.026*t*t
                        return p
                    lock(brush,path,(s*-sin(a)*.014,.005,cos(a)*.014),normal,
                         'sun' if kind=='gray_wolf' and row==0 and a<.23 else 'coat')


def blob(brush,center,radii,color,sides=8):
    x,y,z=center
    a,b,c=radii
    brush.loft([(x,y,z+c*h,a*r,b*r) for h,r in
                ((-.99,.12),(-.63,.77),(0,1),(.63,.77),(.99,.12))],color,sides)


def sculpt_leg(mesh,kind,s,fore,weights):
    bear=kind=='brown_bear'
    boar=kind=='wild_boar'
    feline=kind=='desert_lion'
    name=('Fore' if fore else 'Hind')+('L' if s<0 else 'R')
    x=s*({'brown_bear':.161,'wild_boar':.145,'gray_wolf':.105,'desert_lion':.119}[kind])
    y=-.21 if fore else .30
    skew=s*(.037 if fore else -.043)
    hip=.46 if boar else .50
    width=.101 if bear else .079 if boar else .068 if feline else .055
    paw=.067 if bear else .043 if feline else .035
    knee=y+(.038 if fore else -.082)
    ankle=y+(.007 if fore else .078)
    mesh.bone(name,(x,y,hip),'Spine')
    mesh.bone(name+'Shank',(x,knee,.268),name)
    mesh.bone(name+'Paw',(x,ankle+skew,.081),name+'Shank')
    if not fore:
        # Shape the rested stifle and heel around the same IK pivots.
        knee=y-.049
        ankle=y+.058
    b=mesh.brush(name)
    # Continuous thigh, elbow/hock and pastern. Splayed toes sit on a single ground plane.
    start=len(mesh.vertices)
    levels = [(x*sx,yy+skew*max(0,1-z/hip),z,width*rx,width*ry) for z,yy,rx,ry,sx in (
        (.061,ankle,.42,.54,1),(.088,ankle-.002,.47,.55,1),(.113,ankle+.007,.44,.59,1),(.167,ankle+.011,.54,.71,1),
        (.218,(ankle+knee)/2,.57,.72,1),(.267,knee,.63,.81,1),
        (.306,knee+.005,.73,.92,1),(.349,y+(.031 if fore else -.063),.88,1.10,1),(.390,y-.006,.98,1.32,1),(.426,y+.014,1.03,1.31,1),
        (hip+.004,y,.83,1.00,.87),(hip+.039,y-.010,.27,.42,.63))]
    # Resolve the shoulder cap and gaskin into a broad lateral belly, a slim
    # tendon behind the hock and a slightly flattened inner thigh.
    rings=[]
    for row,(cx,cy,z,rx,ry) in enumerate(levels):
        ring=[]
        for i in range(18):
            a=tau*i/18
            lateral=s*cos(a)
            belly=1+.13*exp(-((z-.365)/.078)**2)*max(0,lateral)
            groove=.06*exp(-((z-.235)/.076)**2)*sin(3*a)
            ring.append((cx+rx*cos(a)*(belly+groove),cy+ry*sin(a),z))
        rings.append(ring)
    b.sections(rings,'leg' if bear or boar else 'coat')
    for i in range(start,len(mesh.vertices)):
        h=mesh.vertices[i].z
        if h<.112: weights[i]=(name+'Shank',name+'Paw',max(0,min(1,(.118-h)/.069)))
        else: weights[i]=(name,name+'Shank',max(0,min(1,(.326-h)/.111)))
    foot=mesh.brush(name+'Paw')
    yy=ankle+skew
    if boar:
        for t in (-1,1):
            foot.loft([(x+t*.019,yy+.021,z,rx,ry) for z,rx,ry in
                       ((.045,.005,.009),(.063,.010,.014),(.085,.007,.010))],'hoof',9)
        for t in (-1,1):
            foot.loft([(x+t*.016,yy+d,z,rx,ry) for d,z,rx,ry in
                       ((-.024,0,.017,.040),(-.024,.012,.019,.045),(-.021,.026,.020,.044),(-.012,.043,.018,.037),(0,.087,.011,.018))],'hoof',12)
    else:
        foot.loft([(x,yy+d,z,paw*w,paw*l) for d,z,w,l in
                  ((-.019,0,.89,1.14),(-.030,.020,1.04,1.32),(-.018,.053,.94,1.16),(.002,.088,.62,.73))],
                  'leg' if bear else 'sun',14)
        for t in ((-2,-1,0,1,2) if bear else (-1.5,-.5,.5,1.5)):
            xx=x+t*paw*(.43 if bear else .48)
            ty=yy-paw*(1.22-.18*abs(t))
            blob(foot,(xx,ty,.021),(.29*paw,.55*paw,.020),'leg' if bear else 'sun',10)
            if bear:
                tube(foot,[(xx,ty-.010,.021,.006,.008),(xx,ty-.032,.011,.003,.004),
                           (xx,ty-.039,.003,.001,.001)],'ivory',5)
