"""A short-wool downland ewe and a summer sika stag, in metres."""

from math import atan2, cos, exp, pi, sin, sqrt, tau
from pathlib import Path
import sys

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_utils import export_glb, make_pbr_material, reset_scene
from generator_cli import generator_args, selected_assets
from pbr_craft import finish_pbr
from unit_mesh import Brush, UnitMesh


PALETTE = {
    'fleece':('ded0ae','fleece'), 'wooltip':('e5d7b8','fleece'), 'honey':('cebc9d','fleece'),
    'umber':('624c42','fur'), 'muzzle':('4a3832','skin'), 'cheek':('8e6f58','fur'),
    'chestnut':('a06342','fur'), 'saddle':('865234','fur'), 'tawny':('b67b50','fur'),
    'cream':('e9d9b8','fur'), 'ivory':('f1deb5','fur'), 'hock':('654938','fur'),
    'inner':('a97968','skin'), 'hoof':('493c34','leather'), 'horn':('786046','leather'),
    'burr':('8d7453','leather'), 'antlertip':('b79870','leather'),
    'ebony':('241f1f','skin'), 'iris':('8a6746','skin'), 'shine':('fff0ce','skin'),
}

# Transverse sections: y, x-radius, floor, keel centre, ridge. Separate dorsal
# and ventral radii keep the belly low at the sternum and tucked at the flank.
EWE = [(-.221,.072,.280,.369,.492),(-.175,.147,.217,.369,.533),
       (-.111,.183,.181,.368,.559),(-.020,.203,.161,.363,.568),
       (.078,.207,.159,.362,.562),(.165,.196,.176,.363,.551),
       (.238,.169,.190,.359,.530),(.302,.111,.226,.356,.479),(.334,.036,.298,.355,.404)]
STAG = [(-.242,.048,.437,.513,.570),(-.196,.096,.367,.484,.595),
        (-.139,.124,.345,.468,.601),(-.059,.129,.347,.466,.594),
        (.050,.130,.350,.470,.595),(.133,.118,.377,.482,.601),
        (.209,.131,.367,.489,.608),(.272,.110,.384,.487,.581),(.311,.065,.425,.483,.550)]


class AnimalBrush(Brush):
    def surface(self,points,faces,material):
        offset=len(self.mesh.vertices)
        self.mesh.vertices.extend(map(Vector,points))
        self.mesh.groups.setdefault(self.bone,[]).extend(range(offset,offset+len(points)))
        self.mesh.faces.extend(tuple(offset+i for i in face) for face in faces)
        self.mesh.face_materials.extend([material]*len(faces))

    def sections(self,rings,material,caps=(True,True)):
        # Hocks, tines and muzzles bend. Orient each section relative to its own
        # centreline so an outer face cannot turn inside out on a tight bend.
        points=[Vector(p) for ring in rings for p in ring]
        n=len(rings[0])
        centers=[sum(points[i:i+n],Vector())/n for i in range(0,len(points),n)]
        faces=[]
        def add(face,out):
            a,b,c=[points[k] for k in face[:3]]
            faces.append(face if (b-a).cross(c-a).dot(out)>=0 else face[::-1])
        if caps[0]: add(tuple(range(n)),centers[0]-centers[1])
        for row in range(len(rings)-1):
            for i in range(n):
                k,j=row*n+i,row*n+(i+1)%n
                add((k,j,j+n,k+n),points[k]+points[j]-2*centers[row])
        if caps[1]: add(tuple(range(len(points)-n,len(points))),centers[-1]-centers[-2])
        self.surface(points,faces,material)


class AnimalMesh(UnitMesh):
    def brush(self,bone):
        return AnimalBrush(self,bone,Vector())


def transverse(b, levels, material, sides=10):
    """Round longitudinal sections, with a slightly squarer muzzle or rib cage."""
    rings=[[(width*cos(a),y,z+h*sin(a)) for a in (tau*i/sides for i in range(sides))]
           for y,z,width,h in levels]
    b.sections(rings,material)


def tube(b, sections, material, sides=5, caps=(False,True)):
    """Taper along the tangent; antler tines and necks keep their oval section on bends."""
    centers=[Vector(p[:3]) for p in sections]
    rings=[]
    for i,(p,(_,_,_,w,d)) in enumerate(zip(centers,sections)):
        tangent=(centers[min(i+1,len(centers)-1)]-centers[max(0,i-1)]).normalized()
        axis=Vector((1,0,0)) if abs(tangent.x)<.83 else Vector((0,1,0))
        v=tangent.cross(axis).normalized()
        u=v.cross(tangent)
        rings.append([p+u*w*cos(a)+v*d*sin(a) for a in (tau*k/sides for k in range(sides))])
    b.sections(rings,material,caps)


