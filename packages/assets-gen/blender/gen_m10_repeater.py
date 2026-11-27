"""Imperial repeater guard, after the TASK-085 painted four-view study."""
import sys
from pathlib import Path
from math import cos, pi, radians, sin, tau

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

import bpy
from mathutils import Matrix, Vector
from common_utils import reset_scene, export_glb
from gen_m9_civ_heroes import PROFILES, animate_foot, hero_mesh
from gen_m9_core_military import finish_military_pbr, foot_legs
from gen_m9_organic_core import garment_bands
from generator_cli import generator_args, selected_assets
from m9_hero_helpers import FOOT_GRIPS, foot_arms, foot_portrait, garment, ground_steps

ID = 'repeater_crossbowman'
OPEN = (False, False)


def lobed_disk(brush, origin, normal, radius, rows, sides=20):
    """Turn the gilded lip, recessed patina and polished convex face as one surface."""
    center, axis = Vector(origin), Vector(normal).normalized()
    u = axis.cross(Vector((0, 0, 1))).normalized()
    v = axis.cross(u)
    rings = [[center + radius * scale * (u * cos(i*tau/sides) + v * sin(i*tau/sides))
              + axis * height for i in range(sides)] for scale, height, _ in rows]
    garment_bands(brush, rings, [row[2] for row in rows[1:]], cap=True)


def plume_feather(brush, base, tip, fan, width, accent):
    """Fold back a metal flight feather, with a ridge and two differently lit vanes."""
    a, b, fan = Vector(base), Vector(tip), Vector(fan).normalized()
    travel = (b-a).normalized()
    fan = (fan - travel * fan.dot(travel)).normalized()
    spine = travel.cross(fan).normalized()
    if spine.x * a.x < 0:
        spine.negate()
    rows = []
    for t, w in ((0,.14),(.22,.78),(.48,1),(.74,.66),(1,.025)):
        p = a.lerp(b,t) - Vector((0,0,.012))*sin(pi*t)
        rows.append([p-fan*width*w, p+spine*.005*w, p+fan*width*w, p-spine*.003*w])
    first = len(brush.mesh.faces)
    brush.sections(rows, 'gilt', OPEN)
    for i in range(first,len(brush.mesh.faces),4):
        brush.mesh.face_materials[i] = accent


def headdress(head):
    courses=[(.746,.059,.064,0),(.751,.065,.068,0),(.757,.063,.066,0),
             (.772,.057,.059,0),(.789,.043,.047,0),(.801,.023,.029,0),(.804,.010,.013,0)]
    garment(head,courses,['gold','gilt','pitch','pitch','steelblue','gold'],24)
    for j in range(6):
        a=tau*j/6-pi/2
        stations = [(radius*cos(a),.003+depth*sin(a),z)
                    for z,radius,depth,_ in courses[2:]]
        for start,end in zip(stations,stations[1:]):
            head.rod(start,end,.0019,.0015,'gilt',5,OPEN)
    for s in (-1,1):
        # Neck lames fan outward below the ears without covering the face.
        for j in range(3):
            z=.746-j*.020
            flap=[(s*.058,-.028,z),(s*.061,.029,z+.004),(s*.050,.057,z),
                  (s*.052,.061,z-.022),(s*.063,.028,z-.021),(s*.057,-.020,z-.016)]
            head.plate(flap,(s*.004,0,0),'darkmetal')
            head.rod(flap[-1],flap[-2],.002,.002,'gold',5,OPEN)
        for j in range(5):
            root=(s*(.052+.001*j),-.022+.002*j,.738+.004*j)
            tip=(s*(.110+.003*sin(j*pi/4)),.078-.009*j,.771+j*.018)
            plume_feather(head,root,tip,(s*.55,-.23,1),.0115,'bronze')
        lobed_disk(head,(s*.056,-.020,.739),(s,-.2,0),.016,
                   [(1,0,''),(.91,.002,'gold'),(.64,.004,'gilt'),(.32,.007,'bronze')],14)
        # Drooping moustache, with the cheek still visible above it.
        head.rod((s*.003,-.059,.705),(s*.020,-.058,.700),.0038,.0032,'ebony',7)
        head.rod((s*.020,-.058,.700),(s*.029,-.052,.692),.0032,.0009,'ebony',6)
        head.rod((s*.010,-.061,.743),(s*.032,-.056,.747),.0027,.0022,'ebony',7)
        head.rod((s*.010,-.060,.738),(s*.030,-.057,.739),.0018,.0011,'ebony',6)
    head.loft([(0,-.042,.686,.011,.012),(0,-.048,.674,.012,.009),
               (0,-.042,.655,.004,.005)],'ebony',9)
    head.mesh.bone('Crest',(0,.006,.804),'Head')
    crest=head.mesh.brush('Crest')
    for j in range(5):
        a=tau*j/5
        crest.loft([(.004*cos(a),.006+.004*sin(a),.804,.004,.004),
                   (.005*cos(a),.010+.004*sin(a),.823,.007,.009),
                   (.006*cos(a),.027+.005*sin(a),.838,.006,.012),
                   (.004*cos(a),.041+.004*sin(a),.832,.002,.004)],'madder' if j%2 else 'plume',7)
    head.loft([(0,.006,.801,.012,.014),(0,.006,.812,.010,.012)],'gold',12)


