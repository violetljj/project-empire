"""Four Scots pine sprays baked to a single alpha-cut atlas.

A shoot has one central rachis and bent pairs of secondary twigs. The
needles grow in small bundles, pointing toward their own bud. No geometry
per needle; interiors use the very same cutouts and branch directions.
"""

from math import cos, hypot, sin
from random import Random

from mathutils import Vector
import numpy as np

from foliage import image_texture
from mesh import UV_SURFACE, mesh, plain


def needle_atlas():
    size = 256
    atlas = np.zeros((size*2, size*2, 4), np.float32)
    # Give the transparent gutters a leaf colour so that trilinear filtering
    # never borrows black or the bright tip from the neighbouring cutout.
    atlas[..., :3] = (69, 91, 50)

    def stroke(a, b, radius, end_radius, colour):
        x, y = a
        dx, dy = b[0]-x, b[1]-y
        pad = max(radius, end_radius)+1
        l, r = max(4, int(min(x,b[0])-pad)), min(size-4, int(max(x,b[0])+pad))
        d, u = max(4, int(min(y,b[1])-pad)), min(size-4, int(max(y,b[1])+pad))
        if r <= l or u <= d:
            return
        sx = np.arange(l,r,dtype=np.float32)[None,:]-x
        sy = np.arange(d,u,dtype=np.float32)[:,None]-y
        t = np.clip((sx*dx + sy*dy)/(dx*dx+dy*dy), 0, 1)
        mask = (sx-t*dx)**2 + (sy-t*dy)**2 < (radius+t*(end_radius-radius))**2
        tile[d:u,l:r][mask] = (*colour, 255)

    for index in range(4):
        rng = Random(796 + 513*index)
        row, col = divmod(index,2)
        tile = atlas[row*size:(row+1)*size, col*size:(col+1)*size]
        bend = (-9,7,12,-5)[index]
        grade = (.88,.96,1.04,1.12)[index]
        def axis(t):
            return (128+bend*sin(t*2.4)+3*sin(7*t), 6+222*t)
        for k in range(10):
            stroke(axis(k*.1),axis((k+1)*.1),3.32-k*.24,3.08-k*.24,(85,63,37))

        shoots = []
        for k in range(7):
            for sign in (-1,1):
                t = (k+.67)/8 + rng.uniform(-.027,.027)
                root = axis(t)
                span = (73-47*t*t)*rng.uniform(.85,1.09)
                end = (root[0]+sign*span, root[1]+rng.uniform(21,43))
                elbow = (root[0]+sign*span*.57,root[1]+(end[1]-root[1])*.34)
                stroke(root,elbow,1.84,1.31,(89,72,36))
                stroke(elbow,end,1.31,.71,(109,93,54))
                shoots.append((root,elbow,end))
        shoots.append((axis(.77),axis(.91),axis(1)))

        for root, elbow, end in shoots:
            light = rng.uniform(.83,1.09)
            for j in range(16):
                s = (j+.4)/16
                a, b = (root,elbow) if s < .5 else (elbow,end)
                dx, dy = b[0]-a[0], b[1]-a[1]
                start = (a[0]+(s*2%1)*dx,a[1]+(s*2%1)*dy)
                span = hypot(dx,dy)
                dx,dy = dx/span,dy/span
                for sign in (-1,1):
                    # Split a pair at each node. A yellow-green outer edge is
                    # lit above the blue-green body of older needles.
                    slope = sign*rng.uniform(.54,1.32)*(1-.30*s)
                    for offset in (0,.28):
                        angle = slope + sign*offset
                        length = rng.uniform(13,26)*(1-.21*s)
                        finish = (start[0]+length*(dx*cos(angle)-dy*sin(angle)),
                                  start[1]+length*(dy*cos(angle)+dx*sin(angle)))
                        shade = grade*light*rng.uniform(.82,1.13)
                        sun = .57*s + .43*start[1]/240
                        colour = ((53+51*sun)*shade, (77+48*sun)*shade, (50+24*sun)*shade)
                        stroke(start,finish,rng.uniform(1.14,1.62),.31,colour)
            stroke(end,(end[0]+dx*4,end[1]+dy*4),1.61,.86,(141,113,68))
    atlas[..., :3] /= 255
    atlas[..., 3] /= 255
    return image_texture("paired_scots_pine_needles", atlas)


def foliage():
    surface = plain("Pine alpha-cut foliage", (1,1,1), .76)
    tree = surface.node_tree
    texture = tree.nodes.new("ShaderNodeTexImage")
    texture.image = needle_atlas()
    texture.extension = "CLIP"
    shader = tree.nodes["Principled BSDF"]
    # Match deciduous crowns: one sunlit cutout, not a separate emissive
    # variant that can draw black when panning into a stand for the first time.
    tree.links.new(texture.outputs["Color"], shader.inputs["Base Color"])
    cutoff = tree.nodes.new("ShaderNodeMath")
    cutoff.operation = "GREATER_THAN"
    cutoff.inputs[1].default_value = .52
    tree.links.new(texture.outputs["Alpha"],cutoff.inputs[0])
    tree.links.new(cutoff.outputs[0],shader.inputs["Alpha"])
    return surface


class Sprays:
    def __init__(self, interior):
        self.interior = interior
        self.points, self.faces, self.uv = [], [], []

    def shoot(self, foot, stem, width, roll, quadrant, *, keep):
        if self.interior and not keep:
            return
        start = len(self.points)
        axis = stem.normalized()
        across = axis.cross(Vector((0,0,1))).normalized()
        normal = axis.cross(across)
        # The longer outer cards carry the same tips at both detail levels.
        # Drop the hinge and slightly widen selected side shoots inside a stand.
        if self.interior:
            width *= 1.52
            foot = foot - .082*stem
            stem = stem*1.082
        row, col = divmod(quadrant, 2)
        for t in ((0,1) if self.interior else (0,.54,1)):
            angle = roll*(.8+.34*t)
            edge = (across*cos(angle) + normal*sin(angle))*width*.5*(1-.21*t)
            center = foot+stem*t
            if 0<t<1:
                center.z += .061*stem.length
            self.points.extend((center-edge,center+edge))
            self.uv.extend(((col*.5,(row+t)*.5),((col+1)*.5,(row+t)*.5)))
        self.faces.append((start,start+1,start+3,start+2))
        if not self.interior:
            self.faces.append((start+2,start+3,start+5,start+4))

    def finish(self):
        crown = mesh("Arched pine boughs", self.points, self.faces, foliage(),
                     smooth=True, auto_uv=False).data
        uv = crown.uv_layers.new(name=UV_SURFACE)
        for loop in crown.loops:
            uv.data[loop.index].uv = self.uv[loop.vertex_index]
        normals = []
        for vertex in crown.vertices:
            up = Vector((vertex.co.x*.28,vertex.co.y*.28,1)).normalized()
            if vertex.normal.dot(up)<0:
                up.negate()
            normals.append(vertex.normal.lerp(up,.62).normalized())
        crown.normals_split_custom_set_from_vertices(normals)
