"""Smooth skin on the sculpted bind rig, with fitted bow contact and trailing cloth."""
from contextlib import contextmanager
from math import pi, radians, sin

import bpy
from mathutils import Matrix, Vector


def ease(t):
    t = min(1., max(0., t))
    return t*t*(3.-2.*t)


def palm_positions(kind, root):
    from gen_m9_core_military import GRIPS as soldier
    from gen_m9_organic_core import BODY_SCALE, GRIPS as civilian
    from m9_hero_helpers import FOOT_GRIPS

    if kind in soldier or kind in FOOT_GRIPS:
        return {s:root+Vector(p) for s,p in zip(('R','L'), (soldier|FOOT_GRIPS)[kind])}
    grips = civilian['archer' if kind == 'archer' else 'villager']
    return {s:root+BODY_SCALE*Vector(p) for s,p in grips.items()}


def add_joints(rig, kind, offset):
    bones = rig.data.bones
    root = bones['Root'].head_local + offset
    palms = palm_positions(kind, root)
    new = {}
    for side, palm in palms.items():
        fore = bones['Fore.'+side].head_local
        new['Hand.'+side] = (fore.lerp(palm, .83), 'Fore.'+side)
        hip = bones['Thigh.'+side].head_local.copy()
        new['Hem.'+side] = (hip, 'Thigh.'+side)
    if kind == 'archer':
        new['Quiver'] = (root+Vector((-.035,.114,.675))*.74, 'Chest')
        new['Cape'] = (root+Vector((0,.008,.804))*.74, 'Chest')
    if kind == 'villager':
        new['Basket'] = (root+Vector((0,.099,.752))*.74, 'Chest')
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='EDIT')
    for name, (pivot, parent) in new.items():
        if name in rig.data.edit_bones:
            continue
        bone = rig.data.edit_bones.new(name)
        bone.head, bone.tail = pivot, pivot+Vector((0,.04,0))
        bone.parent = rig.data.edit_bones[parent]
    bpy.ops.object.mode_set(mode='OBJECT')
    return palms


def islands(data):
    """Rigid equipment is identified as a whole piece, including its remote vertices."""
    links = [[] for v in data.vertices]
    for edge in data.edges:
        a,b = edge.vertices
        links[a].append(b)
        links[b].append(a)
    seen = set()
    for v in data.vertices:
        if v.index in seen:
            continue
        found, stack = [], [v.index]
        seen.add(v.index)
        while stack:
            i = stack.pop()
            found.append(i)
            for j in links[i]:
                if j not in seen:
                    seen.add(j)
                    stack.append(j)
        yield found


