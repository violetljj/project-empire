"""Fit the settled Aegis wardrobe to the shared desktop infantry rig."""

from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Quaternion, Vector
import numpy as np

from heraldry import TEAM_MATERIAL
from mesh import UV_SURFACE
from units_surface import atlas_texture
from villagers.aegis_infantry_gear import bow_binding, dress_gear
from villagers.body import body_subset, ease, head_proportions, merge, select, soften_skin
from villagers.motion import _grip_pose
from villagers.workwear_maps import CELL, MARGIN, SIZE
from villagers.workwear_parts import surface_tree


AUTHORING = Path(__file__).resolve().parents[1]/"authoring"/"desktop"
ROLES = ("spearman","shield_swordsman","archer")
IDENTITIES = tuple(f"v2_{role}_west_europe" for role in ROLES)


def wardrobe(filename, names, rig):
    with bpy.data.libraries.load(str(AUTHORING/filename),link=False) as (_, incoming):
        incoming.collections = list(names)
    pieces = {}
    scene = bpy.context.scene
    for name,collection in zip(names,incoming.collections,strict=True):
        pieces[name] = list(collection.objects)
        for obj in pieces[name]:
            scene.collection.objects.link(obj)
            obj.parent = rig
            obj.matrix_parent_inverse = Matrix.Identity(4)
            for modifier in obj.modifiers:
                if modifier.type=="ARMATURE":
                    modifier.object = rig
        bpy.data.collections.remove(collection)
    return pieces


def visible_skin(body, role):
    wrists = {side: (body.parent.data.bones[f"Fore.{side}"].head_local,
                    body.parent.data.bones[f"Hand.{side}"].head_local) for side in ("L","R")}
    tags = []
    for face in body.data.polygons:
        x,y,z = face.center
        elbow,wrist = wrists["L" if x>0 else "R"]
        forearm = wrist-elbow
        hands = abs(x)>.28 and z>.72 and (face.center-elbow).dot(forearm)>.77*forearm.length_squared
        if role=="archer":
            face_open = z>1.538 and abs(x)<.127 and y<.067-.09*ease(1.65,1.77,z)
        elif role=="spearman":
            face_open = 1.522<z<1.708 and abs(x)<.111
        else:
            face_open = 1.523<z<1.571 and abs(x)<.102
        tags.append(None if hands or face_open else "covered")
    skin = body_subset(body,tags,skin=True)
    soften_skin(skin)
    return skin


def seat_gear_grips(skin, rig, pieces):
    seats = [obj for obj in pieces if "grip_side" in obj]
    for obj in seats:
        rig[f"{'right' if obj['grip_side']=='R' else 'left'}_grip_point"] = tuple(obj["grip_point"])
    pose = _grip_pose(rig,"idle")
    for obj in seats:
        side = obj["grip_side"]
        grip = Vector(obj["grip_point"])
        shaft = Vector(obj["grip_axis"])
        radius = obj["grip_radius"]
        # Only fit skin under the wrapped fingertips. The shared clips still drive the hand and wrist.
        digits = (("Fingers",.022,.071,.76),("Thumb",.014,.053,.39)) if side=="R" else (
            ("Fingers",.022,.071,.67),)
        for digit,hinge,tips,bend in digits:
            joint = f"{digit}.{side}"
            bone = rig.data.bones[joint]
            group = skin.vertex_groups[joint].index
            reach = (bone.tail_local-bone.head_local).normalized()
            curl = reach.cross(grip-bone.head_local).normalized()
            base = bone.head_local+hinge*reach
            fist = pose[joint]
            unbend = fist.inverted()
            for vertex in skin.data.vertices:
                weight = next((item.weight for item in vertex.groups if item.group==group),0)
                depth = (vertex.co-bone.head_local).dot(reach)
                if weight<=0 or depth<=hinge:
                    continue
                turn = bend*ease(hinge,tips,depth)*min(1,1.4*weight)
                seated = base+Quaternion(curl,turn) @ (vertex.co-base)
                closed = bone.head_local+fist @ (seated-bone.head_local)
                offset = closed-grip
                radial = offset-shaft*offset.dot(shaft)
                error = max(-.008,min(.037,radial.length-radius-.006))
                influence = weight*ease(hinge+.008,tips-.005,depth)
                vertex.co = seated-unbend @ (radial.normalized()*error*influence)
    skin.data.update()


