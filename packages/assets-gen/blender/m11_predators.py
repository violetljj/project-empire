"""Continuous shoulder-to-snout sculpts, painted coats and weighted quadruped anatomy."""

from math import cos, exp, pi, sin, tau

from mathutils import Vector

from common_utils import make_pbr_material
from gen_wave4_animals import AnimalMesh, tube
from pbr_craft import finish_pbr
from m11_predator_motion import animate


# y, half-breadth, belly, middle, dorsal crest. A single hide runs over the neck and brow.
BODY = {
    'wild_boar': [
        (.45,.032,.31,.37,.43),(.40,.135,.23,.37,.52),(.30,.186,.20,.38,.56),
        (.15,.206,.19,.39,.58),(-.02,.220,.17,.40,.65),(-.16,.222,.18,.40,.69),
        (-.29,.190,.21,.41,.65),(-.37,.151,.245,.41,.56),(-.46,.129,.262,.391,.510),
        (-.53,.102,.257,.361,.448),(-.62,.079,.245,.325,.391),(-.704,.058,.255,.306,.349)],
    'gray_wolf': [
        (.434,.033,.36,.44,.515),(.38,.119,.30,.455,.56),(.28,.153,.285,.47,.595),
        (.14,.131,.33,.477,.601),(.02,.137,.31,.48,.614),(-.135,.163,.26,.473,.644),
        (-.23,.162,.24,.466,.655),(-.32,.146,.30,.47,.634),(-.405,.120,.376,.484,.610),
        (-.47,.111,.398,.49,.595),(-.529,.090,.394,.477,.54),(-.60,.057,.395,.447,.497),
        (-.682,.039,.397,.427,.455)],
    'brown_bear': [
        (.475,.043,.27,.41,.545),(.427,.177,.18,.42,.59),(.335,.226,.164,.43,.625),
        (.205,.24,.164,.438,.633),(.083,.232,.174,.461,.657),(-.032,.244,.166,.48,.735),
        (-.15,.250,.162,.486,.770),(-.255,.230,.18,.482,.72),(-.344,.20,.252,.496,.658),
        (-.435,.164,.334,.517,.650),(-.51,.144,.351,.510,.617),
        (-.576,.115,.346,.475,.556),(-.642,.091,.356,.442,.508),(-.705,.065,.367,.424,.46)],
    'desert_lion': [
        (.45,.054,.34,.445,.525),(.39,.148,.264,.45,.595),(.277,.165,.27,.461,.605),
        (.12,.140,.310,.474,.595),(-.005,.150,.284,.474,.607),(-.133,.169,.240,.47,.619),
        (-.229,.174,.248,.487,.648),(-.307,.152,.348,.546,.686),
        (-.403,.145,.419,.58,.714),(-.496,.127,.438,.594,.716),
        (-.551,.112,.433,.555,.649),(-.606,.084,.46,.546,.602),(-.648,.06,.478,.533,.560)],
}

# Pelage tones are authored in display space, from sunlit saddle down to legs and lip.
COATS = {
    'wild_boar': ('82604a','583f37','a68260','674d42','b78870'),
    'gray_wolf': ('a69f91','686764','dfd3b9','b1a697','e9dcc4'),
    'brown_bear': ('946642','674637','b48658','805840','bd936d'),
    'desert_lion': ('c39756','a87a45','e1bb76','bf955d','ecd6a2'),
}
DETAIL = {'mane':'664a37','mane_gold':'97704a','mane_dark':'513a31','ivory':'ead2a3',
          'nose':'3e3433','mouth':'493432','ear_in':'ac8371','pupil':'25282a',
          'iris':'c59b4a','light':'f8ead4','hoof':'50413a','sole':'786451'}
SIZE = {'wild_boar':1.12,'gray_wolf':1.25,'brown_bear':1.52,'desert_lion':1.44}


def pigment(mesh,kind):
    colors = {**DETAIL, **dict(zip(('coat','saddle','sun','leg','muzzle'),COATS[kind]))}
    for name,code in colors.items():
        rgb=[int(code[i:i+2],16)/255 for i in (0,2,4)]
        linear=[c/12.92 if c<=.04045 else ((c+.055)/1.055)**2.4 for c in rgb]
        mesh.palette[name]=make_pbr_material('MAT_PELT_'+name,(*linear,1))


