"""Four cultural fortress silhouettes. Local coordinates are in tiles, gate toward -Y."""
from math import cos, sin, pi, sqrt, atan2

TAU = 2 * pi

def surface(k, name, mat, rings, caps=True):
    k.kit.rings(name,rings,k.material(mat),caps=caps)

def bond(k,x,y,z,a,length,rows,count,h,mat,drift=0):
    for row in range(rows):
        for j in range(count+(row%2)):
            u,v=max(0,j-.5*(row%2)),min(count,j+1-.5*(row%2))
            p=orient(x,y,z+(row+.5)*h,a,length*((u+v)/(2*count)-.5),drift*row)
            k.kit.box('Hand dressed face stone',p,(length*(v-u)/count-.013,.054,h-.010),k.material(mat),rot=a,bevel=.009)

def circle(k, name, mat, x, y, levels, n=24, phase=0):
    surface(k, name, mat, [[(x+r*cos(i*TAU/n+phase), y+r*sin(i*TAU/n+phase), z)
                           for i in range(n)] for z, r in levels])

def rect(k, name, mat, x, y, levels):
    surface(k, name, mat, [[(x+sx*w/2, y+sy*d/2, z)
                           for sx, sy in [(-1,-1),(1,-1),(1,1),(-1,1)]]
                          for z, w, d in levels])
def arch(k, name, mat, x, y, base, half, height, depth, form, dark=False):
    """Through portal with dressed archivolts, or blind traceried window on a facade."""
    spring = height * (.50 if form == 'horse' else .46)
    def coord(t):
        if form == 'horse':
            a = -pi/6 + t*(4*pi/3)
            return half*cos(a), spring + sin(a)*(height-spring)
        v = 1 - 2*t
        h = sqrt(max(0, 1-v*v)) if form == 'round' else (1-abs(v))**.69
        return v*half, spring+h*(height-spring)
    samples=[(coord(0)[0],0)] + [coord(i/20) for i in range(21)] + [(coord(1)[0],0)]
    if dark:
        mesh(k,name+' shadow',[(x+a,y,base+b) for a,b in samples],[tuple(range(len(samples)))], 'dark')
    else:
        # Front/back spandrels and a real, continuous soffit over the passage.
        for j in range(20):
            (a,b),(c,d)=samples[j+1:j+3]
            if form == 'horse':
                # Horseshoe returns curve inward below the widest point.
                if j < 3 or j > 16:
                    continue
            top = base+height+.08
            verts = [(x+a,y,base+b),(x+c,y,base+d),(x+c,y,top),(x+a,y,top),
                     (x+a,y+depth,base+b),(x+c,y+depth,base+d),(x+c,y+depth,top),(x+a,y+depth,top)]
            mesh(k,name+' spandrel',verts,[(3,2,1,0),(4,5,6,7),(0,1,5,4),(3,7,6,2)],mat)
    for i, ((a,b),(c,d)) in enumerate(zip(samples,samples[1:])):
        vx, vz = d-b,a-c
        length = max(.00001,sqrt(vx*vx+vz*vz))
        thick = half*(.18 if i % 2 else .195)
        vx, vz = vx*thick/length,vz*thick/length
        pts=[(a,b),(c,d),(c+vx,d+vz),(a+vx,b+vz)]
        front=y-half*.09
        vs=[(x+u,v,base+w) for v in (front, y+min(depth,.06)) for u,w in pts]
        mesh(k,name+' voussoir',vs,[(0,1,2,3),(7,6,5,4),(0,4,5,1),(1,5,6,2),(2,6,7,3),(3,7,4,0)],mat)
def drums(k,x,y,z,r,count,n,mat):
    """Individual masonry voussoirs follow the round tower, in alternating bond."""
    for row in range(count):
        for i in range(n):
            a,b=[(i+row*.5+t)*TAU/n for t in (.018,.982)]
            zs=z+row*.127
            rings=[[(x+rr*cos(t),y+rr*sin(t),h) for rr,t in
                    ((r-.035,a),(r,a),(r,(a+b)/2),(r,b),(r-.035,b))]
                   for h in (zs,zs+.119)]
            surface(k,'Dressed radial ashlar',mat,rings)
