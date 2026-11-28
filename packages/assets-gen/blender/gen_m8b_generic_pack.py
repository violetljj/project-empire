"""M8B generic buildings and units, exported directly into the model library."""

import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

from common_utils import export_glb, reset_scene
from generator_cli import generator_args, selected_assets
# Foot units

from math import cos, sin, tau
from mathutils import Vector
from hero_figures import OPEN, braid, drape, pigments
from infantry_costumes import BOW, GUARD


def foot_helmet(head, style):
    # The visor line stays above the sculpted eyes. The kettle hat curls up
    # fore and aft, whereas the sallet extends over the nape.
    kettle = style == 'hand_cannoneer'
    levels = ((.094,.095,.684),(.153,.137,.678),(.156,.141,.687),(.101,.104,.706),
              (.083,.088,.737),(.045,.061,.761),(.012,.031,.774)) if kettle else (
              (.102,.118,.641),(.109,.120,.669),(.115,.116,.690),(.100,.099,.707),
              (.091,.092,.730),(.053,.075,.751),(.012,.046,.757))
    rings = []
    for i,(w,d,h) in enumerate(levels):
        ring = []
        for j in range(16):
            a = j*tau/16
            rise = .033*abs(sin(a))**2 if kettle else .045*max(0,-sin(a))-.015*max(0,sin(a))
            ring.append((w*cos(a),d*sin(a)+.011,h+rise*max(0,1-i/4)))
        rings.append(ring)
    head.sections(rings[:2],'steelblue',(False,False))
    head.sections(rings[1:3],'gilt' if kettle else 'silver',OPEN)
    head.sections(rings[2:],'pewter' if kettle else 'steelblue',(False,True))
    braid(head,[(0,-.078,.711),(0,-.060,.747),(0,.004,.776),
                (0,.058,.762),(0,.092,.725)],.005,'gilt' if kettle else 'pewter')


def pavise(body):
    # Five curved staves form a peaked shield with a raised central spine.
    def point(u,t,lip=0):
        x = .172*u*(.78+.22*sin(t*1.9))
        return (x,.126+.057*(1-abs(u))+.016*t+lip,
                .203+t*.478+.028*abs(u)*(1-t)+.047*(1-u*u)*t)
    for i in range(5):
        u,v = -.99+.4*i, -.608+.4*i
        u,v = max(-1,u),min(1,v)
        outline = [point(u,0),point(v,0),point(v,.54),point(v,1),point(u,1),point(u,.54)]
        body.plate(outline,(0,.015,0),'bark' if i%2 else 'wood')
        for low,high,tag in ((.13,.18,'bronze'),(.41,.64,'team'),(.65,.68,'gilt'),(.96,1,'welt')):
            offset = .10*(1-abs((u+v)/2)) if low==.41 or low==.65 else 0
            body.plate([point(u,low+offset,.009),point(v,low+offset,.009),
                        point(v,high+offset,.009),point(u,high+offset,.009)],(0,.003,0),tag)
    for u in (-.84,.84):
        for t in (.16,.40,.91):
            body.jewel(point(u,t,.012),(.008,.005,.008),'gilt')