def blob(brush,center,radii,color,sides=8):
    x,y,z=center
    a,b,c=radii
    brush.loft([(x,y,z+c*h,a*r,b*r) for h,r in
                ((-.99,.12),(-.63,.77),(0,1),(.63,.77),(.99,.12))],color,sides)


def profile(stations,y):
    for i in range(1,len(stations)):
        if y >= stations[i][0] or i==len(stations)-1:
            a,b=stations[i-1],stations[i]
            t=min(1,max(0,(a[0]-y)/(a[0]-b[0])))
            return [v+(w-v)*t for v,w in zip(a[1:],b[1:])]


def hide_point(stations,y,angle):
    width,floor,mid,top=profile(stations,y)
    h=sin(angle)
    return Vector((width*cos(angle),y,mid+(top-mid if h>=0 else mid-floor)*h))


def hide(mesh,kind,weights):
    b=mesh.brush('Spine')
    stations=BODY[kind]
    n=20
    start=len(mesh.vertices)
    b.sections([[hide_point(stations,y,i*tau/n) for i in range(n)] for y,*_ in stations],'coat')
    for i in range(start,len(mesh.vertices)):
        y=mesh.vertices[i].y
        if y<-.34: weights[i]=('Neck','Head',min(1,(-.34-y)/.13))
        else: weights[i]=('Spine','Neck',min(1,max(0,(-.13-y)/.21)))


def paint_hide(obj,mesh,kind,count,scale):
    # Paint the coat *through* the surface vertices, so the mantle and cheek mask
    # feather continuously across the shoulders and keep the atlas' occlusion.
    layer=obj.data.color_attributes['Pigment'].data
    def tint(name):
        return Vector(mesh.palette[name].node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value[:3])
    coat,saddle,sun,lip=map(tint,('coat','saddle','sun','muzzle'))
    def smooth(v):
        t=max(0,min(1,v))
        return t*t*(3-2*t)
    shades=[]
    for vertex in mesh.vertices[:count]:
        x,y,z=vertex/scale
        _,floor,mid,top=profile(BODY[kind],y)
        h=(z-mid)/(top-mid if z>mid else mid-floor)
        color=coat.lerp(saddle,smooth((h-.21)/.77))
        color=color.lerp(sun,.74*smooth((-h-.01)/.88))
        if kind=='gray_wolf':
            cheek=exp(-((y+.47)/.14)**2)*smooth((.62-h)/.61)
            color=color.lerp(lip,.90*cheek)
        elif kind=='brown_bear':
            color=color.lerp(lip,.78*smooth((-y-.47)/.16))
        elif kind=='desert_lion':
            color=color.lerp(lip,.74*smooth((-y-.52)/.12)*smooth((.48-h)/.65))
        shades.append(color)
    for loop in obj.data.loops:
        if loop.vertex_index<count:
            old=layer[loop.index].color
            shade=shades[loop.vertex_index]
            layer[loop.index].color=(*(min(1,old[i]*shade[i]/coat[i]) for i in range(3)),1)


def eyes_and_ears(mesh,kind):
    stations=BODY[kind]
    bear=kind=='brown_bear'
    wolf=kind=='gray_wolf'
    boar=kind=='wild_boar'
    head=mesh.brush('Head')
    y={'wild_boar':-.482,'gray_wolf':-.503,'brown_bear':-.521,'desert_lion':-.52}[kind]
    w,lo,mid,top=profile(stations,y)
    for s,side in ((-1,'L'),(1,'R')):
        # Almond eyes slope over the orbit. The bright nose-side glint stays inset in the lid.
        loc=Vector((s*w*.94,y,mid+(top-mid)*.31))
        for wide,high,depth,tint in ((.028,.016,.002,'saddle'),(.019,.012,.005,'nose'),
                                     (.012,.010,.008,'iris'),(.007,.009,.011,'pupil')):
            rim=[loc+Vector((s*(depth-.34*wide*cos(a)),wide*cos(a),high*sin(a)+.17*wide*cos(a)))
                 for a in (i*tau/8 for i in range(8))]
            tip=loc+Vector((s*(depth+.004),0,0))
            head.solid([*rim,tip],[(i,(i+1)%8,8) for i in range(8)],tint)
        head.jewel(loc+Vector((s*.016,-.004,.003)),(.002,.003,.003),'light')
        ey=-.409 if boar or wolf else -.438
        wz=profile(stations,ey)
        base=Vector((s*wz[0]*.68,ey,wz[2]+(wz[3]-wz[2])*.73))
        name='Ear'+side
        mesh.bone(name,base,'Head')
        ear=mesh.brush(name)
        length=.142 if wolf else .122 if boar else .066
        # Rounded bowls on bears and cats; a high tapered ear on boar and wolf.
        outline=([(-.044,0),(-.041,.45),(-.022,.87),(.008,1),(.038,.82),(.050,.49),(.045,.08)]
                 if bear or kind=='desert_lion' else
                 [(-.046,0),(-.044,.44),(-.020,.85),(.010,1),(.037,.70),(.052,.22),(.044,.04)])
        rim=[base+Vector((s*(u+.048*v),.050*v,length*v)) for u,v in outline]
        center=base+Vector((s*.018,.005,length*.42))
        cup=[center+(p-center)*.72+Vector((0,-.006,0)) for p in rim]
        ear.sections([rim,cup],'saddle',(False,False))
        ear.solid(rim+[center+Vector((0,.044,0))],[(i,(i+1)%len(rim),len(rim)) for i in range(len(rim))],'coat')
        ear.solid(cup+[center+Vector((0,.011,0))],[(i,(i+1)%len(cup),len(cup)) for i in range(len(cup))],
                  'ear_in' if wolf or boar else 'mane_dark')


