"""Covered merchant dray with a four-wheel undercarriage and a soft-skinned draft cob."""

import sys
from math import cos, pi, radians, sin, tau
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bpy
from mathutils import Matrix, Vector

from common_utils import export_glb, reset_scene
from generator_cli import generator_args, selected_assets
from gen_m9_civ_heroes import hero_mesh
from gen_m15_highcraft_cavalry import paint
from hero_figures import OPEN
from m15_equine_craft import HeadSculpt, limb, torso
from m15_cavalry_motion import smooth
from m9_cavalry_helpers import NECK_LINE, cervical_point, sculpt_head
from unit_motion import ground_fall


SCALE = .327
AXLES = ((.742, "Wheel_0"), (1.432, "Wheel_1"))
RADIUS = .236


def board(brush, x, y, z, w, d, h, tag):
    # Clipped end grain and a narrow hand-planed top bevel catch the raking light.
    bevel = min(w, d, h) * .16
    rings = []
    for dz, inset in ((0, 0), (h-bevel, 0), (h, bevel)):
        a, b = w*.5-inset, d*.5-inset
        cut = min(a, b) * .16
        rings.append([(x+px, y+py, z+dz) for px, py in (
            (-a+cut,-b), (a-cut,-b), (a,-b+cut), (a,b-cut),
            (a-cut,b), (-a+cut,b), (-a,b-cut), (-a,-b+cut))])
    brush.sections(rings, tag)


def draft_horse(mesh):
    mesh.bone('Withers', (0, 0, .56), 'Root')
    mesh.bone('HorseHead', (0, -.245, .667), 'Withers')
    mesh.bone('Tail', (0, .355, .682), 'Withers')
    body, head = mesh.brush('Withers'), mesh.brush('HorseHead')
    torso(mesh, 'sienna_coat')
    sculpt_head(HeadSculpt(head), 'sienna_coat', 'scout_cavalry')
    # A row of button braids follows the crest; the loose tail hangs lower than a war mount's.
    for station in NECK_LINE[1:]:
        _,y,z = cervical_point(station,pi/2,.009)
        head.loft([(.007,y,z-.021,.017,.027),(.014,y,z-.009,.029,.032),
                   (.008,y,z+.008,.025,.027),(-.004,y,z+.019,.012,.015)],'mane_root',10)
    tail = mesh.brush('Tail')
    for i in range(5):
        a=tau*i/5
        rows=[]
        for y,z,w in ((.365,.693,.027),(.403,.662,.043),(.440,.574,.053),(.466,.470,.052),
                      (.485,.368,.047),(.493,.282,.037),(.480,.210,.023),(.495,.157,.002)):
            rows.append((.005+.48*w*cos(a),y+.48*w*sin(a),z,w*.64,w*.59))
        tail.loft(rows,'mane_light' if i==2 else 'mane_root',8)
    for side in (-1, 1):
        for front in (True, False):
            limb(mesh, side, front, 'sienna_coat')
    # The padded collar stands proud of the draft cob's withers. The belly girth
    # passes behind the front legs and joins the traces at brass buckles.
    def girth(angle, y):
        return (.169*cos(angle), y + .025*sin(angle), .566+.197*sin(angle))
    for i in range(24):
        body.fabric([[girth((i+j)*tau/24,y) for j in (0,1)] for y in (-.069,-.037)], 'hide')
    for side in (-1,1):
        body.rod((side*.176,-.048,.570),(side*.184,-.048,.570),.017,.016,'bronze',10)
    # Padded oval collar follows the shoulder slope. Two curved brass hames sit outside it.
    rings = []
    for i in range(17):
        a = i*tau/16
        x, y, z = .156*cos(a), -.242+.077*sin(a), .592+.207*sin(a)
        rings.append([(x+.022*cos(a)*cos(t), y+.021*sin(t), z+.022*sin(a)*cos(t))
                      for t in (j*tau/6 for j in range(6))])
    body.sections(rings, 'welt', OPEN)
    for side in (-1, 1):
        curve = [(side*.050,-.315,.412), (side*.174,-.250,.540),
                 (side*.155,-.216,.677), (side*.050,-.167,.790)]
        for a,b in zip(curve, curve[1:]):
            body.rod(a,b,.010,.008,'gilt',6,OPEN)
        body.jewel(curve[-1],(.014,.014,.018),'gilt')
        body.rod((side*.135,-.266,.512),(side*.181,.245,.435),
                 .009,.012,'welt',5,OPEN)
    # A broader chest and shorter, stockier legs distinguish the draft cob from the destrier.
    def cob(point):
        x,y,z = point
        return Vector((x*1.18, y*.95, z*.93))
    mesh.vertices[:] = [cob(p) for p in mesh.vertices]
    for name,(pivot,parent) in mesh.bones.items():
        mesh.bones[name] = (cob(pivot), parent)


