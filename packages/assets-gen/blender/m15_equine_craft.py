"""Sculpted M15 mounts. All anatomical stations are in the unscaled horse's bind space."""
from math import cos, exp, pi, sin, tau

from mathutils import Vector
from mathutils.bvhtree import BVHTree

from gen_m10_mangudai import dun_markings, steppe_saddle, strand
from hero_figures import OPEN
from m10_heavy_barding import chamfron, crinet, fitted_cover, peytral
from m9_cavalry_helpers import BREEDS, NECK_LINE, cervical_point, face_point, sculpt_head

BREED = {'scout_cavalry': 'scout_cavalry', 'knight': 'knight', 'templar_paladin': 'knight',
         'cataphract': 'knight', 'steppe_mangudai': 'cavalry_archer'}


def spline(knots, steps, cycle=False):
    """Catmull–Rom through the sculptor's landmarks, including the crest and hock."""
    n = len(knots)
    def at(i):
        return knots[i % n] if cycle else knots[min(n-1, max(0, i))]
    result = []
    for i in range(n if cycle else n-1):
        a,b,c,d = (at(i+k) for k in (-1,0,1,2))
        for j in range(steps):
            t = j / steps
            result.append(tuple(.5*(2*q + (-p+r)*t + (2*p-5*q+4*r-s)*t*t +
                                      (-p+3*q-3*r+s)*t*t*t) for p,q,r,s in zip(a,b,c,d)))
    if not cycle:
        result.append(knots[-1])
    return result


def skin(brush, rings, pigment, caps=(True,True)):
    # Concave regions underneath the neck and behind the hock also need outward normals.
    start, first = len(brush.mesh.vertices), len(brush.mesh.faces) + int(caps[0])
    n = len(rings[0])
    brush.sections(rings, pigment, caps)
    for j in range(len(rings)-1):
        for k in range(n):
            a = start+j*n+k
            b = start+j*n+(k+1)%n
            brush.mesh.faces[first+j*n+k] = (a,b,b+n,a+n)


def torso(mesh, coat):
    stations = [(.437,.008,.608,.569,.542),(.421,.052,.654,.574,.499),
                (.390,.107,.706,.575,.466),(.346,.145,.744,.580,.431),
                (.287,.158,.759,.581,.424),(.223,.157,.756,.578,.422),
                (.152,.145,.738,.569,.421),(.080,.147,.733,.555,.402),
                (.002,.160,.731,.545,.378),(-.076,.162,.746,.545,.366),
                (-.148,.159,.767,.546,.372)]
    rings = []
    for y,w,back,rib,belly in stations:
        row = []
        for j in range(32):
            a = tau*j/32
            t = sin(a)
            # The flank hollow lies in front of the stifle. The haunch ridge rolls
            # diagonally across the lateral face and disappears near the spine.
            flank = exp(-((y-.153-.055*t)/.052)**2 - ((t+.11)/.62)**2)
            haunch = exp(-((y-.281-.041*t)/.075)**2 - ((t-.05)/.79)**2)
            shoulder = exp(-((y+.167+.063*t)/.065)**2 - ((t-.17)/.68)**2)
            radius = w*(1-.12*max(t,0)**2-.093*flank+.10*haunch+.06*shoulder)
            row.append((radius*cos(a), y-.019*haunch*t, rib+t*((back-rib) if t>0 else (rib-belly))))
        rings.append(row)
    for i,station in enumerate(NECK_LINE):
        row=[]
        for j in range(32):
            a=tau*j/32
            x,y,z=cervical_point(station,a)
            ridge=exp(-((sin(a)-.45+.085*i)/.21)**2) * sin(pi*i/(len(NECK_LINE)-1))
            row.append((x*(1+.090*ridge),y,z))
        rings.append(row)
    skin(mesh.brush('Withers'), list(zip(*(spline(column,3) for column in zip(*rings)))), coat)


class HeadSculpt:
    """Keep the fitted bridle and eyelids on the smooth nasal and muzzle sections."""
    def __init__(self, brush):
        self.brush = brush
        self.skull_sections = 0

    def __getattr__(self, name):
        return getattr(self.brush,name)

    def sections(self, rings, pigment, caps=(True,True)):
        if self.skull_sections >= 2:
            return self.brush.sections(rings,pigment,caps)
        self.skull_sections += 1
        loops = [spline(ring,2,True) for ring in rings]
        skin(self.brush,list(zip(*(spline(column,3) for column in zip(*loops)))),pigment,caps)


