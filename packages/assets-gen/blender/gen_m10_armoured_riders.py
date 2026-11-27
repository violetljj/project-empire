"""Build the Order's plate lancer and the imperial cataphract from the Task 085 plates."""
import sys
from pathlib import Path
sys.dont_write_bytecode = True
sys.path.insert(0,str(Path(__file__).resolve().parent))

from math import cos, pi, radians, sin, tau
import bpy
from mathutils import Matrix, Vector

from common_utils import export_glb, reset_scene
from generator_cli import generator_args, selected_assets
from gen_m9_civ_heroes import (PROFILES, hero_mesh, heraldic_cross, reins, seated_anatomy,
                               skin_mount, western_cape)
from gen_m9_core_military import finish_military_pbr
from hero_figures import OPEN, braid
from m9_cavalry_helpers import warhorse
from m9_hero_helpers import ground_steps
from m10_heavy_barding import chamfron, crinet, fitted_cover, peytral
from unit_motion import animate_unit

RIDERS = ('templar_paladin','cataphract')


def plume(mesh,seat,paladin):
    """Curved pennaceous vanes versus a long swept brush of plum horsehair."""
    head=mesh.brush('Head',seat)
    pivot=Vector((0,.004,.396 if paladin else .406))
    head.loft([(0,.004,pivot.z-.010,.016,.017),(0,.004,pivot.z+.009,.016,.018),
               (0,.004,pivot.z+.018,.011,.012)],'gilt',12)
    mesh.bone('Crest',pivot+Vector((0,0,seat)),'Head')
    pen=mesh.brush('Crest',seat)
    count=9 if paladin else 5
    for i in range(count):
        k=2*i/(count-1)-1
        if paladin:
            # Ivory quills open into a broad fan, with a crease and graded barbs on either side.
            def point(t):
                return pivot+Vector((k*(.012+.105*t),(.100+.047*(1-k*k))*t**1.4,
                                    .026+.156*sin(t*pi*.79)*(1-.26*abs(k))-.056*t*t))
            rows=[]
            for j in range(10):
                t=j/9
                p=point(t)
                tangent=point(min(1,t+.01))-point(max(0,t-.01))
                w=.022*(sin(pi*t)**.65)+.001
                axis=Vector((1,-.5*k,-.26*k)).normalized()
                rows.append([p-axis*w,p+Vector((0,-.0035,.003)),p+axis*w])
            pen.fabric([r[:2] for r in rows],'white',True)
            pen.fabric([r[1:] for r in rows],'ivory',True)
            for j in (3,5,7):
                t=j/9
                p=point(t)
                for s in (-1,1):
                    pen.fabric([[p,p+Vector((.0007,0,.001))],
                                [point(t+.065)+axis*s*.013,point(t+.065)+axis*s*.013+Vector((0,.0015,0))]],
                               'flax')
        else:
            rings=[]
            sweep=((0,.006,.005),(.013,.050,.016),(.057,.078,.019),
                   (.095,.067,.016),(.131,.019,.016),(.151,-.045,.013),(.178,-.103,.001))
            for j,(y,z,w) in enumerate(sweep):
                p=pivot+Vector((k*.019*(.25+j/8),y-.009*k*k,z+.010*k*k+.009*k))
                # The brush turns through the crest and falls down the nape.
                py,pz,_=sweep[max(j-1,0)]
                qy,qz,_=sweep[min(j+1,len(sweep)-1)]
                cross=Vector((0,pz-qz,qy-py)).normalized()
                rings.append([p+Vector((w*cos(a),0,0))+cross*w*.75*sin(a) for a in (n*tau/5 for n in range(5))])
            pen.sections(rings,'wine' if i%3 else 'surcoat')