def wagon_wheel(mesh, side, y, axle):
    x = side*.336
    name = f'{axle}_{side}'
    mesh.bone(name, (x, y, RADIUS), 'Root')
    brush = mesh.brush(name)

    def rim(profile, tag):
        rings = [[(x+offset, y+radius*cos(j*tau/24), RADIUS+radius*sin(j*tau/24))
                  for j in range(25)] for offset,radius in profile]
        brush.fabric(rings + [rings[0]], tag)

    rim([(-.024,.193),(-.024,.222),(-.019,.228),(.020,.228),(.025,.222),(.025,.193)], 'bark')
    rim([(-.025,.226),(-.026,.232),(-.021,RADIUS),(.021,RADIUS),(.026,.232),(.024,.226)], 'iron')
    for i in range(10):
        a = i*tau/10
        def center(r, offset=0):
            return (x+side*offset, y+r*cos(a), RADIUS+r*sin(a))
        brush.rod(center(.039), center(.205), .018, .0095, 'bark', 7, OPEN)
        brush.rod(center(.212,.025),center(.212,.030),.006,.004,'brass',6)
    for lo,hi,r0,r1,tag in ((-.045,.038,.045,.050,'iron'),(.038,.061,.048,.039,'bark'),
                             (.061,.066,.036,.032,'brass'),(.066,.078,.020,.015,'iron')):
        brush.rod((x+side*lo,y,RADIUS),(x+side*hi,y,RADIUS),r0,r1,tag,10)


def cover(b):
    front, back = .669, 1.547
    # Five stitched bays sag between the corded bows. The pointed ridge and open
    # ends expose the cargo from the rear and keep the hood legible in silhouette.
    def point(t, angle):
        bay = sin(pi*5*t)**2
        breadth = .307 + .017*sin(pi*t) - .007*bay
        h = sin(angle)
        return Vector((breadth*cos(angle), front+(back-front)*t,
                       .775 + .310*h + .101*h**6 - .029*bay*(1-.55*h)))
    segments = 20
    rows = [[point(i/30, j*pi/segments) for j in range(segments+1)] for i in range(31)]
    b.fabric(rows,'quill',True)
    for side in (1,-1):
        k = 0 if side>0 else segments
        upper = [r[k] for r in rows]
        hem = [p+Vector((side*.002,0,-.019-.045*sin(pi*5*i/30)**2)) for i,p in enumerate(upper)]
        b.fabric([upper,hem],'quill',side>0)
        b.fabric([hem,[p+Vector((0,0,-.007)) for p in hem]],'reed',side>0)
    for i in range(6):
        arc = [point(i/5,k*pi/segments) for k in range(segments+1)]
        outside = [Vector((p.x*1.010,p.y,p.z+.006)) for p in arc]
        for a,c in zip(outside,outside[1:]):
            b.rod(a,c,.006,.006,'reed',5,OPEN)
        for p in (arc[0],arc[-1]):
            b.rod((p.x*.86,p.y,.469),p,.011,.009,'bark',8)
            b.jewel((p.x*1.012,p.y,.752),(.012,.012,.019),'reed')
    # End valances carry the replaceable faction colour and gilt merchant lozenge.
    for t,sign in ((0,-1),(1,1)):
        y = point(t,0).y + sign*.007
        xs = [(-1+i/20)*.305 for i in range(41)]
        def edge(x):
            h=max(0,1-(x/.307)**2)**.5
            return .775+.310*h+.101*h**6
        upper=[(x,y,edge(x)) for x in xs]
        lower=[(x,y,edge(x)-.057-.017*cos(x/.305*3*pi)**2) for x in xs]
        b.fabric([upper,lower],'team',sign<0)
        b.fabric([lower,[(x,yy,z-.006) for x,yy,z in lower]],'gilt',sign<0)
        b.plate([(0,y+sign*.003,1.164),(.010,y+sign*.003,1.145),
                 (0,y+sign*.003,1.127),(-.010,y+sign*.003,1.145)],(0,.002,0),'gilt')


def keg(b,x,y,z,r,h):
    sections = [(z,.82),(z+.04*h,.87),(z+.36*h,1),(z+.64*h,1),(z+.96*h,.87),(z+h,.82)]
    b.loft([(x,y,zz,r*mul,r*mul) for zz,mul in sections],'bark',10)
    for height,mul in ((.12,.92),(.74,.99)):
        b.loft([(x,y,z+h*height,r*mul,r*mul),
                (x,y,z+h*(height+.07),r*(mul+.01),r*(mul+.01))],'iron',10,OPEN)