def smooth_skin(rig, kind, palms, offset):
    obj = next(o for o in rig.children if o.type == 'MESH')
    vert = obj.data.vertices
    groups = obj.vertex_groups
    joints = {b.name:b.head_local.copy() for b in rig.data.bones}
    root, head, waist = (joints[n] for n in ('Root','Head','Chest'))
    upper_origin = root + offset
    # Seam radii follow shoulder breadth; leg length must not widen the wrists.
    shoulder_span = .202 if kind in ('militia','spearman') else .220
    scale = (joints['Arm.L']-joints['Arm.R']).length / shoulder_span
    knee_z = (joints['Shin.L'].z+joints['Shin.R'].z)*.5
    hip_z = (joints['Thigh.L'].z+joints['Thigh.R'].z)*.5
    def skirt_height(z, old_knee, old_hip):
        if z < knee_z:
            return old_knee*(z-root.z)/(knee_z-root.z)
        return old_knee+(old_hip-old_knee)*(z-knee_z)/(hip_z-knee_z)
    for name in joints:
        if name not in groups:
            groups.new(name=name)
    def put(i, weights):
        weights = {n:w for n,w in weights.items() if w > .0001}
        total = sum(weights.values())
        for name in [groups[ref.group].name for ref in vert[i].groups]:
            if name not in weights:
                groups[name].remove([i])
        for name,w in weights.items():
            groups[name].add([i],w/total,'REPLACE')

    def pair(i, at, parent, child):
        put(i, {parent:1-at, child:at})

    # At a seam both meeting surfaces use precisely the same weight field.
    # Distances along the limb choose weights, radius limits the influence
    # to the limb socket instead of dragging nearby clothing or equipment.
    seams = []
    def seam(parent, child, pivot, axis, width, radius):
        seams.append((parent, child, pivot, axis.normalized(), width*scale, radius*scale))
    seam('Root','Chest',waist,Vector((0,0,1)),.042,.16)
    seam('Chest','Head',head,Vector((0,0,1)),.026,.066)
    for side,palm in palms.items():
        arm,fore = 'Arm.'+side,'Fore.'+side
        hip,knee = 'Thigh.'+side,'Shin.'+side
        upper = (joints[fore]-joints[arm]).normalized()
        lower = (palm-joints[fore]).normalized()
        # Tilt the shoulder plane towards its socket to preserve the collar.
        outward = Vector((1 if side == 'L' else -1,0,0))
        seam('Chest',arm,joints[arm],upper+.82*outward,.043,.054)
        seam(arm,fore,joints[fore],upper+lower,.040,.054)
        seam(fore,'Hand.'+side,joints['Hand.'+side],lower,.022,.035)
        seam('Root',hip,joints[hip],Vector((0,0,-1)),.043,.072)
        seam(hip,knee,joints[knee],Vector((0,0,-1)),.042,.065)
    for part in islands(obj.data):
        first = vert[part[0]]
        if not first.groups:
            continue
        owner = groups[max(first.groups,key=lambda g:g.weight).group].name
        coords = [vert[i].co for i in part]
        centre = sum(coords,Vector())/len(coords)
        c = (centre-upper_origin)/.74
        if kind == 'villager' and owner == 'Chest' and c.y>.117 and .56<c.z<.81:
            # The willow body, raised rim and base travel together under the straps.
            groups[owner].remove(part)
            groups['Basket'].add(part,1.,'REPLACE')
            continue
        if owner.startswith('Fore.'):
            side = owner[-1]
            joint, palm = joints[owner], palms[side]
            axis = (palm-joint).normalized()
            # Rods, blades, plaques, shield bosses and rivets follow the grip as a rigid set.
            radius = max(((p-joint)-(p-joint).dot(axis)*axis).length for p in coords)
            if radius > .050*scale or (centre-palm).dot(axis) > .030*scale:
                groups[owner].remove(part)
                groups['Hand.'+side].add(part,1.,'REPLACE')
                continue
        if kind == 'archer' and owner == 'Chest':
            # The painted quiver is slung diagonally across the back. Keep its
            # ferrules and the five feathered shafts on the same rigid socket.
            expected_x = .064-(c.z-.517)*.657
            if .082 < c.y < .170 and .49 < c.z < .95 and abs(c.x-expected_x) < .060:
                groups[owner].remove(part)
                groups['Quiver'].add(part,1.,'REPLACE')
                continue
            if .63 < c.z < .84 and max(p.x-root.x for p in coords)>.14:
                for i in part:
                    height = (vert[i].co.z-upper_origin.z)/.74
                    pair(i,ease((.812-height)/.18),'Chest','Cape')
                continue
        # Embroidery and applique need the *same* fitted field as the female
        # skirt beneath them, including the part driven by the calves at its hem.
        female_skirt = kind=='villager_female' and (
            any(len(vert[i].groups)>1 for i in part) or
            owner=='Chest' and skirt_height(centre.z,.258,.508)<.40 and c.y<-.070)
        for i in part:
            v, p = vert[i], vert[i].co
            old = {groups[g.group].name:g.weight for g in v.groups if g.weight > .0001}
            if not old:
                continue
            if female_skirt:
                # Mix ankle, knee and hip references so the apron and its
                # embroidery follow precisely the same fitted leg profile.
                x = (p.x-root.x)/.74
                z = skirt_height(p.z, .258, .508)
                chest = ease((z-.375)/.194)
                shin = .83*ease((.345-z)/.228)
                left = ease(.5+x/.215)
                weights = {'Chest':chest}
                for side,share in (('L',left),('R',1-left)):
                    weights['Hem.'+side] = (1-chest)*(1-shin)*share
                    weights['Shin.'+side] = (1-chest)*shin*share
                put(i,weights)
                continue
            primary = max(old,key=old.get)
            if kind == 'repeater_crossbowman' and primary.startswith('Thigh.'):
                x,y,_ = p-root
                z = skirt_height(p.z,1.04*.203,1.04*.375)
                radius = ((x/.132)**2+((y-.004)/.104)**2)**.5
                fall = ease((.345-z)/.105)*ease((radius-.71)/.20)
                if fall:
                    # The split brocade hangs from the two thigh armour panels.
                    pair(i,fall,primary,'Hem.'+primary[-1])
                    continue
            if kind == 'archer' and primary == 'Cape':
                pair(i,ease((.812-(p.z-upper_origin.z)/.74)/.18),'Chest','Cape')
                continue
            if primary in ('Crest','Cape','Plume'):
                parent = rig.data.bones[primary].parent.name
                distance = (p-joints[primary]).length
                pair(i,ease(distance/(.080*scale)),parent,primary)
                continue
            if primary == 'Chest' and p.z < waist.z-.008*scale:
                # Leg panels meet across the centreline; join them with a broad
                # smooth blend, never an abrupt left/right weight boundary.
                share = ease(.5+(p.x-waist.x)/(.09*scale))
                hang = .83*ease((waist.z-p.z-.006*scale)/(.095*scale))
                put(i,{'Root':1-hang,'Hem.L':share*hang,'Hem.R':(1-share)*hang})
                continue
            best = None
            for parent,child,pivot,axis,width,radius in seams:
                if primary != parent and primary != child:
                    continue
                delta = p-pivot
                along = delta.dot(axis)
                radial = (delta-axis*along).length
                if radial > radius or abs(along)>width:
                    continue
                score = (along/width)**2 + (radial/radius)**2
                if best is None or score < best[0]:
                    best = (score,ease(.5+.5*along/width),parent,child)
            if best is not None:
                pair(i,*best[1:])
            elif primary.startswith('Fore.'):
                side = primary[-1]
                axis = (palms[side]-joints[primary]).normalized()
                if (p-joints['Hand.'+side]).dot(axis)>0:
                    pair(i,1.,primary,'Hand.'+side)
    return obj