def helm(mesh,seat,paladin):
    head=mesh.brush('Head',seat)
    if paladin:
        head.loft([(0,-.004,.253,.037,.041),(0,-.007,.264,.050,.054),
                   (0,-.007,.322,.062,.067),(0,-.003,.372,.058,.063),
                   (0,0,.385,.055,.055),(0,0,.395,.042,.043)],'silver',18)
        for s in (-1,1):
            def shell(a,z,extra):
                return (s*(.063+extra)*sin(a),-.006-(.069+extra)*cos(a),z+.003*sin(a))
            for lo,hi,dye in ((.325,.337,'horse_lash'),(.338,.342,'gilt')):
                head.fabric([[shell(a,z,.002) for a in (.035,.33,.67,.90,1.20)] for z in (lo,hi)],dye,s<0)
            for j in range(4):
                a=.24+j*.18
                braid(head,[shell(a,.280,.001),shell(a,.298,.002)],.0016,'ink')
        head.plate([(-.004,-.071,.370),(.004,-.071,.370),(.007,-.078,.329),
                    (.003,-.067,.263),(-.003,-.067,.263),(-.007,-.078,.329)],(0,.003,0),'gilt')
    else:
        # Lower half of the organic portrait is left exposed within the mail coif.
        for i in range(14):
            a=-.92+(pi+1.84)*i/14
            b=-.92+(pi+1.84)*(i+1)/14
            for z,w,h,dye in ((.245,.078,.027,'gilded_mail'),(.272,.072,.045,'darkmetal'),(.317,.060,.025,'gilded_mail')):
                head.fabric([[(w*cos(q),.009+w*.9*sin(q),z+.018*max(0,-sin(q))) for q in (a,b)],
                             [((w-.004)*cos(q),.009+(w-.004)*.9*sin(q),z+h) for q in (a,b)]],dye)
        levels=[(.330,.061,.064),(.338,.065,.067),(.352,.064,.065),(.373,.055,.056),
                (.391,.038,.042),(.405,.017,.019)]
        head.loft([(0,.006,z,w,d) for z,w,d in levels],'bronze',18)
        for j in range(8):
            a=tau*j/8
            braid(head,[((w+.001)*cos(a),.006+(d+.001)*sin(a),z) for z,w,d in levels[2:]],.0026,'gilt')
        head.loft([(0,.005,.334,.066,.068),(0,.005,.344,.067,.068)],'gilt',18,OPEN)
    plume(mesh,seat,paladin)


def shield(mesh,seat,hand,paladin):
    b=mesh.brush('Fore.L',seat)
    center=Vector(hand)+Vector((.038,-.037,-.018))
    f=Vector((.76,-.64,.085)).normalized()
    side=Vector((.64,.76,0)).normalized()
    up=side.cross(f)*-1
    w,h=(.116,.169) if paladin else (.128,.131)
    def pos(x,y,standoff=0):
        return center+side*(w*x)+up*(h*y)+f*(.018+.030*max(0,1-x*x-y*y)+standoff)
    outline=([(0,1),(.68,.89),(1,.67),(.95,.32),(.73,-.18),(.36,-.71),(0,-1),
              (-.36,-.71),(-.73,-.18),(-.95,.32),(-1,.67),(-.68,.89)] if paladin else
             [(cos(q*tau/22),sin(q*tau/22)) for q in range(22)])
    inner=.90 if paladin else .78
    for out,inside,dep,dye in ((1,1,-.016,'hide'),(1,.94,0,'gilt'),(.94,inner,0,'gold' if paladin else 'team'),
                               (inner,.09,.0004,'team' if paladin else 'wine')):
        b.sections([[pos(x*out,y*out,dep) for x,y in outline],
                    [pos(x*inside,y*inside,0) for x,y in outline]],dye,(out==inside,inside<.1))
    if paladin:
        heraldic_cross(b,lambda x,y:pos(x,y,.008),.76,.75)
    else:
        for j in range(8):
            a=tau*j/8+.08
            vx,vy=cos(a),sin(a)
            tip=pos(vx*.86,vy*.86,.006)
            for s,dye in ((-1,'gilt'),(1,'sun')):
                b.solid([pos(vx*.14,vy*.14,.008),pos(vx*.28-s*.102*vy,vy*.28+s*.102*vx,.006),tip,
                         pos(vx*.45,vy*.45,.012)],[(0,1,3),(1,2,3)],dye)
        for t,r,rise in ((.018,.028,.007),(.025,.024,.014),(.039,.016,.009)):
            b.rod(pos(0,0,t-.017),pos(0,0,t+rise-.017),r,r*.79,'gilt',12)
    for x,y in outline[::3 if paladin else 4]:
        b.jewel(pos(x*.961,y*.961,.005),(.0033,.0033,.0033),'silver')


