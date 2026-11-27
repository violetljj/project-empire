"""The downland ewe and summer sika. One continuous painted hide from rump to poll."""

from math import atan2, cos, pi, sin, tau
import sys

sys.dont_write_bytecode = True

import bpy
import numpy as np
from mathutils import Vector

from common_utils import make_pbr_material
from gen_wave4_animals import AnimalMesh, eye, transverse, tube
from gen_wave7_core_remaster import animal_motion
from pbr_craft import UV_NAME, finish_pbr, noise, painted_material


PIGMENTS = {
    'coat': ('ffffff', 'fur'), 'fleece': ('ffffff', 'fleece'),
    'coal': ('362c2a', 'fur'), 'umber': ('59443a','fur'), 'cheek': ('785a46', 'fur'),
    'blush': ('af7d6d','skin'), 'velvet': ('50352b','fur'), 'chestnut': ('aa6f43', 'fur'),
    'throat': ('e8cba1', 'fur'), 'ebony': ('282227','skin'), 'iris': ('95724b','skin'),
    'shine': ('f9ebca','skin'), 'horn': ('99683e','leather'), 'hornlip': ('c29968','leather'),
    'hoof': ('3e3231','leather'), 'hemp': ('9a4230','rope'), 'rim': ('e2b268','bronze'),
    'brass': ('c19548','bronze'), 'cavity': ('685036','bronze'),
}

# y, centre height, half breadth, loin/nape depth, belly/throat depth.
EWE = [( .254,.464,.013,.022,.024),(.244,.464,.086,.088,.100),
       (.204,.461,.142,.132,.149),(.135,.458,.166,.153,.165),
       (.042,.455,.173,.147,.174),(-.053,.452,.172,.145,.184),
       (-.136,.454,.165,.150,.181),(-.198,.474,.147,.141,.166),
       (-.234,.506,.134,.126,.145),(-.252,.554,.119,.114,.128),
       (-.268,.608,.101,.100,.111),(-.287,.659,.086,.081,.089),
       (-.305,.699,.068,.068,.064),(-.317,.714,.053,.045,.046)]
SIKA = [(.282,.482,.019,.040,.052),(.266,.494,.072,.100,.100),
        (.226,.502,.113,.128,.118),(.165,.507,.122,.129,.127),
        (.087,.500,.111,.120,.110),(.000,.494,.116,.114,.127),
        (-.099,.490,.126,.129,.143),(-.166,.500,.126,.122,.147),
        (-.212,.530,.109,.111,.122),(-.239,.588,.088,.091,.101),
        (-.264,.657,.071,.084,.082),(-.290,.726,.061,.067,.069),
        (-.313,.780,.054,.058,.058),(-.324,.804,.044,.050,.046)]


def srgb_to_linear(rgb):
    return np.where(rgb < .04045, rgb / 12.92, ((rgb+.055)/1.055)**2.4)


def interpolate(rows, t):
    """Cubic sections put the back, tucked stifle and throat on a common centreline."""
    x = np.clip(t, 0, 1)*(len(rows)-1)
    i = min(int(x),len(rows)-2)
    q = x-i
    a,b,c,d = (rows[max(0,min(len(rows)-1,i+j))] for j in (-1,0,1,2))
    return b + .5*q*((c-a)+q*(2*a-5*b+4*c-d+q*(3*(b-c)+d-a)))


def lock_wave(u,v):
    # Wide interlocking scallops give the silhouette its fleece; the narrower spiral
    # underneath is painted into the same UV space so a lock never slides on the skin.
    return (.43*np.sin(tau*(6.4*u+3*v)+.87*np.sin(tau*(5*v-2*u)))+
            .34*np.cos(tau*(7*v-2.5*u)+1.52*np.sin(tau*(3.1*u+v)))+
            .23*np.cos(tau*(8.1*u-4*v)+.66*np.cos(tau*(6*v+u))))