FORE = [(.043,-.247,.026,.033),(.060,-.234,.024,.028),(.082,-.218,.027,.032),
        (.100,-.214,.032,.039),(.120,-.215,.024,.029),(.165,-.220,.020,.024),
        (.233,-.224,.023,.028),(.263,-.225,.027,.033),(.286,-.228,.035,.044),
        (.303,-.226,.035,.040),(.337,-.217,.033,.044),(.382,-.209,.040,.050),
        (.444,-.195,.052,.068),(.492,-.192,.060,.081),(.547,-.214,.058,.082),
        (.605,-.223,.049,.068),(.655,-.216,.032,.048),(.687,-.214,.010,.024)]
HIND = [(.043,.263,.026,.033),(.062,.278,.024,.031),(.083,.287,.027,.034),
        (.102,.292,.032,.039),(.124,.293,.022,.028),(.166,.301,.022,.024),
        (.224,.311,.024,.028),(.260,.318,.028,.036),(.286,.322,.034,.052),
        (.309,.312,.035,.045),(.340,.280,.040,.046),(.383,.237,.048,.053),
        (.423,.207,.057,.066),(.458,.194,.062,.068),(.512,.214,.064,.081),
        (.574,.249,.063,.083),(.628,.264,.050,.071),(.675,.257,.029,.041),(.705,.253,.008,.022)]


def horseshoe(brush, x, y):
    # The horn and the forged U are separate. The open frog and the nail holes
    # remain visible on a raised hoof and on the underside of the fallen mount.
    for a,b,tag in ((.003,.013,'hoof_horn'),(.013,.018,'coronet')):
        brush.loft([(x,y-.007,a,.039,.051),(x,y-.007,b,.038,.050)],tag,20,OPEN)
    brush.loft([(x,y-.007,.014,.038,.051),(x,y-.005,.029,.037,.046),
                (x,y,.043,.031,.041),(x,y+.002,.053,.026,.034)],'hoof_horn',20)
    rings=[]
    for j in range(23):
        # Start and end near the heel, leaving an unmistakable open shoe.
        a=-.77*pi+j*1.54*pi/22
        normal=Vector((sin(a),-cos(a),0))
        p=Vector((x+.033*sin(a),y-.006-.045*cos(a),.004))
        rings.append([p+normal*w+Vector((0,0,h)) for w,h in
                      ((-.005,-.004),(.004,-.004),(.006,-.002),(.005,.002),(-.005,.002))])
    brush.sections(rings,'pewter')
    for s in (-1,1):
        for k in range(3):
            a=s*(.48+k*.52)
            p=(x+.033*sin(a),y-.006-.045*cos(a),.0005)
            brush.jewel(p,(.0022,.0025,.0007),'darkmetal')


def limb(mesh,side,fore,coat):
    name=('Front' if fore else 'Hind')+('.R' if side<0 else '.L')
    x=side*(.104 if fore else .111)
    mesh.bone(name,(x,-.220 if fore else .247,.566),'Withers')
    mesh.bone(name+'.lower',(x,-.227 if fore else .317,.282),name)
    advance=(.032 if fore else -.042) if side<0 else (-.019 if fore else .026)
    rows=[]
    for z,y,w,d in spline(FORE if fore else HIND,2):
        row=[]
        for k in range(16):
            a=tau*k/16
            t=sin(a)
            tendon=exp(-((z-.192)/.085)**4)*exp(-((t-.55)/.23)**2)
            bulge=1+.073*tendon+.060*exp(-((z-.47)/.11)**2)*side*cos(a)
            row.append((x-side*.40*max(0,z-.567)+w*cos(a)*bulge,
                        y+advance*max(0,1-z/.42)+d*t,z))
        rows.append(row)
    first=len(mesh.vertices)
    skin(mesh.brush(name),rows,coat)
    # One continuous sheet above and below the knee avoids duplicate rings at the joint.
    lower=[i for i in range(first,len(mesh.vertices)) if mesh.vertices[i].z<.282]
    mesh.groups[name]=[i for i in mesh.groups[name] if mesh.vertices[i].z>=.282]
    mesh.groups[name+'.lower']=lower
    horseshoe(mesh.brush(name+'.lower'),x,(-.247 if fore else .262)+advance)


