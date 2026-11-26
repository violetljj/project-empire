"""Two-wheel merchant caravan. Geometry and bone pivots share the same design scale."""

import sys
from math import cos, pi, radians, sin, tau
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bpy
from mathutils import Matrix, Vector

from common_utils import export_glb, make_pbr_material, reset_scene
from generator_cli import generator_args, selected_assets
from hero_figures import OPEN, drape, finish, pigments
from hero_figures_mount import barrel, horse_head, leg
from unit_mesh import UnitMesh
from unit_motion import ground_fall


SCALE = .327
AXLE_Y, RADIUS = 1.055, .280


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
    mesh.bone('Withers', (0,0,.474), 'Root')
    mesh.bone('HorseHead', (0,-.218,.571), 'Withers')
    mesh.bone('Tail', (0,.32,.50), 'Withers')
    body, head = mesh.brush('Withers'), mesh.brush('HorseHead')
    barrel(body)
    horse_head(head)
    # Pale face blaze narrows at the bridge, then fans into a soft star.
    head.solid([(-.028,-.394,.859),(.025,-.394,.859),(.012,-.424,.832),
                (.006,-.488,.762),(-.004,-.502,.748),(-.009,-.448,.800)],
               [(0,1,2,5), (5,2,3,4)], 'oat')
    mesh.brush('Tail').loft([(0,.477,.177,.014,.015),(.008,.464,.243,.043,.037),
                              (.009,.422,.349,.046,.045),(0,.377,.459,.038,.032),
                              (0,.331,.525,.029,.024)], 'mane', 8)
    for side in (-1, 1):
        for station in ('Front', 'Hind'):
            leg(mesh, side, station)
    # Padded oval collar follows the shoulder slope. Two curved brass hames sit outside it.
    rings = []
    for i in range(17):
        a = i*tau/16
        x, y, z = .132*cos(a), -.261+.086*sin(a), .558+.137*sin(a)
        rings.append([(x+.022*cos(a)*cos(t), y+.021*sin(t), z+.022*sin(a)*cos(t))
                      for t in (j*tau/6 for j in range(6))])
    body.sections(rings, 'welt', OPEN)
    for side in (-1, 1):
        curve = [(side*.060,-.325,.454), (side*.138,-.271,.532),
                 (side*.115,-.210,.622), (side*.069,-.170,.704)]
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


def wagon_wheel(mesh, side):
    x = side*.318
    name = 'Wheel.' + ('L' if side>0 else 'R')
    mesh.bone(name, (x,AXLE_Y,RADIUS), 'Root')
    b = mesh.brush(name)
    def rim(profile, tag):
        n = 16
        rings = [[(x+side*offset, AXLE_Y+r*cos(k*tau/n), RADIUS+r*sin(k*tau/n))
                  for k in range(n)] for offset,r in profile]
        # A closed annular section keeps the spokes and road visible through the wheel.
        for i in range(n):
            j = (i+1)%n
            slab = [[row[k] for row in rings] for k in (i,j)]
            b.sections(slab,tag,OPEN)
    rim([(-.025,.220),(-.026,.267),(.026,.267),(.026,.223)], 'bark')
    rim([(-.024,.266),(-.026,.274),(-.021,RADIUS),(.023,RADIUS),
         (.028,.272),(.026,.266)],'iron')
    for i in range(8):
        a = i*tau/8
        b.rod((x,AXLE_Y+.043*cos(a),RADIUS+.043*sin(a)),
              (x,AXLE_Y+.235*cos(a),RADIUS+.235*sin(a)),.021,.013,'buff',5,OPEN)
    b.rod((x-side*.055,AXLE_Y,RADIUS),(x+side*.065,AXLE_Y,RADIUS),.057,.046,'bark',10)
    b.rod((x+side*.056,AXLE_Y,RADIUS),(x+side*.076,AXLE_Y,RADIUS),.038,.031,'gilt',8)


def cover(b):
    # Four sprung bows under hand-tensioned linen. The scalloped selvedge and
    # shadowed undercut leave daylight between the gunwale and the wagon cover.
    front, back = .803, 1.504
    count, segments = 8, 12
    def point(i, angle):
        t = i/count
        thorax = sin(pi*t)
        tension = sin(pi*i/2)**2
        w = .327 + .012*thorax - .007*tension
        return Vector((w*cos(angle), front+(back-front)*t,
                       .713 + (.371+.014*thorax-.011*tension)*sin(angle)))
    for i in range(count):
        tag = 'team' if i in (1,2,5,6) else 'quill'
        arc = [[point(i+j,k*pi/segments) for k in range(segments+1)] for j in (0,1)]
        drape(b,arc,tag)
        for side in (1,-1):
            a0,a1 = arc[0][0 if side>0 else -1], arc[1][0 if side>0 else -1]
            middle = (a0+a1)/2
            line = [a0, middle, a1]
            hem = [p+Vector((side*.003,0,-v)) for p,v in zip(line,(.034,.064,.034))]
            drape(b,[line,hem],tag)
            drape(b,[hem,[p+Vector((side*.002,0,-.009)) for p in hem]],'ochre')
    for i in (0,4,count):
        arc = [point(i,k*pi/segments) for k in range(segments+1)]
        for a,c in zip(arc,arc[1:]):
            b.rod(a,c,.009,.009,'bark',4,OPEN)
        for p in (arc[0],arc[-1]):
            b.rod((p.x*.80,p.y,.436),p,.015,.012,'buff',6)


