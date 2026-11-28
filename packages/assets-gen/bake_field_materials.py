"""Bake the two battlefield HUD materials from the same RGB masters as pbr_craft.py.

Run with Python and Pillow, from any directory. The bronze is a 26px nine-slice, rendered with Blender Cycles.
"""
from math import exp, pi, sin
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from statistics import mean

if "--render-bronze" not in sys.argv:
    from PIL import Image, ImageFilter


PACKAGE = Path(__file__).resolve().parent
MASTERS = PACKAGE / "textures" / "materials"
OUTPUT = PACKAGE.parent / "client" / "public" / "assets" / "ui"


def seamless_swath(master, origin, size):
    """Crossfade neighbouring strips of the photograph at both periodic edges."""
    margin = size // 4
    x, y = origin
    source = master.crop((x, y, x + size + margin, y + size + margin))
    weight = []
    for i in range(size):
        t = min(1.0, i / (margin - 1))
        weight.append(round(255 * t * t * (3 - 2 * t)))
    ramp = Image.frombytes("L", (size, 1), bytes(weight))
    side = Image.composite(source.crop((0, 0, size, size + margin)),
                           source.crop((size, 0, 2 * size, size + margin)), ramp.resize((size, size + margin)))
    return Image.composite(side.crop((0, 0, size, size)), side.crop((0, size, size, 2 * size)),
                           ramp.transpose(Image.Transpose.TRANSPOSE).resize((size, size)))


def periodic_blur(tile, radius):
    size = tile.width
    triple = Image.new(tile.mode, (3 * size, 3 * size))
    for y in range(3):
        for x in range(3):
            triple.paste(tile, (x * size, y * size))
    return triple.filter(ImageFilter.GaussianBlur(radius)).crop((size, size, 2 * size, 2 * size))