def foot_ranged(mesh, style, anatomy):
    from gen_wave6_foot_elites import GRIPS
    hand = mesh.brush('Fore.R')
    rear,front = (Vector(h) for h in GRIPS[anatomy])
    forward = (front-rear).normalized()
    side = Vector((forward.y,-forward.x,0)).normalized()
    up = Vector((0,0,1))
    if style == 'heavy_crossbowman':
        pavise(mesh.brush('Chest'))
        end = rear+forward*.330
        hand.rod(rear-forward*.096,end,.021,.025,'wood',7)
        for sign in (-1,1):
            pts = [end+side*sign*v-forward*w for v,w in ((0,0),(.065,.005),(.118,.030),(.170,.075))]
            for j,(a,b) in enumerate(zip(pts,pts[1:])):
                hand.rod(a,b,.018-j*.003,.015-j*.003,'silver' if j!=1 else 'steelblue',6,OPEN)
            hand.rod(pts[-1],rear+forward*.186,.004,.003,'quill',4,OPEN)
        for t in (.02,.25,.31):
            hand.rod(rear+forward*t,rear+forward*(t+.012),.026,.026,'bronze',7,OPEN)
        for sign in (-1,1):
            braid(mesh.brush('Chest'),[(sign*.038,-.091,.397),(sign*.059,-.099,.458),
                  (sign*.095,-.089,.511),(sign*.099,-.067,.540)],.005,'silver')
        return
    hand.rod(rear-forward*.117,front,.029,.024,'wood',8)
    axis = rear+up*.021
    for a,b,r0,r1,tag in ((.012,.047,.032,.038,'bronze'),(.047,.122,.038,.031,'bronze'),
                          (.122,.312,.032,.028,'gold'),(.312,.368,.028,.033,'bronze'),
                          (.368,.385,.034,.034,'gilt')):
        hand.rod(axis+forward*a,axis+forward*b,r0,r1,tag,10,(False,True))
    hand.rod(axis+forward*.385,axis+forward*.386,.022,.021,'pitch',10,(False,True))
    ember = rear+Vector((.045,-.042,.077))
    braid(hand,[rear+Vector((.05,-.024,.02)),rear+Vector((.075,-.045,.055)),ember],.005,'reed')
    hand.jewel(ember,(.008,.008,.010),'ember')
    body = mesh.brush('Chest')
    for sign in (-1,1):
        points=[(sign*x,y,z) for x,y,z in ((-.102,-.068,.550),(-.047,-.098,.503),
                                            (.003,-.107,.469),(.050,-.095,.427),(.092,-.065,.385))]
        drape(body,[[(x-.012,y-.004,z) for x,y,z in points],[(x+.012,y-.004,z) for x,y,z in points]],'welt')
    for i in range(4):
        x,y,z=-.082+i*.044,-.107+.018*abs(i-1.5),.520-i*.030
        body.rod((x,y,z),(x+.006,y-.004,z-.041),.009,.014,'wood',6)
        body.jewel((x,y-.010,z),(.012,.009,.007),'bronze')


def build_foot(kind):
    from gen_wave6_foot_elites import DYES, SURFACES, champion_face, habit, limbs
    from common_utils import make_pbr_material
    from gen_elite_infantry import perform
    from pbr_craft import finish_pbr
    from unit_mesh import UnitMesh
    anatomy={'heavy_crossbowman':BOW,'hand_cannoneer':GUARD}[kind]
    mesh = UnitMesh(kind)
    pigments(mesh)
    limbs(mesh,anatomy)
    body=mesh.brush('Chest')
    habit(body,anatomy)
    head=champion_face(mesh,anatomy)
    # Dye the underlying garment before adding its insignia and props.
    dyes={'heavy_crossbowman':{'madder':'pewter','steelblue':'team'},
          'hand_cannoneer':{'silver':'hide','pewter':'welt'}}[kind]
    mesh.face_materials=[dyes.get(tag,tag) for tag in mesh.face_materials]
    foot_helmet(head,kind)
    foot_ranged(mesh,kind,anatomy)
    extra=DYES.copy()
    for tag in set(mesh.face_materials).intersection(extra):
        code,_ = extra[tag]
        rgb=[int(code[i:i+2],16)/255 for i in (0,2,4)]
        linear=[v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4 for v in rgb]
        mesh.palette[tag]=make_pbr_material('M8B '+tag,(*linear,1))
    emission={}
    if 'ember' in mesh.face_materials:
        emission['ember']=make_pbr_material('MAT_WICK_EMBER',(1,.21,.032,1),
            emission_color=(1,.15,.012,1),emission_strength=.72)
        mesh.palette['ember']=emission['ember']
    rig=mesh.assemble()
    obj=next(child for child in rig.children if child.type=='MESH')
    profiles=SURFACES | {'ember':'ember'}
    finish_pbr(obj,[profiles[tag] for tag in mesh.face_materials],emissive_materials=emission)
    perform(rig,anatomy)


# Mounted units