def mane_and_tail(mesh,kind):
    head=mesh.brush('HorseHead')
    nomad=kind=='steppe_mangudai'
    # Locks lie along the curved crest and wrap to one side of the neck.
    for i in range(1,15):
        pos=i*.51
        j=int(pos)
        sec=[v+(w-v)*(pos-j) for v,w in zip(NECK_LINE[j],NECK_LINE[j+1])]
        p=Vector(cervical_point(sec,pi/2,.007))
        if nomad:
            for s in (-1,1):
                knots=[]
                for n in range(9):
                    t=n/8
                    q=Vector(cervical_point(sec,pi/2-(.18+.97*t),.010))
                    q.y += .009*s*cos(t*tau*1.25)+.015*t
                    q.x += .005*s*sin(t*tau*1.25)
                    w=.007*(1-.62*t)
                    knots.append((*q,w,w*.85))
                strand(head,knots,'mane_light' if s>0 else 'mane_root',5)
            head.jewel(knots[-1][:3],(.005,.006,.006),'gilt')
        elif kind=='scout_cavalry':
            knots=[]
            for n in range(7):
                t=n/6
                q=Vector(cervical_point(sec,pi/2-.95*t,.010))
                q.y+=.050*t*t
                q.z+=.009*sin(pi*t)-.007*t
                knots.append((*q,.012*(1-.96*t),.010*(1-.95*t)))
            strand(head,knots,'mane_light' if i%3==1 else 'mane_root',6)
    tail=mesh.brush('Tail')
    stations=[(0,.355,.694,.027),(.001,.391,.689,.040),(.006,.424,.657,.048),
              (.018,.454,.589,.051),(.030,.470,.505,.047),(.039,.488,.421,.043),
              (.046,.519,.338,.040),(.045,.552,.281,.031),(.032,.577,.243,.018),(.006,.602,.211,.0018)]
    smooth=spline(stations,2)
    for i in range(6):
        knots=[]
        for n,(x,y,z,w) in enumerate(smooth):
            t=n/(len(smooth)-1)
            a=tau*i/5+.75*t+(t*3*pi if nomad else .16*sin(t*pi*2+i))
            radius=w*(.58 if i else 0)
            x+=radius*cos(a)
            y+=radius*sin(a)
            if i:
                z+=(i-3)*.009*t*t
            strand_width=w*(.51 if i else .78)
            knots.append((x,y,z,strand_width,strand_width*.81))
        strand(tail,knots,'mane_light' if i in (2,5) else 'mane_root',7)
    if nomad:
        for j in (4,9,13):
            x,y,z,w=smooth[j]
            tail.loft([(x,y,z-.003,w*.92,w*.91),(x,y,z+.004,w*.94,w*.92)],'bronze',12,OPEN)


def travel_bags(mesh,back,width):
    brush=mesh.brush('Withers')
    for side in (-1,1):
        x=side*(width+.014)
        y=.186
        profile=[(-.099,.049,.055),(-.092,.066,.073),(-.064,.073,.076),
                 (-.018,.074,.072),(-.007,.063,.065)]
        brush.loft([(x+side*.014,y,back+z,.033,w) for z,w,_ in profile],'hide',16)
        for j in range(2):
            yy=y+(j-.5)*.060
            path=[(x-side*.016,yy,back-.009),(x+side*.017,yy,back-.002),
                  (x+side*.045,yy,back-.018),(x+side*.049,yy,back-.062)]
            brush.fabric([[(a,b-.005,c),(a,b+.005,c)] for a,b,c in path],'welt',side>0)
            brush.jewel((x+side*.051,yy,back-.052),(.003,.008,.007),'gilt')
        roll=[(side*.095,.201,back+.027,.037,.035),(side*.140,.202,back+.025,.041,.035),
              (side*.165,.201,back+.023,.038,.031)]
        strand(brush,roll,'earthcloth',14)
        strand(brush,[(*p[:3],p[3]*1.055,p[4]*1.04) for p in
                       [(side*.143,.202,back+.025,.041,.035),(side*.153,.202,back+.024,.040,.034)]],'hide',14)
        harness=[(side*.109,-.072,back+.019),(side*.161,-.150,.674),
                 (side*.165,-.211,.611),(side*.130,-.268,.566),
                 (side*.070,-.303,.537),(side*.010,-.322,.524)]
        strand(brush,[(*p,.008,.006) for p in harness],'bridle_tan',7)
        p=Vector(harness[2])
        brush.jewel(p+Vector((side*.006,0,0)),(.004,.012,.011),'gilt')
    brush.rod((0,-.317,.523),(0,-.328,.523),.016,.013,'gilt',16)


