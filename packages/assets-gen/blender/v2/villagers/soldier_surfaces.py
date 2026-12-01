"""Bake drape, worn fibres and bound edges for the soldier garments."""

from math import tau

import bmesh
import bpy
import numpy as np

from heraldry import TEAM_MATERIAL
from mesh import UV_SURFACE, activate
from units_surface import atlas_surface, colored_texels
from villagers.body import GAME_SCALE
from villagers.workwear_maps import CELL, MARGIN, SIZE, assign_faces, cell, project, remap


SURFACES = {
    "quilt": ("quilt","b8a07a","linseed"),
    "mail": ("armour","858983","forge"),
    "surcoat": ("cloth","cec0a6","trim"),
    "trousers": ("cloth","766451","linseed"),
    "deel": ("quilt","a8997b","felt_edge"),
    "deel_binding": ("cloth","cec0a6","felt_edge"),
    "belt": ("leather","654634","belt"),
    "linseed": ("cloth","9b805d",None),
    "forge": ("armour","575954",None),
    "trim": ("cloth","b09a71",None),
    "felt_edge": ("quilt","bba583",None),
}


def sheets(kind, relief, shape):
    profile, dye, _ = SURFACES[kind]
    pigment, weave, orm = colored_texels(profile,dye,CELL)
    coords = np.clip((np.arange(CELL,dtype=np.float32)-MARGIN+.5)/(CELL-2*MARGIN),0,1)
    u,v = np.meshgrid(coords,coords)
    seen = shape[...,2]>.1
    contact = np.where(seen,np.clip(shape[...,1],.42,1),1)
    curvature = np.where(seen,np.clip((shape[...,0]-.50)*5,-.32,.31),0)
    fray = np.exp(-(v/.065)**2)
    lower = (1-v)**3
    fibre = np.sin(tau*(6.3*u+1.8*v))*np.sin(tau*(3.7*v-.55*u))
    line = np.exp(-((v-.070)/.009)**2)
    stitch = line*(np.cos(tau*56*u)>.43)
    variation = .067*fibre + .061*fray - .14*lower - .09*line + .11*stitch
    variation += .29*curvature + .27*(contact-1)
    if kind=="mail":
        variation *= .56
    if kind in ("trim","linseed","felt_edge"):
        variation += .055*np.cos(tau*(51*u+.29*np.sin(tau*2.6*v)))*np.sin(tau*13*v)
    if kind=="deel_binding":
        woven = np.sin(tau*(3*u+12*v))
        variation += .056*woven + .038*fray

    normal = np.where(seen[...,None],relief[...,:3]*2-1,(0,0,1)).astype(np.float32)
    normal[...,:2] *= 1.18 if kind=="mail" else 1.50
    normal[...,:2] += (weave[...,:2]*2-1) * (.20 if kind=="mail" else .59)
    if kind=="mail":
        # Staggered rings alternate their lean. The iron scan supplies the smaller wear marks.
        column,row = 21*u,13*v
        first = ring_relief(column,row,.36)
        linked = ring_relief(column+.50,row+.50,-.36)
        wire = np.maximum(first,linked)
        dy,dx = np.gradient(wire)
        normal[...,0] -= .92*dx
        normal[...,1] -= .92*dy
        variation += .52*wire-.37
        orm[...,1] = .66-.16*wire
        orm[...,2] = .54+.30*wire
    elif kind=="quilt":
        # Padded tubes between compressed stitch channels. Their coarse shape is in the drape bake.
        phase = tau*(14*u+.18*np.sin(tau*.65*v))
        valley = (.5+.5*np.cos(phase))**10
        seam_thread = valley*(np.cos(tau*72*v)>.35)
        variation += .10*np.sin(phase)-.21*valley+.14*seam_thread
        normal[...,0] += .31*np.sin(phase)
        normal[...,1] += .064*np.sin(tau*72*v)*valley
    normal /= np.maximum(.001,np.linalg.norm(normal,axis=-1,keepdims=True))
    pigment = np.clip(pigment*(1+variation[...,None]),0,1)
    orm[...,0] *= (.76+.24*contact)
    orm[...,1] = np.clip(orm[...,1]+.076*lower-.042*curvature,.38,.97)
    return pigment, .5+.5*normal, orm


