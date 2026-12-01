"""Project the settled cloth onto the game UVs and combine it with the surface weave."""

from math import tau

import bpy
import numpy as np
from mathutils import Matrix, Vector

from mesh import UV_SURFACE, activate, plain
from units_surface import atlas_surface, shared_maps, srgb_channel, texels
from villagers.body import merge
from villagers.cloth_fit import turn_back
from villagers.textiles import make_atlas


SIZE = 1020
CELL = 204
MARGIN = 5
SWATCHES = {
    "hood": ("linen", "cdbb9d", .21),
    "mantle": ("wool", "bfae90", .17),
    "rust": ("wool", "ad6e50", .25),
    "sleeve": ("linen", "b8a78a", .25),
    "apron": ("linen", "bda889", .25),
    "hose": ("wool", "766556", .25),
    "belt": ("leather", "674535", .18),
    "pouch": ("leather", "79543b", .22),
    "boot": ("leather", "5c4436", .25),
    "lining": ("linen", "89755e", .13),
    "wool_binding": ("wool", "955b44", .17),
    "apron_binding": ("linen", "a89272", .16),
    "mantle_binding": ("wool", "9f896b", .11),
    "steppe_cap": ("wool", "c9b697", .13),
    "steppe_fur": ("wool", "9c8971", .16),
    "steppe_coat": ("wool", "947454", .23),
    "steppe_sleeve": ("wool", "a98f6d", .22),
    "steppe_wrap": ("wool", "c8b89d", .14),
    "steppe_binding": ("linen", "9f8260", .15),
    "brass": ("bronze", "b58c57", .02),
}
FACING_SWATCHES = {"rust": "wool_binding", "apron": "apron_binding", "mantle": "mantle_binding"}


def cell(index):
    return index%5*CELL, index//5*CELL


def remap(obj, index, *, local=False):
    left,bottom = cell(index)
    uv = obj.data.uv_layers[UV_SURFACE]
    for loop in uv.data:
        u,v = loop.uv
        if local:
            u,v = u%1,v%1
        loop.uv = ((left+MARGIN+(CELL-2*MARGIN)*u)/SIZE, (bottom+MARGIN+(CELL-2*MARGIN)*v)/SIZE)


def bake_copy(obj, index):
    clone = obj.copy()
    clone.data = obj.data.copy()
    bpy.context.collection.objects.link(clone)
    clone.data.transform(Matrix.Translation((3.6*index,0,0)))
    return clone


def mask_material():
    material = bpy.data.materials.new("Workwear curvature and contact bake")
    material.use_nodes = True
    tree = material.node_tree
    tree.nodes.clear()
    geometry = tree.nodes.new("ShaderNodeNewGeometry")
    contact = tree.nodes.new("ShaderNodeAmbientOcclusion")
    contact.samples = 12
    contact.inputs["Distance"].default_value = .090
    contact.only_local = True
    mask = tree.nodes.new("ShaderNodeCombineColor")
    tree.links.new(geometry.outputs["Pointiness"],mask.inputs["Red"])
    tree.links.new(contact.outputs["AO"],mask.inputs["Green"])
    mask.inputs["Blue"].default_value = 1
    emission = tree.nodes.new("ShaderNodeEmission")
    output = tree.nodes.new("ShaderNodeOutputMaterial")
    tree.links.new(mask.outputs[0],emission.inputs["Color"])
    tree.links.new(emission.outputs[0],output.inputs["Surface"])
    return material


def project(panels):
    copies = [(bake_copy(piece.high,i),bake_copy(piece.game,i))
              for i,piece in enumerate(panels) if piece.high is not None]
    for hi,lo in copies:
        hi.data.materials.clear()
        lo.data.materials.clear()
    high = merge([hi for hi,_ in copies])
    low = merge([lo for _,lo in copies])
    receiver = plain("Workwear bake receiver",(.6,.6,.6))
    low.data.materials.append(receiver)
    node = receiver.node_tree.nodes.new("ShaderNodeTexImage")
    receiver.node_tree.nodes.active = node
    high.data.materials.append(mask_material())
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 4
    scene.render.bake.use_selected_to_active = True
    scene.render.bake.cage_extrusion = .027
    scene.render.bake.max_ray_distance = .088
    result = []
    try:
        for bake_type in ("NORMAL","EMIT"):
            atlas = bpy.data.images.new(f"Workwear {bake_type} bake",SIZE,SIZE,alpha=False,is_data=True)
            node.image = atlas
            activate(high,low)
            status = bpy.ops.object.bake(type=bake_type,normal_space="TANGENT",margin=MARGIN,
                                         uv_layer=UV_SURFACE,use_clear=True)
            if status != {"FINISHED"}:
                raise RuntimeError(f"Workwear {bake_type} bake failed")
            pixels = np.empty((SIZE,SIZE,4),np.float32)
            atlas.pixels.foreach_get(pixels.ravel())
            result.append(pixels)
            bpy.data.images.remove(atlas)
    finally:
        scene.render.bake.use_selected_to_active = False
        bpy.data.objects.remove(high,do_unlink=True)
        bpy.data.objects.remove(low,do_unlink=True)
    return result