def surface(levels,y,a):
    i=next((i for i in range(len(levels)-1) if y<=levels[i+1][0]),len(levels)-2)
    low,high=levels[i:i+2]
    t=max(0,min(1,(y-low[0])/(high[0]-low[0])))
    width,belly,mid,back=[l+(h-l)*t for l,h in zip(low[1:],high[1:])]
    ripple=1.
    if levels is EWE:
        # The locks share the same underlying contour as the fleece body.
        ripple+=.023*cos(7*a+.71*sin(18*y))+.016*sin(29*y+2*a)
    height=back-mid if sin(a)>0 else mid-belly
    return Vector((width*cos(a)*ripple,y,mid+height*sin(a)*ripple))


def stag_hide(b,sides=16):
    rings=[[surface(STAG,y,i*tau/sides) for i in range(sides)] for y,*_ in STAG]
    b.sections(rings,'chestnut')
    first=len(b.mesh.face_materials)-(len(STAG)-1)*sides-1
    for j in range(len(STAG)-1):
        for i in range(sides):
            z=sin(tau*(i+.5)/sides)
            if z<-.65: b.mesh.face_materials[first+j*sides+i]='cream'
            elif z>.88: b.mesh.face_materials[first+j*sides+i]='saddle'


def fleece_body(b):
    # Sculpt coils INTO one continuous fleece. The larger locks follow the
    # shoulder and rump; the atlas adds the small individual crimps.
    locks=[]
    for j in range(7):
        for k in range(8):
            y=-.170+.075*j+.015*sin(j*3+k)
            a=(k+.53*(j%2))*tau/8+.15*sin(j+k*4)
            locks.append((y,a,.037+.011*sin(3*j+k),.035+.007*cos(2*k+j)))
    rings=[]
    for j in range(18):
        y=EWE[0][0]+(.334-EWE[0][0])*j/17
        row=[]
        for k in range(24):
            a=(k+.17*sin(j))*tau/24
            raised=0.
            for cy,angle,rx,ry in locks:
                u=(y-cy)/rx
                if abs(u)>2.7: continue
                v=atan2(sin(a-angle),cos(a-angle))*.18/ry
                v+=.22*sin(1.3*u)
                q=(u+.20*v)**2+v*v
                if q>6: continue
                ridge=.035*exp(-q*.94)
                fold=.007*exp(-((sqrt(q)-1.04)/.37)**2)*(1+.6*sin(atan2(v,u)))
                raised+=ridge-fold
            strength=max(0.,min(1.,(y+.22)*20,(.334-y)*23))
            offset=raised*strength
            p=surface(EWE,y,a)+Vector((cos(a)*offset,0,sin(a)*offset))
            row.append(p)
        rings.append(row)
    b.sections(rings,'fleece')


def dapple(b,y,a,wide,long):
    def patch(u,v,h):
        angle=a+v/.119
        return surface(STAG,y+u,angle)+h*Vector((cos(angle),0,sin(angle)))
    rim=[patch(long*cos(t)+.17*wide*sin(t),wide*sin(t),.0007) for t in (i*tau/7 for i in range(7))]
    b.solid(rim+[patch(0,0,.0022)],[(i,(i+1)%7,7) for i in range(7)],'ivory')


def eye(b,s,x,y,z):
    normal=Vector((s*.88,-.42,.16)).normalized()
    along=Vector((s*.43,.90,0)).normalized()
    up=Vector((-.13*s,.045,.991))
    pos=Vector((s*x,y,z))
    for width,height,relief,depth,material in (
            (.033,.020,.003,.002,'cheek'),(.027,.016,.008,.005,'ebony'),
            (.015,.012,.008,.010,'iris'),(.012,.005,.004,.017,'ebony')):
        ring=[pos+normal*depth+along*(width*cos(a))+up*(height*sin(a)*(1-.25*abs(cos(a))))
              for a in (i*tau/8 for i in range(8))]
        b.solid(ring+[pos+normal*(relief+depth)],[(i,(i+1)%8,8) for i in range(8)],material)
    b.jewel(pos+normal*.023-along*.006+up*.005,(.004,.005,.004),'shine')


def ear(b,s,stag):
    if stag:
        base=Vector((s*.056,-.284,.786));axis=Vector((s*.101,.068,.079))
        depth,width=.015,.032
    else:
        base=Vector((s*.077,-.247,.493));axis=Vector((s*.116,.036,-.064))
        depth,width=.014,.035
    side=axis.cross(Vector((0,1,-.28))).normalized()
    outer=[base+axis*t+side*width*f for t,f in
           ((0,-.27),(.20,-.70),(.52,-1),(.82,-.64),(1,0),(.81,.69),(.47,.96),(.12,.51))]
    mid=base+axis*.48
    inner=[mid+(p-mid)*.72+Vector((0,-depth*.4,.003)) for p in outer]
    b.solid(outer+inner+[mid+Vector((0,-depth,-.003)),mid+Vector((0,depth,-.006))],
            [(i,(i+1)%8,8+(i+1)%8,8+i) for i in range(8)]
            +[(i,(i+1)%8,17) for i in range(8)],'tawny' if stag else 'umber')
    inset=inner+[mid+Vector((0,depth*.10,0))]
    faces=[]
    for i in range(8):
        j=(i+1)%8
        faces.append((i,j,8) if (inset[j]-inset[i]).cross(inset[8]-inset[i]).y<0 else (j,i,8))
    b.surface(inset,faces,'inner')