def ring_relief(x, y, lean):
    x,y = x%1-.5,y%1-.5
    distance = np.hypot(2.53*(x+lean*y),2.14*y)
    return np.exp(-((distance-.72)/.182)**2)


def turn_garment_edge(obj, thickness):
    # A seam can fold back on itself at a shoulder. Clamp the lining to local edge lengths.
    activate(obj)
    lining = obj.modifiers.new("Turned garment edge", "SOLIDIFY")
    lining.thickness = thickness / GAME_SCALE
    lining.offset = -1
    lining.thickness_clamp = .85
    lining.use_rim_only = True
    lining.material_offset_rim = 1
    bpy.ops.object.modifier_apply(modifier=lining.name)

    edit = bmesh.new()
    edit.from_mesh(obj.data)
    weight = edit.edges.layers.float.new("bevel_weight_edge")
    for edge in edit.edges:
        if {face.material_index for face in edge.link_faces} == {0, 1}:
            edge[weight] = 1
    edit.to_mesh(obj.data)
    edit.free()
    edge = obj.modifiers.new("Rounded seam", "BEVEL")
    edge.width = .0011 / GAME_SCALE
    edge.segments = 1
    edge.limit_method = "WEIGHT"
    edge.material = 1
    bpy.ops.object.modifier_apply(modifier=edge.name)


def pack_soldier_cloth(groups):
    panels = [piece for _,pieces in groups for piece in pieces]
    for i,piece in enumerate(panels):
        remap(piece.game,i)
    normal, shape = project(panels)
    edges = ("linseed","forge","trim","felt_edge","belt")
    names = [piece.surface for piece in panels]+list(edges)
    border_cells = {name: len(panels)+i for i,name in enumerate(edges)}
    atlas = [np.ones((SIZE,SIZE,4),np.float32) for _ in range(3)]
    for i,name in enumerate(names):
        x,y = cell(i)
        region = np.s_[y:y+CELL,x:x+CELL]
        for texture,value in zip(atlas,sheets(name,normal[region],shape[region]),strict=True):
            texture[region][...,:3] = value
    base = atlas_surface("Soldier fitted cloth and iron",atlas,metal=True)
    team = base.copy()
    team.name = TEAM_MATERIAL
    # Keep the studio leather and iron neutral. Only the outer coat and the narrow binding take a seat colour.
    team_shader = team.node_tree.nodes["Principled BSDF"]
    for link in tuple(team_shader.inputs["Metallic"].links):
        team.node_tree.links.remove(link)
    team_shader.inputs["Metallic"].default_value = 0
    for i,piece in enumerate(panels):
        obj = piece.game
        obj.data.materials.append(base)
        obj.data.materials.append(base)
        turn_garment_edge(obj,piece.facing)
        border = SURFACES[piece.surface][2]
        assign_faces(obj,i,border_cells[border],None)
        if piece.surface in ("surcoat","deel_binding"):
            team_faces(obj,i,team)
        if piece.high is not None:
            bpy.data.objects.remove(piece.high,do_unlink=True)
    return team


def team_faces(obj, index, team):
    left,bottom = cell(index)
    uv = obj.data.uv_layers[UV_SURFACE].data
    slot = len(obj.data.materials)
    obj.data.materials.append(team)
    for face in obj.data.polygons:
        point = sum((uv[i].uv for i in face.loop_indices), uv[face.loop_indices[0]].uv*0)/face.loop_total
        x,y = point*SIZE
        if left<x<left+CELL and bottom<y<bottom+CELL:
            face.material_index = slot