def keg(b,x,y,z,r,h):
    sections = [(z,.82),(z+.04*h,.87),(z+.36*h,1),(z+.64*h,1),(z+.96*h,.87),(z+h,.82)]
    b.loft([(x,y,zz,r*mul,r*mul) for zz,mul in sections],'bark',10)
    for height,mul in ((.12,.92),(.74,.99)):
        b.loft([(x,y,z+h*height,r*mul,r*mul),
                (x,y,z+h*(height+.07),r*(mul+.01),r*(mul+.01))],'iron',10,OPEN)


def merchandise(b):
    keg(b,-.109,.699,.414,.105,.262)
    keg(b,-.115,.913,.414,.11,.288)
    for x,y,height in ((.118,.656,.168),(.151,.791,.193)):
        levels = [(0,.057),(.028,.081),(.096,.073),(.129,.043),(.142,.024),(.160,.036)]
        b.loft([(x+.011*i/5,y,z*height/.160+.414,r,r*.84) for i,(z,r) in enumerate(levels)],
               'ochre',8)
        b.rod((x+.011,y,.414+height*.86),(x+.011,y,.414+height*.905),.031,.031,'welt',7)
        b.jewel((x+.046,y-.046,.414+.073),(.014,.008,.018),'gilt')
    # Rear hatch carries a strapped dispatch chest and two rolled bolts of dyed wool.
    board(b,-.054,1.340,.414,.310,.247,.139,'bark')
    board(b,-.054,1.340,.553,.328,.256,.028,'buff')
    for x in (-.160,.052):
        board(b,x,1.339,.576,.022,.258,.009,'welt')
    b.jewel((-.054,1.466,.534),(.025,.008,.026),'gilt')
    for x,z,tag in ((.151,.485,'madder'),(.133,.545,'fern')):
        b.rod((x,1.119,z),(x,1.480,z),.045,.047,tag,8)
        for y in (1.181,1.407):
            b.rod((x,y,z),(x,y+.017,z),.049,.049,'ochre',8,OPEN)


def wagon(mesh):
    mesh.bone('CartBed', (0,AXLE_Y,.362), 'Root')
    b = mesh.brush('CartBed')
    b.rod((-.349,AXLE_Y,RADIUS),(.349,AXLE_Y,RADIUS),.035,.035,'iron',8)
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
                    ('bark','madder')[layer])
        for y in (.73,1.02,1.388):
            board(b,s*.278,y,.371,.023,.031,.144,'buff')
            b.jewel((s*.293,y,.469),(.009,.009,.009),'gilt')
    cover(b)
    merchandise(b)
    for side in (-1,1):
        wagon_wheel(mesh,side)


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
        turn('CartBed',frame,.9*sin(2*t),.55*sin(t))
        for name in ('Wheel.L','Wheel.R'):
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
        turn('CartBed',f,-12*t,4*t)
    ground_fall(rig,36)
    rig.animation_data.action = None
    for b in bones:
        b.matrix_basis = Matrix.Identity(4)
    scene.frame_set(1)


def create():
    reset_scene()
    mesh = UnitMesh('trade_cart')
    pigments(mesh)
    mesh.palette['chestnut'] = make_pbr_material('MAT_CART_BUCKSKIN',(.34,.198,.087,1))
    mesh.bone('Root',(0,0,0))
    draft_horse(mesh)
    wagon(mesh)
    mesh.vertices[:] = [p*SCALE for p in mesh.vertices]
    for name,(pivot,parent) in mesh.bones.items():
        mesh.bones[name] = (pivot*SCALE,parent)
    rig = mesh.assemble()
    finish(mesh,rig)
    animate(rig)
    return rig


if __name__ == '__main__':
    directory, only = generator_args()
    for name in selected_assets(('trade_cart',),only,key=str):
        create()
        export_glb(str(directory/(name+'.glb')),rigid_parts=True,export_skins=True,
                   export_animation_mode='ACTIONS',export_force_sampling=True,
                   export_tangents=True,export_vertex_color='ACTIVE')
