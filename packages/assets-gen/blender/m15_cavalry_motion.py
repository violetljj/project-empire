"""Skin the assembled horse and rider, then bake four 24 Hz clips in their bind space."""
from math import cos, pi, sin, sqrt, tau
from pathlib import Path
from tempfile import NamedTemporaryFile

import bpy
from mathutils import Matrix, Vector

from unit_motion import Pose, ground_fall, idle
from unit_mounted_motion import hoof_binds, mounted_attack, plant


def smooth(t):
    t = min(1., max(0., t))
    return t*t*(3-2*t)


def bind_skin(mesh, model, bindings):
    # A mesh shares the same vertex indices as its sculpt buffer but assemble()
    # translates the model and skeleton. Make all envelope queries in sculpt space.
    groups = model.vertex_groups
    coat = {i for face, tag in zip(mesh.faces, mesh.face_materials)
            if tag.endswith('_coat') or tag in ('blaze_white', 'mane_root', 'mane_light')
            for i in face}
    head = mesh.bones['HorseHead'][0]
    origins = {name: pivot for name, (pivot, _) in mesh.bones.items()}
    def blend(i, first, second, t):
        for name, value in ((first, 1-t), (second, t)):
            if value > .00001:
                groups[name].add([i], value, 'REPLACE')
            else:
                groups[name].remove([i])

    arms = []
    for side in ('L', 'R'):
        arm, fore, thigh, shin = [name+'.'+side for name in ('Arm','Fore','Thigh','Shin')]
        for parent, child, axis, radius in (
            ('Chest', arm, origins[fore]-origins[arm], .048),
            (arm, fore, origins[fore]-origins[arm], .039),
            ('Withers', thigh, origins[shin]-origins[thigh], .050),
            (thigh, shin, origins[shin]-origins[thigh], .048),
        ):
            arms.append((parent, child, origins[child], axis.normalized(), radius))
    legs = tuple(name+side for name in ('Front', 'Hind') for side in ('.R', '.L'))
    for owner, indices in mesh.groups.items():
        for i in indices:
            p = mesh.vertices[i]
            if owner == 'HorseHead' or (owner == 'Withers' and i in coat and p.y < -.12):
                # The crest follows the poll, the underside of the neck sits back over the shoulder.
                along = p.z - head.z - 1.85*(p.y-head.y)
                t = smooth((along+.11)/.49)
                if t > 0 or owner == 'HorseHead':
                    blend(i, 'Withers', 'HorseHead', t)
                    continue
            if owner.startswith(('Front.', 'Hind.')):
                upper = owner.removesuffix('.lower')
                knee, hip = origins[upper+'.lower'], origins[upper]
                if abs(p.z-knee.z) < .053:
                    blend(i, upper+'.lower', upper, smooth(.5+(p.z-knee.z)/.106))
                elif owner == upper and p.z > hip.z-.075:
                    blend(i, upper, 'Withers', smooth((p.z-hip.z+.075)/.145))
                continue
            if owner == 'Withers' and i in coat:
                # Let the moving shoulder blade push the lateral surface of the
                # barrel. The spine, saddle, neck crest and opposite flank stay steady.
                for leg in legs:
                    hip = origins[leg]
                    if p.x*hip.x <= 0 or abs(p.y-hip.y) > .10:
                        continue
                    rise = smooth((hip.z+.070-p.z)/.145)
                    side = smooth((abs(p.x)-.05)/.07)
                    slope = smooth(1-abs(p.y-hip.y)/.10)
                    if rise*side*slope > .001:
                        blend(i, 'Withers', leg, rise*side*slope)
                    break
                continue
            if owner == 'Withers':
                continue     # Horsecloth, tack and saddle share the rigid seat.
            for parent, child, pivot, axis, radius in arms:
                if owner not in (parent, child):
                    continue
                delta = p-pivot
                if delta.length_squared < radius*radius:
                    blend(i, parent, child, smooth(.5+.5*delta.dot(axis)/radius))
                    break
            else:
                if owner == 'Chest' and abs(p.x) < .10 and abs(p.y) < .095:
                    t = smooth(.47+(p.z-origins['Chest'].z)/.105)
                    if t < 1:
                        blend(i, 'Withers', 'Chest', t)
                elif owner in ('Mantle.L', 'Mantle.R'):
                    free = smooth(.18+(p.y-origins[owner].y)/.075)
                    blend(i, 'Chest', owner, free)
    for idx, bit, hand in bindings:
        for bone, influence in (('HorseHead',bit), ('Withers',1-bit-hand), ('Fore.L',hand)):
            if influence > 0:
                groups[bone].add([idx], influence, 'REPLACE')
            else:
                groups[bone].remove([idx])