def knight_cloth(mesh,back):
    body=mesh.brush('Withers')
    inds=set(mesh.groups['Withers'])
    coat=[f for f,t in zip(mesh.faces,mesh.face_materials) if t=='seal_coat']
    trunk=BVHTree.FromPolygons(mesh.vertices,[f for f in coat if f[0] in inds])
    profile=BVHTree.FromPolygons(mesh.vertices,coat)
    def collar(a,u):
        d=Vector((sin(a),-cos(a),0))
        z=.526+.143*sin(a)**2+.068*u-.006*cos(12*a)*(1-u)
        mid=Vector((0,-.132,z))
        hit=trunk.ray_cast(mid+d*.5,-d)[0]
        return hit+d*(.012+.008*(1-u))
    for j in range(13):
        angles=[-1.64+(j+k/4)*3.28/13 for k in range(5)]
        for lo,hi,ink in ((0,.045,'gilt'),(.045,.86,'silver'),(.86,1,'pewter')):
            body.fabric([[collar(a,u) for a in angles] for u in (lo,hi)],ink)
        body.jewel(collar(angles[1],.20),(.0035,.0035,.004),'gilt')
    for side in (-1,1):
        for front,rear in ((-.288,.005),(.012,.377)):
            def point(t,u,extra=0):
                y=front+(rear-front)*t
                top=trunk.ray_cast((0,y,1.3),(0,0,-1))[0].z+.008
                end=.389+.052*t*t if rear<.1 else .407+.049*t**4
                z=top*(1-u)+end*u
                def width(h):
                    hit=profile.ray_cast((side*.5,y,h),(-side,0,0))[0]
                    return abs(hit.x) if hit is not None else .0
                # Lower heavy cloth drops on tangents from the widest rib.
                breadth=max(width(z),width(max(z,top-.14)),width(max(z,top-.19)))
                wx=max(.001,breadth+.008+u*(.020+.008*cos(t*4*pi+.48)+.004*cos(t*8*pi+.6)))
                attach=min(1,u/.20)
                return (side*(wx*attach+extra),y,z)
            row_count=24
            for low,high,ink in ((0,.19,'team'),(.19,.56,'team'),(.56,.85,'team'),
                                  (.85,.88,'gilt'),(.88,.945,'team'),(.945,.983,'gilt'),(.983,1,'ochre')):
                body.fabric([[point(j/row_count,u) for j in range(row_count+1)]
                             for u in (low,(low+high)*.5,high)],ink,side>0)
            for t in (.015,.985):
                body.fabric([[point(t+delta,u,.0012) for delta in (-.006,.006)]
                             for u in (.28,.49,.70,.85)],'gilt',side>0)
    # Saddle arch and raised cantle clear the rider's hips.
    for y,h in ((-.079,.044),(.129,.055)):
        body.loft([(0,y,back+.006,.101,.031),(0,y,back+.026,.112,.026),
                   (0,y+.007,back+h,.092,.022)],'hide',16)


def brow_seal(mesh,breed,solar):
    head=mesh.brush('HorseHead')
    _,sx,sy,sz=BREEDS[breed]
    def brow(a,d):
        p=face_point(3,pi/2+a,d)
        return Vector((p.x*sx,p.y*sy,p.z*sz))
    center=brow(0,.008)
    normal=Vector((0,-.78,.63)).normalized()
    tangent=Vector((0,.63,.78)).normalized()
    horizontal=Vector((1,0,0))
    row=[[brow(a*.85,.006)+tangent*z for a in (-1,-.66,-.33,0,.33,.66,1)] for z in (-.005,.006)]
    head.fabric(row,'hide')
    def rim(angle,r,depth):
        return center+(horizontal*cos(angle)+tangent*sin(angle))*r+normal*depth
    if solar:
        rays=[rim(tau*j/32, .025 if j%2==0 else .017, .002) for j in range(32)]
        head.plate(rays,normal*.002,'gilt')
    head.rod(center,center+normal*.007,.018 if solar else .015,.013,'bronze',16)
    head.rod(center+normal*.007,center+normal*.010,.013,.010,'gilt',16)
    head.jewel(center+normal*.011,(.005,.003,.005),'sun')


