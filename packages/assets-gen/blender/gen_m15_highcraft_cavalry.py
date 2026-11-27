"""M15 mounted miniatures, constructed from the five matching orthographic concept sheets."""
import sys
from pathlib import Path
from math import ceil, cos, exp, pi, sin, sqrt, tau

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

import bpy
from mathutils import Vector
from common_utils import export_glb, reset_scene
from gen_m9_civ_heroes import PROFILES, hero_mesh, reins, seated_anatomy
from mathutils.bvhtree import BVHTree
from gen_m10_armoured_riders import harness, helm, lance, shield
import gen_m10_mangudai as steppe
from generator_cli import generator_args, selected_assets
from hero_figures import OPEN, braid
from infantry_costumes import feather
from m9_cavalry_helpers import rider_body, rider_equipment
from m15_equine_craft import build_horse
from m15_cavalry_motion import finish_motion, ground_export
from pbr_craft import GUTTER, UV_NAME, bake_pigment, finish_pbr

BUDGET = {'scout_cavalry': (15000,23000), 'knight': (17000,25000),
          'templar_paladin': (22000,34000), 'cataphract': (22000,34000),
          'steppe_mangudai': (21000,32000)}


def curved_horn(mesh, seat):
    """Hollow ivory hunting horn, with rolled lip, ferrules and a leather suspension loop."""
    b = mesh.brush('Chest',seat)
    def section(t, rscale=1):
        a = -.72*pi+1.10*pi*t
        center = Vector((.147+.013*t,.026+.065*sin(a),.033-.063*cos(a)))
        radius = (.006+.016*t*t)*rscale
        return [center+radius*Vector((cos(q),-sin(q)*sin(a),sin(q)*cos(a)))
                for q in (i*tau/14 for i in range(14))]
    b.sections([section(i/18) for i in range(19)],'ivory',OPEN)
    for t in (0,.22,.72,.97):
        b.sections([section(t,1.13),section(t+.024,1.15)],'gilt',OPEN)
    b.sections([section(1,1.10),section(.998,.74),section(.88,.62)],'bronze',(False,True))
    for t in (.18,.75):
        ring=section(t)[0]
        braid(b,[ring, (.135,.039,.079),(.094,.037,.09)],.003,'welt')


def kettle(mesh, seat):
    head=mesh.brush('Head',seat)
    head.loft([(0,.009,.341,.099,.093),(0,.007,.344,.100,.094),
               (0,.005,.357,.078,.071),(0,.005,.365,.063,.060),
               (0,.008,.391,.051,.048),(0,.012,.406,.026,.027),
               (0,.012,.410,.010,.010)],'pewter',32)
    head.loft([(0,.006,.357,.071,.067),(0,.005,.365,.067,.063)],'welt',30,OPEN)
    for i in range(12):
        a=tau*i/12
        head.jewel((.069*cos(a),.006+.064*sin(a),.361),(.0022,.0022,.0026),'brass')
    mesh.bone('Crest',(0,.012,seat+.402),'Head')
    plume=mesh.brush('Crest',seat)
    for i in range(5):
        pts=[Vector((.003*i,.013,.401)),Vector((.004*i,.024,.430+.002*i)),
             Vector((.003*i,.057,.458)),Vector((.002*i,.087,.448))]
        for j,(a,b) in enumerate(zip(pts,pts[1:])):
            feather(plume,a,b,(.009,.012,.008)[j],'ivory' if i<2 else 'team')