def stride(pose, kind):
    # A transverse gallop has four distinct footfalls. Linear stance movement keeps
    # the contact moving back at constant speed; swing meets it with the same tangent.
    feet = hoof_binds(pose)
    archer = kind == 'steppe_mangudai'
    stride_length = .42 if archer or kind == 'scout_cavalry' else .36
    contacts = (('Hind.R',0.), ('Hind.L',.15), ('Front.R',.34), ('Front.L',.53))
    stance = .33
    for i in range(25):
        t, frame = (i % 24)/24, i+1
        phase = tau*t
        pitch = -4.8*cos(phase-.55)
        surge = -.012*sin(phase-.22)
        heave = -.015-.013*cos(phase-.39)
        flight = .029*sin(pi*(t-.86)/.14)**2 if t > .86 else 0.
        pose.move('Root', frame, z=flight)
        pose.move('Withers', frame, y=surge, z=heave)
        pose.turn('Withers', frame, pitch)
        pose.turn('HorseHead', frame, 9*sin(phase-.67), 0, 1.7*cos(phase))
        pose.turn('Tail', frame, -10-11*cos(phase-.94), 0, 12*sin(phase-1.2))
        for leg, beat in contacts:
            u = (t-beat) % 1
            if u < stance:
                reach, lift = u/stance-.5, 0.
            else:
                swing = (u-stance)/(1-stance)
                reach = .5+(1-stance)/stance*swing-smooth(swing)/stance
                lift = sin(pi*swing)**1.65
            depth = feet[leg][-1]
            plant(pose, leg, frame, feet[leg], pitch, surge, heave,
                  depth*stride_length*reach, depth*(.18 if leg.startswith('Front') else .15)*lift)
        post = .5-.5*cos(phase-.55)
        pose.move('Chest', frame, y=-.010*post, z=.023*post)
        pose.turn('Chest', frame, 8-1.24*pitch, 1.3*cos(phase), -2.4*sin(phase))
        pose.turn('Head', frame, -5+.55*pitch, 0, 1.7*sin(phase))
        for side in ('L','R'):
            pose.move('Thigh.'+side, frame, y=-.010*post, z=.023*post)
            pose.turn('Thigh.'+side, frame, -6*post)
            pose.turn('Shin.'+side, frame, 9*post)
        if not archer:
            pose.turn('Arm.L', frame, 3*cos(phase-.67))
            pose.turn('Fore.L', frame, -2.8*cos(phase-.82))
            pose.turn('Arm.R', frame, 4.5*cos(phase-.86))
            pose.turn('Fore.R', frame, -3.5*cos(phase-1.23))


def strike(pose, kind):
    archer = kind == 'steppe_mangudai'
    scout = kind == 'scout_cavalry'
    # Anticipation, committed contact/release, recoil and recovery all end on
    # the neutral saddle. Each weapon uses its actual forearm socket.
    beats = ((1,0.,0.),(7,.58,-.06),(13,1.,0.),(17,.94,.22),
             (19,0.,1.),(21,0.,.82),(26,0.,.25),(33,0.,0.))
    mounted_attack(pose, kind, beats)
    for f, wind, hit in beats:
        aim = min(1., max(0., wind+hit))
        if archer:
            pose.turn('Chest',f,-4*wind+4*hit,3*aim,31*aim)
            pose.turn('Head',f,3*wind,0,6*aim)
            pose.turn('Arm.L',f,-21*aim,-7*aim,8*aim)
            pose.turn('Fore.L',f,15*aim,2*aim,4*aim)
            pose.turn('Arm.R',f,-25*aim,-5*aim,12*wind)
            pose.turn('Fore.R',f,-12*aim,0,27*wind-6*hit)
        elif scout:
            pose.turn('Chest',f,-8*wind+13*hit,3*wind,-24*wind+27*hit)
            pose.turn('Head',f,4*wind-6*hit,0,9*wind-10*hit)
            pose.turn('Arm.R',f,-76*wind+9*hit,9*wind,7*wind-21*hit)
            pose.turn('Fore.R',f,-23*wind+49*hit,0,15*wind+22*hit)
            pose.turn('Arm.L',f,-7*wind-10*hit)
        else:
            pose.turn('Chest',f,-6*wind+14*hit,0,-7*wind+6*hit)
            pose.turn('Head',f,4*wind-8*hit,0,6*wind-4*hit)
            pose.turn('Arm.R',f,-20*wind-24*hit,4*aim)
            pose.turn('Fore.R',f,64*wind+90*hit,0,-4*aim)
            pose.turn('Arm.L',f,-12*wind-18*hit)