def lance(mesh,seat,hand,paladin):
    b=mesh.brush('Fore.R',seat)
    axis=Vector((-.065,-.085,1)).normalized()
    def at(t): return hand+axis*t
    end=.565 if paladin else .630
    b.rod(at(-.39),at(end),.011 if paladin else .008,.006,'wood',9)
    for i in range(6):
        z=-.038+i*.014
        b.rod(at(z),at(z+.004),.012,.012,'welt',8,OPEN)
    for z in (-.38,.044,end-.020):
        b.rod(at(z),at(z+.010),.012,.010,'gilt',8,OPEN)
    if paladin:
        b.rod(at(.041),at(.075),.014,.032,'gilt',12)
        b.rod(at(.076),at(end-.024),.021,.007,'ivory',12)
        for i in range(51):
            a=tau*3.2*i/51
            h=(end-.100)/51
            rad=.021*(1-i/51)+.007*i/51+.001
            def mark(j,offset):
                return at(.076+h*j)+Vector((rad*cos(a+offset),rad*sin(a+offset),0))
            b.fabric([[mark(0,0),mark(0,1.68)],[mark(1,.40),mark(1,2.08)]],'team')
        def flag(u,v):
            cut=.058*(1-abs(2*v-1))*u**3
            return at(end-.018-.087*v)+Vector((.150*u-cut,.084*u-.56*cut,
                                                 .009*sin(6*u)-.021*u+.015*u*u*cos(pi*v)))
        for lo,hi,dye in ((0,.07,'gilt'),(.07,.93,'team'),(.93,1,'gilt')):
            b.fabric([[flag(i/9,v) for i in range(10)] for v in (lo,hi)],dye)
        heraldic_cross(b,lambda x,y:flag(.28+x,.50+y)+Vector((0,-.003,0)),.14,.32)
    b.rod(at(end),at(end+.069),.015,.001,'silver' if paladin else 'gilt',6)


def harness(mesh,seat,width,paladin):
    chest=mesh.brush('Chest',seat)
    for s,label in ((-1,'R'),(1,'L')):
        arm=mesh.brush('Arm.'+label,seat)
        shin=mesh.brush('Shin.'+label,seat)
        for j in range(3 if paladin else 2):
            x=s*(.120-.005*j)
            z=.166+.016*j
            arm.loft([(x,0,z,.041,.048),(x,0,z+.006,.044,.051),
                      (x-s*.005,0,z+.025,.035,.043)],'silver' if paladin else 'scale',12,OPEN)
            arm.loft([(x,0,z,.042,.049),(x,0,z+.003,.044,.051)],'gilt',12,OPEN)
        if paladin:
            for j in range(3) if s<0 else ():
                z=.093+.015*j
                chest.loft([(0,0,z,.078,.064),(0,0,z+.012,.077,.064)],'pewter',12,OPEN)
            for j in range(3):
                x=.022+j*.019
                braid(chest,[(s*x,-.063,.130),(s*(x+.003),-.076,.176),
                              (s*(x+.013),-.062,.206)],.0024,'gilt')
            knee=mesh.bones['Shin.'+label][0]-Vector((0,0,seat))
            shin.jewel(knee+Vector((s*.009,-.019,0)),(.030,.023,.031),'silver')
        else:
            corners=[(s*.067,-.037,.093),(s*.079,.046,.094),(s*(width+.036),.051,-.110),
                     (s*(width+.047),-.044,-.147),(s*(width+.022),-.107,-.107)]
            chest.plate(corners,(s*.006,0,0),'wine')
            braid(chest,[Vector(q)+Vector((s*.005,0,0)) for q in corners[1:]],.003,'gilt')
    if not paladin:
        for row in range(3):
            for j in range(12):
                a=tau*(j+(row%2)*.5)/12
                w=.077+(.017*row/3)
                p=Vector((w*cos(a),w*.83*sin(a)-.004,.128+.023*row))
                tangent=.019*Vector((-sin(a),cos(a),0))
                sink=Vector((0,0,.024))
                cx=Vector((cos(a),sin(a),0))
                chest.solid([p-tangent,p+tangent,p+tangent*.8-sink*.75,p-sink,p-tangent*.8-sink*.75,
                     p+.004*cx-.4*sink],[(i,(i+1)%5,5) for i in range(5)],'scale' if (j+row)%4 else 'gilt')


def secondary_motion(rig):
    for action in bpy.data.actions:
        rig.animation_data.action=action
        a,b=map(int,action.frame_range)
        sequence={'idle':(0,2,0,-1,0),'walk':(0,-5,3,-5,0),
                  'attack':(0,-6,-10,7,0),'death':(0,-6,15,-14,-8)}[action.name]
        for i,tilt in enumerate(sequence):
            frame=round(a+(b-a)*i/4)
            for name,x,y in (('Crest',tilt,.28*tilt),('Mantle.L',-.47*tilt,.16*tilt),
                             ('Mantle.R',-.35*tilt,-.20*tilt)):
                bone=rig.pose.bones.get(name)
                if bone:
                    bone.rotation_mode='XYZ'
                    bone.rotation_euler=(radians(x),radians(y),0)
                    bone.keyframe_insert(data_path='rotation_euler',frame=frame,group=name)
    rig.animation_data.action=None
    for joint in rig.pose.bones: joint.matrix_basis=Matrix.Identity(4)
    bpy.context.scene.frame_set(1)


