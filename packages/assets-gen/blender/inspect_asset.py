"""Render a batch of GLB inspection plates, with one isolated scene and render per asset."""

import json
import math
from pathlib import Path
import struct
import sys
import tempfile
from dataclasses import dataclass

import blf
import bpy
import imbuf
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gen_portraits import GROUPS, draw_text, load_fonts, resize, to_imbuf

TILE = 400


@dataclass
class View:
    pixels: np.ndarray
    contacts: np.ndarray


def read_geometry(source, entry):
    # Action names come from the shipped GLB. Blender can rename imported actions
    # and can create invisible display geometry for armatures.
    with source.open("rb") as stream:
        magic, version, length, size, kind = struct.unpack("<4sIIII", stream.read(20))
        if magic != b"glTF" or version != 2 or kind != 0x4e4f534a or length != source.stat().st_size:
            raise ValueError("Invalid GLB 2.0 header")
        document = json.loads(stream.read(size))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(source), disable_bone_shape=True)
    # Inspect the unanimated default pose. Skinning and node transforms are baked
    # into the display copies; mesh datablocks shared by two instances count twice.
    for armature in bpy.data.armatures:
        armature.pose_position = "REST"
    for obj in bpy.context.scene.objects:
        if obj.animation_data:
            obj.animation_data.action = None
            for track in obj.animation_data.nla_tracks:
                track.mute = True
    bpy.context.view_layer.update()
    deps = bpy.context.evaluated_depsgraph_get()
    pieces, coords, cached_meshes = [], [], {}
    triangles = 0
    team_triangles = 0
    team_name = entry.get("teamMaterial", "MAT_TEAM_COLOR")
    for instance in deps.object_instances:
        obj = instance.object
        if obj.type != "MESH" or obj.hide_render or not instance.show_self:
            continue
        key = obj.as_pointer()
        if key not in cached_meshes:
            mesh = bpy.data.meshes.new_from_object(obj, preserve_all_data_layers=True, depsgraph=deps)
            mesh.calc_loop_triangles()
            points = np.empty((len(mesh.vertices), 3), np.float32)
            mesh.vertices.foreach_get("co", points.ravel())
            slots = [i for i, m in enumerate(mesh.materials) if m and m.name == team_name]
            team_count = sum(t.material_index in slots for t in mesh.loop_triangles)
            cached_meshes[key] = mesh, points, slots, team_count
        mesh, points, slots, team_count = cached_meshes[key]
        world = instance.matrix_world.copy()
        a = np.asarray(world)
        coords.append(points @ a[:3, :3].T + a[:3, 3])
        pieces.append((mesh, world, slots))
        triangles += len(mesh.loop_triangles)
        team_triangles += team_count
    if not triangles:
        raise ValueError("No visible triangles in the GLB scene")
    points = np.concatenate(coords)
    low, high = points.min(axis=0), points.max(axis=0)
    middle = (low + high) / 2
    dx, depth, height = high - low
    # glTF uses Y up. Blender imported glTF +Z as local -Y.
    center = [float(middle[0]), float(low[2]), float(-middle[1])]
    w, d = entry["footprintTiles"]
    clips = [anim.get("name", "") for anim in document.get("animations", [])]
    checks = {
        "triangles": 0 < triangles <= entry["hardLimit"],
        "footprint": bool(dx <= w + .35 and depth <= d + .35),
        "grounded": -.08 <= center[1] <= .05,
        "centered": max(abs(center[0]), abs(center[2])) <= .05,
        "teamMaterial": not entry["expectsTeamColor"] or team_triangles > 0,
        "animations": set(entry["expectedAnimations"]).issubset(clips),
    }
    info = {
        "id": entry["id"], "ok": all(checks.values()), "blenderVersion": bpy.app.version_string,
        "triangles": triangles, "hardLimit": entry["hardLimit"], "targetMax": entry["targetMax"],
        "dimensions": [float(dx), float(height), float(depth)], "groundCenter": center,
        "teamTriangles": team_triangles, "animations": clips, "checks": checks,
        "pbrMappedMaterials": sum("normalTexture" in mat or "metallicRoughnessTexture" in
                                  mat.get("pbrMetallicRoughness", {}) for mat in document.get("materials", [])),
    }
    return points, pieces, info


