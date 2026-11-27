"""Smooth skin on the sculpted bind rig, with fitted bow contact and trailing cloth."""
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


def add_joints(rig, kind):
    bones = rig.data.bones
    root = bones['Root'].head_local.copy()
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


def smooth_skin(rig, kind, palms):
    obj = next(o for o in rig.children if o.type == 'MESH')
    vert = obj.data.vertices
    groups = obj.vertex_groups
    joints = {b.name:b.head_local.copy() for b in rig.data.bones}
    root, head, waist = (joints[n] for n in ('Root','Head','Chest'))
    scale = (head.z-root.z)/.65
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
        c = (centre-root)/.74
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
                    height = (vert[i].co.z-root.z)/.74
                    pair(i,ease((.812-height)/.18),'Chest','Cape')
                continue
        # Embroidery and applique need the *same* fitted field as the female
        # skirt beneath them, including the part driven by the calves at its hem.
        female_skirt = kind=='villager_female' and (
            any(len(vert[i].groups)>1 for i in part) or
            owner=='Chest' and c.z<.40 and c.y<-.070)
        for i in part:
            v, p = vert[i], vert[i].co
            old = {groups[g.group].name:g.weight for g in v.groups if g.weight > .0001}
            if not old:
                continue
            if female_skirt:
                x,_,z = (p-root)/.74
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
                x,y,z = p-root
                radius = ((x/.132)**2+((y-.004)/.104)**2)**.5
                fall = ease((.345-z)/.105)*ease((radius-.71)/.20)
                if fall:
                    # The split brocade hangs from the two thigh armour panels.
                    pair(i,fall,primary,'Hem.'+primary[-1])
                    continue
            if kind == 'archer' and primary == 'Cape':
                pair(i,ease((.812-(p.z-root.z)/.74)/.18),'Chest','Cape')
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
    palms = add_joints(rig,kind)
    smooth_skin(rig,kind,palms)
    if kind=='archer':
        draw_with_elbow_hinge(rig)
    if kind in CONTACT_FRAMES:
        rig.animation_data.action = bpy.data.actions['attack']
        specialist_body(Pose(rig),kind,CONTACT_FRAMES[kind])
        rig.animation_data.action = None
        for bone in rig.pose.bones:
            bone.matrix_basis = Matrix.Identity(4)
    if kind=='archer':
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
    from unit_motion_grounding import plant_root_tracks

    path = Path(path)
    model = Glb(path.read_bytes())
    path.write_bytes(plant_root_tracks(model,kind,AnimationBuffer(model)))