def collapse(pose):
    # The front legs fold first. The seat unloads and the rider rolls outward
    # as the flank hits, rebounds briefly and settles on its side.
    for f, roll, fold, toss in ((1,0,0,0),(6,5,.20,0),(12,26,.71,.09),
            (18,64,.95,.42),(23,92,1,.93),(27,85,.82,1),(36,88,.77,.98)):
        pose.turn('Root',f,4*fold,roll,-5*fold)
        pose.turn('HorseHead',f,16*fold-7*toss,-7*toss,-14*fold)
        pose.turn('Tail',f,-14*fold+18*toss,0,24*fold)
        pose.move('Chest',f,x=.018*toss,y=.029*toss,z=.13*toss)
        pose.turn('Chest',f,-15*fold+25*toss,12*toss,18*toss)
        pose.turn('Head',f,-16*toss,5*toss,-7*fold)
        pose.turn('Arm.R',f,36*toss,-12*toss,9*fold)
        pose.turn('Fore.R',f,31*toss)
        pose.turn('Arm.L',f,-25*fold,12*toss)
        for side, sign in (('R',-1),('L',1)):
            pose.turn('Front.'+side,f,-27*fold+sign*12*toss)
            pose.turn('Front.'+side+'.lower',f,57*fold-sign*16*toss)
            pose.turn('Hind.'+side,f,22*fold+sign*16*toss)
            pose.turn('Hind.'+side+'.lower',f,-48*fold+sign*12*toss)
            pose.move('Thigh.'+side,f,x=.018*toss,y=.029*toss,z=.13*toss)
            pose.turn('Thigh.'+side,f,sign*17*toss)
            pose.turn('Shin.'+side,f,(23+sign*10)*toss)


def feather_and_cloth(pose, clip, last):
    accessory = [n for n in ('Crest','HorsehairCrest','Mantle.L','Mantle.R','TailTip') if n in pose.bones]
    beats = {'idle':(0,2,0,-1,0), 'walk':(0,-9,3,8,0),
             'attack':(0,-3,-11,6,0), 'death':(0,-7,15,-12,-8)}[clip]
    for j, value in enumerate(beats):
        f = 1+round((last-1)*j/4)
        for bone in accessory:
            if bone.startswith('Mantle'):
                pose.turn(bone,f,-.65*value,(.22 if bone.endswith('L') else -.28)*value)
            elif bone == 'TailTip':
                pose.turn(bone,f,1.15*value,0,-.61*value)
            else:
                pose.turn(bone,f,value,0,.4*value)


