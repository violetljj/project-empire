"""Bake drape, worn fibres and bound edges for the soldier garments."""

from math import tau

import bmesh
import bpy
import numpy as np

from heraldry import TEAM_MATERIAL
from mesh import UV_SURFACE, activate
from pbr_craft import smooth_field
from units_surface import atlas_surface, colored_texels, shared_maps
from villagers.body import GAME_SCALE
from villagers.workwear_maps import CELL, MARGIN, SIZE, assign_faces, cell, linear_dye, project, remap


SURFACES = {
    "quilt": ("linen","b8a07a","linseed"),
    "mail": ("armour","858983","forge"),
    "surcoat": ("wool","cec0a6","trim"),
    "trousers": ("wool","766451","linseed"),
    "deel": ("wool","a8997b","felt_edge"),
    "deel_binding": ("linen","cec0a6","felt_edge"),
    "belt": ("leather","654634","belt"),
    "linseed": ("linen","9b805d",None),
    "forge": ("armour","575954",None),
    "trim": ("wool","b09a71",None),
    "felt_edge": ("felt","bba583",None),
}


def cloth_texels(profile, dye):
    albedo, weave, shared_orm = shared_maps("cloth_"+profile,CELL)
    value = albedo @ np.array((.2126,.7152,.0722),np.float32)
    field = smooth_field(smooth_field(value,2),6)
    fibres = value-field
    fibres /= max(.009,float(np.percentile(abs(fibres),85)))
    fibres = np.clip(fibres,-1.7,1.7)
    dye_variation = np.clip((field-np.median(field))*.72,-.05,.05)
    pigment = linear_dye(dye)*(1+.084*fibres+dye_variation)[...,None]
    orm = shared_orm.copy()
    orm[...,1] = np.clip(orm[...,1]+.054*fibres,.76,.98)
    orm[...,2] = 0
    return pigment, weave, orm, fibres

def cloth_seams(kind, u, v, sleeve):
    hem = .068+.009*np.sin(tau*(3*u+.10))+.004*np.sin(tau*7*u)
    hem_seam = np.exp(-((v-hem)/.011)**2)
    collar = np.exp(-((v-.945)/.010)**2)
    cut = np.minimum(u,1-u)
    if kind in ("surcoat","deel","quilt") and not sleeve:
        cut = np.minimum(abs(u-.251-.010*v),abs(u-.749+.010*v))
    side = np.exp(-((cut-.026)/.010)**2)
    stitch = hem_seam*np.maximum(0,np.cos(tau*48*u))
    seam = .12*hem_seam+.078*collar+.069*side
    bright_edge = .039*np.exp(-((v-hem+.018)/.011)**2)+.070*stitch
    return np.exp(-(v/.047)**2), bright_edge-seam


def folded_shading(kind, u, v, sleeve, drape, contact, curvature):
    # The base colour carries the large folds on VAT meshes without texture normals.
    slope = smooth_field(smooth_field(.49*drape[...,0]-.34*drape[...,1],1),3)
    cavity = .57*np.minimum(curvature,0)+.57*(contact-1)
    variation = np.clip(slope+cavity,-.36,.24)
    if sleeve:
        # Compression creases follow the modelled bends on the donor's elbow.
        bend = np.sin(tau*u)
        upper = v-.481-.030*bend
        lower = v-.362+.041*bend
        variation -= .097*np.exp(-(upper/.034)**2)+.072*np.exp(-(lower/.034)**2)
        variation += .059*np.exp(-((upper+.040)/.029)**2)+.038*np.exp(-((lower+.047)/.032)**2)
    elif kind in ("surcoat","deel"):
        # Six skirt pleats open up from the belt. Keep their valleys readable at RTS zoom.
        skirt = np.clip((.451-v)/.451,0,1)
        gather = np.clip(skirt/.22,0,1)*(1-.51*skirt)
        phase = tau*6*u+.55-skirt*np.sin(tau*u)
        trough = (.5-.5*np.cos(phase))**4
        variation += gather*(.16*np.sin(phase)-.094*trough)
    return variation


def sheets(kind, relief, shape, *, sleeve=False):
    profile, dye, _ = SURFACES[kind]
    cloth = profile in ("linen","wool","felt")
    if cloth:
        pigment, weave, orm, fibres = cloth_texels(profile,dye)
    else:
        pigment, weave, orm = colored_texels(profile,dye,CELL)
    coords = np.clip((np.arange(CELL,dtype=np.float32)-MARGIN+.5)/(CELL-2*MARGIN),0,1)
    u,v = np.meshgrid(coords,coords)
    seen = shape[...,2]>.1
    contact = np.where(seen,np.clip(shape[...,1],.42,1),1)
    curvature = np.where(seen,np.clip((shape[...,0]-.50)*5,-.32,.31),0)
    drape = np.where(seen[...,None],relief[...,:3]*2-1,(0,0,1)).astype(np.float32)
    normal = drape.copy()
    normal[...,:2] *= 1.46 if cloth else 1.18
    normal[...,:2] += (weave[...,:2]*2-1) * (.51 if cloth else .20)
    dust = (1-v)**3
    variation = .16*curvature+.18*(contact-1)
    if cloth:
        edge, seam = cloth_seams(kind,u,v,sleeve)
        mottling = np.sin(tau*(1.9*u+.65*v))*np.sin(tau*(1.35*v-.53*u))
        grime = .23*dust*(.89+.11*np.cos(tau*(3*u-.51*v)))
        folds = folded_shading(kind,u,v,sleeve,drape,contact,curvature)
        variation = np.where(seen,folds,0)
        variation += .075*mottling+seam-grime+edge*(.10+.051*fibres)
        if kind in ("linseed","trim","felt_edge","deel_binding"):
            braid = np.sin(tau*(4*u+11*v))
            variation += .039*braid
    elif kind=="belt":
        edge = np.minimum(v,1-v)
        variation += .14*np.exp(-(edge/.074)**2)-.095*np.exp(-((edge-.135)/.025)**2)
    elif kind=="mail":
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

    if kind=="quilt":
        # Longitudinal quilting follows the measured relief on the gambeson body.
        phase = tau*(9 if sleeve else 14)*u+.17*np.sin(tau*(1-v))
        loft = np.cos(phase)
        valley = (.5-.5*loft)**9
        seam_thread = valley*np.maximum(0,np.cos(tau*63*v))
        variation += .14*loft-.15*valley+.10*seam_thread
        normal[...,0] += .29*np.sin(phase)
        normal[...,1] += .054*np.sin(tau*63*v)*valley

    normal /= np.maximum(.001,np.linalg.norm(normal,axis=-1,keepdims=True))
    pigment = np.clip(pigment*np.clip(1+variation[...,None],.47,1.35),0,1)
    orm[...,0] *= .69+.31*contact
    orm[...,1] = np.clip(orm[...,1]+.066*dust-.042*curvature,.38,.98)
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
        sleeve = i<len(panels) and "sleeve" in panels[i].game.name
        for texture,value in zip(atlas,sheets(name,normal[region],shape[region],sleeve=sleeve),strict=True):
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
