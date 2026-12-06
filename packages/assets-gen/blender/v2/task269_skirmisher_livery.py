"""Dyed sleeveless deel overlay, a linen-faced buckler and paired Steppe tamgas."""
import bmesh
import bpy
import numpy as np
from mathutils import Vector

from mesh import UV_SURFACE
from units_surface import atlas_surface, colored_texels
from villagers.body import shell, transfer_weights
from villagers.soldier_garments import front_hit
from villagers.steppe_infantry import cloth_cell
from villagers.workwear_maps import CELL, MARGIN, SIZE, cell
from villagers.workwear_parts import surface_tree


def neutral_canvas(binding):
    """Keep the dyed facing's woven value changes, but start from pale unbleached cloth."""
    mat = binding.data.materials["MAT_TEAM_COLOR"]
    link = mat.node_tree.nodes.get("Principled BSDF").inputs["Base Color"].links[0]
    tex = link.from_node
    image = tex.image.copy()
    w,h = image.size
    px = np.empty((h,w,4),np.float32)
    image.pixels.foreach_get(px.ravel())
    x,y = cell(cloth_cell(binding))
    cloth = px[y:y+CELL,x:x+CELL,:3]
    light = cloth @ np.array((.22,.70,.08),np.float32)
    cloth[:] = np.clip(.69+.52*(light-np.median(light)),.47,.91)[...,None]
    image.name = "Skirmisher undyed fulled cloth"
    image.pixels.foreach_set(px.ravel())
    image.pack()
    tex.image = image


def team_face(obj,face,material_index,binding,coords):
    face.material_index = material_index
    left,bottom = cell(cloth_cell(binding))
    uv = obj.data.uv_layers[UV_SURFACE].data
    for loop,(u,v) in zip(face.loop_indices,coords,strict=True):
        uv[loop].uv = ((left+MARGIN+(CELL-2*MARGIN)*u)/SIZE,
                       (bottom+MARGIN+(CELL-2*MARGIN)*v)/SIZE)


def snip(obj,remove):
    edit = bmesh.new()
    edit.from_mesh(obj.data)
    bmesh.ops.delete(edit,geom=[face for face in edit.faces if face.index in remove],context="FACES")
    edit.to_mesh(obj.data)
    edit.free()
    obj.data.update()


def cut_waistcoat(coat,binding):
    # Cut the independent front, side and back pieces along the fitted robe's existing
    # weighted seams. They replace hidden underlying polygons rather than doubling them.
    vest = coat.copy()
    vest.data = coat.data.copy()
    vest.name = "Sleeveless felt waistcoat · belted front and back"
    bpy.context.collection.objects.link(vest)
    panels = set()
    for face in coat.data.polygons:
        x,y,z = face.center
        # Front dips below the upper collar, opening the wool neckline. The deep
        # armholes leave the original brown sleeves and shoulders visible.
        neck = 1.456 + min(1,abs(x)/.105)*.083 if y < .025 else 1.525
        armhole = 1.535-min(1,max(0,(abs(x)-.115)/.10))*.148
        hem = 1.033+.032*min(1,abs(x)/.18)
        if hem < z < min(neck,armhole):
            panels.add(face.index)
    all_faces = set(range(len(coat.data.polygons)))
    snip(vest,all_faces-panels)
    snip(coat,panels)
    vest.data.materials.clear()
    vest.data.materials.append(binding.data.materials["MAT_TEAM_COLOR"])
    edges = {}
    for face in vest.data.polygons:
        for edge in face.edge_keys:
            edges[edge] = edges.get(edge,0)+1
    seam = {i for edge,count in edges.items() if count==1 for i in edge}
    for v in vest.data.vertices:
        outward = Vector((v.co.x,v.co.y-.022,0))
        if v.index not in seam and outward.length > .001:
            v.co += .010*outward.normalized()
    vest.data.update()
    for face in vest.data.polygons:
        coords = [(.5+.95*vest.data.vertices[v].co.x,
                   .05+1.80*(vest.data.vertices[v].co.z-1.033)) for v in face.vertices]
        team_face(vest,face,0,binding,coords)
    return vest


def chevrons(name,point,material,*,bone=None,cloth=None):
    # Two uninterrupted woven V's; the space between them is actual dyed fabric,
    # not a rectangular image/decal which turns dark when flattened into the atlas.
    vertices,faces = [],[]
    for level in (.24,-.24):
        start = len(vertices)
        for x in (-1,-.48,0,.48,1):
            ridge = level+.38-.68*abs(x)
            vertices.extend((point(x,ridge-.14),point(x,ridge+.14)))
        for j in range(4):
            i = start+j*2
            faces.append((i,i+2,i+3,i+1))
    obj = shell(name,vertices,faces,bone=bone)
    obj.data.materials.append(material)
    uv = obj.data.uv_layers.new(name=UV_SURFACE)
    for loop in obj.data.loops:
        idx=loop.vertex_index
        uv.data[loop.index].uv=(.03+.23*(idx%10//2),.18+.52*(idx%2))
    if cloth is not None:
        transfer_weights(cloth,obj)
    return obj


def marks(mark,left,vest):
    center,right,up,normal = mark
    sheets = [np.ones((96,96,4),np.float32) for _ in range(3)]
    for sheet,channel in zip(sheets,colored_texels("cloth","fff2d7",96),strict=True):
        sheet[:,:,:3] = channel
    mat = atlas_surface("Undyed ivory couched twin chevrons",sheets,metal=False)

    def shield_point(x,z):
        px,pz = .202*x, .183*z+.035
        depth = .045-.026*((px/.281)**2+(pz/.281)**2)
        p = center+px*right+pz*up+depth*normal
        return left+.77*(p-left)

    tree = surface_tree(vest)
    def chest_point(x,z):
        return front_hit(tree,-.012+.102*x,1.283+.115*z,.013)

    return [chevrons("Buckler · pale twin chevrons",shield_point,mat,bone="Hand.L"),
            chevrons("Waistcoat · pale twin chevrons",chest_point,mat,cloth=vest)]
