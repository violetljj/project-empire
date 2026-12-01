"""Build and photograph the reusable soldier wardrobe without replacing a unit."""

import argparse
from collections import defaultdict
from pathlib import Path
import sys
import tempfile

import bmesh
import bpy
import imbuf
import numpy as np
from mathutils import Vector


V2 = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(V2))
sys.path.insert(0,str(V2.parent))
from gen_portraits import draw_text, load_fonts, studio_lamp, to_imbuf
from villagers.body import body_subset, head_proportions, soften_skin, transfer_weights
from villagers.soldier_garments import deel, gambeson, mail, split_weights, surcoat, trousers
from villagers.soldier_surfaces import pack_soldier_cloth
from villagers.workwear_parts import surface_tree


def exposed_skin(body):
    bones = body.parent.data.bones
    wrists = {side: (bones[f"Fore.{side}"].head_local,bones[f"Hand.{side}"].head_local)
              for side in ("L","R")}
    tags = []
    for face in body.data.polygons:
        fore,wrist = wrists["L" if face.center.x>=0 else "R"]
        arm = wrist-fore
        hand = abs(face.center.x)>.28 and face.center.z>.72 and (face.center-fore).dot(arm)>.78*arm.length_squared
        head = face.center.z>1.514
        tags.append(None if head or hand else "covered")
    visible = body_subset(body,tags,skin=True)
    soften_skin(visible)
    return visible


def place_objects(name, objects, parent):
    collection = bpy.data.collections.new(name)
    parent.children.link(collection)
    for obj in objects:
        collection.objects.link(obj)
        for old in tuple(obj.users_collection):
            if old != collection:
                old.objects.unlink(obj)
    return collection


def prepare(output, scratch):
    bpy.ops.wm.open_mainfile(filepath=str(V2/"authoring/human-base-male.blend"),load_ui=False)
    scene = bpy.context.scene
    scene.render.fps = 24
    scene.render.threads_mode = "FIXED"
    scene.render.threads = 3
    body = bpy.data.objects["Human base surface"]
    rig = body.parent
    rig.animation_data_clear()
    rig.data.pose_position = "REST"
    scene.frame_set(1)
    for vert in body.data.vertices:
        vert.co = head_proportions(vert.co)
    body.data.update()

    padded = gambeson(body)
    linked = mail(body,padded)
    dyed,cross = surcoat(body,linked,scratch/"aegis-cross.png")
    legs = trousers(body)
    robe = deel(body,legs)
    groups = [("01 Gambeson",padded),("02 Mail",linked),("03 Surcoat",dyed),
              ("04 Trousers",legs),("05 Steppe deel",robe)]
    team = pack_soldier_cloth(groups)
    objects = [piece.game for _,pieces in groups for piece in pieces]+[cross]
    visible = exposed_skin(body)
    for obj in objects:
        transfer_weights(body,obj)
        obj.parent = rig
        obj.modifiers.new("Anatomical donor skin","ARMATURE").object = rig
    split_weights(groups)

    library = bpy.data.collections.new("Soldier garments on the shared donor")
    scene.collection.children.link(library)
    garment_collections = {}
    counts = defaultdict(int)
    for name,pieces in groups:
        members = [piece.game for piece in pieces]
        if name=="03 Surcoat":
            members += [cross]
        garment_collections[name] = place_objects(name,members,library)
        for obj in members:
            obj.data.calc_loop_triangles()
            counts[name] += len(obj.data.loop_triangles)
        print(f"[soldier-workwear] {name}: {counts[name]} triangles",flush=True)
    skin = place_objects("Donor rig and visible skin", [rig,visible], scene.collection)
    for obj in tuple(scene.objects):
        if obj not in objects and obj not in (rig,visible):
            bpy.data.objects.remove(obj,do_unlink=True)
    garment_collections["05 Steppe deel"].hide_viewport = True
    garment_collections["05 Steppe deel"].hide_render = True
    for obj in scene.objects:
        obj.select_set(False)
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    bpy.ops.wm.save_as_mainfile(filepath=str(output),compress=True)
    return rig, skin, garment_collections, counts, team


