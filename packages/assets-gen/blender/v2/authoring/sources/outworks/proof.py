"""Blender 5.3: -b -t 2 --factory-startup --python-exit-code 1 -P proof.py -- <folder> [role ...].

Re-import issue.py's <folder>/issued/*.glb files for a two-angle CPU check.
Team mask and surface wear use the exported color streams, not hardcoded polygons.
This is a studio proof, not an in-engine capture.
"""
from pathlib import Path
import sys
import bpy
from mathutils import Vector

def draw(path, target, back):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(path),merge_vertices=False)
    scene=bpy.context.scene
    obj = next(o for o in scene.objects if o.type=='MESH')
    mat = obj.data.materials[0]
    shader = next(n for n in mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
    tree = mat.node_tree
    tex = next(n for n in tree.nodes if n.type=='TEX_IMAGE' and 'Dyes' in n.image.name)
    c0,c1=obj.data.color_attributes[:2]
    mat.use_backface_culling=True
    def color(layer):
        n=tree.nodes.new('ShaderNodeVertexColor')
        n.layer_name=layer.name
        return n.outputs[0]
    mask=tree.nodes.new('ShaderNodeSeparateColor')
    tree.links.new(color(c0), mask.inputs[0])
    dye=tree.nodes.new('ShaderNodeMixRGB')
    tree.links.new(mask.outputs[0],dye.inputs[0])
    dye.inputs[1].default_value=(1,1,1,1)
    dye.inputs[2].default_value=(.046,.254,.661,1) if not back else (.749,.079,.034,1)
    paint=tex.outputs[0]
    for src in [color(c1),dye.outputs[0]]:
        mix=tree.nodes.new('ShaderNodeMixRGB')
        mix.blend_type='MULTIPLY'
        mix.inputs[0].default_value=1.
        tree.links.new(src,mix.inputs[1])
        tree.links.new(paint,mix.inputs[2])
        paint=mix.outputs[0]
    tree.links.new(paint,shader.inputs['Base Color'])
    cam=bpy.data.objects.new('Proof',bpy.data.cameras.new('Proof'))
    scene.collection.objects.link(cam)
    cam.data.type='ORTHO'
    cam.data.ortho_scale=3.19
    aim=Vector((0,0,.92 if obj.dimensions.z>1.95 else .64 if obj.dimensions.z>1.82 else .44))
    cam.location=((-3.5,4.,3.45) if back else (2.3,-4.1,3.3))
    cam.rotation_euler=(aim-cam.location).to_track_quat('-Z','Y').to_euler()
    scene.camera=cam
    for i, (point, energy, color) in enumerate([((-2.2,-4,5),485,(1,.87,.72)),((2.5,2.4,3.2),278,(1,.94,.76)),((0,2.7,4),175,(.63,.79,1))]):
        l=bpy.data.lights.new('Key','AREA');l.energy=energy;l.color=color;l.size=3.7
        lamp=bpy.data.objects.new(f'Lamp{i}',l);scene.collection.objects.link(lamp)
        lamp.location=point;lamp.rotation_euler=(aim-lamp.location).to_track_quat('-Z','Y').to_euler()
    scene.world=bpy.data.worlds.new('Skylight')
    scene.world.color=(.46,.56,.71)
    bpy.ops.mesh.primitive_plane_add(size=64, location=(0,0,-.01))
    ground=bpy.context.object
    dirt=bpy.data.materials.new('Ground')
    dirt.diffuse_color=(.318,.306,.253,1)
    ground.data.materials.append(dirt)
    scene.render.engine='CYCLES'
    scene.render.threads_mode='FIXED'
    scene.render.threads=2
    scene.cycles.samples=6
    scene.cycles.max_bounces=3
    scene.cycles.use_denoising=True
    scene.render.resolution_x=640
    scene.render.resolution_y=640
    scene.render.resolution_percentage=100
    scene.render.filepath=str(target)
    scene.render.image_settings.file_format='JPEG'
    scene.render.image_settings.quality=94
    bpy.ops.render.render(write_still=True)

if __name__=='__main__':
    d=Path(sys.argv[sys.argv.index('--')+1]).resolve()
    roles=sys.argv[sys.argv.index('--')+2:]
    for p in sorted((d/'issued').glob('v2_*.glb')):
        if roles and not any(p.stem.startswith('v2_'+r) for r in roles):continue
        for back in (False,True):
            out=d/(p.stem+('-back' if back else '')+'.jpg')
            if not out.exists() or out.stat().st_mtime_ns < p.stat().st_mtime_ns:
                draw(p,out,back)