def body_point(rows,u,v,stag):
    y,z,width,ridge,belly = interpolate(rows,u)
    along = interpolate(rows,min(1,u+.002))[:2] - interpolate(rows,max(0,u-.002))[:2]
    dy,dz = along / np.linalg.norm(along)
    a = tau*v
    lift = cos(a)
    relief = 0 if stag else .017*lock_wave(u,v)*max(0,min(1,u*23,(1-u)*18))
    radius = (ridge if lift>0 else belly) + relief
    return Vector(((width+relief)*sin(a), y+dz*radius*lift, z-dy*radius*lift))


def hide(body,stag,chart):
    rows = np.array(SIKA if stag else EWE)
    cols, count = (16,21) if stag else (18,22)
    start = len(body.mesh.vertices)
    body.sections([[body_point(rows,i/(count-1),j/cols,stag) for j in range(cols)]
                   for i in range(count)],'coat')
    for i in range(count):
        for j in range(cols):
            chart[start+i*cols+j] = (i/(count-1),j/cols)


def coat_maps(stag,size=512):
    """Paint directly on the length/azimuth chart, across every section boundary."""
    v,u = (np.indices((size,size))+.5)/size
    rng = np.random.default_rng(441 if stag else 276)
    broad = noise(u,v,9,12,rng)
    fibres = noise(u+.009*broad,v,71,124,rng)
    lift = np.cos(tau*v)
    if stag:
        nap = .008*fibres+.006*broad
        # A buck's flank is tawny below the spot line. The cream anal disc is
        # edged in espresso and remains visible from high behind the animal.
        lit = np.clip(.49+.32*lift+.11*broad,0,1)
        rgb = np.array([.61,.405,.249])+lit[:,:,None]*[.058,.026,.007]
        ventral = np.clip((-lift-.45)*1.8,0,1)*(1-np.clip((u-.56)*5,0,1))
        throat = np.clip((-lift-.29)*2.25,0,1)*np.clip((u-.67)*7.9,0,1)
        rgb += ventral[:,:,None]*[.085,.086,.082]
        rgb = rgb*(1-throat[:,:,None])+throat[:,:,None]*[.96,.85,.69]
        dorsal = np.clip((lift-.85)*6,0,1)
        rgb -= dorsal[:,:,None]*[.062,.052,.034]
        boundary = .10+.022*np.maximum(0,lift)+.014*broad
        disc = np.clip((boundary-u)*64,0,1)
        edge = np.exp(-((boundary-u)/.022)**2)
        rgb = (1-disc[:,:,None])*rgb + disc[:,:,None]*[.90,.79,.625]
        rgb -= edge[:,:,None]*[.23,.15,.10]
        for side in (-1,1):
            for band,center in enumerate((.084,.160,.241,.311)):
                for j in range(10-band):
                    x=.14+j*.053+band*.017+rng.uniform(-.009,.009)
                    y=(side*(center+rng.uniform(-.022,.022)))%1
                    dx=(u-x)/rng.uniform(.009,.018)
                    dy=((v-y+.5)%1-.5)/rng.uniform(.007,.013)
                    rim = (dx+.16*dy)**2+dy**2+.19*fibres+.13*broad
                    mark = np.clip((1-rim)*2.4,0,1)*rng.uniform(.82,.98)
                    rgb = rgb*(1-mark[:,:,None])+mark[:,:,None]*[.965,.855,.655]
        rgb += (nap+.023*broad)[:,:,None]
        h = nap
    else:
        # Shingled locks lie in the coat direction. Model each hooked tip and
        # the shadow under it independently, then break its edge into fine hairs.
        h=np.zeros_like(u)
        for row in range(15):
            for col in range(16):
                x=(row+.5+rng.uniform(-.24,.24))/15
                y=(col+.5*(row%2)+rng.uniform(-.22,.22))/16
                dx=(u-x)/rng.uniform(.027,.046)
                dy=((v-y+.5)%1-.5)/rng.uniform(.024,.038)
                angle=.47*np.sin(tau*y)+.24*np.sin(11*x)+rng.uniform(-.24,.24)
                along=dx*cos(angle)+dy*sin(angle)
                across=dy*cos(angle)-dx*sin(angle)
                outward=1 if sin(tau*y)>0 else -1
                across=across*outward+.060*fibres
                hook=.48-.80*along**2+.39*along+.15*broad
                taper=np.clip(1-(along/1.14)**2,0,1)**.85
                distance=across-hook
                lip=np.exp(-((distance+.08)/.38)**2)
                fold=np.exp(-((distance-.25)/.19)**2)
                h+=taper*(.20*lip-.23*fold)*rng.uniform(.67,1.15)
        raised=lock_wave(u,v)
        fine=.023*noise(u+.019*broad,v+.013*raised,23,27,rng)+.014*fibres
        lum=.043*raised+.044*broad+fine+.52*h
        pale=np.clip(.48+.43*lift+.10*broad,0,1)
        rgb=np.array([.701,.554,.397])+pale[:,:,None]*[.239,.304,.308]+lum[:,:,None]
        h+=.041*raised+fine*.51
    rgb = np.clip(rgb,.015,.985)
    dy,dx=np.gradient(h)
    normal=np.stack((-dx*3.6,-dy*3.6,np.ones_like(dx)),axis=2)
    normal/=np.linalg.norm(normal,axis=2)[:,:,None]
    orm = np.stack((np.clip(.98+.23*h,0,1),np.clip(.88-.16*h,0,1),np.zeros_like(h)),axis=2)
    result=[]
    for name,pixels in (('Paint',rgb),('Relief',normal*.5+.5),('ORM',orm)):
        img=bpy.data.images.new(('Sika hide ' if stag else 'Ewe curls ')+name,
                                width=size,height=size,alpha=False,is_data=name!='Paint')
        rgba=np.ones((size,size,4),dtype=np.float32)
        rgba[:,:,:3]=pixels
        img.pixels.foreach_set(rgba.ravel())
        img.pack()
        result.append(img)
    return result