def muzzle(mesh,kind):
    b=mesh.brush('Head')
    y,w,low,z,high=BODY[kind][-1]
    boar=kind=='wild_boar'
    # The boar's flat, warm disc has two raised nostril rims. Cats have paired whisker pads.
    if boar:
        b.sections([[(r*cos(a),y+d,z+h*sin(a)) for a in (i*tau/12 for i in range(12))]
                    for d,r,h in ((.035,w*.91,.036),(.003,w*1.13,.045),(-.014,w*1.10,.041))],'ear_in')
        for s in (-1,1):
            blob(b,(s*.027,y-.015,z+.004),(.012,.003,.016),'nose',8)
            tube(b,[(s*.078,-.555,.294,.031,.028),(s*.107,-.577,.290,.027,.025),
                    (s*.137,-.596,.313,.022,.025),(s*.157,-.588,.352,.017,.016),
                    (s*.161,-.577,.393,.009,.008),(s*.156,-.565,.414,.001,.001)],'ivory',8)
    else:
        cat=kind=='desert_lion'
        if cat:
            for s in (-1,1):
                blob(b,(s*.038,y+.018,z-.012),(.048,.049,.030),'muzzle',8)
                for k in range(3):
                    b.jewel((s*(.05+.008*k),y-.018+.013*k,z-.010),(.003,.003,.003),'saddle')
        b.sections([[(r*cos(a)*(1+.23*sin(a)),y+d,z+h*sin(a)) for a in (i*tau/10 for i in range(10))]
                    for d,r,h in ((.021,w*.77,.023),(-.004,w*.89,.027),(-.019,w*.64,.019))],'nose')
    jaw=mesh.brush('Jaw')
    btm=low+.012
    tube(jaw,[(0,y+.18,btm+.014,w*1.02,.047),(0,y+.095,btm,w*.93,.037),
              (0,y+.040,btm+.005,w*.85,.027),(0,y+.007,btm+.016,w*.57,.013)],
         'leg' if boar else 'muzzle',10)
    if not boar:
        for s in (-1,1):
            tube(b,[(s*w*.75,y+.055,btm+.023,.006,.008),
                    (s*w*.77,y+.050,btm-.003,.001,.001)],'ivory',5)