def linear_dye(code):
    return np.array([srgb_channel(int(code[k:k+2],16)/255) for k in (0,2,4)],np.float32)


def dress_cell(name, folded, shape):
    family, hex_rgb, dirt = SWATCHES[name]
    if family in ("linen","wool"):
        albedo, weave, orm = shared_maps("cloth_"+family,CELL)
    else:
        albedo, weave, orm = texels(family,CELL)
    uv = np.clip((np.arange(CELL,dtype=np.float32)-MARGIN+.5)/(CELL-2*MARGIN),0,1)
    u,v = np.meshgrid(uv,uv)
    dye = linear_dye(hex_rgb)
    strength = {"linen": .42,"wool":.60,"leather":.46,"bronze":.32}[family]
    if name == "sleeve":
        wool = v > .5
        albedo, weave, orm = (np.where(wool[...,None],source,current)
                              for current,source in zip((albedo,weave,orm),shared_maps("cloth_wool",CELL),strict=True))
        dye = np.where(wool[...,None],linear_dye("ad6e50"),dye)
        strength = np.where(wool,.60,strength)
    thread = albedo @ np.array((.2126,.7152,.0722),np.float32)
    grain = thread - np.median(thread)
    if name == "sleeve":
        grain[wool] = thread[wool] - np.median(thread[wool])
        grain[~wool] = thread[~wool] - np.median(thread[~wool])
    fine = np.clip(grain/max(.012,float(np.percentile(abs(grain),85))),-1.6,1.6)
    variation = .057*np.sin(tau*(2.2*u+.73*v))*np.sin(tau*(1.6*v-.37*u)) + .023*np.sin(tau*(4.6*v+.87*u))
    seam = np.exp(-((np.minimum(u,1-u)-.037)/.008)**2) + np.exp(-((v-.066)/.013)**2)
    if name in ("rust","steppe_coat"):
        # The side seams and the sewn waist are independent of the draped fold bake.
        side = np.minimum(abs(u-.255-.018*v),abs(u-.752+.017*v))
        seam += .74*np.exp(-(side/.009)**2) + .91*np.exp(-((v-.542)/.009)**2)
    elif name == "boot":
        seam += .90*np.exp(-((v-.174)/.011)**2) + .62*np.exp(-((v-.933)/.012)**2)
    elif name == "hood":
        seam += .72*np.exp(-((v-.960)/.012)**2)
    elif name in ("sleeve","mantle"):
        running = .43+.57*np.maximum(0,np.cos(tau*31*u))
        seam += .64*running*np.exp(-((v-.088)/.009)**2)
        if name == "sleeve":
            seam += 1.1*np.exp(-((v-.5)/.014)**2)
    dirty = dirt*(1-v)**3*(.87+.13*np.cos(tau*(u*3.7+.3*v)))
    coverage = shape[...,2] > .1
    curvature = np.where(coverage,np.clip((shape[...,0]-.50)*4,-.31,.36),0)
    contact = np.where(coverage,np.clip(shape[...,1],.44,1),1)
    fold_focus = np.zeros_like(v)
    if name in ("rust","steppe_coat"):
        fold_focus = np.clip((.55-v)*18,0,1)*np.exp(-((v-.39)/.32)**2)
    elif name == "apron":
        fold_focus = np.exp(-((v-.76)/.37)**2)
    elif name == "sleeve":
        fold_focus = np.exp(-((v-.38)/.15)**2)
    elif name in ("hood","steppe_cap","mantle","steppe_wrap"):
        fold_focus = .40+.52*(1-v)**2
    elif name == "steppe_sleeve":
        fold_focus = np.exp(-((v-.43)/.24)**2)
    edge = np.exp(-(np.minimum(np.minimum(u,1-u),v)/.080)**2)
    exposed = np.clip(curvature,0,.35) * (.31+.29*edge)
    faded = dye*.86+dye.mean(axis=-1,keepdims=True)*.14
    grain_strength = .117 if family in ("linen","wool") else .095
    pigment = (dye + exposed[...,None]*(faded-dye))*(1+variation+grain_strength*fine-.14*seam-dirty+exposed)[...,None]
    pigment *= (.91+.09*contact+.09*np.minimum(curvature,0))[...,None]
    # The VAT material keeps the baked cavity as well as the broad geometric folds.
    cavity = .29*np.minimum(curvature,0)+.31*(contact-1)
    slope = np.where(coverage,.33*(2*folded[...,0]-1)-.21*(2*folded[...,1]-1),0)
    fold_light = np.clip(1+fold_focus*(cavity+slope),.72,1.14)
    pigment *= fold_light[...,None]
    if name == "boot":
        pigment *= np.where(v[...,None]<.16,.64,1)
    if name in FACING_SWATCHES.values():
        fibers = np.sin(tau*(57*u+.20*np.sin(tau*7*v)))
        lint = (.5+.5*fibers)*(.5+.5*np.sin(tau*(11*u+3*v)))
        pigment *= (.93+.14*lint+.065*fine)[...,None]
        strength *= 1.28

    normal = np.where(coverage[...,None],folded[...,:3]*2-1,(0,0,1)).astype(np.float32)
    normal[...,:2] *= (1+1.25*fold_focus)[...,None]
    woven = weave*2-1
    detail = np.stack((woven[...,0]*strength,woven[...,1]*strength,np.ones_like(u)),axis=-1)
    detail /= np.linalg.norm(detail,axis=-1,keepdims=True)
    normal /= np.maximum(.001,np.linalg.norm(normal,axis=-1,keepdims=True))
    t = normal + np.array((0,0,1),np.float32)
    detail *= (-1,-1,1)
    combined = t*(np.sum(t*detail,axis=-1,keepdims=True)/np.maximum(t[...,2:3],.001))-detail
    combined /= np.maximum(.001,np.linalg.norm(combined,axis=-1,keepdims=True))

    roughness = np.ones((CELL,CELL,3),np.float32)
    roughness[...,0] = np.clip(.76+.24*contact + fold_focus*.24*(contact-1),0,1)
    roughness[...,1] = np.clip(.21+.74*orm[...,1]+.064*dirty+.032*seam-exposed*.16,.37,.96)
    roughness[...,2] = .55 if family=="bronze" else 0
    return pigment.clip(0,1), (combined+1)/2, roughness