def prune_lining(piece, outer, collar):
    """Keep seam allowances at visible openings and remove enclosed cloth faces."""
    cover = [surface_tree(obj) for obj in outer]

    def covered(point):
        forward = Vector((point.x,point.y-.030,0)).normalized()
        side = Vector((-forward.y,forward.x,0))
        for offset in (Vector(),side*.52,-side*.52,Vector((0,0,.63)),Vector((0,0,-.67))):
            if not any(layer.ray_cast(point,(forward+offset).normalized(),.18)[0] is not None for layer in cover):
                return False
        return True

    edit = bmesh.new()
    edit.from_mesh(piece.data)
    hidden = []
    for face in edit.faces:
        center = face.calc_center_median()
        if all(v.co.z<collar for v in face.verts) and covered(center):
            if all(covered(v.co.lerp(center,.024)) for v in face.verts):
                hidden.append(face)
    bmesh.ops.delete(edit,geom=hidden,context="FACES")
    edit.to_mesh(piece.data)
    edit.free()


def shortened(coat, fraction, fullness):
    for vertex in coat.data.vertices:
        x,y,z = vertex.co
        taper = ease(.98,.64,z)
        vertex.co = (x*(1-fullness*taper), .030+(y-.030)*(1-fullness*.43*taper),
                     1.032-(1.032-z)*fraction if z<1.032 else z)
    coat.data.update()


def donor_stations(body, rig):
    donor = surface_tree(body)
    bones = rig.data.bones
    chest = bones["Chest"].head_local+Vector((0,0,.058))
    neck = bones["Neck"].head_local.lerp(bones["Head"].head_local,.718)
    distances = [donor.ray_cast(chest,Vector((side,0,0)),.400)[3] for side in (-1,1)]
    rib_width = sum(distances)/2
    neck_span = [donor.ray_cast(neck,Vector(axis),.20)[3] for axis in ((-1,0,0),(1,0,0),(0,-1,0),(0,1,0))]
    print(f"[aegis-fit] ribs {2*rib_width:.3f}m wide; collar at {neck.z:.3f}m, "
          f"neck {sum(neck_span[:2]):.3f} x {sum(neck_span[2:]):.3f}m",flush=True)
    return donor,chest,neck,rib_width


def seat_sleeves(rig, donor, rib_width, padding, links):
    for padded in padding:
        side = padded.name.split(" · ")[-1][0]
        shoulder,elbow = (rig.data.bones[f"{bone}.{side}"].head_local for bone in ("Arm","Fore"))
        axis = elbow-shoulder
        inward = -1 if side=="L" else 1
        taken_in = max(.020,abs(shoulder.x)-rib_width+.013)
        lift = donor.ray_cast(shoulder,Vector((0,0,1)),.12)[3]
        for part in (padded, *(obj for obj in links if f"{side} sleeve" in obj.name)):
            lining = surface_tree(padded) if part!=padded else None
            for vertex in part.data.vertices:
                point = vertex.co
                along = (point-shoulder).dot(axis)/axis.length_squared
                center = shoulder+along*axis
                radial = point-center
                front = ease(.027,-.069,radial.y)
                top = max(front*.67,ease(-.017,.047,radial.z))
                root = ease(.50,-.21,along)
                point += top*root*Vector((taken_in*inward,-.010,.80*lift))
                direction = radial.normalized()
                if .25<along<.76:
                    allowance = .040 if lining is not None else .016
                    measured,_,_,dist = donor.ray_cast(center,direction,.15)
                    if measured is not None:
                        point += direction*max(0,dist+allowance-radial.length)*.72
                if lining is not None and along>.48:
                    cover,_,_,_ = lining.ray_cast(center+.175*direction,-direction,.176)
                    if cover is not None:
                        fitted = (cover-center).length+.025
                        point -= direction*max(0,radial.length-fitted)*ease(.48,.94,along)
            part.data.update()