def merchandise(b):
    keg(b,-.109,.699,.414,.105,.262)
    board(b,-.123,1.050,.414,.226,.305,.164,'team')
    board(b,-.123,1.050,.578,.230,.311,.019,'indigo')
    for y in (.943,1.157):
        board(b,-.123,y,.597,.230,.012,.007,'gilt')
        board(b,-.240,y,.413,.009,.016,.186,'welt')
    for x,y,height in ((.118,.656,.168),(.151,.791,.193)):
        levels = [(0,.057),(.028,.081),(.096,.073),(.129,.043),(.142,.024),(.160,.036)]
        b.loft([(x+.011*i/5,y,z*height/.160+.414,r,r*.84) for i,(z,r) in enumerate(levels)],
               'ochre',8)
        b.rod((x+.011,y,.414+height*.86),(x+.011,y,.414+height*.905),.031,.031,'welt',7)
        b.jewel((x+.046,y-.046,.414+.073),(.014,.008,.018),'gilt')
    # Rear hatch carries a strapped dispatch chest and two rolled bolts of dyed wool.
    board(b,0,1.495,.360,.455,.340,.042,'wood')
    board(b,-.025,1.515,.402,.350,.238,.145,'hide')
    # Rounded lid and the straps share the same arch, without straps sinking into the lid.
    def lid(x, extra=0):
        return [(x,1.515+(.119+extra)*cos(a*pi/10),.546+(.057+extra)*sin(a*pi/10))
                for a in range(11)]
    b.sections([lid(-.201),lid(.151)],'hide')
    for x in (-.139,.089):
        b.fabric([lid(x-.010,.003),lid(x+.010,.003)],'welt')
        board(b,x,1.636,.414,.020,.010,.136,'welt')
        b.rod((x,1.643,.509),(x,1.650,.509),.009,.007,'gilt',8)
    b.plate([(-.047,1.638,.552),(-.003,1.638,.552),(-.006,1.638,.504),
             (-.025,1.638,.493),(-.044,1.638,.504)],(0,.006,0),'gilt')
    b.jewel((-.025,1.643,.522),(.006,.003,.011),'black')
    for x,z,tag in ((.151,.485,'madder'),(.133,.545,'fern')):
        b.rod((x,1.119,z),(x,1.480,z),.045,.047,tag,8)
        for y in (1.181,1.407):
            b.rod((x,y,z),(x,y+.017,z),.049,.049,'ochre',8,OPEN)


def wagon(mesh):
    mesh.bone('Wagon', (0,1.085,.362), 'Root')
    b = mesh.brush('Wagon')
    for y,_ in AXLES:
        b.rod((-.349,y,RADIUS),(.349,y,RADIUS),.032,.032,'iron',10)
        for side in (-1,1):
            board(b,side*.18,y,.245,.047,.132,.118,'wood')
    # Driver's bench at the front of the wagon, outside the first canvas bow.
    board(b,0,.576,.593,.482,.112,.024,'bark')
    for side in (-1,1):
        board(b,side*.198,.584,.403,.031,.035,.192,'wood')
    for i in range(5):
        board(b, (i-2)*.107,1.019,.359,.105,.984,.055,('bark','buff')[i%2])
    for s in (-1,1):
        # Shafts run from the body undercarriage to the collar's traces.
        branch = [(s*.236,.930,.356),(s*.237,.571,.362),
                  (s*.223,.293,.406),(s*.200,-.167,.446)]
        for a,c in zip(branch,branch[1:]):
            b.rod(a,c,.022,.017,'bark',7,OPEN)
        b.rod((s*.210,-.130,.444),(s*.183,-.239,.478),.009,.009,'welt',5)
        # The foredeck is open; the tiered plank lip rises over the loaded body.
        for layer in range(2):
            b.plate([(s*.261,.540+.049*layer,.390+.053*layer),
                     (s*.261,1.485,.390+.053*layer),(s*.261,1.510,.439+.053*layer),
                     (s*.261,.602+.063*layer,.439+.053*layer)],(.022,0,0),
                    ('bark','wood')[layer])
        for y in (.73,1.02,1.388):
            board(b,s*.278,y,.371,.023,.031,.144,'buff')
            b.jewel((s*.293,y,.469),(.009,.009,.009),'gilt')
    cover(b)
    merchandise(b)
    for side in (-1,1):
        for y,axle in AXLES:
            wagon_wheel(mesh,side,y,axle)