def skirt_plates(mesh, seat, kind):
    """Each Eastern lame has a convex belly, punched eyelets and crossed leather lacing."""
    b=mesh.brush('Chest',seat)
    rus=kind=='steppe_mangudai'
    for row in range(4):
        z=.095+.026*row
        wx=.083+row*.005
        wy=.068+row*.004
        for i in range(22):
            angle=tau*(i+(row%2)*.5)/22
            def pos(x,y,lift=0):
                a=angle+x*.145
                return Vector(((wx+lift)*cos(a),-.003+(wy+lift)*sin(a),z+y*.025))
            rings=[[pos(x,y,lift) for x in (-1,-.52,0,.52,1)]
                   for y,lift in ((-.25,.001),(-.16,.004),(.28,.006),(.79,.003),(1,0))]
            b.fabric(rings,'nomad_lamella' if rus else ('bronze' if (i+row)%5 else 'gilt'))
            if (i+row)%2==0:
                for s in (-1,1):
                    b.rod(pos(s*.56,.48,.007),pos(s*.18,.88,.006),.0018,.0016,'welt' if rus else 'gilt',5,OPEN)


def gothic_plate(mesh, seat):
    b=mesh.brush('Chest',seat)
    # Vertical flutes converge above the plackart. The side and back reflect separate lobes.
    levels=[(.090,.079,.066),(.106,.081,.068),(.134,.086,.071),(.160,.095,.080),
            (.182,.102,.084),(.201,.106,.080),(.221,.103,.070),(.236,.077,.058)]
    def panel(a,j):
        z,w,d=levels[j]
        wave=.0036*cos(18*a+.55*j/7)*sin(pi*j/7)
        return Vector(((w+wave)*cos(a),-.003+(d+wave)*sin(a), z+.008*cos(2*a)))
    b.sections([[panel(i*tau/72,j) for i in range(72)] for j in range(len(levels))],'silver',OPEN)
    for j in (0,7):
        braid(b,[panel(i*tau/36,j) for i in range(37)],.0023,'gilt')
    for s in (-1,1):
        arm=mesh.brush('Arm.'+('R' if s<0 else 'L'),seat)
        for j in range(3):
            z=.159+j*.018
            levels=[(s*.124,.002,z,.038,.049),(s*.123,.002,z+.004,.044,.053),
                    (s*.118,.004,z+.010,.045,.055),(s*.114,.004,z+.024,.036,.046)]
            arm.loft(levels,'silver',24,OPEN)
            arm.loft([levels[0],levels[1]],'pewter',24,OPEN)


def crown(mesh,seat):
    h=mesh.brush('Head',seat)
    h.loft([(0,-.002,.367,.062,.066),(0,-.002,.373,.064,.068),
            (0,-.002,.382,.061,.065)],'gold',32,OPEN)
    for i in range(9):
        a=tau*i/9
        def p(turn,z,bow):
            return Vector(((.062+bow)*sin(a+turn),-.002-(.066+bow)*cos(a+turn),z))
        h.plate([p(-.27,.378,0),p(-.11,.385,.002),p(0,.403,.004),
                 p(.11,.385,.002),p(.27,.378,0)],(.001*sin(a),-.001*cos(a),0),'gold')
        h.jewel(p(0,.377,.003),(.003,.003,.004),'wine')


def riveted_mail(mesh,seat,templar):
    """Visible interlocked wire, at the paladin's sleeve openings and the Eastern face veil."""
    for s,side in ((1,'L'),(-1,'R')):
        b=mesh.brush('Arm.'+side if templar else 'Head',seat)
        for row in range(3):
            for col in range(12 if templar else 6):
                a=(col+.45*(row%2))*tau/12 if templar else s*(col+.42+.38*(row%2))*.26
                center=(Vector((s*.134+.033*cos(a),.004+.036*sin(a),.151-.008*row))
                        if templar else Vector((.061*sin(a),-.006-.065*cos(a),.314-.012*row+.006*abs(sin(a)))))
                tangent=Vector((-sin(a),cos(a),0)) if templar else Vector((cos(a),sin(a),0))
                normal=tangent.cross(Vector((0,0,1))).normalized()
                rings=[]
                for j in range(11):
                    t=tau*j/10
                    radial=tangent*cos(t)+Vector((0,0,sin(t)))
                    axis=.0071*tangent*cos(t)+Vector((0,0,.006*sin(t)))+.0021*normal*sin(t+row*pi)
                    rings.append([center+axis+.00145*(radial*cos(k*tau/4)+normal*sin(k*tau/4)) for k in range(4)])
                b.sections(rings,'silver' if templar else 'darkmetal',OPEN)