def bow_ready(rig, finger, middle):
    """Solve the right arm in chest space using the finished rider's actual reach."""
    bones = rig.pose.bones
    arm, fore, bow, chest = (bones[n] for n in ('Arm.R','Fore.R','Fore.L','Chest'))
    bpy.context.scene.frame_set(6)
    inv = chest.matrix.inverted()
    shoulder, elbow = inv @ arm.head, inv @ fore.head
    wrist = inv @ fore.matrix @ finger
    centre = inv @ bow.matrix @ bow.bone.matrix_local.inverted() @ middle
    upper, lower = elbow-shoulder, wrist-elbow
    # Keep a small bend in the supporting elbow even at maximum reach.
    direction = centre.lerp(wrist,.12)-shoulder
    span = min(direction.length, .97*(upper.length+lower.length))
    axis = direction.normalized()
    pole = (upper-axis*axis.dot(upper)).normalized()
    along = (upper.length_squared-lower.length_squared+span*span)/(2*span)
    raised = axis*along+pole*sqrt(max(0.,upper.length_squared-along*along))
    up = upper.rotation_difference(raised) @ (inv @ arm.matrix).to_quaternion()
    lo = lower.rotation_difference(axis*span-raised) @ (inv @ fore.matrix).to_quaternion()
    rotations = {n:bones[n].rotation_euler.copy() for n in ('Arm.L','Fore.L')}
    def local_rotation(b):
        return (b.parent.bone.matrix_local.inverted() @ b.bone.matrix_local).to_quaternion()
    rotations['Arm.R'] = (local_rotation(arm).inverted() @ up).to_euler()
    rotations['Fore.R'] = (local_rotation(fore).inverted() @ up.inverted() @ lo).to_euler()
    for action, frames in (('idle',(1,)),('walk',(1,)),('attack',(1,33))):
        rig.animation_data.action = bpy.data.actions[action]
        for name, rotation in rotations.items():
            joint = bones[name]
            joint.rotation_euler = rotation
            for f in frames:
                joint.keyframe_insert(data_path='rotation_euler',frame=f,group=name)


def bow_release(rig, hands, seat):
    bones = rig.pose.bones
    bow, hand = bones['Fore.L'], bones['Fore.R']
    tips = [bones[b] for b in ('UpperString','LowerString')]
    middle = (tips[0].bone.head_local+tips[1].bone.head_local)*.5
    neutral = bow.bone.matrix_local.inverted() @ middle
    fingers = hand.bone.matrix_local.inverted() @ (bones['Root'].bone.head_local + hands['R'] + Vector((0,0,seat)))
    rig.animation_data.action = bpy.data.actions['attack']
    bow_ready(rig, fingers, middle)
    for clip, frames in (('idle',(1,)),('walk',(1,)),('attack',range(1,34))):
        rig.animation_data.action = bpy.data.actions[clip]
        for frame in frames:
            bpy.context.scene.frame_set(frame)
            pull = 1.
            if clip == 'attack' and frame > 18:
                pull = -.044 if frame == 19 else .015 if frame == 20 else smooth((frame-26)/7)
            target = (bow.matrix @ neutral).lerp(hand.matrix @ fingers,pull)
            for bone in tips:
                bone.rotation_mode = 'QUATERNION'
                base = bone.bone.matrix_local.inverted() @ middle
                current = bow.matrix @ bow.bone.matrix_local.inverted() @ bone.bone.matrix_local
                drawn = current.inverted() @ target
                bone.rotation_quaternion = base.rotation_difference(drawn)
                bone.scale = (drawn.length/base.length,)*3
                for channel in ('rotation_quaternion','scale'):
                    bone.keyframe_insert(data_path=channel,frame=frame,group=bone.name)


def draw_sabre(mesh, rig, hand):
    bones = rig.pose.bones
    sword, fore = bones['Sword'], bones['Fore.R']
    pivot = mesh.bones['Sword'][0]
    tip = max((mesh.vertices[i]-pivot for i in mesh.groups['Sword']),key=lambda v:v.length_squared)
    lift = tip.normalized().rotation_difference(Vector((-.22,-.44,.88)).normalized())
    palm = fore.bone.matrix_local.inverted() @ (bones['Root'].bone.head_local+hand)
    rig.animation_data.action = bpy.data.actions['attack']
    local = sword.bone.matrix_local.inverted() @ sword.parent.bone.matrix_local
    for frame in range(1,34):
        bpy.context.scene.frame_set(frame)
        t = smooth(min((frame-1)/8,(33-frame)/9))
        rotation = fore.matrix.to_quaternion() @ fore.bone.matrix_local.to_quaternion().inverted() @ lift
        target = local @ sword.parent.matrix.inverted() @ Matrix.LocRotScale(fore.matrix @ palm, rotation, None)
        sword.rotation_mode = 'QUATERNION'
        sword.rotation_quaternion = Matrix.Identity(4).to_quaternion().slerp(target.to_quaternion(),t)
        sword.location = target.translation*t
        for channel in ('location','rotation_quaternion'):
            sword.keyframe_insert(data_path=channel,frame=frame,group=sword.name)