def pack_workwear(panels):
    for index,piece in enumerate(panels):
        remap(piece.game,index,local=piece.high is None and piece.surface=="brass")
    folded, shape = project(panels)
    maps = [np.ones((SIZE,SIZE,4),np.float32) for _ in range(3)]
    facings = ("lining", *FACING_SWATCHES.values())
    facing_regions = {name: len(panels)+i for i,name in enumerate(facings)}
    names = [piece.surface for piece in panels]+list(facings)
    for index,name in enumerate(names):
        x,y = cell(index)
        region = np.s_[y:y+CELL,x:x+CELL]
        swatch = dress_cell(name,folded[region],shape[region])
        for atlas,pixels in zip(maps,swatch,strict=True):
            atlas[region][...,:3] = pixels
    material = atlas_surface("Aegis Workwear_equipment",maps,metal=True)
    team,_ = make_atlas("Aegis dyed hem",("team",),team=True)
    for index,piece in enumerate(panels):
        obj = piece.game
        obj.data.materials.clear()
        obj.data.materials.append(material)
        obj.data.materials.append(material)
        turn_back(obj,piece.facing)
        facing = FACING_SWATCHES.get(piece.surface,"lining")
        assign_faces(obj,index,facing_regions[facing],team if piece.hem_team else None)
        if piece.high is not None:
            bpy.data.objects.remove(piece.high,do_unlink=True)
    return material


def assign_faces(obj, index, lining, team):
    uv = obj.data.uv_layers[UV_SURFACE]
    left,bottom = cell(lining)
    _,hem = cell(index)
    if team:
        obj.data.materials.append(team)
    for face in obj.data.polygons:
        face.use_smooth = True
        if face.material_index == 1:
            normal = face.normal
            tangent = normal.cross(Vector((0,0,1)))
            if tangent.length < .1:
                tangent = normal.cross(Vector((0,1,0)))
            tangent.normalize()
            along = normal.cross(tangent)
            for loop in face.loop_indices:
                where = obj.data.vertices[obj.data.loops[loop].vertex_index].co
                u = .50+.45*np.sin(15*where.dot(tangent))
                v = .50+.45*np.sin(25*where.dot(along))
                uv.data[loop].uv = ((left+MARGIN+(CELL-2*MARGIN)*u)/SIZE,
                                    (bottom+MARGIN+(CELL-2*MARGIN)*v)/SIZE)
            face.material_index = 0
        elif team and max(SIZE*uv.data[i].uv.y for i in face.loop_indices) <= hem+MARGIN+.1253*(CELL-2*MARGIN):
            face.material_index = 2
            # The neutral woven preview uses the full local swatch. The engine replaces only this slot.
            x,_ = cell(index)
            for i in face.loop_indices:
                u,v = uv.data[i].uv
                uv.data[i].uv = (.06+.88*(u*SIZE-x-MARGIN)/(CELL-2*MARGIN),
                                 .06+.88*(v*SIZE-hem-MARGIN)/(.125*(CELL-2*MARGIN)))
    obj.data.materials.pop(index=1)