def court_coat(mesh):
    # Two parted skirts follow the individual hips. The open front exposes the boots.
    for s, side in ((-1,'R'),(1,'L')):
        brush=mesh.brush('Thigh.'+side)
        angles=[-.5*pi+.045+i*(pi-.09)/16 for i in range(17)]
        widths=(.077,.087,.099,.110,.122,.131,.132)
        depths=(.057,.071,.080,.088,.096,.103,.104)
        heights=(.445,.416,.370,.320,.264,.213,.206)
        rows=[]
        for j,(w,d,z) in enumerate(zip(widths,depths,heights)):
            row=[]
            for a in angles:
                t=j/(len(heights)-1)
                ripple=.005*t*cos(7*a+.6)
                row.append((s*(.010*t+(w+ripple)*cos(a)),.004+(d+ripple)*sin(a),
                            z-.011*t*cos(a)+.006*t*cos(5*a)))
            rows.append(row)
        for j,(r,q) in enumerate(zip(rows,rows[1:])):
            for i in range(len(angles)-1):
                tag = 'gilt' if j==len(rows)-2 or i in (0,15) else 'indigo' if i in (4,12) else 'team'
                brush.fabric([r[i:i+2],q[i:i+2]],tag,s<0)
        # Mountain embroidery follows the curved front hem.
        for j in range(2):
            edge=[]
            for i in range(10):
                col=1+i*.65
                k=int(col)
                peak=(.007,.002,.013,.008,.023,.011,.015,.006,.012,.002)[i]
                blend=.18+.25*j+peak/.057
                low=Vector(rows[-2][k]).lerp(Vector(rows[-2][k+1]),col-k)
                high=Vector(rows[-3][k]).lerp(Vector(rows[-3][k+1]),col-k)
                p=low.lerp(high,blend)
                p+=Vector((p.x,p.y,0)).normalized()*.001
                edge.append(p)
            brush.fabric([edge,[p+Vector((0,0,.0023)) for p in edge]],'gilt',s<0)
        # Tasselled frog closure; hangs outside the split in the cloth.
        x=s*.068
        mesh.bone('Tassel.'+side,(x,-.052,.443),'Thigh.'+side)
        tassel=mesh.brush('Tassel.'+side)
        for dx in (-.003,0,.003):
            tassel.loft([(x+dx,-.052,.443,.002,.002),(x+s*.004+dx,-.058,.412,.003,.003),
                        (x+s*.009+dx,-.064,.394,.004,.004),(x+s*.017+dx,-.070,.363,.002,.003)],
                       'red' if dx else 'plume',6)