def leg(mesh,kind,s,fore,weights):
    bear=kind=='brown_bear'
    boar=kind=='wild_boar'
    feline=kind=='desert_lion'
    name=('Fore' if fore else 'Hind')+('L' if s<0 else 'R')
    x=s*({'brown_bear':.161,'wild_boar':.145,'gray_wolf':.105,'desert_lion':.119}[kind])
    y=-.21 if fore else .30
    skew=s*(.037 if fore else -.043)
    hip=.46 if boar else .50
    width=.101 if bear else .079 if boar else .068 if feline else .055
    paw=.057 if bear else .043 if feline else .035
    knee=y+(.038 if fore else -.082)
    ankle=y+(.007 if fore else .078)
    mesh.bone(name,(x,y,hip),'Spine')
    mesh.bone(name+'Shank',(x,knee,.268),name)
    mesh.bone(name+'Paw',(x,ankle+skew,.081),name+'Shank')
    b=mesh.brush(name)
    # Continuous thigh, elbow/hock and pastern. Splayed toes sit on a single ground plane.
    start=len(mesh.vertices)
    b.loft([(x*sx,yy+skew*max(0,1-z/hip),z,width*rx,width*ry) for z,yy,rx,ry,sx in (
        (.061,ankle,.42,.54,1),(.113,ankle+.012,.44,.59,1),(.167,ankle+.014,.51,.68,1),
        (.218,(ankle+knee)/2,.57,.72,1),(.267,knee,.63,.81,1),
        (.349,y+(.031 if fore else -.063),.88,1.10,1),(.426,y+.014,1.03,1.31,1),
        (hip+.004,y,.83,1.00,.87),(hip+.039,y-.010,.27,.42,.63))],
        'leg' if bear or boar else 'coat',9)
    for i in range(start,len(mesh.vertices)):
        h=mesh.vertices[i].z
        if h<.112: weights[i]=(name+'Shank',name+'Paw',max(0,min(1,(.118-h)/.069)))
        else: weights[i]=(name,name+'Shank',max(0,min(1,(.326-h)/.111)))
    foot=mesh.brush(name+'Paw')
    yy=ankle+skew
    if boar:
        for t in (-1,1):
            foot.loft([(x+t*.016,yy+d,z,rx,ry) for d,z,rx,ry in
                       ((-.024,0,.017,.040),(-.024,.012,.019,.045),(-.012,.043,.018,.037),(0,.087,.011,.018))],'hoof',7)
    else:
        foot.loft([(x,yy+d,z,paw*w,paw*l) for d,z,w,l in
                  ((-.019,0,.89,1.14),(-.030,.020,1.04,1.32),(-.018,.053,.94,1.16),(.002,.088,.62,.73))],
                  'leg' if bear else 'sun',9)
        for t in (-1,0,1):
            xx=x+t*paw*.52
            ty=yy-paw*(1.22-.18*abs(t))
            blob(foot,(xx,ty,.021),(.31*paw,.55*paw,.020),'leg' if bear else 'sun',6)
            if bear:
                tube(foot,[(xx,ty-.010,.021,.006,.008),(xx,ty-.032,.011,.003,.004),
                           (xx,ty-.039,.003,.001,.001)],'ivory',5)


def pelage(mesh,kind):
    b=mesh.brush('Neck')
    if kind=='desert_lion':
        # A continuous bell of hair drapes to the breastbone; scallops and layered locks
        # carry the sweep down and back around the cheeks without hiding the eyes.
        levels=[(-.510,.584,.141,.117),(-.46,.571,.175,.185),(-.371,.564,.205,.219),
                (-.281,.532,.205,.229),(-.202,.527,.182,.181),(-.143,.517,.149,.140)]
        rings=[]
        for j,(y,z,w,h) in enumerate(levels):
            ring=[]
            for i in range(40):
                a=i*tau/40
                swept=a+.17*sin(j*.77+a)
                folds=.058*cos(10*swept)+.034*cos(14*swept+.7)
                scallop=cos(10*swept-.75*j)*.023
                ring.append((w*(1+folds)*cos(a),y+scallop,z+h*(1+folds)*sin(a)))
            rings.append(ring)
        b.sections(rings,'mane')
        return len(rings),40
    elif kind=='wild_boar':
        # Razorback bristles grow from a continuous crest; tapered ends break the skyline.
        b=mesh.brush('Spine')
        for row in range(15):
            y=-.389+.043*row
            env=sin(pi*(row+.5)/15)**.72
            points=[]
            for side in (-1,-.5,0,.5,1):
                a=pi/2+side*.54
                for t,w in ((0,0),(.038,.051),(.068,.066)):
                    p=hide_point(BODY[kind],y+t,a)
                    p.z+=env*(1-abs(side)**1.3)*w-.007-abs(side)*.004
                    p.y+=.013*(1-abs(side))
                    points.append(p)
            faces=[(k,k+3,k+4,k+1) for k in range(12) if k%3<2]
            b.surface(points,[f[::-1] for f in faces],'mane')
    else:
        for s in (-1,1):
            for j in range(6):
                # Long overlapping cheek feathers follow the direction of the coat.
                y=-.446+.019*(j%2)
                a=.67-j*.23
                rows=[]
                for t,w,r in ((0,.105,-.014),(.037,.14,.005),(.092,.095,.013),(.136,.008,.021)):
                    row=[]
                    for k in (-1,0,1):
                        ang=a+k*w-t*3
                        n=Vector((s*cos(ang),0,sin(ang)))
                        p=hide_point(BODY[kind],y+t,ang if s>0 else pi-ang)
                        row.append(p+n*(r*(1-abs(k)*.7)-.003))
                    rows+=row
                fs=[(k,k+3,k+4,k+1) for k in range(9) if k%3<2]
                b.surface(rows,fs if s>0 else [f[::-1] for f in fs],'coat')
    return 0,0