def append_preview_boots(rig):
    source = V2/"authoring/desktop/aegis-villager-workwear.blend"
    with bpy.data.libraries.load(str(source),link=False) as (available, incoming):
        incoming.objects = [name for name in available.objects if name.startswith("Boot ·")]
    if len(incoming.objects)!=2:
        raise ValueError("The approved village wardrobe does not contain its two boots")
    for obj in incoming.objects:
        obj.parent = rig
        for mod in obj.modifiers:
            if mod.type=="ARMATURE":
                mod.object = rig
    return place_objects("Village sample boots · fitting preview",incoming.objects,bpy.context.scene.collection)


def mask_inner_padding(garments):
    padding = garments["01 Gambeson"]
    torso = next(obj for obj in padding.objects if "padded body" in obj.name)
    cover = [surface_tree(obj) for obj in garments["02 Mail"].objects]
    cover.append(surface_tree(next(obj for obj in garments["03 Surcoat"].objects if "slit dyed" in obj.name)))
    fit = torso.copy()
    fit.data = torso.data.copy()
    fit.name = "Gambeson · torso beneath Aegis layers"
    padding.objects.link(fit)
    torso.hide_render = True

    def covered(point):
        radial = Vector((point.x,point.y-.030,0)).normalized()
        tangent = Vector((-radial.y,radial.x,0))
        for side,pitch in ((0,0),(-.46,0),(.46,0),(0,.58),(0,-.58)):
            direction = (radial + side*tangent + Vector((0,0,pitch))).normalized()
            if not any(layer.ray_cast(point,direction,.17)[0] is not None for layer in cover):
                return False
        return True

    edit = bmesh.new()
    edit.from_mesh(fit.data)
    hidden = []
    for face in edit.faces:
        center = face.calc_center_median()
        if all(vertex.co.z<1.46 for vertex in face.verts) and covered(center):
            if all(covered(vertex.co.lerp(center,.015)) for vertex in face.verts):
                hidden.append(face)
    bmesh.ops.delete(edit,geom=hidden,context="FACES")
    edit.to_mesh(fit.data)
    edit.free()
    return torso,fit


def triangle_count(groups):
    count = 0
    for group in groups:
        for obj in group.objects:
            if obj.type=="MESH" and not obj.hide_render:
                obj.data.calc_loop_triangles()
                count += len(obj.data.loop_triangles)
    return count


def display_tint(team, rgb):
    tree = team.node_tree
    shader = tree.nodes["Principled BSDF"]
    mixer = tree.nodes.get("Review colour")
    if mixer is None:
        source = shader.inputs["Base Color"].links[0].from_socket
        mixer = tree.nodes.new("ShaderNodeMixRGB")
        mixer.name = "Review colour"
        mixer.blend_type = "MULTIPLY"
        mixer.inputs[0].default_value = 1
        tree.links.new(source,mixer.inputs[1])
        tree.links.new(mixer.outputs[0],shader.inputs["Base Color"])
    mixer.inputs[2].default_value = (*rgb,1)


def set_scene():
    scene = bpy.context.scene
    camera = bpy.data.objects.new("Garment review camera",bpy.data.cameras.new("Orthographic"))
    scene.collection.objects.link(camera)
    camera.data.type = "ORTHO"
    scene.camera = camera
    scene.world = bpy.data.worlds.new("Cold skylight")
    sky = scene.world.node_tree.nodes["Background"]
    sky.inputs["Color"].default_value = (.45,.52,.62,1)
    sky.inputs["Strength"].default_value = .28
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 28
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 4
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.render.film_transparent = True
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.image_settings.file_format = "PNG"
    for name,offset,size,power,color in (
        ("Wool key",(-1.2,-2.5,3.6),2.6,325,(1,.87,.72)),
        ("Cool fill",(2.5,-1.0,1.58),2.6,130,(.69,.82,1)),
        ("Edge light",(.0,2.1,2.25),1.3,192,(1,.88,.73)),
    ):
        studio_lamp(name,Vector((0,0,1.02)),offset,size,power,color,1.7)
    return scene,camera