def finish_motion(mesh, rig, model, kind, hands, seat, bindings=()):
    bind_skin(mesh,model,bindings)
    bpy.context.scene.render.fps = 24
    rig.animation_data_create()
    pose = Pose(rig)
    for clip, last in (('idle',73),('walk',25),('attack',33),('death',36)):
        pose.begin(clip)
        if clip == 'idle':
            idle(pose,kind,True)
        elif clip == 'walk':
            stride(pose,kind)
        elif clip == 'attack':
            strike(pose,kind)
        else:
            collapse(pose)
        feather_and_cloth(pose,clip,last)
        pose.ease()
        if clip == 'death':
            ground_fall(rig,last)
    pose.clear()
    if kind == 'steppe_mangudai':
        bow_release(rig,hands,seat)
    elif 'Sword' in rig.pose.bones:
        draw_sabre(mesh,rig,hands['R']+Vector((0,0,seat)))
    rig.animation_data.action = None
    for bone in rig.pose.bones:
        bone.matrix_basis = Matrix.Identity(4)
    bpy.context.scene.frame_set(1)


def ground_roll(source):
    """While falling, support migrates from the hooves to the horse, rider and equipment."""
    import numpy as np
    from reanimate_m9_units import AnimationBuffer
    from unit_motion_grounding import Soles, accessor
    whole = Soles(source)
    whole.parts.clear()
    doc = source.doc
    for node in doc['nodes']:
        if 'skin' not in node:
            continue
        skin = doc['skins'][node['skin']]
        inverse = accessor(source,skin['inverseBindMatrices']).reshape(-1,4,4)
        for primitive in doc['meshes'][node['mesh']]['primitives']:
            attrs = primitive['attributes']
            pos = accessor(source,attrs['POSITION'])
            points = np.column_stack((pos,np.ones(len(pos))))
            joints = accessor(source,attrs['JOINTS_0'])
            weights = accessor(source,attrs['WEIGHTS_0']).astype(float)
            weights /= weights.sum(axis=1,keepdims=True)
            terms = []
            for j, joint in enumerate(skin['joints']):
                rows, slots = np.nonzero((joints==j)&(weights>0))
                if rows.size:
                    terms.append((joint,rows,(points[rows] @ inverse[j])*weights[rows,slots,None]))
            whole.parts.append((len(points),terms))
    pool = AnimationBuffer(source)
    result = []
    for clip in doc['animations']:
        samplers = [dict(s,input=pool.copy(source,s['input']),output=pool.copy(source,s['output']))
                    for s in clip['samplers']]
        if clip['name'] == 'death':
            curves = {}
            for ch in clip['channels']:
                target = ch['target']
                curves.setdefault(target['node'],{})[target['path']] = clip['samplers'][ch['sampler']]
            root = curves[whole.root]['translation']
            keys = accessor(source,root['input'])[:,0]
            times = np.linspace(keys[0],keys[-1],1+round(float(keys[-1]-keys[0])*192),dtype=np.float32)
            positions = whole.correction(curves,times.astype(float),False)
            samplers[clip['samplers'].index(root)] = dict(interpolation='LINEAR',
                input=pool.values(times[:,None].tolist(),'SCALAR'),output=pool.values(positions.tolist(),'VEC3'))
        result.append(dict(clip,samplers=samplers))
    return pool.finish(source,result)


def ground_export(path, kind):
    """Correct only the glTF root between baked poses, preserving the gallop's flight."""
    from reanimate_m9_units import AnimationBuffer, Glb
    from unit_motion_grounding import plant_root_tracks
    path = Path(path)
    source = Glb(path.read_bytes())
    # Blender's glTF exporter preserves the multiply node's texture but drops the dye.
    enamel = next(m for m in source.doc['materials'] if m['name'] == 'MAT_TEAM_COLOR')
    enamel['pbrMetallicRoughness']['baseColorFactor'] = [.038,.088,.285,1.]
    grounded = ground_roll(Glb(plant_root_tracks(source, kind, AnimationBuffer(source))))
    with NamedTemporaryFile(dir=path.parent, delete=False) as temp:
        temp_path = Path(temp.name)
    try:
        temp_path.write_bytes(grounded)
        temp_path.replace(path)
    finally:
        temp_path.unlink(missing_ok=True)