def sable_trim(mesh,seat):
    """Two staggered tiers of tapered, directional fur tufts trim the archer's cap."""
    h=mesh.brush('Head',seat)
    for row in range(2):
        for j in range(29):
            a=tau*(j+row*.46)/29
            rings=[]
            for u,w,hair_z in ((0,.009,.352),(.35,.011,.348),(.7,.0075,.342),(1,.0008,.333)):
                a1=a+.087*u
                r=.065+.004*sin(u*pi)+.0015*sin(j*3)
                p=Vector((r*sin(a1),.004-r*cos(a1),hair_z+.008*row+.002*cos(j)))
                tangent=Vector((cos(a1),sin(a1),0))
                normal=Vector((sin(a1),-cos(a1),0))
                rings.append([p+w*cos(q)*tangent+w*.36*sin(q)*normal for q in (k*tau/6 for k in range(6))])
            h.sections(rings,('flax','smoke','fur','beard')[j%4],OPEN)


def mantle_bones(mesh,seat):
    for s,side in ((1,'L'),(-1,'R')):
        mesh.bone('Mantle.'+side,(s*.055,.052,seat+.224),'Chest')


def split_cape(mesh,seat):
    """Two separately hung blue panels open down the back of the courier's jerkin."""
    for s,side in ((1,'L'),(-1,'R')):
        b=mesh.brush('Mantle.'+side,seat)
        def cloth(u,t):
            a=.025+2.15*u
            fold=.008*sin(3*pi*u+.7)*t
            return (s*(.003+.023*t+sin(a)*(.070+.071*t+fold)),
                    .012+cos(a)*(.061+.032*t)+.106*t*t,
                    .244-.209*t-.016*sin(pi*u)*t+.004*cos(4*pi*u)*t)
        for bottom,top,tag in ((0,.017,'gilt'),(.017,.97,'team'),(.97,1,'gilt')):
            b.fabric([[cloth(i/18,bottom+(top-bottom)*j/6) for i in range(19)] for j in range(7)],tag,s<0)
        braid(b,[cloth(0,j/14) for j in range(15)],.002,'brass')


def order_cape(mesh,seat):
    # Drape the hem over the finished barding and the tail, including the cantle.
    hind=set(mesh.groups['Withers'])|set(mesh.groups['Tail'])
    tree=BVHTree.FromPolygons(mesh.vertices,[f for f in mesh.faces if f[0] in hind])
    def surface(u,t,lift=0):
        a=u*1.64
        wave=cos(u*4*pi)*.008*t
        x=sin(a)*(.091+.151*t+wave)
        y=.018+cos(a)*(.055+.045*t)+(.419-.130*abs(u))*t**1.5
        z=.250-.322*t-.116*t*abs(u)**1.6+wave
        if y>.068:
            pos=tree.ray_cast((x,y,1.4),(0,0,-1))[0]
            if pos:
                z=max(z,pos.z-seat+.030+.007*cos(u*4*pi))
        return (x,y+lift*.55,z+lift)
    for s,side in ((1,'L'),(-1,'R')):
        b=mesh.brush('Mantle.'+side,seat)
        for lo,hi,tag,count in ((0,.035,'gilt',1),(.035,.865,'team',17),(.865,.882,'gilt',1),
                                (.882,.968,'team',3),(.968,1,'gold',2)):
            b.fabric([[surface(s*j/20,lo+(hi-lo)*i/count) for j in range(21)]
                      for i in range(count+1)],tag,s>0)
        # A laid gold cross is sewn into the slope of the trailing cloth.
        for u0,u1,t0,t1 in ((0,.048,.24,.69),(.048,.29,.388,.439)):
            b.fabric([[surface(s*(u0+(u1-u0)*j/4),t0+(t1-t0)*i/7,.004)
                       for j in range(5)] for i in range(8)],'gilt',s>0)
        for j in range(10):
            u=(j+.5)/10
            b.fabric([[surface(s*(u+dx),t,.003) for dx in (-w,w)] for t,w in
                      ((.897,.002),(.925,.021),(.953,.002))],'gilt',s>0)