def animate(rig):
    bones = rig.pose.bones
    scene = bpy.context.scene
    scene.render.fps = 24
    rig.animation_data_create()
    def start(name):
        rig.animation_data.action = None
        for b in bones:
            b.rotation_mode = 'XYZ'
            b.matrix_basis = Matrix.Identity(4)
        action = bpy.data.actions.new(name)
        action.use_fake_user = True
        rig.animation_data.action = action
    def turn(name,frame,x=0,y=0,z=0):
        b = bones[name]
        b.rotation_euler = tuple(radians(i) for i in (x,y,z))
        b.keyframe_insert(data_path='rotation_euler',frame=frame,group=name)
    def heave(name,frame,z):
        b = bones[name]
        b.location.z = z*SCALE
        b.keyframe_insert(data_path='location',frame=frame,group=name)
    start('idle')
    for frame,tilt,glance in ((1,0,0),(14,3,2),(27,1,-6),(39,-1,-2),(49,0,0)):
        turn('HorseHead',frame,tilt,0,glance)
        turn('Tail',frame,0,glance*.95)
    start('walk')
    # Three full strides to one wheel revolution. Sampled quarter strides keep
    # the quaternion exporter from taking the short path back around a wheel.
    for step in range(25):
        frame, t = 1+3*step, tau*step/8
        for station,offset in (('Front',0),('Hind',pi+.35)):
            for side,shift in (('L',0),('R',pi)):
                phase = t+offset+shift
                name = station+'.'+side
                turn(name,frame,22*sin(phase))
                turn(name+'.lower',frame,max(0,cos(phase))*(25 if station=='Front' else -27))
        turn('HorseHead',frame,2.4*sin(2*t),0,1.0*sin(t))
        heave('Withers',frame,.005*(1-cos(2*t)))
        turn('Tail',frame,-3.0*cos(t),3.7*sin(t))
        turn('Wagon',frame,.9*sin(2*t),.55*sin(t))
        for name in ('Wheel_0_1', 'Wheel_0_-1', 'Wheel_1_1', 'Wheel_1_-1'):
            turn(name,frame,step*15)
    start('attack')
    for f,alert in ((1,0),(6,.35),(12,1),(19,.84),(29,0)):
        turn('HorseHead',f,-13*alert,0,7*alert)
        turn('Front.L',f,-11*alert)
        turn('Front.L.lower',f,18*alert)
        turn('Tail',f,-9*alert,4*alert)
    start('death')
    for f,t in ((1,0),(10,.12),(19,.80),(25,1),(30,.94),(36,.96)):
        turn('Withers',f,5*t,74*t)
        heave('Withers',f,-.26*t)
        turn('HorseHead',f,18*t,7*t)
        for side in ('L','R'):
            turn('Front.'+side,f,-25*t)
            turn('Front.'+side+'.lower',f,54*t)
            turn('Hind.'+side,f,21*t)
            turn('Hind.'+side+'.lower',f,-38*t)
        turn('Wagon',f,-12*t,4*t)
    ground_fall(rig,36)
    rig.animation_data.action = None
    for b in bones:
        b.matrix_basis = Matrix.Identity(4)
    scene.frame_set(1)


def bind_cob(mesh, model):
    # Firmer tack keeps its shape; blend the neck and the continuous flesh over each knee.
    groups = model.vertex_groups
    for owner,indices in mesh.groups.items():
        leg = owner.startswith(('Front.', 'Hind.'))
        if not leg and owner not in ('Withers','HorseHead'):
            continue
        for i in indices:
            p = mesh.vertices[i]
            if leg:
                upper = owner.removesuffix('.lower')
                height = mesh.bones[upper+'.lower'][0].z / SCALE
                if abs(p.z-height) >= .048:
                    continue
                a,b,t = upper+'.lower', upper, smooth(.5+(p.z-height)/.096)
            else:
                if p.y > -.114 or p.z < .51:
                    continue
                a,b,t = 'Withers','HorseHead',smooth((p.z-.557-1.80*(p.y+.236))/.45)
            for name,w in ((a,1-t),(b,t)):
                if w>0:
                    groups[name].add([i],w,'REPLACE')
                elif name == owner:
                    groups[name].remove([i])


def create():
    reset_scene()
    mesh = hero_mesh('trade_cart')
    mesh.bone('Root',(0,0,0))
    draft_horse(mesh)
    wagon(mesh)
    triangles = sum(len(face)-2 for face in mesh.faces)
    if not 14000 <= triangles <= 25000:
        raise ValueError(f'trade_cart: {triangles} triangles')
    sculpt = mesh.vertices
    mesh.vertices = [p*SCALE for p in sculpt]
    for name,(pivot,parent) in mesh.bones.items():
        mesh.bones[name] = (pivot*SCALE,parent)
    rig = mesh.assemble()
    mesh.vertices = sculpt
    model = next(child for child in rig.children if child.type == 'MESH')
    bind_cob(mesh, model)
    paint(mesh,model,'trade_cart')
    animate(rig)
    return rig


if __name__ == '__main__':
    directory, only = generator_args()
    for name in selected_assets(('trade_cart',),only,key=str):
        create()
        export_glb(str(directory/(name+'.glb')),export_skins=True,
                   export_animation_mode='ACTIONS',export_force_sampling=True,
                   export_tangents=True,export_vertex_color='ACTIVE')