def field_saddle(mesh, seat_base, width, camel):
    """Cut a stepped blanket around each flank, with a woven border following its folds."""
    from math import cos, pi
    from hero_figures import OPEN, braid

    b = mesh.brush('Withers')
    for side in (-1, 1):
        rows = [[], [], [], [], []]
        for j in range(9):
            t = (j - 4) / 4
            y = .015 + (.244 if camel else .186) * t
            lean = .015 * t * t
            x = width * (1 - .11 * t * t)
            hem = seat_base - (.126 if camel else .091) + .068 * t*t + .013*cos(j*pi)
            rows[0].append((side*.024, y, seat_base+.18-lean))
            rows[1].append((side*x*.83, y, seat_base+.153-lean))
            rows[2].append((side*(x+.031), y, seat_base+.048))
            rows[3].append((side*(x+.040), y, hem+.028))
            rows[4].append((side*(x+.039), y, hem))
        for a, c, pigment in zip(rows, rows[1:], ('welt','team','team','madder' if camel else 'oat')):
            b.fabric([a,c], pigment, side>0)
        for j in (1, 3, 5, 7):
            x, y, z = rows[3][j]
            p = [(x+side*.004, y+dy, z+dz) for dy,dz in
                 ((-.026,.041),(0,.066),(.026,.041),(0,.015))]
            b.plate(p, (side*.002,0,0), 'oat' if camel else 'welt')
            if camel:
                b.rod((x,y,z-.022),(x+side*.006,y,z-.073),.007,.014,'ochre',5,OPEN)
        braid(b, [(side*.093,-.074,seat_base+.174),(side*(width+.006),-.069,seat_base+.084),
                  (side*(width+.045),-.046,seat_base-.036),(side*.146,-.025,seat_base-.121)], .009,'welt')
        if not camel:
            # Short floating leather breast scales leave the entire neck in view.
            for j in range(5):
                y = -.272+.043*j
                x = side*(.132+.011*j)
                z = seat_base+.069-.008*j
                b.plate([(x,y-.022,z),(x+side*.016,y+.023,z+.014),
                         (x+side*.026,y+.033,z-.063),(x+side*.012,y,z-.085),
                         (x+side*.004,y-.020,z-.052)],(side*.007,0,0),'hide' if j%2 else 'welt')
                b.jewel((x+side*.018,y+.004,z-.012),(.006,.009,.007),'gilt')
    b.loft([(0,.002,seat_base+.137,.13,.141),(0,.004,seat_base+.176,.105,.122)],'hide',10)


def desert_roundel(mesh, seat):
    from math import sin, cos, tau
    from hero_figures import OPEN

    fore = mesh.brush('Fore.L', seat)
    def ring(radius, depth, count=16):
        return [(.194+radius*cos(a),-.159+.35*radius*cos(a)-depth,.19+radius*sin(a))
                for a in (tau*i/count for i in range(count))]
    for radius, outer, depth, rise, pigment in ((.034,.103,.045,.023,'hide'),(.103,.115,.023,.015,'brass'),
                                                (.115,.115,.015,0,'welt'),(.115,.028,0,.010,'leather')):
        fore.sections([ring(radius,depth),ring(outer,rise)],pigment,OPEN)
    fore.rod((.194,-.195,.19),(.194,-.219,.19),.037,.016,'gilt',10)
    for j in range(8):
        a = tau*j/8
        fore.jewel((.194+.081*cos(a),-.188+.028*cos(a),.19+.081*sin(a)),(.009,.005,.009),'brass')


def camel_pace(rig):
    """Change the horse's diagonal trot to a lateral pace with a gentle saddle roll."""
    from math import cos, pi, radians, sin
    import bpy
    from mathutils import Matrix

    rig.animation_data.action = bpy.data.actions['walk']
    for i in range(9):
        frame = 1 + 3*i
        phase = i*pi/4
        for side, offset in (('R',0),('L',pi)):
            for station, lag in (('Front',0),('Hind',.26)):
                leg = station+'.'+side
                t = phase+offset+lag
                for bone, pitch in ((leg,22*sin(t)), (leg+'.lower',(29 if station=='Front' else -26)*max(0,cos(t)))):
                    joint = rig.pose.bones[bone]
                    joint.rotation_euler = (radians(pitch),0,0)
                    joint.keyframe_insert(data_path='rotation_euler', frame=frame, group=bone)
        for name, pitch, roll in (('Chest',-1.8*sin(2*phase),-2.8*cos(phase)),
                                  ('HorseHead',2.1*sin(2*phase),1.3*cos(phase))):
            joint = rig.pose.bones[name]
            joint.rotation_euler = (radians(pitch),radians(roll),0)
            joint.keyframe_insert(data_path='rotation_euler',frame=frame,group=name)
    rig.animation_data.action = None
    for joint in rig.pose.bones:
        joint.matrix_basis = Matrix.Identity(4)
    bpy.context.scene.frame_set(1)


