"""Dress the Aegis villager and save the six independent weighted pieces."""

from pathlib import Path

import bmesh
import bpy

from villagers.body import SCALE, body_subset, ease, fit, head_proportions, merge, shell, soften_skin, transfer_weights
from villagers.garments import tools_and_belt
from villagers.textiles import assign_atlas, make_atlas
from villagers.workwear_maps import pack_workwear
from villagers.workwear_parts import apron, belt_and_pouch, boots, hood, mantle, tunic
from villagers import steppe_workwear


IDENTITY = "v2_villager_west_europe"
LIBRARY = "aegis-villager-workwear.blend"
LIBRARIES = {IDENTITY: LIBRARY, "v2_villager_steppe_nomad": "steppe-villager-workwear.blend"}


def work_axe():
    gear = tools_and_belt(False)
    ids = gear.groups["WorkTool"]
    offsets = {index:i for i,index in enumerate(ids)}
    faces, tags = zip(*[(tuple(offsets[i] for i in face),tag)
                        for face,tag in zip(gear.faces,gear.face_materials,strict=True)
                        if all(i in offsets for i in face)],strict=True)
    axe = shell("Work axe",[fit(gear.vertices[i]) for i in ids],faces,bone="WorkTool")
    material,cells = make_atlas("Aegis work axe",set(tags))
    axe.data.materials.append(material)
    assign_atlas(axe,tags,None,"gear",cells,[vertex.co/SCALE for vertex in axe.data.vertices])
    return axe


def cut_skirt_vents(obj):
    edit = bmesh.new()
    edit.from_mesh(obj.data)
    edit.verts.ensure_lookup_table()
    columns = 20
    slits = [edit.edges.get((edit.verts[row*columns+col],edit.verts[(row+1)*columns+col]))
             for row in (9,10) for col in (0,10)]
    bmesh.ops.split_edges(edit,edges=slits)
    edit.to_mesh(obj.data)
    edit.free()


def weight_hem(obj):
    sides = [[] for _ in obj.data.vertices]
    for face in obj.data.polygons:
        for index in face.vertices:
            sides[index].append(face.center.x)
    legs = [obj.vertex_groups[f"Thigh.{side}"] for side in ("R","L")]
    middle = obj.vertex_groups["Spine"]
    for vertex in obj.data.vertices:
        if vertex.co.z >= .956 or not sides[vertex.index]:
            continue
        around = sum(sides[vertex.index])/len(sides[vertex.index])
        across = vertex.co.x if abs(vertex.co.x)>.023 else around
        step = ease(-.065,.065,across)
        pull = .88*(1-ease(.60,.956,vertex.co.z))
        for group in list(vertex.groups):
            obj.vertex_groups[group.group].remove([vertex.index])
        middle.add([vertex.index],1-pull,"REPLACE")
        for group,mix in zip(legs,(1-step,step),strict=True):
            if mix > 0:
                group.add([vertex.index],pull*mix,"REPLACE")


def exposed_skin(body, *, steppe=False):
    bones = body.parent.data.bones
    forearms = {
        side: (bones[f"Fore.{side}"].head_local,bones[f"Hand.{side}"].head_local)
        for side in ("L","R")
    }
    tags = []
    for face in body.data.polygons:
        x,y,z = face.center
        elbow,wrist = forearms["L" if x>0 else "R"]
        fore = wrist-elbow
        # The skin ends inside the turned cuff, so a bent wrist cannot pull free of it.
        hand = abs(x)>.25 and z>.72 and (face.center-elbow).dot(fore)>.44*fore.length_squared
        if steppe:
            brim = 1.708-.045*ease(-.065,.088,y)-.035*ease(.035,.084,abs(x))
            face_opening = 1.528<z<brim and abs(x)<.127
        else:
            face_opening = z>1.542 and abs(x)<.127 and y<.067-.09*ease(1.65,1.77,z)
        tags.append(None if hand or face_opening else "covered")
    skin = body_subset(body,tags,skin=True)
    soften_skin(skin)
    return skin


def group_components(groups):
    workwear = bpy.data.collections.new("Aegis workwear · six fitted components")
    bpy.context.scene.collection.children.link(workwear)
    for name, pieces in groups:
        collection = bpy.data.collections.new(name)
        workwear.children.link(collection)
        for piece in pieces:
            collection.objects.link(piece.game)
            for original in tuple(piece.game.users_collection):
                if original != collection:
                    original.objects.unlink(piece.game)


def dress(body, rig, library, *, steppe=False):
    scene = bpy.context.scene
    fps = scene.render.fps
    scene.render.fps = 24
    rig.data.pose_position = "REST"
    for vertex in body.data.vertices:
        vertex.co = head_proportions(vertex.co)
    body.data.update()
    if steppe:
        shirt = steppe_workwear.coat(body)
        cowl = steppe_workwear.cap(body)
        shoulders = steppe_workwear.shoulders(body,shirt)
        front = steppe_workwear.overlap(shirt[0])
        leather = belt_and_pouch(body,shirt[0])
    else:
        shirt = tunic(body)
        cowl = hood(body)
        shoulders = mantle(body,shirt[0].high,(shirt[1].high,shirt[2].high))
        front = apron(body,shirt[0])
        leather = belt_and_pouch(body,shirt[0],front[0])
    footwear = boots(body)
    groups = [("01 Cap" if steppe else "01 Hood",cowl),("02 Mantle",shoulders),("03 Tunic",shirt),
              ("04 Overlap" if steppe else "04 Apron",front),("05 Belt and pouch",leather),("06 Boots",footwear)]
    cut_skirt_vents(shirt[0].game)
    panels = [piece for _,group in groups for piece in group]
    pack_workwear(panels)
    skin = exposed_skin(body,steppe=steppe)
    for piece in panels:
        transfer_weights(body,piece.game,lower=not steppe and piece in front)
    weight_hem(shirt[0].game)
    if not steppe:
        weight_hem(front[0].game)
    bpy.data.objects.remove(body,do_unlink=True)
    objects = [skin,*(piece.game for piece in panels)]
    counts = []
    for name,group in groups:
        for piece in group:
            piece.game.data.calc_loop_triangles()
        count = sum(len(piece.game.data.loop_triangles) for piece in group)
        counts.append(f"{name}={count}")
    for obj in objects:
        obj.parent = rig
        if not any(m.type=="ARMATURE" for m in obj.modifiers):
            obj.modifiers.new("Shared body skin","ARMATURE").object = rig
    for obj in tuple(scene.objects):
        if obj != rig and obj not in objects:
            bpy.data.objects.remove(obj,do_unlink=True)
    group_components(groups)
    scene.render.fps = fps
    scene.frame_set(1)
    rig.data.pose_position = "POSE"
    library = Path(library)
    bpy.ops.wm.save_as_mainfile(filepath=str(library),compress=True,copy=True)
    print("[blender-gen] Workwear triangles " + ", ".join(counts),flush=True)
    axe = work_axe()
    axe.parent = rig
    axe.modifiers.new("Shared body skin","ARMATURE").object = rig
    return merge([*objects,axe])