def seat_coat(coat, donor, chest, neck_center, underlayers):
    surfaces = [surface_tree(obj) for obj in underlayers]
    edit = bmesh.new()
    edit.from_mesh(coat.data)
    shifts = []
    for vertex in edit.verts:
        x,y,z = vertex.co
        neck = ease(1.422,1.515,z)*ease(.20,.122,abs(x))
        collar_ray = Vector((x-neck_center.x,y-neck_center.y,0)).normalized()
        rim,_,_,radius = donor.ray_cast(neck_center,collar_ray,.17)
        if rim is not None:
            measured = rim+collar_ray*.039
            vertex.co.xy = vertex.co.xy.lerp(measured.xy,.55*neck)
        vertex.co.z -= .027*neck*ease(.022,-.064,y)
        border = [edge.other_vert(vertex) for edge in vertex.link_edges if edge.is_boundary]
        if len(border)!=2 or abs(x)<.139 or not 1.282<z<1.491:
            continue
        middle = (border[0].co+border[1].co)*.5
        point = vertex.co.lerp(middle,.46)
        outward = Vector((x-chest.x,y-chest.y,0)).normalized()
        start = point+.090*outward
        hits = [hit for tree in surfaces if (hit := tree.ray_cast(start,-outward,.17)[0]) is not None]
        if hits:
            nearest = max(hits,key=lambda hit: hit.dot(outward))
            depth = (nearest-point).dot(outward)+.014
            point += outward*max(-.046,min(.025,depth))
        shifts.append((vertex.co.copy(),point-vertex.co))
    for vertex in edit.verts:
        if not shifts or abs(vertex.co.x)<.13 or not 1.25<vertex.co.z<1.50:
            continue
        center,shift = min(shifts,key=lambda change: (change[0]-vertex.co).length_squared)
        vertex.co += shift*ease(.045,0,(center-vertex.co).length)
    edit.to_mesh(coat.data)
    edit.free()
    coat.data.update()


def cinch_belt(belt, coat_before, coat_after):
    for vertex in belt.data.vertices:
        xyz = vertex.co
        waist = Vector((0,.030,xyz.z))
        outward = (xyz-waist).normalized()
        start = waist+.53*outward
        old,_,_,_ = coat_before.ray_cast(start,-outward,.53)
        new,_,_,_ = coat_after.ray_cast(start,-outward,.53)
        if old is None or new is None:
            continue
        clearance = max(-.002,min(.014,(xyz-old).dot(outward)-.008))
        vertex.co = new+outward*clearance
    belt.data.update()


def set_chest_cross(emblem, coat):
    surface = surface_tree(coat)
    for vertex in emblem.data.vertices:
        coord,_,_,_ = surface.ray_cast(Vector((vertex.co.x,-.55,vertex.co.z)),Vector((0,1,0)),.56)
        if coord is not None:
            vertex.co.y = coord.y-.006
    emblem.data.update()


def keep_torso_nested(inner, outer, top):
    """Leave hidden lining room underneath the fitted outer cloth."""
    shell = surface_tree(outer)
    for vertex in inner.data.vertices:
        x,y,z = vertex.co
        if z>=top:
            continue
        direction = Vector((x,y-.030,0)).normalized()
        origin = Vector((0,.030,z))+.48*direction
        hit,_,_,_ = shell.ray_cast(origin,-direction,.49)
        if hit is not None:
            depth = (vertex.co-hit).dot(direction)+.018
            vertex.co -= direction*max(0,min(.042,depth))*ease(top,top-.060,z)
    inner.data.update()