def cloth_take(rig, action, kind):
    """Continuous phase for looping takes; delayed recoil and settling on strikes."""
    first,last = map(int,action.frame_range)
    clip = action.name
    followers = [('Cape',8.,.18),('Quiver',2.8,.10),('Basket',2.1,.14),
                 ('Hem.R',4.2,.10),('Hem.L',4.2,.60),('Plume',9.,.24)]
    if kind in ('villager','villager_female'):
        # The working wrist keeps its tool socket; the empty hand yields to the arm swing.
        followers.append(('Hand.L',6.,.19))
    for name, amplitude, lag in followers:
        bone = rig.pose.bones.get(name)
        if not bone:
            continue
        bone.rotation_mode = 'XYZ'
        for f in range(first,last+1):
            t = (f-first)/max(1,last-first)
            if clip in ('walk','idle'):
                strength = amplitude*(1 if clip=='walk' else .19)
                pitch = sin(2*pi*(t-lag))+.24*sin(4*pi*(t-lag))
                roll = .38*sin(2*pi*(t-lag+.26))
            elif clip == 'death':
                strength = amplitude
                pitch = -1.2*ease((t-.15)/.43)+.47*sin(5*pi*t)*sin(pi*t)**2
                roll = .42*sin(pi*t)
            else:
                strength = amplitude
                pitch = sin(pi*t)**2*(-.46*sin(2*pi*t)+sin(4*pi*(t-lag*.3)))
                roll = .32*sin(pi*t)**2*sin(3*pi*t)
            bone.rotation_euler = (radians(strength*pitch),radians(strength*roll),0)
            bone.keyframe_insert(data_path='rotation_euler',frame=f,group=name)


@contextmanager
def bow_reference_frame(rig, offset):
    """The M9 draw curves measure both wrists and the nock from a standing origin."""
    # Only move the reference origin during the arm solve. Its unconnected
    # children keep their actual bind coordinates, and the exported root stays planted.
    bpy.context.view_layer.objects.active = rig
    def move_root(delta):
        bpy.ops.object.mode_set(mode='EDIT')
        root = rig.data.edit_bones['Root']
        root.translate(delta)
        bpy.ops.object.mode_set(mode='OBJECT')
    move_root(offset)
    try:
        yield
    finally:
        move_root(-offset)