def cloven_foot(brush,x,y):
    for side in (-1,1):
        brush.loft([(x+side*.011,y-.012,.000,.0105,.022),
                    (x+side*.011,y-.011,.016,.011,.023),
                    (x+side*.008,y+.004,.041,.008,.014)],'hoof',5,(True,False))


def legs(mesh,stag,weights):
    for s,side in ((-1,'L'),(1,'R')):
        for front,label in ((True,'Fore'),(False,'Hind')):
            joint=label+side
            x=s*((.093 if front else .09) if stag else (.10 if front else .105))
            y=((- .163 if front else .189) if stag else (-.159 if front else .167))+.008*s
            base=.49 if stag else .441
            knee=(.292 if front else .303) if stag else (.234 if front else .242)
            # A hock breaks aft at the Achilles; the fore fetlock loads vertically.
            ky=y+(-.010 if front else -.024)
            fy=y+(.01 if front else .043)
            ankle=y+(.005 if front else .042)
            mesh.bone(joint,(x,y,base),'Root')
            mesh.bone(joint+'Shank',(x,ky,knee),joint)
            mesh.bone(joint+'Hoof',(x,fy,.035),joint+'Shank')
            brush=mesh.brush(joint)
            points=[(x,fy,.028,.015,.017),(x,fy+.005,.057,.019,.022),
                    (x,ankle+.005,.213 if stag else .175,.021,.025),
                    (x,ky,knee,.028 if front else .034,.032 if front else .040),
                    (x,ky-.006,knee+.035,.029 if front else .044,.034 if front else .048),
                    (x,y-.013,base-.069,.036 if front else .056,.053 if front else .080),
                    (x*.78,y,base+.031,.030,.045 if front else .059)]
            start=len(mesh.vertices)
            brush.loft(points if stag else points[:5],'chestnut' if stag else 'umber',7,(False,False))
            for i in range(start,len(mesh.vertices)):
                z=mesh.vertices[i].z
                # The leg is one piece. Skin weights feather the bend over two rings.
                weights[i]=(joint,joint+'Shank',max(0,min(1,.5+(knee-z)/.07)))
                if z<.055: weights[i]=(joint+'Shank',joint+'Hoof',min(1,(.055-z)/.028))
            cloven_foot(mesh.brush(joint+'Hoof'),x,fy)
            if not stag:
                # The haunch is sheathed in the same curled fleece as the barrel.
                brush.loft([(x,ky+.004,knee+.011,.023,.032),
                            (x,ky-.003,knee+.045,.047,.058),
                            (x*.93,y-.006,knee+.098,.062,.077),
                            (x*.73,y-.002,base-.008,.061,.078)],'fleece',8,(True,False))