def render(scene, camera, groups, path, width, height, fraction=.89):
    direction = Vector((.54,-1.0,.24)).normalized()
    attitude = (-direction).to_track_quat("-Z","Y")
    axes = np.asarray(attitude.to_matrix())
    coords = np.array([obj.matrix_world @ v.co for group in groups for obj in group.objects
                       if obj.type=="MESH" and not obj.hide_render for v in obj.data.vertices],dtype=np.float32)
    projected = coords @ axes
    lo,hi = projected.min(axis=0),projected.max(axis=0)
    aim = Vector(axes @ ((lo+hi)*.5))
    camera.location = aim+direction*5
    camera.rotation_euler = attitude.to_euler()
    model_width, model_height = (hi-lo)[:2]
    largest = max(width,height)
    camera.data.ortho_scale = max(model_width*largest/width,model_height*largest/height)/fraction
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.resolution_percentage = 100
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    buffer = imbuf.load(str(path))
    try:
        with buffer.with_buffer() as view:
            return np.asarray(view)[::-1].copy()
    finally:
        buffer.free()


def put(canvas, image, x, y):
    alpha = image[...,3:4].astype(np.float32)/255
    dest = canvas[y:y+image.shape[0],x:x+image.shape[1],:3]
    dest[:] = dest*(1-alpha)+image[...,:3]*alpha


def review(output, scratch, rig, skin, garments, counts, team):
    scene,camera = set_scene()
    boots = append_preview_boots(rig)
    fonts = load_fonts()
    fit = np.full((804,1120,4),(24,27,31,255),np.uint8)
    captions = []
    source_padding,fit_padding = mask_inner_padding(garments)
    for i,(label,keys,color) in enumerate((
        ("圣盾 · 棉甲、锁甲与罩袍",tuple(garments)[:4],(.11,.24,.52)),
        ("苍穹 · 交领长袍",tuple(garments)[3:],(.12,.40,.51)),
    )):
        display_tint(team,color)
        for key,collection in garments.items():
            collection.hide_render = key not in keys
            collection.hide_viewport = key not in keys
        worn = [skin,boots,*[garments[key] for key in keys]]
        count = triangle_count(worn)
        print(f"[soldier-workwear] Fitting {label}: {count} triangles",flush=True)
        img = render(scene,camera,worn,scratch/f"fitting-{i}.png",530,665,.86)
        x = 15+560*i
        fit[86:751,x:x+530,:3] = (34,39,44)
        put(fit,img,x,86)
        captions.extend(((x+16,775,label),(x+408,775,f"{count:,} tris")))
    write_plate(fit,output/"fitting.png",fonts,"士兵服装 · 穿着效果",captions)

    source_padding.hide_render = False
    bpy.data.objects.remove(fit_padding,do_unlink=True)
    skin.hide_render = True
    boots.hide_render = True
    parts = np.full((489,1375,4),(24,27,31,255),np.uint8)
    captions = []
    labels = ("棉甲","锁甲","罩袍","裤子","苍穹长袍")
    for i,(key,collection) in enumerate(garments.items()):
        for sibling in garments.values():
            sibling.hide_render = sibling!=collection
            sibling.hide_viewport = sibling!=collection
        display_tint(team,(.11,.24,.52) if i<4 else (.12,.40,.51))
        image = render(scene,camera,[collection],scratch/f"garment-{i}.png",252,342,.87)
        x = 14+274*i
        parts[83:425,x:x+252,:3] = (34,39,44)
        put(parts,image,x,83)
        captions.extend(((x+8,453,labels[i]),(x+98,453,f"{counts[key]:,} tris")))
    write_plate(parts,output/"components.png",fonts,"五件可复用服装 · 三角面数",captions)


def write_plate(pixels, path, fonts, title, captions):
    text = (231,221,202)
    buffer = to_imbuf(pixels)
    try:
        draw_text(buffer,fonts[0],29,22,53,text,title)
        for x,y,label in captions:
            draw_text(buffer,fonts[0],18,x,y,text,label)
        imbuf.write(buffer,filepath=str(path))
    finally:
        buffer.free()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library",type=Path,default=V2/"authoring/desktop/soldier-workwear.blend")
    parser.add_argument("--previews",type=Path,default=V2/"previews/soldier-workwear")
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    output,proof = args.library.resolve(),args.previews.resolve()
    output.parent.mkdir(parents=True,exist_ok=True)
    proof.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="soldier-review-") as folder:
        scratch = Path(folder)
        assets = prepare(output,scratch)
        review(proof,scratch,*assets)


if __name__=="__main__":
    main()