def make_rider(mesh,kind,back,width):
    seat=back+.035
    if kind in ('scout_cavalry','knight'):
        hands=rider_body(mesh,kind,seat,width)
        if kind=='scout_cavalry':
            cloak=set(mesh.groups['Chest'])
            keep=[i for i,(f,tag) in enumerate(zip(mesh.faces,mesh.face_materials))
                  if not (f[0] in cloak and tag=='team')]
            mesh.faces=[mesh.faces[i] for i in keep]
            mesh.face_materials=[mesh.face_materials[i] for i in keep]
            rider_equipment(mesh,kind,seat,hands)
            kettle(mesh,seat)
            curved_horn(mesh,seat)
            mantle_bones(mesh,seat)
            split_cape(mesh,seat)
        else:
            gothic_plate(mesh,seat)
            start=len(mesh.faces)
            shield(mesh,seat,hands['L'],True)
            mesh.face_materials[start:]=['gold' if tag=='ivory' else tag for tag in mesh.face_materials[start:]]
            # The western knight carries plain ash and a forged steel vamplate.
            b=mesh.brush('Fore.R',seat)
            grip=hands['R']
            axis=Vector((-.035,-.065,1)).normalized()
            for lo,hi,r0,r1,tag in ((-.28,-.04,.013,.014,'wood'),(-.04,.05,.012,.012,'welt'),
                (.05,.116,.039,.021,'silver'),(.116,.70,.021,.007,'wood'),
                (.70,.716,.010,.010,'pewter'),(.716,.784,.013,.0008,'silver')):
                b.rod(grip+lo*axis,grip+hi*axis,r0,r1,tag,16)
            mesh.bone('Crest',(0,.014,seat+.390),'Head')
            crest=[i for i in mesh.groups['Head'] if mesh.vertices[i].z>seat+.409]
            mesh.groups['Crest']=crest
            moved=set(crest)
            mesh.groups['Head']=[i for i in mesh.groups['Head'] if i not in moved]
        return hands
    first=len(mesh.faces)
    hands=seated_anatomy(mesh,kind,seat,width)
    if kind=='steppe_mangudai':
        skirt_plates(mesh,seat,kind)
        steppe.lamellar(mesh,seat)
        start=len(mesh.faces)
        steppe.wolf_mantle(mesh,seat)
        tones={'smoke':'beard','fur':'mane_light','flax':'tan'}
        mesh.face_materials[start:]=[tones.get(p,p) for p in mesh.face_materials[start:]]
        start=len(mesh.faces)
        steppe.helmet(mesh,seat)
        mesh.face_materials[start:]=['mane_root' if p in ('madder','plume','lacquer') else p for p in mesh.face_materials[start:]]
        sable_trim(mesh,seat)
        steppe.weapons(mesh,hands,seat)
        return hands
    templar=kind=='templar_paladin'
    head=set(mesh.groups['Head'])
    # Replace the hidden portrait under the great helm; expose the eyes above Byzantine mail.
    remove={i for i in range(first,len(mesh.faces)) if mesh.faces[i][0] in head and
            (templar or min(mesh.vertices[v].z for v in mesh.faces[i])>seat+.344)}
    mesh.faces=[f for i,f in enumerate(mesh.faces) if i not in remove]
    mesh.face_materials=[t for i,t in enumerate(mesh.face_materials) if i not in remove]
    helm(mesh,seat,templar)
    harness(mesh,seat,width,templar)
    riveted_mail(mesh,seat,templar)
    if templar:
        crown(mesh,seat)
        mantle_bones(mesh,seat)
        order_cape(mesh,seat)
        gothic_plate(mesh,seat)
    else:
        skirt_plates(mesh,seat,kind)
        b=mesh.brush('Chest',seat)
        # The porphyry silk sash holds the skirt of independent pendant lames.
        b.loft([(0,.004,.080,.086,.066),(0,.004,.093,.091,.070),
                (0,.004,.104,.087,.069)],'wine',24,OPEN)
        for s,side in ((1,'L'),(-1,'R')):
            skirt=mesh.brush('Thigh.'+side,seat)
            for lo,hi,tag in ((0,.065,'gilt'),(.065,.93,'team'),(.93,1,'gilt')):
                skirt.fabric([[(s*(.100+.095*t+.008*cos(pi*u)),-.055+.080*u,
                                .070-.211*t+.010*sin(pi*u)) for u in (0,.25,.5,.75,1)]
                              for t in (lo,hi)],tag,s<0)
    shield_start=len(mesh.faces)
    shield(mesh,seat,hands['L'],templar)
    if templar:
        mesh.face_materials[shield_start:]=['gold' if p=='ivory' else p for p in mesh.face_materials[shield_start:]]
    lance(mesh,seat,hands['R'],templar)
    return hands