def armour(mesh):
    chest=mesh.brush('Chest')
    garment(chest,[(.386,.079,.058,0),(.421,.085,.061,0),(.457,.078,.058,0),
                   (.500,.083,.068,0),(.545,.097,.074,0),(.589,.106,.078,0),
                   (.612,.104,.068,0),(.633,.078,.055,0),(.644,.044,.039,0)],
            ['pitch','pitch','darkmetal','darkmetal','darkmetal','pitch','steelblue','gold'],20)
    garment(chest,[(.439,.084,.064,0),(.444,.086,.066,0),(.465,.083,.065,0),
                   (.470,.082,.064,0)],['gilt','welt','gold'],18)
    chest.loft([(0,0,.636,.039,.036),(0,0,.651,.033,.030),(0,0,.678,.030,.029)],'complexion',12,OPEN)
    # Curved overlapping tiles cast real shadows along the flanks and lower breastplate.
    for j in range(3):
        for i in range(18):
            a=(i+.42*(j%2))*tau/18
            z=.466+j*.023
            w,d=.085+.006*j,.071+.003*j
            def point(da, dz, r):
                return ((w+r)*cos(a+da),.002+(d+r)*sin(a+da),z+dz)
            outline=[point(-.16,.025,0),point(.16,.025,0),point(.16,.010,.002),
                     point(.04,-.002,.004),point(-.12,.006,.003)]
            chest.plate(outline,(.0012*cos(a),.0012*sin(a),0),'darkmetal' if (i+j)%3 else 'steelblue')
            chest.solid([point(-.13,.013,.005),point(.04,.004,.006),point(.14,.016,.005),
                         point(.04,.009,.007)],[(0,1,3),(1,2,3)],'gilt')
    for s,side in ((-1,'R'),(1,'L')):
        lobed_disk(chest,(s*.047,-.059,.588),(s*.42,-1,.12),.043,
                   [(1,0,''),(1,.003,'bronze'),(.95,.006,'gold'),(.86,.006,'gilt'),
                    (.82,.006,'pitch'),(.70,.012,'silver'),(.42,.018,'silver'),(.13,.020,'pewter')],24)
        arm=mesh.brush('Arm.'+side)
        shoulder=mesh.bones['Arm.'+side][0]
        elbow=mesh.bones['Fore.'+side][0]
        for j in range(4):
            base=shoulder.lerp(elbow,.04+.135*j)
            rings=[]
            for dz,rad in ((-.013,1),(-.009,1.04),(.009,.93),(.021,.49)):
                rings.append([base+Vector((.045*rad*cos(a),.046*rad*sin(a),dz-.012*s*cos(a)))
                              for a in (tau*k/12 for k in range(12))])
            garment_bands(arm,rings,['gilt','pitch' if j%2 else 'steelblue','bronze'],cap=j==0)
        fore=mesh.brush('Fore.'+side)
        hand=Vector(FOOT_GRIPS[ID][0 if s<0 else 1])
        for t0,t1,r0,r1,tag in ((.16,.21,.027,.028,'gold'),(.21,.73,.028,.022,'steelblue'),
                                 (.73,.76,.023,.023,'gilt'),(.77,.87,.021,.019,'welt')):
            fore.rod(elbow.lerp(hand,t0),elbow.lerp(hand,t1),r0,r1,tag,12,OPEN)
        # Fingertips curl under the display stock.
        for k in range(4):
            p=hand+Vector(((k-1.5)*.005,-.010,-.001))
            fore.rod(p,p+Vector((.002,-.006,-.010)),.003,.0027,'complexion',6)
        shin=mesh.brush('Shin.'+side)
        knee=mesh.bones['Shin.'+side][0]
        ankle=Vector((s*.069,.004-s*.009,.055))
        for frac,r,tag in ((.12,.025,'welt'),(.24,.028,'bronze'),(.70,.034,'welt'),(.78,.036,'gilt')):
            p=ankle.lerp(knee,frac)
            shin.loft([(p.x,p.y+.004,p.z,r,r+.002),
                       (p.x,p.y+.004,p.z+.005,r+.0005,r+.002)],tag,12,OPEN)
        greave=[]
        for frac,r in ((.12,.023),(.28,.026),(.60,.034),(.77,.032)):
            mid=ankle.lerp(knee,frac)
            greave.append([mid+Vector((r*sin(a),.003-r*cos(a),.003*abs(sin(a))))
                           for a in (-.88,-.45,0,.45,.88)])
        shin.fabric(greave,'steelblue')
    lobed_disk(chest,(0,-.066,.454),(0,-1,0),.014,[(1,0,''),(.8,.002,'gilt'),(.4,.004,'gold')],12)


def quiver(chest):
    p,q=Vector((-.066,.064,.407)),Vector((.079,.093,.680))
    axis=(q-p).normalized()
    u=axis.cross(Vector((0,1,0))).normalized()
    v=axis.cross(u)
    for j in range(10):
        off=.022*(u*cos(j*tau/10)+v*sin(j*tau/10))
        chest.rod(p+off,q+off,.007,.008,'reed' if j%3 else 'wood',7,OPEN)
    for t in (.04,.19,.80,.97):
        mid=p.lerp(q,t)
        chest.rod(mid-axis*.004,mid+axis*.004,.030,.030,'bronze' if t in (.19,.80) else 'gilt',14,OPEN)
    for j in range(6):
        off=.015*(u*cos(j*tau/6)+v*sin(j*tau/6))
        tip=q+off*1.5+axis*(.061+.013*sin(j*2))
        chest.rod(q+off,tip,.002,.0022,'wood',6)
        for d in (u,-u):
            chest.plate([tip-axis*.030,tip-axis*.015+d*.006,tip+d*.004,tip-axis*.004],
                        .001*v,'quill' if j%3 else 'ochre')