def flags(k,x,y,z,w,h,angle=0):
    # The sleeve hangs from a protruding lintel, with a weighted, pointed free hem.
    rings=[]
    for i in range(10):
        v=i/9
        rings.append([orient(x,y,z-h*v-(v**4)*.07*(1-abs(j/4-1)),angle,
                             (j/8-.5)*w,-.033*sin(j*1.9+.5*v)-.06*v) for j in range(9)])
    verts=[p for row in rings for p in row]
    faces=[(i*9+j,i*9+j+1,i*9+j+10,i*9+j+9) for i in range(9) for j in range(8)]
    with k.kit.wind((x,y,z),(x,y,z-h)):
        mesh(k,'Hanging silk standard',verts,faces,'team')
    rod(k,'Banner crossbar','bronze',orient(x,y,z+.025,angle,-w*.62,.015),orient(x,y,z+.025,angle,w*.62,.015),.026)
def cone_roof(k,x,y,z,r,h):
    for i in range(7):
        t=i/7
        r1=r*(1-t)
        r2=r*(1-(i+1)/7)
        n=64 if r>.4 else 24
        rings=[]
        for frac,rr in ((0,r1*.95),(.035,r1),(.98,max(.012,r2))):
            rings.append([(x+rr*(1+.013*cos(j*pi/2))*cos(j*TAU/n),
                           y+rr*(1+.013*cos(j*pi/2))*sin(j*TAU/n),z+(i+frac)*h/7)
                          for j in range(n)])
        surface(k,'Lapped slate courses','slate',rings)
    circle(k,'Bronze spire','bronze',x,y,[(z+h-.02,.048),(z+h+.14,.012)],12)

def build_west(k):
    k=Palette(k)
    rect(k,'Court of the bailey','ground',0,0,[(0,4.76,4.64),(.12,4.63,4.51)])
    for x in (-1.87,1.87):
        for y in (-1.84,1.84):
            circle(k,'Battered corner drum','stone',x,y,[(.07,.52),(.35,.48),(.55,.43),(1.64,.43),(1.78,.47)],32)
            drums(k,x,y,.53,.441,9,16,'stone')
            circle(k,'Corbelled turret cornice','trim',x,y,[(1.65,.44),(1.73,.49),(1.8,.5),(1.89,.46)],32)
            for a in range(8):
                ang=a*TAU/8
                xx,yy=x+.446*cos(ang),y+.446*sin(ang)
                box(k,'Arrow slit','dark',xx,yy,1.32,.022,.08,.32,ang)
            cone_roof(k,x,y,1.86,.57,.98)
    for s in (-1,1):
        for x,y,w,d in ((s*1.86,0,.28,3.65),(s*1.31,-1.83,1.05,.32)):
            rect(k,'Curtain wall','stone',x,y,[(.10,w+.15,d+.16),(.41,w,d),(1.19,w,d),(1.24,w+.09,d+.09)])
        for i in range(12):
            box(k,'Parapet merlon','trim',s*1.86,-1.68+i*.30,1.34,.28,.16,.24)
        for i in range(3):
            box(k,'Front merlon','trim',s*(.90+i*.31),-1.83,1.34,.16,.32,.24)
    for side in (-1,1):
        bond(k,side*2.008,0,.29,side*pi/2,2.80,5,9,.177,'stone')
        bond(k,side*1.31,-2.007,.27,0,.96,5,3,.182,'stone')
    rect(k,'Rear wall','stone',0,1.85,[(.10,3.70,.39),(1.23,3.70,.31)])
    for i in range(10):
        box(k,'Rear merlon','trim',-1.55+i*.34,1.85,1.35,.18,.30,.24)
    for s in (-1,1):
        rect(k,'Gatehouse shoulder','stone',s*.69,-1.80,[(.10,.52,.79),(1.46,.45,.65),(1.58,.50,.7)])
        flags(k,s*.67,-2.16,1.45,.25,.68)
    arch(k,'Gothic gate','trim',0,-2.14,.12,.49,1.24,.64,'point')
    for i in range(-4,5):
        height=.80-.052*abs(i)
        box(k,'Raised portcullis tooth','iron',i*.095,-2.09,.91+height*.21,.026,.05,height*.64)
    for z in (1.01,1.14):
        box(k,'Portcullis cross tie','iron',0,-2.08,z,.69,.055,.035)
    keep_start=len(k.kit.vertices)
    rect(k,'Norman keep','stone',0,.21,[(.1,2.16,1.92),(.55,1.94,1.71),(2.52,1.94,1.71),(2.63,2.04,1.81)])
    for z in (.67,1.54,2.38):
        rect(k,'Keep belt course','trim',0,.21,[(z,1.95,1.72),(z+.04,2.00,1.76),(z+.10,1.95,1.72)])
    for x in (-.69,.69):
        arch(k,'Keep lancet','trim',x,-.653,1.73,.12,.46,.035,'point',True)
    rect(k,'Steep hipped keep roof','slate',0,.21,[(2.60,2.09,1.87),(3.29,1.11,.13)])
    gable=[(-.53,-.666,2.45),(.53,-.666,2.45),(0,-.666,3.24)]
    mesh(k,'Great hall gable',gable,[(0,1,2)],'stone')
    for side in (-1,1):
        rod(k,'Pinnacled gable coping','trim',(side*.55,-.68,2.44),(0,-.68,3.26),.035)
    arch(k,'Great hall traceried lancet','trim',0,-.69,1.67,.38,1.15,.04,'point',True)
    for x in (-.22,0,.22):
        rod(k,'Mullion','trim',(x,-.71,1.68),(x,-.71,2.58-.38*abs(x)),.025)
        for side in (-1,1):
            rod(k,'Branching tracery','trim',(x,-.71,2.42),(x+side*.095,-.71,2.57),.016)
    box(k,'Ridge crest','bronze',0,.21,3.30,1.19,.095,.055)
    for x in (-.88,.88):
        for y in (-.53,.95):
            circle(k,'Engaged keep turret','trim',x,y,[(.16,.195),(2.59,.175),(2.69,.204)],16)
            cone_roof(k,x,y,2.68,.245,.51)
    k.kit.vertices[keep_start:]=[(x,y+.50,.1+(z-.1)*1.10) for x,y,z in k.kit.vertices[keep_start:]]