def paint(mesh,model,kind):
    data=model.data
    bake_pigment(data)
    pigment=data.color_attributes['Pigment']
    horse_tags={'sienna_coat','seal_coat','dun_coat','blaze_white'}
    for polygon,tag in zip(data.polygons,mesh.face_materials,strict=True):
        if tag not in horse_tags:
            continue
        for loop in polygon.loop_indices:
            x,y,z=mesh.vertices[data.loops[loop].vertex_index]
            leg=max(0,min(1,(z-.08)/.34))
            flank=sin(31*y+.4*sin(22*z))*sin(23*z+.6*cos(26*x))
            contrast=.26 if tag=='blaze_white' else .62
            gain=1-contrast*(1-leg)**2+.045*flank
            if tag=='dun_coat':
                stripes=exp(-((z-.215)/.105)**4)*(.5+.5*cos(149*z+12*y+7*x))**6
                dorsal=exp(-(x/.020)**2)*max(0,min(1,(z-.66)/.055))*max(0,min(1,(y-.13)/.08))
                gain*=1-.35*stripes-.34*dorsal
            col=pigment.data[loop].color
            col[:]=(*[min(1,c*gain) for c in col[:3]],1)
    profiles_by_tag=PROFILES|{'rose_bronze':'bronze','aged_bronze':'bronze','lamella':'lamellar','blue':'cloth'}
    profiles=[profiles_by_tag[tag] for tag in mesh.face_materials]
    finish_pbr(model,profiles,texture_size=1024)
    # Reuse the cloth swatch for the dyeable weave. Pigment remains a neutral AO layer
    # on the team primitive so its hue can change while its folds keep their relief.
    mats=data.materials
    body,team=mats[0],mats['MAT_TEAM_COLOR']
    images={n.image.name.rsplit(' ',1)[-1]:n.image for n in body.node_tree.nodes if n.type=='TEX_IMAGE'}
    kinds=sorted(set(profiles)-{'team'})
    cell=1024//ceil(sqrt(len(kinds)))
    index=kinds.index('cloth')
    uv=data.uv_layers[UV_NAME]
    cols=ceil(sqrt(len(kinds)))
    for face in data.polygons:
        if mats[face.material_index]!=team:
            continue
        for idx in face.loop_indices:
            p=uv.data[idx].uv
            p.x=(index%cols*cell+GUTTER+.5+p.x*(cell-2*GUTTER-1))/1024
            p.y=(index//cols*cell+GUTTER+.5+p.y*(cell-2*GUTTER-1))/1024
    nt=team.node_tree
    shader=nt.nodes['Principled BSDF']
    default=(.038,.088,.285,1)
    textures={}
    for role,img in images.items():
        node=nt.nodes.new('ShaderNodeTexImage')
        node.image=img
        textures[role]=node.outputs['Color']
    dye=nt.nodes.new('ShaderNodeMixRGB')
    dye.blend_type='MULTIPLY'
    dye.inputs[0].default_value=1
    dye.inputs[2].default_value=default
    nt.links.new(textures['Albedo'],dye.inputs[1])
    nt.links.new(dye.outputs[0],shader.inputs['Base Color'])
    normal=nt.nodes.new('ShaderNodeNormalMap')
    nt.links.new(textures['Normal'],normal.inputs['Color'])
    nt.links.new(normal.outputs['Normal'],shader.inputs['Normal'])
    channels=nt.nodes.new('ShaderNodeSeparateColor')
    nt.links.new(textures['ORM'],channels.inputs[0])
    for channel,name in [('Green','Roughness'),('Blue','Metallic')]:
        nt.links.new(channels.outputs[channel],shader.inputs[name])
    occlusion=nt.nodes.new('ShaderNodeGroup')
    occlusion.node_tree=bpy.data.node_groups['glTF Material Output']
    nt.links.new(channels.outputs['Red'],occlusion.inputs['Occlusion'])


def geometry(kind):
    mesh=hero_mesh(kind)
    mesh.palette['lamella']=mesh.palette['scale']
    mesh.palette['blue']=mesh.palette['silk']
    mesh.bone('Root',(0,0,0))
    back,width=build_horse(mesh,kind)
    horse_bones=set(mesh.bones)
    rider_start=len(mesh.vertices)
    hands=make_rider(mesh,kind,back,width)
    seat=back+.035
    # Match the higher human shoulder line in the orthographic sheets. The riding
    # boots stay on the stirrups; the sloping part of the coat still clears the croup.
    def fit(point):
        point.x*=1.06
        point.z+=max(0,point.z-seat)*.23
    for v in mesh.vertices[rider_start:]:
        fit(v)
    for name,(origin,_) in mesh.bones.items():
        if name not in horse_bones:
            fit(origin)
    for grip in hands.values():
        grip.x*=1.06
        grip.z*=1.23
    bindings=reins(mesh,kind,back,seat,hands)
    return mesh,hands,seat,bindings


def build(kind,directory):
    reset_scene()
    mesh,hands,seat,bindings=geometry(kind)
    rig=mesh.assemble()
    model=next(o for o in rig.children if o.type=='MESH')
    finish_motion(mesh,rig,model,kind,hands,seat,bindings)
    if kind=='templar_paladin':
        # The paired cloth bones animate one sewn cape. Both sides of its centre
        # seam must interpolate the same transforms, including the appliqué.
        left,right=(model.vertex_groups['Mantle.'+s] for s in ('L','R'))
        for owner in (left,right):
            for i in mesh.groups[owner.name]:
                x=mesh.vertices[i].x
                if abs(x)<.060:
                    free=sum(g.weight for g in model.data.vertices[i].groups if g.group in (left.index,right.index))
                    share=.5+x/.120
                    left.add([i],free*share,'REPLACE')
                    right.add([i],free*(1-share),'REPLACE')
    paint(mesh,model,kind)
    model.data.calc_loop_triangles()
    n=len(model.data.loop_triangles)
    low,high=BUDGET[kind]
    if not low<=n<=high:
        raise ValueError(f'{kind}: {n:,} tris outside {low:,}–{high:,}')
    path=directory/(kind+'.glb')
    export_glb(str(path),export_animation_mode='ACTIONS',export_skins=True,
               export_force_sampling=True,export_vertex_color='ACTIVE',export_tangents=True,export_yup=True)
    ground_export(path,kind)
    print(f'[m15] {kind}: {n:,} tris',flush=True)


if __name__=='__main__':
    out,only=generator_args(default_directory=Path(__file__).resolve().parents[2]/'client/public/assets/models/units')
    for kind in selected_assets(tuple(BUDGET),only,key=str):
        build(kind,out)