def ears(mesh,stag):
    for s,side in ((-1,'L'),(1,'R')):
        base=Vector((s*.052,-.320,.825)) if stag else Vector((s*.064,-.305,.715))
        axis=Vector((s*.079,.038,.069)) if stag else Vector((s*.113,.020,-.033))
        mesh.bone('Ear'+side,base,'Head')
        b=mesh.brush('Ear'+side)
        tall=Vector((0,-.04,1))
        tall=(tall-axis*tall.dot(axis)/axis.length_squared).normalized()
        edge=[base+axis*f+tall*w for f,w in ((0,-.005),(.17,-.018),(.43,-.027),
              (.69,-.024),(.92,-.012),(1,0),(.91,.012),(.67,.024),(.41,.027),(.17,.017),(0,.006))]
        n=len(edge)
        centre=base+axis*.48
        inner=[p.lerp(centre,.26)+Vector((0,-.005,0)) for p in edge]
        b.solid(edge+inner+[centre+Vector((0,.014,0))],
                [(i,(i+1)%n,n+(i+1)%n,n+i) for i in range(n)]+
                [(i,(i+1)%n,n*2) for i in range(n)],'velvet' if stag else 'coal')
        mid=centre+Vector((0,-.004,0))
        faces=[]
        for i,p in enumerate(inner):
            j=(i+1)%n
            faces.append((i,j,n) if (inner[j]-p).cross(mid-p).y<0 else (j,i,n))
        b.surface(inner+[mid],faces,'blush')


def skull(head,stag):
    if stag:
        levels=[(-.266,.796,.037,.045),(-.292,.806,.056,.064),(-.318,.810,.065,.071),
                (-.348,.809,.065,.069),(-.377,.802,.059,.057),(-.413,.786,.044,.043),
                (-.453,.775,.034,.032),(-.481,.772,.030,.024),(-.490,.772,.019,.018)]
        nose=(-.486,.776,.030,.018)
        eyes=.055,-.365,.826
        color='chestnut'
    else:
        levels=[(-.257,.688,.050,.049),(-.284,.693,.071,.069),(-.311,.693,.081,.077),
                (-.342,.687,.079,.071),(-.370,.675,.068,.063),(-.399,.653,.055,.054),
                (-.430,.639,.044,.042),(-.452,.637,.035,.030),(-.460,.640,.024,.020)]
        nose=(-.452,.648,.034,.018)
        eyes=.069,-.347,.707
        color='umber'
    transverse(head,levels,color,12)
    y,z,w,h=nose
    transverse(head,[(y+.023,z,w*.88,h*.86),(y+.005,z,w,h),
                     (y-.010,z,w*.85,h*.82),(y-.016,z,w*.52,h*.44)],
               'ebony' if stag else 'blush',8)
    for s in (-1,1):
        eye(head,s,*eyes)
        head.jewel((s*w*.56,y-.013,z+.003),(.006,.003,.004),'ebony')
        tube(head,[(s*w*.13,y-.014,z-.009,.003,.003),(s*w*.36,y-.010,z-.018,.003,.002),
                   (s*w*.70,y+.010,z-.024,.002,.002)],'coal',3)
    if stag:
        transverse(head,[(-.421,.765,.027,.016),(-.454,.756,.029,.017),
                         (-.482,.759,.022,.014)],'throat',8)
    else:
        transverse(head,[(-.258,.722,.046,.034),(-.284,.739,.067,.031),
                         (-.310,.744,.073,.027),(-.333,.742,.068,.023),
                         (-.353,.734,.052,.019),(-.366,.729,.029,.012)],'fleece',9)