def orient(x,y,z,angle,lx,ly):
    return x+lx*cos(angle)-ly*sin(angle), y+lx*sin(angle)+ly*cos(angle), z

def pavilion_roof(k,x,y,z,w,d,h):
    """Four roof slopes sweep toward their lifted corners and meet a short ridge."""
    half_ridge = .28*w
    sections = 40 if w>1 else 20
    for side in range(4):
        outlines = [(-w/2,-d/2),(w/2,-d/2),(w/2,d/2),(-w/2,d/2)]
        a,b=outlines[side],outlines[(side+1)%4]
        e=[(-half_ridge,0),(half_ridge,0),(half_ridge,0),(-half_ridge,0)]
        c,f=e[side],e[(side+1)%4]
        verts=[]
        for j in range(9):
            t=j/8
            for i in range(sections+1):
                s=i/sections
                u,v=a[0]*(1-s)+b[0]*s,a[1]*(1-s)+b[1]*s
                uu,vv=c[0]*(1-s)+f[0]*s,c[1]*(1-s)+f[1]*s
                uplift=h*.37*abs(2*s-1)**4
                roll=(.010 if i%2==0 else -.004)*min(1,w)
                verts.append((x+u*(1-t)+uu*t,y+v*(1-t)+vv*t,
                              z+h*t**1.55+(1-t)*uplift+roll*(1-t)))
        faces=[(j*(sections+1)+i,j*(sections+1)+i+1,(j+1)*(sections+1)+i+1,(j+1)*(sections+1)+i)
               for j in range(8) for i in range(sections)]
        mesh(k,'Fluted glazed tile slopes',verts,faces,'tile')
        for i in range(0,sections,2):
            rod(k,'Eave tile end','tile',verts[i],verts[i+2],.021 if w>1 else .014)
        for j in range(8):
            rod(k,'Golden hip roll','bronze',verts[j*(sections+1)],verts[(j+1)*(sections+1)],.023)
        for j0 in (0,sections+1,2*(sections+1)):
            ax,ay,az=verts[j0]
            circle(k,'Ridge figurine','bronze',ax,ay,[(az,.031),(az+.060,.025),(az+.10,.006)],8)
    rod(k,'Crested ridge','bronze',(x-half_ridge,y,z+h),(x+half_ridge,y,z+h),.037)

