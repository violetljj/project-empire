"""The hawk and the sun lion, two heraldic tabletop carriage miniatures."""
from math import cos, pi, radians, sin, tau
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bpy
from mathutils import Matrix, Vector

from common_utils import export_glb, make_pbr_material, reset_scene
from generator_cli import generator_args, selected_assets
from gen_siege_art import beam, hanging_standard, thread
from pbr_craft import finish_pbr
from unit_mesh import UnitMesh
from unit_motion import ground_fall


PAINT = {
    'oak': ('ab7343','wood'), 'darkwood': ('65402c','wood'), 'honey': ('cf9e64','wood'),
    'iron': ('58646c','armour'), 'blade': ('aebbc0','armour'), 'gilt': ('dbaa60','bronze'),
    'bronze': ('a27b55','bronze'), 'patina': ('618079','bronze'), 'rope': ('c2a074','rope'),
    'ink': ('222932','armour'), 'vermilion': ('8c4637','wood'),
}
OPEN = (False,False)


def pigment(code):
    rgb = [int(code[i:i+2],16)/255 for i in (0,2,4)]
    return tuple(c/12.92 if c<=.04045 else ((c+.055)/1.055)**2.4 for c in rgb)+(1,)


def wheel(mesh, name, x, y, radius, half, detailed):
    """Separate iron tire, curved felloe segments and eight open timber spokes."""
    sign = 1 if x>0 else -1
    z = radius
    mesh.bone(name,(x,y,z),'Chassis')
    b = mesh.brush(name)
    def point(depth, rad, a):
        return (x+sign*depth,y+radius*rad*cos(a),z+radius*rad*sin(a))

    count = 16 if detailed else 12
    outline = [(-half,.74),(-half,.92),(-half*.90,.99),(half*.85,1.00),
               (half, .96),(half,.90),(half,.76),(half*.74,.73)]
    for i in range(count):
        a, c = tau*i/count,tau*(i+1)/count
        rows = [[point(dx,r,t) for dx,r in outline] for t in (a,c)]
        first = len(mesh.face_materials)
        b.sections(rows,'iron',OPEN)
        for j in (0,5,6,7):
            mesh.face_materials[first+j] = 'oak' if (i//2)%2 else 'honey'
        if detailed and i%2==0:
            b.jewel(point(half*1.02,.934,(a+c)/2),(.004,.008,.008),'gilt')
    for i in range(8):
        a = tau*i/8+.09
        b.rod(point(0,.16,a),point(0,.78,a),radius*.114,radius*.062,'oak',5,OPEN)
    for offset,outer,r0,r1,mat in ((-1.25,1.28,.265,.25,'darkwood'),
                                   (1.26,1.61,.245,.185,'iron'),(1.59,1.80,.165,.105,'gilt')):
        b.rod((x+sign*half*offset,y,z),(x+sign*half*outer,y,z),radius*r0,radius*r1,
              mat,8,(False,True))


def carriage(mesh, front, rear, big_radius, rear_radius, width):
    mesh.bone('Root',(0,0,0))
    mesh.bone('Chassis',(0,0,.13),'Root')
    mesh.bone('Crest',(0,0,.23),'Chassis')
    b = mesh.brush('Chassis')
    for label,y,r in (('Front',front,big_radius),('Rear',rear,rear_radius)):
        b.rod((-width,y,r),(width,y,r),.025,.025,'iron',8,OPEN)
        for sign,suffix in ((-1,'L'),(1,'R')):
            wheel(mesh,'Wheel'+label+suffix,sign*width,y,r,r*.17,r>.14)
    for side in (-1,1):
        x = side*(width-.067)
        a,c = Vector((x,front-.073,big_radius+.008)),Vector((x,rear+.035,rear_radius+.029))
        beam(b,a,c,.071,.069,'darkwood')
        for t in (.07,.42,.90):
            beam(b,a.lerp(c,t),a.lerp(c,t+.043),.076,.076,'iron')
    for y,z in ((front+.025,big_radius+.007),(rear-.026,rear_radius+.032)):
        beam(b,(-width+.053,y,z),(width-.053,y,z),.078,.058,'oak')


def crest_flag(mesh, x, y, base, rise, trailing, width):
    """A swallowtail with a turned ivory-gold lining and a raised lozenge."""
    b = mesh.brush('Crest')
    tip = base+rise
    b.rod((x,y,base),(x,y,tip+.016),.009,.006,'darkwood',7)
    b.jewel((x,y,tip+.020),(.012,.012,.023),'gilt')
    mesh.bone('Pennant',(x,y,tip-.015),'Crest')
    cloth = mesh.brush('Pennant')
    design = ((0,0),(.33,-.06),(.69,.045),(1,.045),(.77,-.46),(1,-.82),
              (.67,-.69),(.32,-.96),(0,-1))
    def wave(u,v):
        return Vector((x+.008*sin(u*tau)+.008*u,y+u*trailing,tip+v*width))
    points = [wave(u,v) for u,v in design]
    faces = [(0,1,7,8),(1,2,6,7),(2,3,4,6),(6,4,5)]
    cloth.solid(points,faces+[f[::-1] for f in faces],'team')
    for i,j in ((0,1),(1,2),(2,3),(8,7),(7,6),(6,5)):
        a,c = points[i],points[j]
        offset = Vector((0,0,.004 if i>=6 else -.004))
        cloth.plate((a,c,c+offset,a+offset),(.0008,0,0),'gilt')
    for sign in (-1,1):
        cloth.jewel(wave(.33,-.46)+Vector((.003*sign,0,0)),(.003,.012,.017),'gilt')


def hawk(mesh):
    carriage(mesh,-.18,.18,.116,.116,.207)
    b = mesh.brush('Crest')
    for i in range(4):
        beam(b,((i-1.5)*.076,-.255,.177),((i-1.5)*.076,.268,.177),
             .074,.041,'oak' if i%2 else 'honey')
    for sign in (-1,1):
        x = sign*.137
        # Pierced side cheeks, edged in warm oak and blue-black iron.
        for y,z in ((-.22,.279),(.174,.205)):
            beam(b,(x,y,.189),(x,-.098,.339),.039,.038,'darkwood')
        beam(b,(x,-.23,.278),(x,.222,.218),.038,.043,'vermilion')
        hanging_standard(b,sign,sign*.159,.032,.290,.191,.090)
        for yy in (-.17,-.06):
            b.rod((sign*.117,yy,.225),(sign*.117,yy,.373),.033,.032,'rope',10)
            for j in range(3):
                a = j*tau/3
                path = []
                for row in range(7):
                    t=row/6
                    turn=a+tau*.62*t
                    path.append((sign*.117+.031*cos(turn),yy+.031*sin(turn),.236+.122*t))
                thread(b,path,[.006]*len(path),'honey',4)
            for z in (.228,.362):
                b.rod((sign*.117,yy,z),(sign*.117,yy,z+.019),.037,.036,'iron',8,OPEN)
        # Sweeping solid feather carving: the two copper tips curl inward.
        path = [(.105,-.129,.361,.045,.030),(.171,-.163,.388,.043,.027),
                (.246,-.172,.397,.036,.023),(.319,-.134,.407,.028,.019),
                (.372,-.074,.430,.019,.017),(.403,-.041,.454,.009,.013)]
        rings = [[(sign*xx,yy+dy*w,zz+dz*h) for dy,dz in
                  ((1,0),(.54,1),(-.58,1),(-1,.20),(-.64,-1),(.57,-1))]
                 for xx,yy,zz,w,h in path]
        first=len(mesh.face_materials)
        b.sections(rings,'iron')
        for row,tag in ((1,'gilt'),(3,'blade')):
            start=first+1+6*row
            mesh.face_materials[start:start+6]=[tag]*6
        for j in range(3):
            x1,y1,z1,_,_ = path[1+j]
            b.jewel((sign*x1,y1-.005,z1+.025),(.013,.008,.006),'gilt')
        thread(b,[(sign*.399,-.043,.447),(sign*.294,.007,.427),
                  (sign*.165,.082,.395),(sign*.02,.152,.370)],
               [.006,.006,.006,.006],'ink',5)
    # One carved central beak; fixed relief along the back reads as a silver quill.
    beam(b,(0,-.330,.343),(0,.243,.265),.081,.062,'darkwood')
    beam(b,(0,-.283,.372),(0,.207,.307),.032,.015,'gilt')
    for sign in (-1,1):
        outline = [(0,-.399,.385),(sign*.044,-.288,.396),(sign*.025,-.305,.377),
                   (sign*.021,-.260,.374),(0,-.290,.363)]
        b.plate(outline,(0,0,.008),'blade')
        cheek=[(sign*x,y,z) for x,y,z in ((.017,-.340,.378),(.048,-.316,.368),
               (.058,-.274,.366),(.044,-.261,.373),(.031,-.286,.384))]
        b.plate(cheek,(0,0,.012),'gilt')
        b.jewel((sign*.042,-.290,.379),(.009,.012,.006),'ink')
        thread(b,[(sign*.025,.189,.315),(sign*.059,.229,.342),
                  (sign*.044,.256,.363)],[.008,.010,.003],'gilt',5)
    b.rod((-.116,.215,.240),(.116,.215,.240),.033,.033,'rope',10)
    for sign in (-1,1):
        b.rod((sign*.085,.215,.240),(sign*.123,.215,.240),.036,.039,'iron',8)
        b.jewel((sign*.126,.215,.240),(.012,.023,.023),'gilt')
    crest_flag(mesh,-.093,.153,.211,.274,.169,.081)


def sun_lion(mesh):
    carriage(mesh,-.097,.265,.183,.078,.214)
    b = mesh.brush('Crest')
    for sign in (-1,1):
        # High scalloped cheeks taper down toward the little travelling wheels.
        side = ((-.237,.193),(-.201,.267),(-.144,.294),(-.082,.286),(-.047,.305),
                (.044,.284),(.145,.209),(.319,.149),(.338,.116),(.281,.113),
                (.039,.158),(-.079,.211),(-.188,.169))
        b.plate([(sign*.136,y,z) for y,z in side],(.033,0,0),'vermilion')
        for yy,zz in ((-.188,.217),(-.106,.249),(.015,.242),(.106,.199),(.266,.149)):
            b.jewel((sign*.155,yy,zz),(.006,.012,.012),'gilt')
        hanging_standard(b,sign,sign*.158,.082,.248,.114,.092)
        beam(b,(sign*.133,-.153,.264),(sign*.085,.092,.221),.037,.024,'darkwood')
    # Turned solid, with a fixed dark enamel faux aperture and champlevé lion-sun collar.
    def point(y,r,a):
        return (r*cos(a),y,.304-.19*y+r*sin(a))
    def shell(profile,tag,sides=20,caps=OPEN):
        b.sections([[point(y,r,tau*i/sides) for i in range(sides)] for y,r in profile],tag,caps)
    shell([(-.417,.101),(-.400,.115),(-.377,.112),(-.349,.086),(-.255,.079),
           (-.152,.084),(-.118,.096),(.065,.097),(.126,.093),(.157,.077),
           (.178,.056),(.182,.030)],'bronze',20,(False,True))
    shell([(-.413,.064),(-.418,.081),(-.417,.101),(-.401,.113)],'gilt')
    shell([(-.411,.025),(-.412,.050),(-.413,.064)],'ink',20,(True,False))
    for y,r in ((-.365,.106),(-.292,.083),(-.134,.092),(.019,.099),(.115,.095)):
        shell([(y-.007,r),(y-.003,r+.004),(y+.006,r+.004),(y+.009,r)],'gilt')
    for i in range(12):
        a=tau*(i+.5)/12
        # Inlays are curved ribbons on the outside with a patinated tear at the tip.
        for y,span,r in ((-.334,.040,.087),(-.103,.092,.097)):
            points=[point(y,r,a),point(y+span*.52,r+.002,a-.13),point(y+span,r+.003,a),
                    point(y+span*.49,r+.003,a+.13)]
            b.solid(points,[(0,1,2),(0,2,3)],'patina')
    # Enamel shields follow the cast curve, facing the two three-quarter views.
    for side in (-1,1):
        center=.65 if side>0 else pi-.65
        badge=[(-.034,-.31),(-.034,.31),(.002,.35),(.034,0),(.002,-.35)]
        for scale,r,tag in ((1,.086,'gilt'),(.78,.088,'team'),(.31,.089,'gilt')):
            border=[point(-.221+dy*scale,r,center+da*scale) for dy,da in badge]
            middle=point(-.221,r+.002,center)
            b.solid([middle]+border,[(0,k+1,(k+1)%len(border)+1) for k in range(len(border))],tag)
    for sign in (-1,1):
        y,z=-.061,.318
        b.rod((sign*.084,y,z),(sign*.154,y,z),.050,.047,'iron',12)
        b.rod((sign*.151,y,z),(sign*.165,y,z),.041,.031,'gilt',10)
        b.jewel((sign*.165,y,z),(.008,.019,.023),'patina')
    # The brass-cornered coffer carries a relief of three iron orbs on the lid.
    beam(b,(-.123,.228,.179),(.113,.228,.179),.110,.073,'oak')
    beam(b,(-.127,.228,.220),(.117,.228,.220),.119,.023,'darkwood')
    for x in (-.077,.073):
        beam(b,(x,.170,.220),(x,.286,.220),.020,.027,'gilt')
    for x,y in ((-.024,.204),(.022,.208),(.002,.245)):
        b.loft([(x,y,.23,.020,.020),(x,y,.246,.025,.025),(x,y,.260,.016,.016),
                (x,y,.265,.008,.008)],'iron',8,(False,True))
    crest_flag(mesh,-.116,.195,.203,.291,.160,.096)


def animate(rig):
    scene = bpy.context.scene
    scene.render.fps = 24
    rig.animation_data_create()
    bones = rig.pose.bones
    wheels = [b.name for b in bones if b.name.startswith('Wheel')]
    def start(name):
        rig.animation_data.action = None
        for bone in bones:
            bone.rotation_mode = 'XYZ'
            bone.matrix_basis = Matrix.Identity(4)
        act = bpy.data.actions.new(name)
        act.use_fake_user = True
        rig.animation_data.action = act
    def tilt(name,frame,x=0,y=0,z=0):
        bone = bones[name]
        bone.rotation_euler = tuple(radians(v) for v in (x,y,z))
        bone.keyframe_insert(data_path='rotation_euler',frame=frame,group=name)
    start('idle')
    for frame,value in ((1,0),(10,-.45),(24,.92),(36,-.71),(49,0)):
        tilt('Pennant',frame,4*value,3*value,13*value)
    start('walk')
    for i in range(9):
        frame,t = 1+3*i,tau*i/8
        for name in wheels:
            tilt(name,frame,45*i)
        tilt('Crest',frame,.9*sin(2*t),.8*sin(t))
        tilt('Pennant',frame,5*sin(t),2,8*sin(t))
    action = rig.animation_data.action
    bag = action.layers[0].strips[0].channelbag(rig.animation_data.action_slot)
    for curve in bag.fcurves:
        for k in curve.keyframe_points:
            k.interpolation='LINEAR'
    ground_fall(rig,25)
    start('attack')
    for frame,bounce in ((1,0),(7,-.28),(11,.87),(14,1),(20,-.26),(30,0)):
        tilt('Crest',frame,6*bounce,-1.8*bounce)
        tilt('Pennant',frame,-16*bounce,4*bounce,-12*bounce)
    start('death')
    for frame,t in ((1,0),(6,.12),(15,.77),(21,1),(26,.95),(34,1)):
        for name in wheels:
            tilt(name,frame,17*t,(-1 if name.endswith('L') else 1)*74*t)
        chassis=bones['Chassis']
        chassis.scale.z=1-.46*t
        chassis.keyframe_insert(data_path='scale',frame=frame,group='Chassis')
        tilt('Crest',frame,10*t,22*t)
        bone=bones['Crest']
        bone.location.z = -.093*t
        bone.keyframe_insert(data_path='location',frame=frame,group='Crest')
        tilt('Pennant',frame,45*t,58*t)
    ground_fall(rig,34)
    rig.animation_data.action = None
    for bone in bones:
        bone.matrix_basis = Matrix.Identity(4)
    scene.frame_set(1)


RECIPES = (('springald',hawk,(2600,3800)),('bombard_cannon',sun_lion,(3000,4200)))


def build(name,sculpt,budget,directory):
    reset_scene()
    mesh = UnitMesh(name)
    for tag,(color,_) in PAINT.items():
        mesh.palette[tag] = make_pbr_material('MAT_CARRIAGE_'+tag.upper(),pigment(color))
    sculpt(mesh)
    rig = mesh.assemble()
    obj = next(c for c in rig.children if c.type=='MESH')
    profiles = {tag:kind for tag,(_,kind) in PAINT.items()} | {'team':'team'}
    finish_pbr(obj,[profiles[tag] for tag in mesh.face_materials])
    obj.data.calc_loop_triangles()
    tris = len(obj.data.loop_triangles)
    if not budget[0]<=tris<=budget[1]:
        raise ValueError(f'{name} has {tris} triangles, expected {budget}')
    animate(rig)
    export_glb(str(directory/(name+'.glb')),rigid_parts=True,export_animation_mode='ACTIONS',
               export_skins=True,export_force_sampling=False,export_tangents=True,
               export_vertex_color='ACTIVE')
    print(f'[blender-gen] {name}: {tris} triangles')


if __name__=='__main__':
    directory,only = generator_args()
    for name,sculpt,budget in selected_assets(RECIPES,only):
        build(name,sculpt,budget,directory)
