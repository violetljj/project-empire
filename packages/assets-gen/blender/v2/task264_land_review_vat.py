"""VAT pose sampling and fixed cameras shared by the land review plates."""

import bpy
from mathutils import Vector
import numpy as np

import task264_review as studio
from task264_fix_review import load_image


def dominant_bones(glb,binding):
    doc = glb.document
    attrs = doc["meshes"][binding["mesh"]]["primitives"][binding["primitive"]]["attributes"]
    joint,weight = (glb.array(attrs[key]) for key in ("JOINTS_0","WEIGHTS_0"))
    strongest = np.take_along_axis(joint,weight.argmax(axis=1)[:,None],axis=1)[:,0]
    skin = doc["skins"][doc["nodes"][binding["node"]]["skin"]]
    names = np.asarray([doc["nodes"][i]["name"] for i in skin["joints"]])
    return names[strongest]


class LandVat:
    def __init__(self,folder,meta,glb):
        self.count = meta["vertices"]
        atlas = meta["atlas"]
        shape = (atlas["vertexLanes"],meta["frames"],atlas["width"])
        self.positions = studio.read_png(folder/"positions.png").reshape(*shape,3)
        self.normals = studio.read_png(folder/"normals.png").reshape(*shape,2)
        self.low = np.asarray(meta["bounds"]["min"],np.float32)
        self.span = np.asarray(meta["bounds"]["max"],np.float32)-self.low
        self.clips = {c["name"]:c for c in meta["clips"]}
        doc = glb.document
        self.bones = np.concatenate([dominant_bones(glb,p) for p in meta["primitives"]])
        self.faces = np.concatenate([glb.array(doc["meshes"][p["mesh"]]["primitives"][p["primitive"]]["indices"])
                                     .reshape(-1,3).astype(np.int32)+p["vertexOffset"] for p in meta["primitives"]])

    def points(self,frame):
        packed = studio.frame_from_atlas(self.positions,frame,self.count)
        return studio.gltf_to_blender(studio.decode_positions(packed,self.low,self.span))

    def pose(self,clip,i):
        f = self.clips[clip]["firstFrame"]+i
        normals = studio.decode_normals(studio.frame_from_atlas(self.normals,f,self.count))
        return i,self.points(f),studio.gltf_to_blender(normals)

    def indices(self,names):
        ids = np.flatnonzero(np.isin(self.bones,names))
        if not len(ids):
            raise ValueError(f"No vertices bound to {names}. Available: {np.unique(self.bones)}")
        return ids

    def peak(self,name,groups=None):
        clip = self.clips[name]
        ids = self.indices(groups) if groups else slice(None)
        initial = self.points(clip["firstFrame"])[ids]
        tail = max(1,len(initial)//12)
        def distance(i):
            coords = self.points(clip["firstFrame"]+i)[ids]
            sq = np.sum((coords-initial)**2,axis=1)
            return np.partition(sq,-tail)[-tail:].mean()
        return max(range(1,clip["frameCount"]),key=distance)

    def palm_vertices(self,side):
        hand = np.flatnonzero(self.bones=="Hand."+side)
        if len(hand):
            return hand
        # These VAT units can rigidly bind the hand and sleeve to Fore.L/R.
        # Find the sleeve end nearest its upper arm, then the hand at the far end.
        fore = self.indices(["Fore."+side])
        upper = self.indices(["Arm."+side])
        idle = self.pose("idle",0)[1]
        diff = idle[fore,None,:]-idle[upper[::4],:]
        nearest = np.einsum("ijk,ijk->ij",diff,diff).min(axis=1)
        elbow = idle[fore[nearest<=np.percentile(nearest,8)]].mean(axis=0)
        from_elbow = np.linalg.norm(idle[fore]-elbow,axis=1)
        return fore[from_elbow>=np.percentile(from_elbow,83)]

    def lowest_tool(self,name):
        clip = self.clips[name]
        ids = self.indices(["WorkTool"])
        return min(range(clip["frameCount"]),key=lambda i:self.points(clip["firstFrame"]+i)[ids,2].min())


def axes(direction):
    return (-Vector(direction)).to_track_quat("-Z","Y").to_matrix().transposed()


def render(scene,path,width,height):
    """Use the fleet PBR lighting, with the land batch's two-thread limit."""
    camera = bpy.data.objects.new("Land inspection camera",bpy.data.cameras.new("Land inspection"))
    scene.collection.objects.link(camera)
    camera.location = (width/(2*studio.UNIT),height/(2*studio.UNIT),14)
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = max(width,height)/studio.UNIT
    scene.camera = camera
    studio.pbr_studio(scene)
    scene.render.engine = "CYCLES"
    scene.render.threads_mode,scene.render.threads = "FIXED",2
    scene.cycles.samples,scene.cycles.max_bounces = 10,3
    scene.cycles.use_denoising = True
    scene.render.film_transparent = True
    scene.render.resolution_x,scene.render.resolution_y = width,height
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format,scene.render.image_settings.color_mode = "PNG","RGBA"
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True,scene=scene.name)
    return load_image(path)


def mask(geometry,view,gain,floor,*,x_bounds=None):
    # The cart can be considerably wider than 24 pixels when its height is
    # normalized. Keep the entire native-width image in the 24-pixel-high strip.
    triangles = (geometry @ np.asarray(view).T)[:,:,:2]
    x_min,x_max = (triangles[:,:,0].min(),triangles[:,:,0].max()) if x_bounds is None else x_bounds
    width = int(np.ceil((x_max-x_min)*gain))+2
    scale = 5
    xy = np.empty_like(triangles)
    xy[:,:,0] = ((triangles[:,:,0]-(x_max+x_min)/2)*gain + width/2)*scale
    xy[:,:,1] = (24.-(triangles[:,:,1]-floor)*gain)*scale
    occupied = np.zeros((24*scale,width*scale),dtype=bool)
    for tri in xy:
        a,b,c = tri
        ab,ac = b-a,c-a
        volume = ab[0]*ac[1]-ac[0]*ab[1]
        if abs(volume)<1e-7:
            continue
        x0,y0 = np.maximum(np.floor(tri.min(axis=0)).astype(int),0)
        x1,y1 = np.minimum(np.ceil(tri.max(axis=0)).astype(int),(width*scale,24*scale))
        if x0>=x1 or y0>=y1:
            continue
        yy,xx = np.ogrid[y0+.5:y1+.5,x0+.5:x1+.5]
        dx,dy = xx-a[0],yy-a[1]
        u = (dx*ac[1]-dy*ac[0])/volume
        v = (ab[0]*dy-ab[1]*dx)/volume
        occupied[y0:y1,x0:x1] |= (u>=0)&(v>=0)&(u+v<=1)
    return occupied.reshape(24,scale,width,scale).mean(axis=(1,3))>=.32