def build_east(k):
    k=Palette(k)
    rect(k,'Rammed plinth','stone',0,.02,[(0,4.82,4.48),(.13,4.76,4.44)])
    for x,y,w,d in ((-1.42,.05,1.92,4.28),(1.42,.05,1.92,4.28),(0,.63,1.16,3.14)):
        rect(k,'Battered grey brick rampart','brick',x,y,[(.1,w,d),(.94,w-.19,d-.14),(1.13,w-.19,d-.14)])
        rect(k,'White granite coping','trim',x,y,[(1.08,w-.13,d-.07),(1.19,w-.1,d-.05)])
    for side in (-1,1):
        bond(k,side*2.355,.04,.14,side*pi/2,3.87,6,11,.145,'brick',.014)
        bond(k,side*1.42,-2.082,.14,0,1.75,6,7,.145,'brick',.010)
    arch(k,'Barbican vault','trim',0,-2.49,.13,.51,.90,.74,'round')
    for side in (-1,1):
        for i in range(9):
            a=(i+.5)*pi/20
            x,y,rot=side*(.48+.63*sin(a)),-1.85-.63*cos(a),side*a
            box(k,'Curving barbican face','brick',x,y,.60,.19,.28,1.,rot)
            box(k,'Barbican limestone coping','trim',x,y,1.13,.19,.30,.095,rot)
            if i%2==0: box(k,'Barbican rail pier','trim',x,y,1.22,.10,.13,.16,rot)
        bx,by=side*(.48+.88*sin(.53)),-1.85-.88*cos(.53)
        rod(k,'Wall mounted banner bracket','bronze',(bx-side*.10,by+.18,1.12),(bx,by,1.28),.038)
        flags(k,bx,by,1.26,.25,.68,side*.53)
        for j in range(5):
            dx=(j+.5)*.098
            top=.54+.47*sqrt(1-(dx/.51)**2)
            box(k,'Vermilion studded gate leaf','lacquer',side*dx,-2.428,(top+.13)/2,.095,.085,top-.13)
            for z in (.32,.51,.70,.85):
                if z<top-.045: ball(k,'Brass plum nail','bronze',(side*dx,-2.477,z),(.027,.020,.027))
    for i in range(8): box(k,'Axial processional stair','trim',0,-1.62+i*.085,1.125+i*.030,1.0,.105,.12)
    for x in (-1.82,1.82):
        for y in (-1.53,1.59):
            rect(k,'Corner tower plinth','trim',x,y,[(1.15,.75,.75),(1.26,.70,.70)])
            box(k,'Ivory plaster watch chamber','trim',x,y,1.48,.58,.60,.49)
            for dx in (-.26,.26):
                for dy in (-.26,.26):
                    circle(k,'Lacquer support','cinnabar',x+dx,y+dy,[(1.24,.043),(1.79,.043)],10)
            for dx in (-.125,.125): box(k,'Lattice light','dark',x+dx,y-.304,1.50,.15,.03,.22)
            pavilion_roof(k,x,y,1.75,.92,.86,.37)
    for s in (-1,1):
        for i in range(8):
            y=-1.21+i*.34
            box(k,'Tile capped battlement','brick',s*2.22,y,1.28,.16,.20,.22)
        for i in range(4): box(k,'Frontal step merlon','brick',s*(.62+i*.32),-2.01,1.28,.20,.16,.20)
    for side in (-1,1):
        for i in range(10):
            y=-1.35+i*.30
            box(k,'Stone gallery baluster','trim',side*2.22,y,1.32,.082,.09,.24)
            box(k,'Stone gallery handrail','trim',side*2.22,y,1.44,.09,.313,.057)
    rect(k,'Palace terrace','trim',0,.24,[(1.12,2.65,1.96),(1.35,2.52,1.85)])
    for z,w,d,h in ((1.35,2.27,1.54,.53),(2.13,1.58,1.04,.36)):
        box(k,'Palace plaster screen','trim',0,.24,z+h*.5,w*.85,d*.85,h)
        for side in (-1,1):
            for i in range(7):
                x,y=(i/6-.5)*w,.24+side*d/2
                circle(k,'Vermilion colonnade','lacquer',x,y,[(z,.061),(z+h,.056)],12)
                for j in range(3):
                    box(k,'Tiered bracket arm','bronze' if j==2 else 'cinnabar',x,y,z+h-.10+j*.047,
                        .093+.055*j,.10+.045*j,.049)
                if i<6:
                    for m in range(3):
                        box(k,'Vermilion lattice stiles','cinnabar',x+(m+1)*w/24,.24+side*d*.428,z+h*.54,.019,.026,h*.72)
        pavilion_roof(k,0,.24,z+h,w+.54,d+.52,.52 if w>2 else .55)
    for x in (-.85,.85): flags(k,x,-.58,1.83,.20,.39)
    box(k,'Golden gate tablet border','bronze',0,-.60,1.84,.59,.065,.16)
    box(k,'Tablet enamel','team',0,-.64,1.84,.52,.018,.11)

