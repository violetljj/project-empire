"""Detail paintings sampled from the approved concept, mapped only to carved surfaces."""
from functools import lru_cache
from pathlib import Path

import bpy
import numpy as np

from common_utils import make_pbr_material

# Coordinates in the 1774 x 887 concept painting. Tiny border bleed is packed
# around each crop to keep the render clean at the lower mip levels.
SWATCHES = {
    "nordic_viking": {
        "door": (103, 700, 151, 767), "weave": (96, 682, 175, 697),
        "shingle": (320, 216, 353, 240), "sod": (178, 613, 228, 646),
        "knot": (144, 247, 175, 271), "shield": (141, 716, 178, 751),
    },
    "byzantine_med": {
        "tympanum": (544, 166, 749, 228), "arch": (663, 300, 724, 338),
        "tracery": (577, 135, 592, 161), "tile": (550, 551, 588, 570),
        "flower": (489, 660, 523, 676), "lattice": (643, 318, 670, 370),
    },
    "meso_sun": {
        "sun": (1061, 92, 1096, 126), "snake": (1097, 312, 1179, 361),
        "lintel": (990, 641, 1091, 686), "glyph": (991, 684, 1015, 744),
        "weave": (926, 738, 982, 753), "thatch": (1020, 573, 1070, 604),
    },
}


@lru_cache(maxsize=1)
def source_pixels():
    path = Path(__file__).resolve().parents[1] / "concepts" / "new_civs.png"
    source = bpy.data.images.load(str(path))
    width, height = source.size
    data = np.empty(width*height*4, dtype=np.float32)
    source.pixels.foreach_get(data)
    bpy.data.images.remove(source)
    return data.reshape(height, width, 4)[::-1]


class Frescoes:
    def __init__(self, style):
        self.style = style
        self.verts = []
        self.faces = []
        self.uvs = []

    def surface(self, kind, points, uvs=None):
        if uvs is None:
            uvs = [(0,0),(1,0),(1,1),(0,1)]
        idx = list(SWATCHES[self.style]).index(kind)
        offset = len(self.verts)
        self.faces.append(tuple(range(offset, offset+len(points))))
        self.verts.extend(points)
        self.uvs.extend([((idx%3+(3+u*122)/128)/3,
                          (idx//3+(3+v*122)/128)/2) for u,v in uvs])

    def wall(self, tag,x,y,z,w,h, side=False):
        def p(u,v):
            return (x,y+u*w,z+v*h) if side else (x+u*w,y,z+v*h)
        self.surface(tag,[p(-.5,0),p(.5,0),p(.5,1),p(-.5,1)])

    def finish(self):
        if not self.faces:
            return
        atlas=np.ones((256,384,4),dtype=np.float32)
        source=source_pixels()
        for idx,(tag,rect) in enumerate(SWATCHES[self.style].items()):
            left,top,right,bottom=rect
            rows=np.linspace(bottom-1,top,122).round().astype(int)
            cols=np.linspace(left,right-1,122).round().astype(int)
            patch=source[rows[:,None],cols[None,:]].copy()
            if tag=="shingle":
                patch[:,:,:3]*=(.64,.71,.82)
            elif tag=="sod":
                patch[:,:,:3]*=(.72,.80,.68)
            elif tag=="tile":
                patch[:,:,:3]*=(.83,.74,.66)
            patch[:,:,3]=1
            x,y=idx%3*128,idx//3*128
            atlas[y:y+128,x:x+128]=np.pad(patch,((3,3),(3,3),(0,0)),mode="edge")
        image=bpy.data.images.new(self.style+" enamel and carving",width=384,height=256,alpha=False)
        image.pixels.foreach_set(atlas.ravel())
        image.pack()
        mat=make_pbr_material("MAT_"+self.style.upper()+"_ARTWORK",(1,1,1,1),roughness=.81)
        tree=mat.node_tree
        node=tree.nodes.new("ShaderNodeTexImage")
        node.image=image
        tree.links.new(node.outputs["Color"],tree.nodes["Principled BSDF"].inputs["Base Color"])
        mesh=bpy.data.meshes.new("Architectural inlays")
        mesh.from_pydata(self.verts,[],self.faces)
        mesh.materials.append(mat)
        uv=mesh.uv_layers.new(name="Painting")
        for li,loop in enumerate(mesh.loops):
            uv.data[li].uv=self.uvs[loop.vertex_index]
        obj=bpy.data.objects.new("Inlaid panels and roof finish",mesh)
        bpy.context.collection.objects.link(obj)