def rack(head):
    for s in (-1,1):
        def beam(points,n):
            tube(head,[(s*x,y,z,r,r*.91) for x,y,z,r in points],'horn',n)
        head.loft([(s*.037,-.32,.857,.019,.022),(s*.040,-.317,.871,.023,.023),
                   (s*.041,-.314,.880,.018,.018)],'hornlip',8)
        beam([(.039,-.317,.868,.019),(.048,-.311,.898,.020),(.073,-.285,.933,.018),
              (.110,-.241,.970,.016),(.146,-.204,1.011,.013),(.162,-.185,1.055,.011),
              (.163,-.177,1.091,.008),(.156,-.177,1.121,.005),(.145,-.180,1.147,.0015)],7)
        beam([(.065,-.293,.922,.014),(.075,-.311,.950,.011),(.079,-.327,.980,.007),
              (.076,-.331,1.009,.002)],5)
        beam([(.120,-.230,.982,.012),(.119,-.239,1.009,.009),
              (.111,-.249,1.038,.006),(.108,-.250,1.059,.0015)],5)
        beam([(.161,-.184,1.055,.010),(.179,-.174,1.077,.008),
              (.194,-.169,1.105,.005),(.197,-.167,1.125,.0015)],5)


def shepherd_bell(brush):
    # The cord follows an anatomical cross-section, allowing the bell to hang
    # below the chin when the head grazes; the open lip reveals its clapper.
    rows=np.array(EWE)
    ring=[body_point(rows,.811,i/16,False) for i in range(16)]
    center=sum(ring,Vector())/len(ring)
    ring=[center+(p-center)*1.065 for p in ring]
    rims=[]
    for p in ring:
        normal=(p-center).normalized()
        tangent=Vector((0,-.35,.94))
        rims.append([p+.0082*(cos(j*tau/4)*normal+sin(j*tau/4)*tangent)
                     for j in range(4)])
    brush.sections(rims+[rims[0]],'hemp',(False,False))
    x,y,z=ring[8]
    z-=.006
    brush.loft([(x,y-.006,z-.048,.022,.019),(x,y-.006,z-.043,.022,.019),
                (x,y-.005,z-.027,.014,.013),(x,y-.004,z-.014,.011,.010),
                (x,y-.003,z-.010,.005,.005)],'brass',8,(False,True))
    brush.loft([(x,y-.006,z-.048,.0235,.020),(x,y-.006,z-.043,.0235,.020)],'rim',8,(False,False))
    brush.rod((x,y-.003,z-.012),(x,y,z+.001),.004,.004,'rim',6)
    brush.rod((x,y-.006,z-.049),(x,y-.006,z-.035),.006,.003,'cavity',6)


def small_fleece_panels(mesh,chart):
    """Match the cap, dock and leg locks to the barrel's warm curl painting."""
    fleece={i for poly,tag in zip(mesh.faces,mesh.face_materials) if tag=='fleece' for i in poly}
    for bone,indices in mesh.groups.items():
        local=sorted(fleece.intersection(indices))
        if not local: continue
        span=np.array([mesh.vertices[i][:] for i in local])
        lo,hi=span.min(axis=0),span.max(axis=0)
        center=Vector((lo+hi)*.5)
        leg=bone.startswith(('Fore','Hind'))
        axis=2 if leg else 1
        for i in local:
            v=mesh.vertices[i]
            x,y,z=v-center
            u=.21+.31*(v[axis]-lo[axis])/(hi[axis]-lo[axis])
            around=atan2(x,y if leg else z)/tau%1.
            chart[i]=(u,around)
            if bone=='Head':
                v.z+=.004*lock_wave(u,around)