def tent(k,x,y,z,r,h):
    n=72
    rings=[]
    for height,rad in ((0,1),(.05,1.02),(.36,1),(.41,1.09),(.46,1.06),(.63,.68),(.83,.36),(.92,.22),(1,.12)):
        rings.append([(x+r*rad*(1+.019*cos(i*pi/2))*cos(i*TAU/n),
                       y+r*rad*(1+.019*cos(i*pi/2))*sin(i*TAU/n),
                       z+h*height) for i in range(n)])
    surface(k,'Pleated felt pavilion','felt',rings)
    for i in range(24):
        a=i*TAU/24
        for h1,h2,r1,r2 in ((.44,.62,1.08,.70),(.62,.83,.70,.37),(.83,1,.37,.12)):
            rod(k,'Gilded tent seams','bronze',(x+r*r1*cos(a),y+r*r1*sin(a),z+h*h1),
                (x+r*r2*cos(a),y+r*r2*sin(a),z+h*h2),.018)
        a1,a2=a-pi/24,a+pi/24
        pp=[(x+r*1.08*cos(ai),y+r*1.08*sin(ai),z+h*hh) for ai,hh in ((a1,.44),(a2,.44),(a2,.36),(a,.275),(a1,.36))]
        mesh(k,'Dyed scalloped lambrequin',pp,[(0,1,2,3,4)],'team' if i%4==0 else 'bronze')
    for z0,z1,r0,r1 in ((.36,.46,1.08,1.08),(.64,.69,.67,.59),(.86,.89,.33,.29)):
        circle(k,'Broad madder ceremonial sash','madder',x,y,[(z+h*z0,r*r0),(z+h*z1,r*r1)],72)
        for t,rr in ((z0,r0),(z1,r1)):
            circle(k,'Gilt woven selvedge','bronze',x,y,[(z+h*t-.012,r*rr+.01),(z+h*t+.012,r*rr+.01)],72)
    for i in range(36):
        a=i*TAU/36
        for j in range(4):
            t=a+j*TAU/144
            zz=z+h*(.41+.030*sin(j*pi/2))
            uu=t+TAU/144
            rod(k,'Woven wave applique','bronze',(x+1.091*r*cos(t),y+1.091*r*sin(t),zz),
                (x+1.091*r*cos(uu),y+1.091*r*sin(uu),z+h*(.41+.030*sin((j+1)*pi/2))),.012)
    for h0,rr in ((.09,1.025),(.39,1.07),(.96,.21)):
        circle(k,'Woven gilded binding','bronze',x,y,[(z+h*h0,r*rr),(z+h*(h0+.021),r*rr)],64)
    circle(k,'Pavilion peak collar','bronze',x,y,[(z+h-.04,.18),(z+h+.03,.15),(z+h+.18,.023)],20)