def face(b,stag):
    if stag:
        tube(b,[(0,-.16,.455,.101,.100),(0,-.185,.552,.090,.086),(0,-.239,.655,.069,.066),
                (0,-.294,.748,.055,.058)],'tawny',10)
        transverse(b,[(-.246,.745,.043,.058),(-.284,.757,.071,.078),(-.326,.751,.069,.066),
                     (-.374,.734,.052,.049),(-.426,.716,.042,.037),(-.462,.710,.032,.027)],'tawny')
        transverse(b,[(-.395,.703,.034,.021),(-.447,.697,.030,.020),(-.466,.702,.023,.010)],'cream',8)
        transverse(b,[(-.446,.715,.032,.021),(-.468,.715,.030,.016),(-.477,.715,.018,.009)],'ebony',8)
        eyes=(.060,-.339,.770)
    else:
        transverse(b,[(-.152,.419,.076,.097),(-.212,.464,.097,.092),(-.263,.468,.099,.088),
                      (-.303,.452,.090,.078),(-.354,.418,.070,.063),(-.392,.396,.054,.045),
                      (-.406,.394,.035,.030)],'umber')
        transverse(b,[(-.327,.392,.054,.038),(-.373,.378,.054,.029),(-.405,.387,.040,.022)],'cheek',8)
        transverse(b,[(-.382,.402,.053,.029),(-.407,.402,.048,.023),(-.416,.399,.036,.014)],'muzzle',8)
        transverse(b,[(-.159,.490,.078,.044),(-.217,.517,.099,.056),
                      (-.261,.520,.099,.046),(-.293,.509,.078,.027),(-.308,.503,.044,.017)],'wooltip',11)
        eyes=(.081,-.301,.474)
    for s in (-1,1):
        eye(b,s,*eyes)
        ear(b,s,stag)
        if not stag:
            b.jewel((s*.031,-.409,.407),(.013,.005,.007),'ebony')


def antler(b,s):
    def beam(points,sides=6):
        scaled=[(s*x,y,z,r,r*.88) for x,y,z,r in points]
        tube(b,scaled,'horn',sides)
        a,z=scaled[-2:]
        root=Vector(a[:3]).lerp(Vector(z[:3]),.59)
        tube(b,[(*root,a[3]*.48,a[4]*.48),(*z[:3],z[3]*1.06,z[4]*1.06)],
             'antlertip',sides)
    b.loft([(s*.043,-.285,.801,.025,.027),(s*.049,-.278,.828,.029,.026),
            (s*.051,-.269,.840,.024,.024)],'burr',8)
    beam([(.047,-.279,.817,.024),(.065,-.253,.873,.023),(.101,-.202,.919,.020),
          (.136,-.141,.955,.016),(.150,-.086,.997,.013),(.144,-.056,1.041,.003)])
    beam([(.067,-.252,.869,.017),(.077,-.289,.906,.013),(.087,-.318,.954,.003)],5)
    beam([(.106,-.198,.925,.014),(.128,-.209,.973,.010),(.133,-.215,1.015,.003)],5)
    beam([(.144,-.124,.967,.012),(.177,-.121,.995,.008),(.193,-.126,1.027,.003)],5)


def legs(mesh,stag,body):
    for s,suffix in ((-1,'L'),(1,'R')):
        for front,prefix in ((True,'Fore'),(False,'Hind')):
            name=prefix+suffix
            x=s*(.083 if stag else .110)
            y=(-.151 if front else .201)+s*.005
            top=.458 if stag else .303
            kn=.245 if stag else .155
            ky=y+(-.036 if not front else -.002)
            ankle_y=y+(.037 if not front else .011)
            mesh.bone(name,(x,y,top),body)
            mesh.bone(name+'Shank',(x,ky,kn),name)
            upper=mesh.brush(name);lower=mesh.brush(name+'Shank')
            thick=(.052 if front else .067) if stag else .047
            upper.loft([(x,ky,kn-.009,.022,.025),(x,ky,kn+.024,.025,.030),
                        (x,y-.012,(top+kn)/2,.034,thick*.78),
                        (x,y,top,.044,thick)],'tawny' if stag else 'umber',7,(False,False))
            hx=y+(.063 if not front else .010)
            lower.loft([(x,ankle_y,.023,.015,.017),(x,ankle_y+.004,.055,.019,.021),
                        (x,hx,kn*.63,.018,.022),(x,ky,kn+.012,.023,.026)],
                       'hock' if stag else 'umber',6,(False,False))
            for toe in (-1,1):
                xx=x+toe*.0105
                lower.loft([(xx,ankle_y-.014,.000,.011,.027),(xx,ankle_y-.011,.014,.012,.028),
                            (x+toe*.008,ankle_y-.001,.039,.010,.019)],'hoof',5,(True,False))