def tail(mesh,kind):
    paths={
        'wild_boar':[(0,.39,.447,.032),(.012,.46,.438,.021),(.018,.51,.395,.015),(.027,.54,.36,.019),(.03,.57,.339,.002)],
        'gray_wolf':[(0,.353,.471,.061),(.004,.454,.407,.075),(.02,.551,.334,.078),
                     (.052,.646,.231,.067),(.076,.731,.161,.042),(.084,.761,.135,.004)],
        'brown_bear':[(0,.414,.405,.051),(.012,.484,.411,.035),(.020,.516,.384,.008)],
        'desert_lion':[(0,.39,.469,.035),(.009,.490,.434,.025),(.022,.559,.334,.021),
                       (.040,.649,.233,.018),(.084,.731,.181,.017),(.134,.785,.167,.030),
                       (.151,.817,.139,.043),(.163,.858,.100,.028),(.15,.879,.064,.002)]}
    points=paths[kind]
    mesh.bone('Tail',points[0][:3],'Spine')
    mid=len(points)//2
    mesh.bone('TailTip',points[mid][:3],'Tail')
    for name,part in (('Tail',points[:mid+1]),('TailTip',points[mid:])):
        tube(mesh.brush(name),[(x,y,z,r,r*1.12) for x,y,z,r in part],
             'mane_dark' if kind=='desert_lion' and name=='TailTip' else 'saddle',8)


def build_predator(kind):
    mesh=AnimalMesh(kind)
    pigment(mesh,kind)
    mesh.bone('Root',(0,0,.27))
    mesh.bone('Spine',(0,.16,.43),'Root')
    mesh.bone('Neck',(0,-.19,.47),'Spine')
    mesh.bone('Head',(0,-.405,.50),'Neck')
    y,w,low,z,high=BODY[kind][-1]
    mesh.bone('Jaw',(0,y+.177,low+.044),'Head')
    weights={}
    hide(mesh,kind,weights)
    hide_count=len(mesh.vertices)
    eyes_and_ears(mesh,kind)
    muzzle(mesh,kind)
    mane_start=len(mesh.vertices)
    mane_rows,mane_cols=pelage(mesh,kind)
    tail(mesh,kind)
    for s in (-1,1):
        for fore in (True,False):
            leg(mesh,kind,s,fore,weights)
    length=max(v.y for v in mesh.vertices)-min(v.y for v in mesh.vertices)
    scale=SIZE[kind]/length
    for p in mesh.vertices: p*=scale
    for p,_ in mesh.bones.values(): p*=scale
    rig=mesh.assemble()
    obj=rig.children[0]
    groups=obj.vertex_groups
    for name in mesh.bones:
        if groups.get(name) is None: groups.new(name=name)
    for i,(a,b,w) in weights.items():
        for entry in list(obj.data.vertices[i].groups): groups[entry.group].remove([i])
        if w<1: groups[a].add([i],1-w,'REPLACE')
        if w>0: groups[b].add([i],w,'REPLACE')
    profiles={'nose':'skin','mouth':'skin','ear_in':'skin','ivory':'leather',
              'pupil':'berry_skin','iris':'berry_skin','light':'berry_skin','hoof':'leather'}
    finish_pbr(obj,[profiles.get(t,'hair' if t.startswith('mane') else 'fur') for t in mesh.face_materials])
    paint_hide(obj,mesh,kind,hide_count,scale)
    from m11_predator_pelt import brush_pelt
    brush_pelt(obj,kind,hide_count,mane_start,mane_rows,mane_cols)
    animate(rig,kind,scale)