def build_steppe(k):
    k=Palette(k)
    shape=[(-1.24,-2.15),(1.24,-2.15),(2.18,-1.22),(2.18,1.20),
           (1.24,2.15),(-1.24,2.15),(-2.18,1.2),(-2.18,-1.22)]
    surface(k,'Trampled earth court','ground',[[(x*1.09,y*1.09,z) for x,y in shape] for z in (0,.13)])
    for i,(a,b) in enumerate(zip(shape,shape[1:]+shape[:1])):
        dx,dy=b[0]-a[0],b[1]-a[1]
        theta=atan2(dy,dx)
        for u,v in (((0,.30),(.70,1)) if i==0 else ((0,1),)):
            length=(v-u)*sqrt(dx*dx+dy*dy)
            x,y=a[0]+dx*(u+v)/2,a[1]+dy*(u+v)/2
            px,py,_=orient(x,y,0,theta,0,-.19)
            bond(k,px,py,.105,theta,length,5,max(2,round(length/.24)),.086,'stone',.010)
            box(k,'Rammed earth wall', 'earth',x,y,.39,length,.34,.56,theta)
            for tier in (.53,.79,1.03):
                pts=[orient(x,y,tier,theta,t*length,.02) for t in (-.5,.5)]
                rod(k,'Horizontal timber tie','wood',*pts,.06)
            count=max(2,round(length/.14))
            for j in range(count):
                xx,yy,_=orient(x,y,0,theta,((j+.5)/count-.5)*length,-.086)
                top=1.13+.07*cos(j*4.1)
                circle(k,'Uneven split palisade','wood',xx,yy,[(.40,.084),(top-.16,.082),(top,.012)],10)
    for x in (-1.72,1.72):
        for y in (-1.70,1.70):
            for dx in (-.23,.23):
                for dy in (-.23,.23):
                    rect(k,'Battered tower footing','stone',x+dx*1.15,y+dy*1.15,[(0,.27,.27),(.13,.25,.25),(.32,.16,.16)])
                    rod(k,'Trestle legs','wood',(x+dx*1.15,y+dy*1.15,.13),(x+dx,y+dy,1.52),.055)
                    rod(k,'Lodge uprights','wood',(x+dx,y+dy,1.27),(x+dx,y+dy,1.86),.043)
                rod(k,'Diagonal watch brace','wood',(x+dx,y-.23,.41),(x-dx,y-.23,1.2),.035)
            box(k,'Raised sentry deck','wood',x,y,1.24,.70,.70,.13)
            for side in (-1,1): box(k,'Watch shelter sides','wood',x+side*.28,y,1.40,.069,.58,.20)
            rect(k,'Felt watch cap','felt',x,y,[(1.83,.78,.74),(2.11,.26,.20)])
    circle(k,'Raised khan dais','stone',0,.30,[(.12,1.59),(.29,1.55),(.54,1.46),(.63,1.48)],16,pi/16)
    drums(k,0,.30,.25,1.52,2,36,'earth')
    tent(k,0,.30,.63,1.26,1.87)
    for i in range(5):
        box(k,'Processional stone step','stone',0,-1.04-.105*i,.18+.046*(4-i),.70,.16,.10+.06*(4-i))
    # Felt porch shelters the entrance into the screen of the khan's tent.
    for x in (-.34,.34):
        rod(k,'Tent entry poles','wood',(x,-1.17,.49),(x,-1.17,1.43),.043)
    rect(k,'Striped entry awning','team',0,-1.00,[(1.39,.86,.54),(1.56,.50,.25)])
    for s in (-1,1):
        for y in (-1.35,.75):
            x=s*1.57
            rod(k,'Wolf standard pole','bronze',(x,y,.14),(x,y,1.98),.046)
            flags(k,x,y-.03,1.59,.29,.48)
            ball(k,'Cast wolf head','bronze',(x,y,1.98),(.122,.18,.12))
            ball(k,'Wolf muzzle','bronze',(x,y-.13,1.95),(.082,.135,.070))
            for ear in (-1,1):
                circle(k,'Wolf ears','bronze',x+.07*ear,y+.052,[(2.05,.047),(2.16,.009)],8)
        x=s*.84
        circle(k,'Drum stand','wood',x,-1.49,[(.12,.12),(.33,.10),(.38,.21)],12)
        circle(k,'War drum body','cinnabar',x,-1.49,[(.36,.19),(.53,.24),(.72,.20)],24)
        circle(k,'Rawhide drumhead','felt',x,-1.49,[(.70,.21),(.74,.21)],24)
        for j in range(12):
            a=j*TAU/12
            rod(k,'Laced drum hide','bronze',(x+.20*cos(a),-1.49+.20*sin(a),.38),
                (x+.21*cos(a+.21),-1.49+.21*sin(a+.21),.71),.012)
        circle(k,'Bronze firestand','bronze',s*1.15,-.91,[(.13,.14),(.20,.10),(.52,.068),(.65,.20)],16)
        circle(k,'Hearth flame','amber',s*1.15,-.91,[(.63,.12),(.74,.12),(.92,.012)],9)