def bake_leather():
    master = Image.open(MASTERS / "leather.png").convert("L")
    grain = seamless_swath(master, (438, 174), 384)
    small = periodic_blur(grain, 1.5)
    pores = periodic_blur(grain, 5)
    broad = periodic_blur(grain, 18)
    worn = seamless_swath(master, (607, 681), 192).resize(grain.size, Image.Resampling.BICUBIC)
    worn_base = periodic_blur(worn, 7)
    broad_mean = mean(broad.tobytes())
    size = grain.width
    surface = bytearray()
    for index, (g, s, p, b, mark, base) in enumerate(zip(
            *(im.tobytes() for im in (grain, small, pores, broad, worn, worn_base)))):
        x, y = (index % size) * 2*pi / size, (index // size) * 2*pi / size
        # Wide polish on the grazing shoulder of a pulled fold; interrupted by wear from the hide.
        fold = sin(y + .48*sin(x+.6)) + .42*sin(y-x-.8)
        reflection = 12 * exp(-((fold-.15)/.29)**2) - 7 * exp(-((fold+.12)/.14)**2)
        patina = .16*(g-s) + .22*(s-p) + .34*(p-b) + .48*(b-broad_mean) + .22*(mark-base)
        glancing = 3*sin(x+y+.4*sin(2*x)) + reflection
        light = max(-18, min(25, patina + glancing))
        surface.extend(round(dye + light*factor) for dye, factor in ((48,1.08),(40,1.0),(32,.88)))
    Image.frombytes("RGB", grain.size, bytes(surface)).save(OUTPUT/"field-leather.webp", lossless=True, method=6)


def render_hardware(path):
    import bpy
    from mathutils import Vector

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 30
    scene.cycles.seed = 41
    scene.cycles.use_denoising = False
    scene.render.resolution_x = scene.render.resolution_y = 512
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.view_settings.view_transform = "AgX"
    scene.world = bpy.data.worlds.new("Broad studio reflections")
    if scene.world.node_tree is None:
        scene.world.use_nodes = True
    sky = scene.world.node_tree.nodes.get("Background")
    sky.inputs["Color"].default_value = (.56,.50,.42,1)
    sky.inputs["Strength"].default_value = .42
    swatch = bpy.data.images.load(str(MASTERS/"gilt_bronze.png"))

    def metal(name, rgb, rough, aged=False):
        mat = bpy.data.materials.new(name)
        if mat.node_tree is None:
            mat.use_nodes = True
        nodes, links = mat.node_tree.nodes, mat.node_tree.links
        shader = nodes.get("Principled BSDF")
        shader.inputs["Base Color"].default_value = (*rgb,1)
        shader.inputs["Metallic"].default_value = .87 if aged else .92
        shader.inputs["Roughness"].default_value = rough
        if aged:
            # World XY coordinates keep the same metallurgical variation across all the separate pieces.
            coords = nodes.new("ShaderNodeNewGeometry")
            scale = nodes.new("ShaderNodeVectorMath")
            scale.operation = "SCALE"
            scale.inputs["Scale"].default_value = 1/76
            links.new(coords.outputs["Position"],scale.inputs[0])
            tex = nodes.new("ShaderNodeTexImage")
            tex.image = swatch
            links.new(scale.outputs["Vector"],tex.inputs["Vector"])
            ramp = nodes.new("ShaderNodeValToRGB")
            ramp.color_ramp.elements[0].position = .08
            ramp.color_ramp.elements[0].color = tuple(c*.55 for c in rgb)+(1,)
            ramp.color_ramp.elements[1].position = .66
            ramp.color_ramp.elements[1].color = tuple(c*1.28 for c in rgb)+(1,)
            links.new(tex.outputs["Color"],ramp.inputs["Fac"])
            links.new(ramp.outputs[0],shader.inputs["Base Color"])
            bump = nodes.new("ShaderNodeBump")
            bump.inputs["Strength"].default_value = .15
            bump.inputs["Distance"].default_value = .09
            links.new(tex.outputs["Color"],bump.inputs["Height"])
            links.new(bump.outputs["Normal"],shader.inputs["Normal"])
        return mat

    aged = metal("Oxidised bronze body", (.30,.16,.065), .38, True)
    brass = metal("Worn bronze armour", (.50,.30,.12), .32, True)
    polish = metal("Burnished shoulder", (.65,.44,.21), .23)
    groove = metal("Patinated groove", (.115,.085,.061), .48, True)
    pin = metal("Hammered brass rivets", (.58,.35,.15), .25)
    size = 128

    def mesh_object(name, verts, faces, materials):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(verts, [], faces)
        mesh.update()
        obj = bpy.data.objects.new(name,mesh)
        scene.collection.objects.link(obj)
        for mat in materials:
            mesh.materials.append(mat)
        return obj

    def disk_coords(inset, height):
        low, high = inset, size-inset
        bevel = max(1,5-inset*.6)
        return [(x,y,height) for x,y in ((low+bevel,low),(high-bevel,low),(high,low+bevel),
                (high,high-bevel),(high-bevel,high),(low+bevel,high),(low,high-bevel),(low,low+bevel))]

    # Lathed rectangular rail, with an outward shoulder, a polished ridge, a rolled groove and a lower ledge.
    profile = [(0,.05,0),(.33,.53,0),(1.18,1.35,2),(1.78,1.55,2),(2.25,1.32,1),
               (3.05,.86,0),(3.40,.69,3),(3.88,.71,3),(4.17,.95,1),(4.65,1.1,2),
               (5.15,1.02,1),(5.78,.43,0),(6.05,.10,3)]
    verts = [vertex for inset,z,_ in profile for vertex in disk_coords(inset,z)]
    faces = [(k*8+j,k*8+(j+1)%8,(k+1)*8+(j+1)%8,(k+1)*8+j)
             for k in range(len(profile)-1) for j in range(8)]
    rail = mesh_object("Stepped rubbed bronze rail",verts,faces,(aged,brass,polish,groove))
    for polygon in rail.data.polygons:
        polygon.material_index = profile[polygon.index//8][2]

    def sheet(name, outline, bottom, top, mat):
        n = len(outline)
        verts = [(x,y,z) for z in (bottom,top) for x,y in outline]
        obj = mesh_object(name,verts,[tuple(reversed(range(n))),tuple(range(n,2*n))]
                          +[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)],(mat,))
        bevel = obj.modifiers.new("Folded, rounded edges", "BEVEL")
        bevel.width,bevel.segments = .64,3
        obj.modifiers.new("Plate normals", "WEIGHTED_NORMAL")
        return obj

    cap = [(1.25,6.3),(5.8,1.2),(22.8,1.2),(24.8,3.2),(24,6.6),
           (17.9,7.3),(13.4,10.4),(10.4,13.4),(7.3,17.9),(6.6,24),
           (3.2,24.8),(1.2,22.8)]

    def emboss(points):
        curve = bpy.data.curves.new("Pressed edge", "CURVE")
        curve.dimensions = "3D"
        curve.bevel_depth = .34
        curve.bevel_resolution = 2
        curve.resolution_u = 1
        spline = curve.splines.new("POLY")
        spline.points.add(len(points)-1)
        for p, (x,y) in zip(spline.points,points):
            p.co = (x,y,2.60,1)
        obj = bpy.data.objects.new("Pressed inner fold",curve)
        scene.collection.objects.link(obj)
        curve.materials.append(polish)

    def rivet(x,y,radius,slotted,angle):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=24,ring_count=12,location=(x,y,2.6))
        dome = bpy.context.object
        dome.name = "Slotted head" if slotted else "Peened stud"
        dome.scale = (radius,radius,radius*.46)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        dome.data.materials.append(pin)
        for face in dome.data.polygons:
            face.use_smooth = True
        if slotted:
            bpy.ops.mesh.primitive_cube_add(size=1,location=(x,y,3.9))
            cutter = bpy.context.object
            cutter.dimensions = (radius*1.63,.72,1.4)
            cutter.rotation_euler.z = angle
            cut = dome.modifiers.new("Machined slot", "BOOLEAN")
            cut.operation,cut.object = "DIFFERENCE",cutter
            bpy.context.view_layer.objects.active = dome
            bpy.ops.object.modifier_apply(modifier=cut.name)
            bpy.data.objects.remove(cutter,do_unlink=True)

    for right, upper in ((False,False),(True,False),(False,True),(True,True)):
        def turn(x,y):
            return (size-x if right else x, size-y if upper else y)
        outline = [turn(x,y) for x,y in cap]
        if right != upper:
            outline.reverse()
        sheet("Forged corner guard",outline,.63,2.68,brass)
        emboss([turn(x,y) for x,y in ((7.5,17),(9.1,12.3),(12.3,9.1),(17,7.5))])
        rivet(*turn(7.1,7.1),2.85,True,.62 if right!=upper else -.76)
        rivet(*turn(19.6,4.0),1.6,False,0)
        rivet(*turn(4.0,19.6),1.6,False,0)

    def studio_light(name, position, energy, dimensions, color):
        lamp = bpy.data.lights.new(name, "AREA")
        lamp.shape, lamp.size, lamp.size_y = "RECTANGLE", *dimensions
        lamp.energy, lamp.color = energy, color
        obj = bpy.data.objects.new(name,lamp)
        scene.collection.objects.link(obj)
        obj.location = position
        obj.rotation_euler = (Vector((64,64,0))-obj.location).to_track_quat("-Z","Y").to_euler()

    studio_light("Large warm upper-left window",(-48,185,156),620000,(125,65),(1,.91,.77))
    studio_light("Strip reflected in rolled edges",(64,173,110),240000,(180,17),(1,.94,.85))
    studio_light("Cool reflected fill",(183,-35,103),175000,(108,68),(.64,.77,1))
    bpy.ops.object.camera_add(location=(64,64,220),rotation=(0,0,0))
    camera = bpy.context.object
    camera.data.type = "ORTHO"
    camera.data.ortho_scale, camera.data.clip_end = size,500
    scene.camera = camera
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)