def fit_split_hem(coat, rig):
    data = coat.data
    hips = rig.data.bones["Thigh.L"].head_local.z
    bottom = min(vertex.co.z for vertex in data.vertices)
    edit = bmesh.new()
    edit.from_mesh(data)
    slit = []
    for edge in edit.edges:
        a,b = (v.co for v in edge.verts)
        if not edge.is_manifold or max(abs(a.x),abs(b.x))>.046:
            continue
        if min(abs(a.y-.030),abs(b.y-.030))<.080:
            continue
        if abs(a.z-b.z)>.025 and max(a.z,b.z)<hips+.158:
            slit.append(edge)
    bmesh.ops.split_edges(edit,edges=slit)
    edit.to_mesh(data)
    edit.free()
    data.update()

    sides = [[] for _ in data.vertices]
    for face in data.polygons:
        for index in face.vertices:
            sides[index].append(face.center.x)
    for vertex in data.vertices:
        x,y,z = vertex.co
        pull = ease(hips+.152,max(bottom+.020,hips+.005),z)
        if not pull or not sides[vertex.index]:
            continue
        hem_side = x if abs(x)>.042 else sum(sides[vertex.index])/len(sides[vertex.index])
        right = ease(.055,-.055,hem_side)
        for weight in list(vertex.groups):
            coat.vertex_groups[weight.group].remove([vertex.index])
        for label,weight in (("Spine",1-pull),("Thigh.R",pull*right),("Thigh.L",pull*(1-right))):
            if weight>0:
                coat.vertex_groups[label].add([vertex.index],weight,"REPLACE")
        vertex.co.y += (.019 if y>.030 else -.024)*pull
        if abs(x)<.044:
            vertex.co.x += (.010 if hem_side>0 else -.010)*pull
    data.update()


def dyed_fabric(source, name, tint):
    """Dye the albedo itself so offline, glTF and VAT use the same texture."""
    material = source.copy()
    material.name = name
    shader = material.node_tree.nodes["Principled BSDF"]
    color = shader.inputs["Base Color"].links[0].from_node
    width,height = color.image.size
    rgba = np.empty((height,width,4),dtype=np.float32)
    color.image.pixels.foreach_get(rgba.ravel())
    rgba[...,:3] *= tint
    color.image = atlas_texture(name+"_albedo",rgba,color=True)
    return material


def role_dye(role, coat, cowls):
    team = next(i for i,mat in enumerate(coat.data.materials) if mat.name.startswith(TEAM_MATERIAL))
    if role=="shield_swordsman":
        coat.data.materials[team] = dyed_fabric(coat.data.materials[team],"Slate campaign wool",(.63,.66,.70))
        return

    name,tint = ("Oat-brown archer wool",(.77,.72,.63)) if role=="archer" else (
        "Undyed grey-brown infantry wool",(.78,.75,.70))
    neutral = len(coat.data.materials)
    coat.data.materials.append(dyed_fabric(coat.data.materials[0],name,tint))
    pattern = coat.data.uv_layers[UV_SURFACE].data
    dyed_hem = 1.066 if role=="archer" else .985
    for face in coat.data.polygons:
        if face.material_index!=team:
            continue
        z = face.center.z
        u = SIZE*sum(pattern[i].uv.x for i in face.loop_indices)/face.loop_total
        around = (u%CELL-MARGIN)/(CELL-2*MARGIN)
        to_panel = min(abs(around-.5),around,1-around)
        waist = 1-ease(0,.12,abs(z-1.075))
        collar = ease(1.380,1.507,z)
        half = (.149 if role=="archer" else .137)-.020*waist-.023*collar
        if to_panel>half or z<dyed_hem:
            face.material_index=neutral
    if role=="archer":
        for obj in cowls:
            source = obj.data.materials[0]
            obj.data.materials[0] = dyed_fabric(source,"Dry walnut bowman's hood",(.71,.65,.56))


def pad_tone(role, pads):
    source = pads[0].data.materials[0]
    name,tint = {
        "spearman": ("Ochre linen quilt",(.87,.85,.79)),
        "shield_swordsman": ("Gray canvas under iron",(.56,.58,.60)),
        "archer": ("Walnut linen quilt",(.71,.68,.60)),
    }[role]
    dye = dyed_fabric(source,name,tint)
    for obj in pads:
        for slot,material in enumerate(obj.data.materials):
            if material==source:
                obj.data.materials[slot] = dye


def use_team_material(joined):
    used = {joined.data.materials[face.material_index] for face in joined.data.polygons}
    team = [mat for mat in used if mat.name.startswith(TEAM_MATERIAL)]
    if len(team)!=1:
        raise ValueError(f"Expected one Aegis color primitive, found {len(team)}")
    previous = bpy.data.materials.get(TEAM_MATERIAL)
    if previous is not None and previous!=team[0]:
        previous.name = "Unused colour reference"
    team[0].name = TEAM_MATERIAL
    bpy.ops.object.material_slot_remove_unused()