def battlement(k,x,y,z,a,size):
    for level in range(3):
        box(k,'Stepped Almohad merlon','sand',x,y,z+.055+level*.084,
            size*(1-level*.24),.19,.097,a)

def build_desert(k):
    k=Palette(k)
    rect(k,'Desert acropolis footing','earth',0,0,[(0,4.80,4.75),(.12,4.72,4.67)])
    for side in (-1,1):
        bond(k,side*2.23,0,.135,side*pi/2,3.46,5,11,.18,'sand',.014)
        bond(k,side*1.43,-2.238,.14,0,1.11,5,4,.18,'sand',.014)
    for x,y,w,d in ((-2.0,0,.40,3.85),(2.0,0,.40,3.85),(0,1.98,3.92,.42),
                    (-1.43,-1.97,1.20,.46),(1.43,-1.97,1.20,.46)):
        rect(k,'Battered ochre curtain','sand',x,y,[(.1,w+.23,d+.23),(.89,w,d),(1.08,w,d)])
        rect(k,'Parapet string course','sandtrim',x,y,[(1.02,w+.05,d+.05),(1.11,w+.06,d+.06)])
    for s in (-1,1):
        for i in range(9):
            battlement(k,s*2.02,-1.35+i*.34,1.1,pi/2,.25)
        for i in range(3):
            battlement(k,s*(.99+i*.29),-1.99,1.1,0,.22)
    for i in range(9):
        battlement(k,-1.36+i*.34,1.99,1.1,0,.25)
    for x in (-1.88,1.88):
        for y in (-1.85,1.85):
            rect(k,'Square alcazar bastion','sand',x,y,[(.1,.95,.94),(.51,.81,.80),(1.47,.73,.72),
                                                       (1.52,.84,.83),(1.68,.84,.83)])
            for side in (-1,1): bond(k,x,y+side*.410,.19,0,.71,5,3,.19,'sand',-side*.007)
            for z in (.57,1.45,1.60):
                box(k,'Tower stone frieze','sandtrim',x,y,z,.807,.80,.058)
            for s in (-1,1):
                for j in (-1,0,1):
                    battlement(k,x+j*.265,y+s*.32,1.67,0,.20)
                battlement(k,x+s*.32,y,1.67,pi/2,.20)
            for z,rr in ((1.44,.825),(.73,.795)):
                box(k,'Cobalt zellij band','cobalt',x,y,z,rr,rr,.081)
                for q in range(7):
                    box(k,'Glazed inset tessera','turquoise',x+(q-3)*.11,y-rr/2-.005,z,.040,.020,.042)
            for dx in (-.156,.156):
                arch(k,'Keyhole tower slit','sandtrim',x+dx,y-.381,.94,.048,.26,.024,'horse',True)
    for x in (-.89,0,.89):
        rect(k,'Alcazar gate pier','sand',x,-1.91,[(.10,.28,.80),(1.40,.22,.69),(1.53,.27,.72)])
    for x in (-.44,.44):
        for i in range(7):
            for j in range(2):
                box(k,'Azulejo gate frieze','cobalt' if (i+j)%2 else 'turquoise',x+(i-3)*.115,-2.268,1.34+j*.060,.112,.025,.056)
        arch(k,'Horseshoe entrance','sandtrim',x,-2.24,.11,.34,1.15,.68,'horse')
        box(k,'Gatehouse frieze','tile',x,-1.91,1.44,.85,.70,.17)
        for i in range(3):
            battlement(k,x-.27+i*.27,-2.20,1.54,0,.195)
    for x in (-.88,.88):
        flags(k,x,-2.30,1.34,.19,.61)
    circle(k,'Octagonal audience hall','sand',0,.31,[(.1,1.44),(.55,1.34),(1.37,1.31),(1.46,1.35)],8,pi/8)
    for i in range(20):
        a=i*TAU/20
        xx,yy=1.33*cos(a),.31+1.33*sin(a)
        box(k,'Shadow behind horseshoe gallery','dark',xx,yy,1.12,.06,.19,.38,a)
        circle(k,'Arcaded courtyard pillar','sandtrim',1.35*cos(a+.12),.31+1.35*sin(a+.12),[(.89,.043),(1.27,.038),(1.35,.067)],12)
    circle(k,'Turquoise gallery sill','tile',0,.31,[(1.43,1.36),(1.51,1.35),(1.57,1.20)],8,pi/8)
    circle(k,'Lantern drum','sandtrim',0,.31,[(1.52,1.15),(2.05,1.13),(2.13,1.16)],16,pi/16)
    for i in range(24):
        a=i*TAU/24
        xx,yy=1.145*cos(a),.31+1.145*sin(a)
        box(k,'Gallery recess','dark',xx,yy,1.80,.075,.12,.31,a)
        circle(k,'Slender engaged gallery column','sand',1.155*cos(a+.10),.31+1.155*sin(a+.10),
               [(1.54,.046),(1.60,.040),(2.02,.039),(2.07,.053)],12)
    for t in range(12):
        n=120
        rings=[]
        for j in (0,.12,.98):
            a=(t+j)*pi/24
            rr=1.20*cos(a)*(1+.10*sin(2*a))
            rings.append([(rr*(1+.017*cos(i*TAU/5))*cos(i*TAU/n),
                           .31+rr*(1+.017*cos(i*TAU/5))*sin(i*TAU/n),
                           2.10+1.12*sin(a)+(.014 if j==.12 else 0)) for i in range(n)])
        surface(k,'Fluted glazed dome','turquoise' if t not in (0,10) else 'bronze',rings,False)
    for i in range(24):
        a=i*TAU/24
        def dome(t):
            r=1.22*cos(t)*(1+.10*sin(2*t))
            return r*cos(a),.31+r*sin(a),2.115+1.12*sin(t)
        for j in range(10):
            rod(k,'Gilded dome rib','bronze',dome(j*pi/20),dome((j+1)*pi/20),.017)
    circle(k,'Gilded finial','bronze',0,.31,[(3.20,.065),(3.31,.10),(3.39,.040),(3.53,.013)],20)