def order_embroidery(mesh,surface):
    body=mesh.brush('Withers')
    # Blue or red enamel unifies the painted horse cloth with its rider's shield.
    angles=[tau*i/72 for i in range(73)]
    for lo,hi,dye in ((.828,.845,'gilt'),(.845,.954,'team'),(.954,.972,'gilt')):
        body.fabric([[surface(a,u,.013) for a in angles] for u in (lo,hi)],dye,True)
    for j in range(32):
        a=j*tau/32
        points=[surface(a+dx,.902+dy,.0155) for dx,dy in
                ((0,-.045),(.016,-.020),(.008,-.001),(.038,-.018),(.043,-.004),
                 (.030,.009),(.009,.012),(.012,.027),(0,.038),(-.012,.027),(-.009,.012),
                 (-.030,.009),(-.043,-.004),(-.038,-.018),(-.008,-.001),(-.016,-.020))]
        root=surface(a,.903,.017)
        body.solid([root]+points,[(0,i+1,1+(i+1)%len(points)) for i in range(len(points))],'gilt')
    # A close fringe at the hem reads as gold at command distance and separates
    # into twisted threads in the 3/4 inspection view.
    for j in range(72):
        a=tau*j/72
        p=surface(a,.99,.006)
        bow=Vector((.003*sin(a),-.003*cos(a),-.017-.007*cos(3*a)))
        body.rod(p,p+bow,.0029,.0015,'flax' if j%3 else 'gilt',5)


def silk_scallops(mesh,surface):
    body=mesh.brush('Withers')
    count=24
    for i in range(count):
        def edge(t,v):
            return surface(tau*(i+t)/count,.825+v*(.164+.085*sin(pi*t)),.016)
        for lo,hi,dye in ((0,.88,'wine'),(.88,.96,'gilt'),(.96,1,'bronze')):
            body.fabric([[edge(t/8,v) for t in range(9)] for v in (lo,hi)],dye,True)
        if i%4==0:
            p=edge(.5,1)
            body.loft([(p.x,p.y,p.z-.040,.007,.007),(p.x,p.y,p.z-.032,.010,.010),
                       (p.x,p.y,p.z-.008,.004,.004)],'wine',8)
            body.jewel(p,(.007,.007,.008),'gilt')


def copper_scales(mesh,surface):
    from common_utils import make_pbr_material
    for tag,rgb in (('rose_bronze',(.48,.195,.103)),('aged_bronze',(.31,.115,.069))):
        mesh.palette[tag]=make_pbr_material('M15 '+tag,(*rgb,1))
    brush=mesh.brush('Withers')
    n=35
    for row in range(6):
        for j in range(n):
            a=tau*(j+.5*(row%2))/n
            v=.135+.104*row
            outer=[]; inner=[]
            for dx,dy in ((-.098,0),(.098,0),(.096,.067),(.076,.102),
                          (.040,.133),(0,.154),(-.041,.133),(-.076,.100),(-.097,.064)):
                lift=.010+.047*dy
                outer.append(surface(a+dx,v+dy,lift))
                inner.append(surface(a+dx*.87,v+.058+(dy-.058)*.87,lift+.0027))
            boss=surface(a,v+.056,.022)
            # Each overlapping scale has a different edge bevel and an embossed midrib.
            shade='aged_bronze' if (j*7+row)%11<3 else 'rose_bronze'
            brush.sections([outer,inner],'gilt' if row%3==2 else 'bronze',OPEN)
            brush.solid([boss]+inner,[(0,k+1,1+(k+1)%len(inner)) for k in range(len(inner))],shade)
            if row<5 and j%2==0:
                p=surface(a,v+.023,.020)
                brush.jewel(p,(.0025,.0025,.003),'gilt')