def team_paint(name, hex_color):
    rgb = [int(hex_color[i:i+2], 16)/255 for i in (1, 3, 5)]
    linear = [v/12.92 if v <= .04045 else ((v+.055)/1.055)**2.4 for v in rgb]
    mat = bpy.data.materials.new(name)
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*linear, 1)
    bsdf.inputs["Metallic"].default_value = .08
    bsdf.inputs["Roughness"].default_value = .58
    return mat


def studio_material(mat):
    """Deterministic studio light on the imported base colour, UVs and vertex paint.

    Cycles still traces the real silhouettes and alpha masks. An emission surface
    with a wrapped key and small metal highlight dispenses with path sampling and
    neural denoiser startup for this deliberately unshadowed turntable.
    """
    tree = mat.node_tree
    bsdf = next((n for n in tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    output = tree.get_output_node("ALL")
    if bsdf is None or output is None:
        return
    def copy_input(source, dest):
        if source.is_linked:
            tree.links.new(source.links[0].from_socket, dest)
        else:
            dest.default_value = source.default_value

    normal = tree.nodes.new("ShaderNodeNewGeometry").outputs["Normal"]
    def directional(axis):
        dot = tree.nodes.new("ShaderNodeVectorMath")
        dot.operation = "DOT_PRODUCT"
        tree.links.new(normal, dot.inputs[0])
        dot.inputs[1].default_value = Vector(axis).normalized()
        return dot.outputs["Value"]
    key = tree.nodes.new("ShaderNodeMath")
    key.operation = "MULTIPLY_ADD"
    tree.links.new(directional((-.48,.62,.72)),key.inputs[0])
    key.inputs[1].default_value = .67
    key.inputs[2].default_value = .76
    # The studio normalizes the model to one world unit. Short AO rays catch
    # overlaps between separate GLB parts at the same scale for every asset.
    ao = tree.nodes.new("ShaderNodeAmbientOcclusion")
    ao.inputs["Distance"].default_value = .085
    ao.samples = 6
    occlusion = tree.nodes.new("ShaderNodeMath")
    occlusion.operation = "MULTIPLY_ADD"
    tree.links.new(ao.outputs["AO"],occlusion.inputs[0])
    occlusion.inputs[1].default_value,occlusion.inputs[2].default_value = .43,.57
    light = tree.nodes.new("ShaderNodeMath")
    light.operation = "MULTIPLY"
    tree.links.new(key.outputs[0],light.inputs[0])
    tree.links.new(occlusion.outputs[0],light.inputs[1])
    albedo = tree.nodes.new("ShaderNodeEmission")
    copy_input(bsdf.inputs["Base Color"], albedo.inputs["Color"])
    tree.links.new(light.outputs[0], albedo.inputs["Strength"])
    # A tightly localized specular lobe retains the legibility of gilt trim and
    # metal helmets. Its energy follows the exported material's metallic value.
    shine = tree.nodes.new("ShaderNodeMath")
    shine.operation = "POWER"
    facing = tree.nodes.new("ShaderNodeMath")
    facing.operation = "MAXIMUM"
    tree.links.new(directional((-.22,.38,.91)), facing.inputs[0])
    facing.inputs[1].default_value = 0
    tree.links.new(facing.outputs[0], shine.inputs[0])
    shine.inputs[1].default_value = 10
    glint = tree.nodes.new("ShaderNodeEmission")
    gloss = .025 + .29*bsdf.inputs["Metallic"].default_value
    glint.inputs["Color"].default_value = (gloss,gloss*.9,gloss*.7,1)
    tree.links.new(shine.outputs[0],glint.inputs["Strength"])
    add = tree.nodes.new("ShaderNodeAddShader")
    tree.links.new(albedo.outputs[0],add.inputs[0])
    tree.links.new(glint.outputs[0],add.inputs[1])
    surface = add.outputs[0]
    glow = bsdf.inputs["Emission Color"]
    power = bsdf.inputs["Emission Strength"]
    if glow.is_linked or (power.default_value and max(glow.default_value[:3]) > 0):
        emission = tree.nodes.new("ShaderNodeEmission")
        copy_input(glow, emission.inputs["Color"])
        copy_input(power, emission.inputs["Strength"])
        lit = tree.nodes.new("ShaderNodeAddShader")
        tree.links.new(surface, lit.inputs[0])
        tree.links.new(emission.outputs[0], lit.inputs[1])
        surface = lit.outputs[0]
    alpha = bsdf.inputs["Alpha"]
    if alpha.is_linked or alpha.default_value < 1:
        mix = tree.nodes.new("ShaderNodeMixShader")
        copy_input(alpha, mix.inputs[0])
        tree.links.new(tree.nodes.new("ShaderNodeBsdfTransparent").outputs[0],mix.inputs[1])
        tree.links.new(surface,mix.inputs[2])
        surface = mix.outputs[0]
    tree.links.new(surface,output.inputs["Surface"])


def pbr_studio(scene):
    """Distant lights keep the five side-by-side copies at the same exposure."""
    scene.world = bpy.data.worlds.new("Material inspection studio")
    tree = scene.world.node_tree
    environment = tree.nodes.new("ShaderNodeTexEnvironment")
    environment.image = bpy.data.images.load(bpy.context.preferences.studio_lights["studio.exr"].path)
    sky = tree.nodes["Background"]
    tree.links.new(environment.outputs["Color"], sky.inputs["Color"])
    sky.inputs["Strength"].default_value = .65
    # Camera is along +Z in the composite scene; +Y is the top of the card.
    for name, direction, color, power, spread in (
        ("Warm key", (-.48,.62,.82), (1.0,.88,.73), 2.4, 24),
        ("Cool rim", (.54,.63,-.24), (.70,.82,1.0), 1.15, 34),
    ):
        lamp = bpy.data.lights.new(name, "SUN")
        lamp.color, lamp.energy, lamp.angle = color, power, math.radians(spread)
        obj = bpy.data.objects.new(name, lamp)
        scene.collection.objects.link(obj)
        obj.rotation_euler = (-Vector(direction)).to_track_quat("-Z", "Y").to_euler()


def photograph(points, pieces, entry, info, scratch):
    scene = bpy.data.scenes.new("Inspection studio")
    bpy.context.window.scene = scene
    az = math.radians(40)
    front = Vector((math.sin(az), -math.cos(az), math.tan(math.radians(38))))
    back = Vector((-front.x, -front.y, front.z))
    directions = [front, back, Vector((1, 0, 0))]
    paints = [None, None, None]
    if info["teamTriangles"]:
        blue, red = entry["teamColors"]
        directions.extend((front, front))
        paints.extend((team_paint("Blue player", blue), team_paint("Red player", red)))
    projections = []
    for direction in directions:
        axes = (-direction).to_track_quat("-Z", "Y").to_matrix().transposed()
        projected = points @ np.asarray(axes).T
        low, high = projected.min(axis=0), projected.max(axis=0)
        projections.append((axes, (high+low)/2, max((high-low)[:2])))
    scale = .92/max(span for _, _, span in projections)
    for i, ((axes, center, _), paint) in enumerate(zip(projections, paints)):
        affine = (Matrix.Translation((i+.5, 0, 0)) @ Matrix.Scale(scale, 4)
                  @ Matrix.Translation(-Vector(center)) @ axes.to_4x4())
        for mesh, world, slots in pieces:
            obj = bpy.data.objects.new(mesh.name, mesh)
            scene.collection.objects.link(obj)
            obj.matrix_world = affine @ world
            if paint:
                for j in slots:
                    obj.material_slots[j].link = "OBJECT"
                    obj.material_slots[j].material = paint
    n = len(directions)
    camera = bpy.data.objects.new("Orthographic views", bpy.data.cameras.new("Orthographic views"))
    scene.collection.objects.link(camera)
    camera.location = (n/2, 0, 10)
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = n
    scene.camera = camera
    pbr = info["pbrMappedMaterials"] > 0
    if pbr:
        pbr_studio(scene)
    else:
        for mat in set(m for mesh, _, _ in pieces for m in mesh.materials if m) | set(filter(None, paints)):
            studio_material(mat)
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 16 if pbr else 4
    scene.cycles.max_bounces = 3 if pbr else 1
    scene.cycles.use_denoising = pbr
    scene.render.threads_mode = "FIXED"
    scene.render.threads = 12
    scene.render.film_transparent = True
    scene.render.resolution_x, scene.render.resolution_y = n*TILE, TILE
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.image_settings.compression = 1
    scene.render.filepath = str(scratch)
    bpy.ops.render.render(write_still=True, scene=scene.name)
    buf = imbuf.load(str(scratch))
    with buf.with_buffer() as view:
        strip = np.asarray(view)[::-1].copy()
    buf.free()
    result = []
    low = points[points[:,2] <= points[:,2].min()+.025*max(np.ptp(points[:,2]),.001)].copy()
    _, samples = np.unique(np.round(low[:,:2]*scale/.07),axis=0,return_index=True)
    feet = low[samples]
    feet[:,2] = points[:,2].min()
    for tile, (axes,center,_) in zip(np.split(strip, n, axis=1),projections):
        ys, xs = np.where(tile[:,:,3] > 32)
        if not xs.size:
            raise ValueError("Empty rendered view")
        left,top = max(0,xs.min()-2),max(0,ys.min()-2)
        crop = tile[top:ys.max()+3,left:xs.max()+3].copy()
        projected = (feet @ np.asarray(axes).T - center)[:,:2]
        uv = ((.5+projected*np.array((scale,-scale)))*TILE-(left,top))/crop.shape[1::-1]
        result.append(View(crop,uv))
    return result


INK, MUTED, GOLD, LIGHT = (38,48,49), (99,94,77), (207,168,99), (245,236,213)


def place(canvas, view, box, silhouette=False):
    left,top,width,height = box
    source = view.pixels
    ratio = min(width/source.shape[1],height/source.shape[0])
    w,h = max(1,round(ratio*source.shape[1])),max(1,round(ratio*source.shape[0]))
    x,y = left+(width-w)//2,top+(height-h)//2
    # Contact shadows originate at the projected wheels/hooves/foundation.
    # An extra margin lets them dissipate naturally beyond the outline.
    margin = max(4,round(max(w,h)*.1))
    dx,dy = max(0,x-margin),max(0,y-margin)
    patch = canvas[dy:y+h+margin,dx:x+w+margin,:3]
    mask = np.zeros(patch.shape[:2],dtype=np.float32)
    rx = max(3,max(w,h)*.060)
    ry = max(1.5,rx*.40)
    for u,v in view.contacts:
        cx,cy = x-dx+u*w+rx*.13,y-dy+v*h+ry*.18
        l,r = max(0,int(cx-3*rx)),min(mask.shape[1],int(cx+3*rx+1))
        t,b = max(0,int(cy-3*ry)),min(mask.shape[0],int(cy+3*ry+1))
        if r<=l or b<=t:
            continue
        yy,xx = np.ogrid[t:b,l:r]
        shadow = np.exp(-((yy-cy)/ry)**2-((xx-cx)/rx)**2)
        np.maximum(mask[t:b,l:r],shadow,out=mask[t:b,l:r])
    patch[:] = patch*(1-.21*mask[:,:,None])
    rgba = resize(source,w,h)
    alpha = rgba[:,:,3:4].astype(np.float32)/255
    ink = (52,62,59) if silhouette else rgba[:,:,:3]
    dest = canvas[y:y+h,x:x+w,:3]
    dest[:] = ink*alpha + dest*(1-alpha)


def draw_card(path, views, entry, info):
    width, height = 1160, 690
    canvas = np.full((height,width,4),255,np.uint8)
    canvas[:,:,:3] = (236,229,209)
    canvas[:100,:,:3] = INK
    canvas[97:100,:,:3] = GOLD
    canvas[456:458,30:-30,:3] = (177,160,129)
    canvas[128:440,397:398,:3] = canvas[128:440,763:764,:3] = (202,191,164)
    zh, sans, mono = load_fonts()
    ident = entry["id"]
    title = next((g[ident] for g in GROUPS.values() if ident in g), ident)
    labels = [
        (sans,15,30,30,GOLD,"PROJECT EMPIRE   /   ASSET INSPECTION"),
        (zh,36,28,77,LIGHT,title),
        (mono,16,776,34,LIGHT,ident),
        (mono,14,776,66,GOLD,entry["category"] + ("   /   PASS" if info["ok"] else "   /   FAIL")),
    ]
    names = ["正面 · 等距 3/4", "背面 · 等距 3/4", "正侧 · 轮廓"]
    for i, x in enumerate((32,406,772)):
        place(canvas,views[i],(x+6,121,345,278),silhouette=i==2)
        labels.append((zh,20,x+15,431,INK,names[i]))
    labels.append((zh,18,32,498,INK,"模型实测"))
    labels.append((zh,18,691,498,INK,"阵营色对照"))
    values = [
        ("三角面", f'{info["triangles"]:,}   /   {info["hardLimit"]:,}'),
        ("尺度 X / Y / Z", "  ×  ".join(f"{v:.3f}" for v in info["dimensions"])+" m"),
        ("底面中心 X / Y / Z", "   ".join(f"{v:+.3f}" for v in info["groundCenter"])+" m"),
        ("动画轨", "  ·  ".join(info["animations"]) or "—"),
    ]
    for i,(name,value) in enumerate(values):
        y = 536+i*36
        labels.extend(((zh,15,33,y,MUTED,name),(mono,15,217,y,INK,value)))
    if len(views) == 5:
        # Both thumbnails have an identical camera and size, including their crop.
        for view, x, colour, name in zip(views[3:], (687,920), ((45,90,146),(155,56,51)), ("蓝方","红方")):
            place(canvas,view,(x,510,203,130))
            labels.append((zh,16,x+84,669,colour,name))
    else:
        labels.append((zh,17,691,555,MUTED,"不适用 · 模型无阵营色面"))
    buf = to_imbuf(canvas)
    for font, size, x, baseline, colour, value in labels:
        blf.size(font, size)
        room = (width-32-x if baseline < 100 else 453 if x==217 else width-25-x)
        while blf.dimensions(font,value)[0] > room and size > 10:
            size -= 1
            blf.size(font, size)
        draw_text(buf,font,size,x,baseline,colour,value)
    imbuf.write(buf, filepath=str(path))
    buf.free()


def inspect_asset(source, output, entry):
    # read_geometry resets all Blender datablocks before importing the next asset.
    points, pieces, result = read_geometry(source, entry)
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".inspection-", dir=output.parent) as tmp:
        views = photograph(points, pieces, entry, result, Path(tmp)/"views.png")
    draw_card(output, views, entry, result)
    return result


def main():
    if bpy.app.version != (5, 3, 0):
        raise RuntimeError(f"Expected Blender 5.3.0; got {bpy.app.version_string}")
    args = sys.argv[sys.argv.index("--") + 1:]
    if len(args) == 2 and args[0] == "--batch":
        batch = Path(args[1])
        results = []
        for job in json.loads(batch.read_text(encoding="utf-8")):
            entry = job["entry"]
            output = batch.parent / f"inspect_{entry['id']}.png"
            try:
                results.append(inspect_asset(Path(job["source"]), output, entry))
            except Exception as exc:
                raise RuntimeError(f"Failed to inspect {entry['id']}") from exc
        (batch.parent / "reports.json").write_text(json.dumps(results, allow_nan=False), encoding="utf-8")
    else:
        source, output, metadata = args
        result = inspect_asset(Path(source).resolve(), Path(output).resolve(), json.loads(metadata))
        print("[asset-inspect] " + json.dumps(result, separators=(",", ":"), allow_nan=False))


if __name__ == "__main__":
    main()