def build(kind,directory):
    reset_scene()
    mesh=hero_mesh(kind)
    paladin=kind==RIDERS[0]
    mesh.bone('Root',(0,0,0))
    back,width=warhorse(mesh,'knight')
    skin={v for face,tag in zip(mesh.faces,mesh.face_materials) if tag=='seal_coat' for v in face}
    cover=fitted_cover(mesh,back,paladin)
    crinet(mesh,paladin)
    chamfron(mesh,paladin)
    if paladin:
        peytral(mesh,cover)
        colors={'seal_coat':'blaze_white','mane_root':'ivory','mane_light':'flax'}
        mesh.face_materials=[colors.get(t,t) for t in mesh.face_materials]
    seat=back+.035
    start=len(mesh.faces)
    hands=seated_anatomy(mesh,kind,seat,width)
    headdress=set(mesh.groups['Head'])
    hidden=[i for i in range(start,len(mesh.faces)) if mesh.faces[i][0] in headdress and
            (paladin or min(mesh.vertices[v].z for v in mesh.faces[i])>seat+.344)]
    hidden=set(hidden)
    if not paladin:
        colors={'steelblue':'darkmetal','silver':'bronze','pewter':'wine'}
        mesh.face_materials[start:]=[colors.get(t,t) for t in mesh.face_materials[start:]]
    mesh.faces=[f for i,f in enumerate(mesh.faces) if i not in hidden]
    mesh.face_materials=[t for i,t in enumerate(mesh.face_materials) if i not in hidden]
    helm(mesh,seat,paladin)
    harness(mesh,seat,width,paladin)
    cape=[]
    if paladin:
        for side,name in ((-1,'Mantle.R'),(1,'Mantle.L')):
            mesh.bone(name,(side*.055,.052,seat+.224),'Chest')
        cape_start=len(mesh.vertices)
        western_cape(mesh.brush('Chest',seat),True)
        cape=range(cape_start,len(mesh.vertices))
    else:
        # A short imperial collar leaves the scalloped horse armour visible from behind.
        b=mesh.brush('Chest',seat)
        b.loft([(0,.007,.204,.105,.080),(0,.004,.213,.099,.071)],'gilt',16,OPEN)
        b.loft([(0,.004,.213,.099,.071),(0,0,.248,.041,.045)],'wine',16,OPEN)
    shield(mesh,seat,hands['L'],paladin)
    lance(mesh,seat,hands['R'],paladin)
    bindings=reins(mesh,kind,back,seat,hands)
    rig=mesh.assemble()
    model=next(o for o in rig.children if o.type=='MESH')
    skin_mount(mesh,model,kind,skin,bindings)
    if cape:
        left,right=[model.vertex_groups.new(name=name) for name in ('Mantle.L','Mantle.R')]
        for idx in cape:
            p=mesh.vertices[idx]
            free=min(1,max(0,(p.y-.060)/.22))
            share=min(1,max(0,.5+p.x/.115))
            model.vertex_groups['Chest'].add([idx],1-free,'REPLACE')
            left.add([idx],free*share,'REPLACE')
            right.add([idx],free*(1-share),'REPLACE')
    finish_military_pbr(model,[PROFILES[t] for t in mesh.face_materials])
    model.data.calc_loop_triangles()
    triangles=len(model.data.loop_triangles)
    if not 6000<=triangles<=8800:
        raise ValueError(f'{kind}: {triangles} triangles outside the hero target')
    animate_unit(rig,kind,True)
    secondary_motion(rig)
    ground_steps(rig,model,True,kind)
    export_glb(str(directory/(kind+'.glb')),export_skins=True,export_yup=True,
               export_animation_mode='ACTIONS',export_force_sampling=True,
               export_vertex_color='ACTIVE',export_tangents=True)
    print(f'[m10-armour] {kind} {triangles:,} tris',flush=True)


if __name__=='__main__':
    directory,only=generator_args(default_directory=Path(__file__).resolve().parents[2]/'client/public/assets/models/units')
    for kind in selected_assets(RIDERS,only,key=str):
        build(kind,directory)