def tile_saddle_border(mesh,back,width):
    brush=mesh.brush('Withers')
    for s in (-1,1):
        def at(t,u,offset=0):
            return (s*(width+.019+.004*sin(t*4*pi)+.007*u+offset),-.120+t*.396,
                    back+.029-.015*(2*t-1)**2-.238*u+.012*cos(t*pi)*u)
        steps=[j/24 for j in range(25)]
        for lo,hi,tag in ((.76,.78,'quill'),(.78,.962,'lacquer'),(.962,.986,'quill')):
            brush.fabric([[at(t,u,.002) for t in steps] for u in (lo,hi)],tag,s>0)
        for j in range(10):
            t=(j+.5)/10
            for w,h,tag,extra in ((.041,.075,'ivory',.003),(.026,.045,'indigo',.004)):
                points=[at(t+dx,.869+dy,extra) for dx,dy in ((0,-h),(w,0),(0,h),(-w,0))]
                brush.solid(points,[(0,1,2,3)],tag)


def build_horse(mesh,kind):
    breed=BREED[kind]
    coat,sx,sy,sz=BREEDS[breed]
    mesh.bone('Withers',(0,0,.56),'Root')
    mesh.bone('HorseHead',(0,-.245,.667),'Withers')
    mesh.bone('Tail',(0,.355,.682),'Withers')
    torso(mesh,coat)
    # The stirruped war horses get fitted metal afterwards, so leave the bridge unarmoured here.
    sculpt_head(HeadSculpt(mesh.brush('HorseHead')),coat,breed if breed!='knight' else 'unarmoured')
    mane_and_tail(mesh,kind)
    for side in (-1,1):
        for fore in (True,False):
            limb(mesh,side,fore,coat)
    for p in [*mesh.vertices,*(origin for origin,_ in mesh.bones.values())]:
        p.x,p.y,p.z=p.x*sx,p.y*sy,p.z*sz
    back,width=.730*sz,.157*sx
    if kind in ('templar_paladin','cataphract'):
        templar=kind=='templar_paladin'
        cloth_start=len(mesh.face_materials)
        cover=fitted_cover(mesh,back,templar)
        if templar:
            # An ivory field, four gilt crosses and the blue fleur-de-lis border.
            dyes={'team':'white','ivory':'gilt'}
            mesh.face_materials[cloth_start:]=[dyes.get(t,t) for t in mesh.face_materials[cloth_start:]]
            order_embroidery(mesh,cover)
        else:
            # Replace the older broad seven-sided scales, retaining the fitted foundation and tack.
            retired={'bronze','darkmetal','scale','steelblue','gilt','pewter'}
            keep=[i for i,(f,t) in enumerate(zip(mesh.faces,mesh.face_materials))
                  if not (i>=cloth_start and len(f)==3 and t in retired)]
            mesh.faces[:]=[mesh.faces[i] for i in keep]
            mesh.face_materials[:]=[mesh.face_materials[i] for i in keep]
            dyes={'steelblue':'bronze','scale':'bronze','pewter':'gilt','darkmetal':'wine'}
            mesh.face_materials[cloth_start:]=[dyes.get(t,t) for t in mesh.face_materials[cloth_start:]]
            copper_scales(mesh,cover)
            silk_scallops(mesh,cover)
        crinet(mesh,templar)
        chamfron(mesh,templar)
        if templar:
            start=len(mesh.face_materials)
            peytral(mesh,cover)
            mesh.face_materials[start:]=['team' if t=='pewter' else t for t in mesh.face_materials[start:]]
            silver={'seal_coat':'blaze_white','mane_root':'ivory','mane_light':'flax'}
            mesh.face_materials[:]=[silver.get(t,t) for t in mesh.face_materials]
    elif kind=='knight':
        knight_cloth(mesh,back)
        crinet(mesh,True)
        chamfron(mesh,True)
    elif kind=='steppe_mangudai':
        dun_markings(mesh)
        steppe_saddle(mesh,back,width)
        tile_saddle_border(mesh,back,width)
        brow_seal(mesh,breed,False)
    else:
        from m9_cavalry_helpers import saddle_fit
        first=len(mesh.face_materials)
        saddle_fit(mesh,kind,back,width)
        dyes={'madder':'flax','ochre':'indigo'}
        mesh.face_materials[first:]=[dyes.get(t,t) for t in mesh.face_materials[first:]]
        brow_seal(mesh,breed,True)
        travel_bags(mesh,back,width)
    return back,width