def build_mounted(kind):
    from gen_wave6_mounted_elites import PROFILE, camel, horse, paint, rider
    from gen_mounted_elites import PaintedMount, mounted_attack, weapons
    from hero_figures import OPEN, braid
    from mathutils import Vector
    from pbr_craft import finish_pbr
    from unit_motion import animate_unit

    is_camel = kind == 'camel_rider'
    dress = 'imperial_camel' if is_camel else 'cavalry_archer'
    mesh = PaintedMount(kind)
    paint(mesh,dress)
    mesh.bone('Root',(0,0,0))
    z,width = camel(mesh) if is_camel else horse(mesh,'steppe_mangudai')
    seat = z+.158
    field_saddle(mesh,z,width,is_camel)
    rider(mesh,dress,seat)
    if is_camel:
        desert_roundel(mesh,seat)
        chest = mesh.brush('Chest',seat)
        chest.fabric([[(-.087,-.091,.286),(-.053,-.098,.285)],
                      [(.013,-.108,.207),(.045,-.107,.209)],
                      [(.078,-.066,.145),(.098,-.051,.152)]], 'hide')
    else:
        head = mesh.brush('Head',seat)
        head.loft([(0,0,.437,.100,.086),(0,.004,.459,.106,.097),
                   (0,.009,.474,.099,.089)],'fur',14,OPEN)
        head.loft([(0,.006,.469,.100,.089),(0,.011,.503,.081,.071),
                   (-.006,.023,.547,.046,.046),(-.018,.037,.583,.011,.014)],'hide',14)
        braid(head,[(0,-.084,.473),(0,-.058,.509),(-.007,-.022,.547),(-.018,.03,.583)],.004,'oat')
    cut = len(mesh.groups['Chest'])
    weapons(mesh,dress,seat)
    if not is_camel:
        # The archer rides with an accessible hip quiver slung backwards on his right.
        for idx in mesh.groups['Chest'][cut:]:
            v = mesh.vertices[idx]
            h = v.z - seat
            v += Vector((-.036,.014+.26*h,-.148))
    rig = mesh.assemble()
    model = next(obj for obj in rig.children if obj.type=='MESH')
    finish_pbr(model, [PROFILE[tag] for tag in mesh.face_materials])
    animate_unit(rig,'knight',True)
    mounted_attack(rig,dress)
    if is_camel:
        camel_pace(rig)


# Direct export entry point

BUILDINGS = ('granary', 'guild_hall', 'arsenal', 'keep_tower')
FOOT = ('heavy_crossbowman', 'hand_cannoneer', 'petard', 'eagle_scout')
MOUNTED = ('camel_rider', 'nomad_horse_archer')


def export_asset(directory, kind):
    reset_scene()
    flags = {'export_tangents': True, 'export_vertex_color': 'ACTIVE'}
    if kind in ('petard', 'eagle_scout'):
        from m18_sapper_and_scout import export_specialist
        export_specialist(directory / 'units', kind)
        return
    if kind in BUILDINGS:
        from m18_w2_civ_landmarks_export import make_building
        make_building(kind)
        folder = 'buildings'
    else:
        (build_foot if kind in FOOT else build_mounted)(kind)
        flags.update(rigid_parts=True, export_animation_mode='ACTIONS',
                     export_skins=True, export_force_sampling=True)
        folder = 'units'
    export_glb(str(directory / folder / (kind + '.glb')), **flags)


if __name__ == '__main__':
    output, only = generator_args()
    for asset in selected_assets(BUILDINGS + FOOT + MOUNTED, only, key=str):
        export_asset(output, asset)
