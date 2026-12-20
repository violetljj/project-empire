"""Read delivered binary and present two scaled angles under evening light."""
import sys
from pathlib import Path
import bpy
from mathutils import Vector
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from aegis_bridge import GLB,WORK

bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
bpy.ops.import_scene.gltf(filepath=str(GLB))
obj=next(o for o in scene.objects if o.type=="MESH")
bounds=obj.dimensions
print("Bounds",bounds[:],len(obj.data.polygons))
assert len(obj.data.polygons)<=4500 and abs(bounds[0]-2.66)<.001 and abs(bounds[1]-.98)<.001
world=bpy.data.worlds.new("Light")
scene.world=world
world.color=(.46,.50,.62)
bpy.ops.object.light_add(type='SUN',location=(-3.,-1.,4.))
sun=bpy.context.object
sun.rotation_euler=(-sun.location).to_track_quat('-Z','Y').to_euler()
sun.data.energy=4.
sun.data.color=(1.,.84,.62)
sun.data.angle=.13
bpy.ops.object.camera_add()
cam=bpy.context.object
scene.camera=cam
cam.data.type="ORTHO"
cam.data.ortho_scale=3.72
scene.render.engine='CYCLES'
scene.render.threads_mode="FIXED"
scene.render.threads=3
scene.cycles.samples=5
scene.cycles.max_bounces=2
scene.cycles.use_denoising=True
scene.render.resolution_percentage=100
scene.render.resolution_x,scene.render.resolution_y=950,560
scene.render.film_transparent=True
scene.view_settings.view_transform="AgX"
for name,pos in [('proof',(-2.6,-3.5,3.8)),('side',(1.8,-5.,1.7))]:
    cam.location=pos
    cam.rotation_euler=(Vector((0,0,.22))-cam.location).to_track_quat('-Z','Y').to_euler()
    scene.render.filepath=str(WORK/(name+".png"))
    bpy.ops.render.render(write_still=True)