class Palette:
    specs = {
        'stone':('Abbey ashlar','#b9ae94','masonry'), 'ground':('Paved courtyard','#796d59','stone'),
        'trim':('Dressed limestone','#c9bfa5','masonry'), 'slate':('Storm blue slate','#485875','shingle'),
        'bronze':('Gilt bronze','#c89243','gilt_bronze'), 'dark':('Shadowed recess','#302c28','wood'),
        'iron':('Wrought iron','#403e3b','cast_iron'), 'brick':('Imperial blue brick','#626e73','masonry'),
        'cinnabar':('Cinnabar lacquer','#9c3427','wood'), 'tile':('Jade glazed tile','#397969','glazed_tile'),
        'wood':('Weathered larch','#75513b','wood'), 'felt':('Ivory woven felt','#d8c29b','cloth'),
        'earth':('Rammed earth','#a18161','earth'), 'sand':('Ochre fortress masonry','#c69458','masonry'),
        'sandtrim':('Golden limestone','#dab680','stone'), 'turquoise':('Turquoise glazed tile','#318c92','glazed_tile'),
        'madder':('Madder woven sash','#9c332c','silk'), 'cobalt':('Cobalt zellij','#285989','glazed_tile'),
        'lacquer':('Palace vermilion','#bc3d2d','wood'), 'amber':('Amber brazier','#ff973b','emissive')}
    def __init__(self, kit):
        self.kit=kit
        self.keys={'team':kit.team}
    def material(self,key):
        if key not in self.keys:
            self.keys[key]=self.kit.mat(*self.specs[key])
        return self.keys[key]

def mesh(k,name,verts,faces,mat): k.kit.mesh(name,verts,faces,k.material(mat))
def box(k,name,mat,x,y,z,w,d,h,a=0): k.kit.box(name,(x,y,z),(w,d,h),k.material(mat),rot=a)
def rod(k,name,mat,a,b,r): k.kit.beam(name,a,b,r,k.material(mat),n=8)
def ball(k,name,mat,where,radii): k.kit.ball(name,where,radii,k.material(mat),n=12,lat=8)