def finish_motion(rig, kind):
    from unit_ground_actions import specialist_body
    from unit_motion import Pose, animate_unit, ground_fall
    from reanimate_m9_units import CONTACT_FRAMES, draw_with_elbow_hinge
    from unit_bow_guard import fit_bow_guard

    bpy.context.scene.render.fps = 24
    if not bpy.data.actions.get('walk'):
        if kind in ('frost_berserker','repeater_crossbowman'):
            from gen_m9_civ_heroes import animate_foot
            animate_foot(rig,kind)
        else:
            animate_unit(rig,'villager' if kind=='villager_female' else kind,False)
    offset = Vector(rig['m15_upper_offset'])
    palms = add_joints(rig,kind,offset)
    smooth_skin(rig,kind,palms,offset)
    if kind=='archer':
        with bow_reference_frame(rig,offset):
            draw_with_elbow_hinge(rig)
    if kind in CONTACT_FRAMES:
        rig.animation_data.action = bpy.data.actions['attack']
        specialist_body(Pose(rig),kind,CONTACT_FRAMES[kind])
        rig.animation_data.action = None
        for bone in rig.pose.bones:
            bone.matrix_basis = Matrix.Identity(4)
    if kind=='archer':
        with bow_reference_frame(rig,offset):
            fit_bow_guard(rig,kind)
    for action in list(bpy.data.actions):
        rig.animation_data.action = action
        cloth_take(rig,action,kind)
        if action.name == 'death':
            ground_fall(rig,int(action.frame_range[1]))
        rig.animation_data.action = None
        for bone in rig.pose.bones:
            bone.matrix_basis = Matrix.Identity(4)
    bpy.context.scene.frame_set(1)


def ground_export(path, kind):
    """Correct the interpolated glTF sole trajectory, including between 24 fps keys."""
    from pathlib import Path
    from reanimate_m9_units import AnimationBuffer, Glb
    import numpy as np
    from unit_motion_grounding import accessor, plant_root_tracks

    path = Path(path)
    model = Glb(path.read_bytes())
    positions = np.concatenate([accessor(model, primitive['attributes']['POSITION'])
                                for mesh in model.doc['meshes'] for primitive in mesh['primitives']])
    rig = next(obj for obj in bpy.context.scene.objects if obj.type=='ARMATURE')
    def landmark_height(name):
        x,y,z = rig[name]
        delta = positions - (x,z,-y)
        nearest = np.argmin(np.sum(delta*delta,axis=1))
        if np.linalg.norm(delta[nearest]) > .001:
            raise ValueError(f'{kind}: {name} is missing from the exported surface')
        return positions[nearest,1]
    crown,chin = landmark_height('m15_crown'),landmark_height('m15_chin')
    heads = (crown - positions[:,1].min())/(crown-chin)
    if not 6.8 <= heads <= 7.3:
        raise ValueError(f'{kind}: exported adult proportion {heads:.3f} is outside 6.8..7.3')
    print(f'[M15] {kind}: exported crown to sole = {heads:.3f} heads',flush=True)
    path.write_bytes(plant_root_tracks(model,kind,AnimationBuffer(model)))