def attach_bowstring(rig):
    binding = bow_binding()
    select(rig)
    bpy.ops.object.mode_set(mode="EDIT")
    for name in ("UpperString","LowerString"):
        curve = rig.data.edit_bones.new(name)
        curve.head,curve.tail = binding[name]
        curve.parent = rig.data.edit_bones["Hand.L"]
    bpy.ops.object.mode_set(mode="OBJECT")
    rig["bow_draw_point"] = tuple(binding["draw_hand"])
    rig["bow_grip_point"] = tuple(binding["grip"])


def dress(body, rig, identity, scratch):
    """Return a single weighted authoring-scale mesh with the existing rig and Surface UVs."""
    role = identity.removeprefix("v2_").removesuffix("_west_europe")
    if role not in ROLES:
        raise ValueError(f"No Aegis infantry wardrobe for {identity}")
    rig.data.pose_position = "REST"
    for vertex in body.data.vertices:
        vertex.co = head_proportions(vertex.co)
    body.data.update()
    donor,chest,neck,rib_width = donor_stations(body,rig)

    padding_name,mail_name,coat_name,hose_name = "01 Gambeson","02 Mail","03 Surcoat","04 Trousers"
    names = [padding_name,coat_name,hose_name]
    if role=="shield_swordsman":
        names.append(mail_name)
    pieces = wardrobe("soldier-workwear.blend",names,rig)
    village = wardrobe("aegis-villager-workwear.blend",["01 Hood","06 Boots"] if role=="archer" else ["06 Boots"],rig)
    pads = pieces[padding_name]
    shirt = next(obj for obj in pads if "padded body" in obj.name)
    overcoat = pieces[coat_name]
    coat = next(obj for obj in overcoat if "slit dyed" in obj.name)
    crest = next(obj for obj in overcoat if "cross decal" in obj.name)
    belt = next(obj for obj in overcoat if "waist strap" in obj.name)
    links = pieces.get(mail_name,[])
    coat_before = surface_tree(coat)
    if role=="archer":
        shortened(coat,.51,-.050)
    elif role=="spearman":
        shortened(coat,.80,.075)
    seat_sleeves(rig,donor,rib_width,[obj for obj in pads if obj!=shirt],links)
    seat_coat(coat,donor,chest,neck,links if links else pads)
    fit_split_hem(coat,rig)
    cinch_belt(belt,coat_before,surface_tree(coat))
    set_chest_cross(crest,coat)
    role_dye(role,coat,village.get("01 Hood",[]))
    pad_tone(role,pads)
    prune_lining(shirt,[coat,*links],1.457 if links else 1.387)
    if links:
        mail_torso = next(obj for obj in links if "hauberk body" in obj.name)
        keep_torso_nested(mail_torso,coat,1.503)
        prune_lining(mail_torso,[coat],1.329)
    if role=="archer":
        hip = next(obj for obj in pieces[hose_name] if "waist and seat" in obj.name)
        prune_lining(hip,[coat],1.044)

    skin = visible_skin(body,role)
    gear = dress_gear(role,rig,coat,crest.data.materials[0],donor,links)
    if role=="shield_swordsman":
        seat_gear_grips(skin,rig,gear)
    if role=="archer":
        attach_bowstring(rig)
    objects = [skin,*(obj for group in pieces.values() for obj in group),
               *(obj for group in village.values() for obj in group),*gear]
    bpy.data.objects.remove(body,do_unlink=True)
    for obj in objects:
        obj.parent = rig
    joined = merge([*objects[1:],skin])
    if not any(modifier.type=="ARMATURE" for modifier in joined.modifiers):
        joined.modifiers.new("Shared human skeleton","ARMATURE").object = rig
    use_team_material(joined)
    rig.data.pose_position = "POSE"
    joined.data.calc_loop_triangles()
    print(f"[aegis-infantry] {identity}: {len(joined.data.loop_triangles)} triangles",flush=True)
    return joined