def animate(rig,stag,body,head):
    rig.animation_data_create()
    scene=bpy.context.scene
    scene.render.fps=24
    legs=('ForeL','ForeR','HindL','HindR')
    for clip,period in (('idle',72 if stag else 48),('walk',24)):
        action=bpy.data.actions.new(clip)
        action.use_fake_user=True
        rig.animation_data.action=action
        for step in range(13):
            t=tau*(step%12)/12
            frame=1+period*step//12
            back=rig.pose.bones[body]
            back.location=(0,0,0)
            neck=rig.pose.bones[head]
            neck.rotation_euler=(.09*sin(t) if clip=='idle' else .051*sin(2*t),
                                 .023*(1-cos(t)),(.085 if clip=='idle' else .014)*sin(t))
            neck.keyframe_insert('rotation_euler',frame=frame)
            for k,name in enumerate(legs):
                phase=t+(0,pi,pi+.43,.43)[k]
                swing=(.34 if stag else .32)*sin(phase) if clip=='walk' else 0.
                fold=-.31*max(0,cos(phase)) if clip=='walk' else 0.
                for joint,angle in ((name,swing),(name+'Shank',fold)):
                    bone=rig.pose.bones[joint]
                    bone.rotation_euler=(angle,0,0)
                    bone.keyframe_insert('rotation_euler',frame=frame)
        if clip=='walk':
            # Bake the root height against the planted hoof after all joint
            # curves exist. Read the whole cycle before inserting the offsets.
            model=next(o for o in rig.children if o.type=='MESH')
            heights=[]
            for frame in range(1,period+2):
                scene.frame_set(frame)
                posed=model.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
                heights.append(-min(v.co.z for v in posed.vertices))
            for frame,height in enumerate(heights,1):
                back.location.z=height
                back.keyframe_insert('location',frame=frame)
    rig.animation_data.action=None
    for bone in rig.pose.bones:
        bone.matrix_basis=Matrix.Identity(4)
    scene.frame_set(1)


def build(kind):
    reset_scene()
    stag=kind=='deer'
    mesh=AnimalMesh(kind)
    for tag,(hexcode,_) in PALETTE.items():
        rgb=[int(hexcode[i:i+2],16)/255 for i in (0,2,4)]
        linear=[c/12.92 if c<=.04045 else ((c+.055)/1.055)**2.4 for c in rgb]
        mesh.palette[tag]=make_pbr_material('MAT_'+tag,(*linear,1))
    body,head=('Back','Neck') if stag else ('Fleece','Face')
    mesh.bone(body,(0,.03,.38 if stag else .32))
    mesh.bone(head,(0,-.157,.476 if stag else .41),body)
    b=mesh.brush(body)
    if stag:
        stag_hide(b)
        for row in range(3):
            for j in range(7-row):
                y=-.130+j*.057+.025*row
                a=.968-.300*row+.075*sin(j*1.1+row)
                for s in (-1,1):
                    dapple(b,y+.006*s,pi-a if s<0 else a,.009+.003*cos(j),.016+.004*sin(j*2+row))
        tube(b,[(0,.262,.525,.041,.037),(0,.311,.532,.043,.035),(0,.354,.513,.029,.024),
                (0,.368,.481,.007,.013)],'cream',7)
    else:
        fleece_body(b)
        tube(b,[(0,.268,.380,.052,.059),(0,.319,.370,.052,.061),
                (0,.341,.329,.042,.044),(0,.343,.291,.024,.023)],'honey',7)
    h=mesh.brush(head)
    face(h,stag)
    if stag:
        for s in (-1,1): antler(h,s)
    legs(mesh,stag,body)
    rig=mesh.assemble()
    model=next(o for o in rig.children if o.type=='MESH')
    finish_pbr(model,[PALETTE[tag][1] for tag in mesh.face_materials])
    for bone in rig.pose.bones:
        bone.rotation_mode='XYZ'
    animate(rig,stag,body,head)
    return rig


if __name__=='__main__':
    directory,only=generator_args()
    for name in selected_assets(('sheep','deer'),only,key=str):
        build(name)
        export_glb(str(directory/(name+'.glb')),rigid_parts=True,export_animation_mode='ACTIONS',
                   export_tangents=True,export_vertex_color='ACTIVE')