def lower_poll(point):
    at_neck=np.clip((-.14-point.y)/.14,0,1)
    above_shoulder=np.clip((point.z-.43)/.18,0,1)
    weight=above_shoulder*at_neck
    point.z-=.058*weight
    point.y-=.015*weight


def build_animal(kind):
    stag=kind=='deer'
    m=AnimalMesh(kind)
    for name,(code,_) in PIGMENTS.items():
        rgb=np.array([int(code[i:i+2],16)/255 for i in (0,2,4)])
        m.palette[name]=make_pbr_material('Animal '+name,(*srgb_to_linear(rgb),1))
    m.bone('Root',(0,0,0))
    m.bone('Spine',(0,.056,.482 if stag else .445),'Root')
    m.bone('Neck',(0,-.168,.510 if stag else .470),'Spine')
    m.bone('Head',(0,-.308,.782 if stag else .684),'Neck')
    body,head=m.brush('Spine'),m.brush('Head')
    chart,weights={},{}
    hide(body,stag,chart)
    for i,(u,v) in chart.items():
        weights[i]=('Spine','Neck',np.clip((u-.537)/.176,0,1))
        if u>.86:
            weights[i]=('Neck','Head',np.clip((u-.86)/.14,0,1))
    if stag:
        tube(body,[(0,.260,.548,.040,.035),(0,.284,.534,.042,.037),
                   (0,.310,.508,.031,.025),(0,.315,.470,.008,.011)],'throat',8)
        rack(head)
    else:
        tube(body,[(0,.228,.521,.040,.038),(0,.264,.508,.056,.044),
                   (0,.288,.475,.045,.043),(0,.296,.433,.035,.035),
                   (0,.287,.403,.015,.021)],'fleece',9)
        shepherd_bell(m.brush('Neck'))
    ears(m,stag)
    skull(head,stag)
    legs(m,stag,weights)
    if not stag:
        small_fleece_panels(m,chart)
        for point in m.vertices: lower_poll(point)
        for point,parent in m.bones.values(): lower_poll(point)
    rig=m.assemble()
    obj=rig.children[0]
    groups=obj.vertex_groups
    for name in m.bones:
        if not groups.get(name): groups.new(name=name)
    for i,(a,b,w) in weights.items():
        for ref in list(obj.data.vertices[i].groups):
            groups[ref.group].remove([i])
        if w<1: groups[a].add([i],1-w,'REPLACE')
        if w>0: groups[b].add([i],w,'REPLACE')
    finish_pbr(obj,[PIGMENTS[name][1] for name in m.face_materials])
    coat=painted_material('PBR Sika summer markings' if stag else 'PBR Ewe curled staple',coat_maps(stag))
    slot=len(obj.data.materials)
    obj.data.materials.append(coat)
    uv=obj.data.uv_layers[UV_NAME]
    pigment=obj.data.color_attributes['Pigment'].data
    leg_ids={i for bone,ids in m.groups.items() if bone.startswith(('Fore','Hind')) for i in ids}
    for face in obj.data.polygons:
        if all(i in chart for i in face.vertices):
            face.material_index=slot
            coords=[chart[i] for i in face.vertices]
            across_seam=max(v for _,v in coords)-min(v for _,v in coords)>.5
            for loop,(u,v) in zip(face.loop_indices,coords):
                uv.data[loop].uv=(u,v+int(across_seam and v<.5))
        elif stag and all(i in leg_ids for i in face.vertices):
            for loop,i in zip(face.loop_indices,face.vertices):
                fade=np.clip((.39-m.vertices[i].z)/.33,0,1)
                old=pigment[loop].color[:3]
                pigment[loop].color=(*(c*(1-w*fade) for c,w in zip(old,(.61,.59,.51))),1)
    animal_motion(rig,stag)
    return rig