def repeater(mesh):
    # The silhouette is a single lacquered display prop; ornaments follow the moving hand.
    hand,front=(Vector(v) for v in FOOT_GRIPS[ID])
    axis=(front-hand).normalized()
    cross=axis.cross(Vector((0,0,1))).normalized()
    up=cross.cross(axis).normalized()
    brush=mesh.brush('Fore.R')
    def pos(x,y,z):
        return hand+axis*x+cross*y+up*z
    def shell(stations,tag):
        rings=[]
        for x,w,lo,hi in stations:
            k=min(w*.28,(hi-lo)*.22)
            rings.append([pos(x,y,z) for y,z in ((-w,lo+k),(-w+k,lo),(w-k,lo),(w,lo+k),
                                                  (w,hi-k),(w-k,hi),(-w+k,hi),(-w,hi-k))])
        brush.sections(rings,tag)
    shell([(-.095,.012,-.024,.004),(-.070,.018,-.017,.010),(.015,.016,-.012,.016),
           (.168,.017,-.012,.014),(.254,.010,-.005,.012)],'wood')
    shell([(-.014,.024,.014,.045),(.002,.026,.014,.055),(.132,.024,.014,.053),
           (.146,.021,.015,.043)],'wood')
    shell([(-.011,.024,.047,.054),(.001,.028,.053,.060),(.135,.025,.051,.058)],'lacquer')
    for x in (.001,.124):
        shell([(x,.026,.013,.054),(x+.005,.027,.013,.056)],'gold')
    for s in (-1,1):
        # Inlaid gilt cloud scroll on the cheeks of the lacquered box.
        ribbon=[pos(.014+.098*j/16,s*.026,.034+.008*sin(j*tau/12))
                for j in range(17)]
        brush.fabric([ribbon,[p+up*.002 for p in ribbon]],'gilt',s>0)
        limb=[pos(x,s*y,z) for x,y,z in ((.245,0,.008),(.239,.046,.010),(.223,.087,.013),
                                          (.194,.119,.017),(.171,.136,.015),(.162,.146,.022))]
        for j,(a,b) in enumerate(zip(limb,limb[1:])):
            brush.rod(a,b,.010-j*.0014,.0085-j*.0014,'bronze' if j in (0,4) else 'wood',8)
        brush.rod(limb[-1],pos(.075,0,.023),.0015,.0015,'quill',5,OPEN)
    # A bronze finger-guard gives the underside its characteristic visible loop.
    loops=[pos(x,0,z) for x,z in ((.054,-.006),(.049,-.026),(.032,-.034),(.012,-.027),(.008,-.009))]
    for a,b in zip(loops,loops[1:]):
        brush.rod(a,b,.0032,.0032,'bronze',7)


def animate_trimmings(rig):
    """Secondary motion on the silk knots and crown tuft, timed to footsteps and recoil."""
    envelopes={
        'idle':[(0,0),(.24,1),(.5,0),(.74,-1),(1,0)],
        'walk':[(0,1),(.17,-.4),(.37,-1),(.55,-.3),(.77,1.15),(1,1)],
        'attack':[(0,0),(.40,-.5),(.52,1.4),(.64,-.8),(.82,.27),(1,0)],
        'death':[(0,0),(.2,-.25),(.45,-1.6),(.63,1.4),(.76,-.7),(1,.10)],
    }
    for clip,keys in envelopes.items():
        rig.animation_data.action=action=bpy.data.actions[clip]
        first,last=map(int,action.frame_range)
        gain=.32 if clip=='idle' else 1
        for joint,pitch,roll in (('Crest',-15,8),('Tassel.L',11,8),('Tassel.R',-9,-7)):
            bone=rig.pose.bones[joint]
            bone.rotation_mode='XYZ'
            for t,sway in keys:
                bone.rotation_euler=(radians(pitch*gain*sway),radians(roll*gain*sway),0)
                bone.keyframe_insert(data_path='rotation_euler',frame=round(first+t*(last-first)),group=joint)
            bone.matrix_basis=Matrix.Identity(4)
    rig.animation_data.action=None
    bpy.context.scene.frame_set(1)


def build(directory):
    reset_scene()
    mesh=hero_mesh(ID)
    mesh.bone('Root',(0,0,0))
    mesh.bone('Chest',(0,.004,.391),'Root')
    mesh.bone('Head',(0,0,.650),'Chest')
    foot_legs(mesh,'spearman')
    foot_arms(mesh,ID)
    foot_portrait(mesh,ID)
    court_coat(mesh)
    armour(mesh)
    headdress(mesh.brush('Head'))
    quiver(mesh.brush('Chest'))
    repeater(mesh)
    rig=mesh.assemble()
    model=next(obj for obj in rig.children if obj.type=='MESH')
    finish_military_pbr(model,[PROFILES[tag] for tag in mesh.face_materials])
    animate_foot(rig,ID)
    ground_steps(rig,model,False,ID)
    animate_trimmings(rig)
    model.data.calc_loop_triangles()
    print(f'[repeater] {len(model.data.loop_triangles)} sculpt triangles', flush=True)
    export_glb(str(directory/(ID+'.glb')),export_animation_mode='ACTIONS',export_skins=True,
               export_force_sampling=True,export_vertex_color='ACTIVE',export_tangents=True)


if __name__=='__main__':
    out,only=generator_args(default_directory=Path(__file__).resolve().parents[2]/'client/public/assets/models/units')
    for name in selected_assets((ID,),only,key=str):
        build(out)