def fit_adult_bind(mesh, kind):
    """Retarget the rest skeleton and its garments together, before inverse binds exist."""
    from math import cos, sin, tau
    from mathutils import Quaternion
    from gen_m9_organic_core import BODY_SCALE

    civilian = kind in ('villager','villager_female','archer')
    western = kind in ('militia','spearman')
    neck = mesh.bones['Head'][0].copy()
    skull = mesh.brush('Head')
    if civilian:
        # Complete the dome omitted under the original hood/hat. The lower rim
        # overlaps the last sculpted temple ring inside the cloth.
        lift = Quaternion((1,0,0),radians(-10))
        pivot = Vector((0,0,.813))
        def head_space(x,y,z):
            return BODY_SCALE*(pivot+lift@(Vector((x,y,z))-pivot))
        chin = head_space(0,-.051,.834)
        dome = ((.950,.064,.056),(.968,.062,.055),(.986,.047,.040),(.997,.022,.020))
        crown = head_space(0,.004,1.)
        rings = [[head_space(w*cos(a),.004+d*sin(a),z) for a in (tau*j/24 for j in range(24))]
                 for z,w,d in dome]
        tag = 'complexion'
    elif western:
        # The kettle helm and nasal helm had a recessed open scalp. Fit a shared
        # anatomical vault under their different shells, preserving the steel tip.
        chin = Vector((0,.001+.994*(-.079*.625)+.105*(.528-.593)*.72,
                       .698-.105*(-.079*.625)+.994*(.528-.593)*.72))
        crown = Vector((0,.007,.776))
        rings = [[Vector((w*cos(a),.007+d*sin(a),z)) for a in (tau*j/24 for j in range(24))]
                 for z,w,d in ((.743,.047,.048),(.759,.041,.042),(.769,.029,.03),(.774,.015,.015))]
        tag = 'tan'
    else:
        chin, crown = Vector((0,-.051,.834))*.8, Vector((0,.004,1.))* .8
        rings = []
    if rings:
        points = [p for ring in rings for p in ring]+[crown]
        faces = [(24*r+j,24*r+(j+1)%24,24*(r+1)+(j+1)%24,24*(r+1)+j)
                 for r in range(len(rings)-1) for j in range(24)]
        faces += [(72+j,72+(j+1)%24,96) for j in range(24)]
        skull.solid(points,faces,tag)
    else:
        # The heroic skull already has an intact, flat crown ring. Use a real
        # vertex on that ring, so both landmarks can be found again in the GLB.
        crown = min((mesh.vertices[i] for i in mesh.groups['Head']),key=lambda p:(p-crown).length_squared).copy()
    chin = min((mesh.vertices[i] for i in mesh.groups['Head']),key=lambda p:(p-chin).length_squared).copy()
    floor = min(mesh.vertices[i].z for side in ('R','L') for i in mesh.groups['Shin.'+side])
    hip, shoulder = (mesh.bones[b][0].z for b in ('Thigh.L','Arm.L'))
    leg_rise = (hip-floor)*.071
    trunk_rise = (shoulder-hip)*.049
    rise = leg_rise+trunk_rise
    ratio = 7.18
    sz = (neck.z+rise-floor)/(ratio*(crown.z-chin.z)-(crown.z-neck.z))
    def skull_point(p):
        d = p-neck
        return neck+Vector((.755*d.x,.79*d.y+.003,d.z*sz+rise))
    # Fit excess millinery (including winged cheeks) to the skull without
    # flattening its dome. The horsehair itself hangs from the resized socket.
    head_ids = mesh.groups['Head']
    old_top = max(mesh.vertices[i].z for i in head_ids)
    brow = chin.z+.58*(crown.z-chin.z)
    hat_fit = min(1.,(crown.z-brow+.006)/(old_top-brow))
    flesh = {v for f,t in zip(mesh.faces,mesh.face_materials)
             if t in ('complexion','warm_skin','tan','cheek','blush') for v in f}
    def dressed_head(p):
        q = skull_point(p)
        radius = ((p.x-crown.x)**2+(p.y-crown.y)**2)**.5
        vault = crown.z+.002-(crown.z-brow)*min(1.,(radius/.065)**2)
        q.z -= min(max(0.,p.z-vault),max(0.,p.z-brow)*(1-hat_fit))*sz
        return q
    crest = mesh.bones.get('Crest')
    def reshape(p, owner, skin=False):
        if owner=='Head':
            return skull_point(p) if skin else dressed_head(p)
        if owner=='Crest':
            return dressed_head(crest[0])+(p-crest[0])*.78
        if owner.startswith(('Arm.','Fore.')) or owner in ('BowGrip','UpperString','LowerString','WorkTool','Quiver','Cape','Basket'):
            return p+Vector((0,0,rise))
        l = min(1., max(0.,(p.z-floor-.047)/(hip-floor-.047)))
        t = min(1., max(0.,(p.z-hip)/(shoulder-hip)))
        q = p+Vector((0,0,leg_rise*l+trunk_rise*t))
        # Taper the neck to meet the newly fitted jaw without a collar ledge.
        if owner=='Chest' and abs(p.x)<.058 and abs(p.y)<.056:
            blend = ease((p.z-shoulder)/(neck.z-shoulder))
            q.x *= 1-.245*blend
            q.y = q.y*(1-.21*blend)+.003*blend
        return q
    for name,indices in mesh.groups.items():
        for i in indices:
            mesh.vertices[i] = reshape(mesh.vertices[i],name,i in flesh)
    mesh.bones = {name:(reshape(p,name),parent) for name,(p,parent) in mesh.bones.items()}
    return rise,skull_point(chin),skull_point(crown)