def bake_bronze():
    executable = next((p for p in (os.environ.get("BLENDER_BIN"),
        r"F:\SteamLibrary\steamapps\common\Blender\blender.exe", shutil.which("blender"))
        if p and Path(p).is_file()), None)
    if not executable:
        raise SystemExit("Set BLENDER_BIN to the Blender executable.")
    with tempfile.TemporaryDirectory() as temporary:
        raw = Path(temporary)/"hardware.png"
        subprocess.run([executable,"--background","--factory-startup","--threads","6",
                        "--python-exit-code","1","--python",str(Path(__file__).resolve()),"--",
                        "--render-bronze",str(raw)], check=True)
        hardware = Image.open(raw).convert("RGBA").resize((128,128),Image.Resampling.LANCZOS)
    alpha = hardware.getchannel("A")
    shadow = Image.new("L",hardware.size)
    shadow.paste(alpha,(1,2))
    result = Image.new("RGBA",hardware.size,(17,13,12,0))
    result.putalpha(shadow.filter(ImageFilter.GaussianBlur(.85)).point(lambda a: round(a*.64)))
    result.alpha_composite(hardware)
    result.save(OUTPUT/"field-bronze-frame.png", optimize=True)


if __name__ == "__main__":
    if "--render-bronze" in sys.argv:
        render_hardware(Path(sys.argv[sys.argv.index("--render-bronze")+1]))
    else:
        OUTPUT.mkdir(parents=True, exist_ok=True)
        bake_leather()
        bake_bronze()


