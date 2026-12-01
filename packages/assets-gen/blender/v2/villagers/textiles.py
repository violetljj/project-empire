"""Continuous fabric UVs and baked weave, stitching, abrasion and tool surfaces."""
from math import atan2, tau

import numpy as np

from finish import attach_geometry_ao, bake_scene_geometry
from heraldry import TEAM_MATERIAL
from mesh import UV_SURFACE
from units_surface import atlas_surface, colored_texels, shared_maps, srgb_channel


SWATCH = {
    "tunic": ("c88a64", "wool"), "steppe_tunic": ("b59165", "wool"),
    "linen": ("c5b393", "linen"), "linen_edge": ("d1bf9f", "edge"),
    "hood": ("e2d3b7", "linen"), "hood_lining": ("8e7b60", "linen"),
    "felt": ("d7c9ae", "wool"), "apron": ("bba887", "linen"),
    "lining": ("76604b", "wool"), "steppe_binding": ("744a38", "edge"),
    "smoke": ("625647", "wool"), "boot": ("4e3b31", "leather"),
    "boot_edge": ("635043", "leather"), "sole": ("382b23", "leather"),
    "hide": ("775239", "leather"), "belt": ("503b30", "leather"), "fitting": ("b28a52", "brass"),
    "steel": ("9ca3a5", "iron"), "edge": ("f5f3e9", "iron"), "ash": ("a07a4d", "wood"),
    "helmet": ("b6b9b4", "iron"), "mail": ("96938b", "mail"),
    "gambeson": ("9b8062", "wool"), "hose": ("716052", "wool"),
    "team": ("e2e2e2", "wool"),
}


def maps(tag, size):
    color, profile = SWATCH[tag]
    if profile == "mail":
        alpha = np.ones((size,size,1), dtype=np.float32)
        albedo, normal, orm = colored_texels(profile,color,size)
        orm[...,2] *= .56
        return tuple(np.concatenate((sheet,alpha),axis=-1) for sheet in (albedo,normal,orm))
    rgb = np.array([srgb_channel(int(color[i:i + 2], 16) / 255) for i in (0, 2, 4)], dtype=np.float32)
    uv = (np.arange(size, dtype=np.float32) + .5) / size
    u, v = np.meshgrid(uv, uv)
    fibres = 43 if profile == "linen" else 31
    thread_x = np.sin(tau * (fibres*u + .21*np.sin(tau*2.6*v)))
    thread_y = np.sin(tau * (46*v + .16*np.sin(tau*3.1*u)))
    variation = np.sin(tau*(3.3*u + 1.2*v)) * np.sin(tau*(2.9*v - .71*u))
    crease = (.5 + .5*np.cos(tau*(7*u + .31*v)))**5
    weather = (.5 + .5*variation) * (1 - v)**2
    seam = np.exp(-((v - .053) / .010)**2)
    stitch = seam * (np.cos(tau*45*u) > .22)
    substance = np.full_like(u, .73)
    metallic = np.zeros_like(u)
    sheet_normal = None
    if profile in ("linen", "wool", "edge"):
        woven, sheet_normal, _ = shared_maps("cloth_wool", size)
        luma = woven @ np.array((.2126, .7152, .0722), dtype=np.float32)
        fibres = np.clip((luma - np.median(luma)) / max(.027,np.percentile(np.abs(luma-np.median(luma)), 80)), -2, 2)
        tight_weave = thread_x*thread_y
        relief = .006*tight_weave + .029*crease - .022*seam + .014*stitch + .012*fibres
        pigment = .88 + .08*variation + .016*tight_weave + .092*crease + .12*weather + .084*fibres
        pigment = pigment - .14*seam + .24*stitch
        substance = .84 + .052*variation + .049*crease
        if profile == "edge" or tag == "team":
            wear_line = np.exp(-((v - .07 - .014*np.sin(u*tau*11))/.048)**2)
            pigment += wear_line*(.13+.06*thread_x)
            substance += .047*wear_line
    elif profile == "leather":
        pores = np.sin(tau*(39*u + 14*v)) * np.sin(tau*(27*v - 9*u))
        rubbed = (.5+.5*np.cos(tau*(v+.16*np.sin(tau*u))))**4
        relief = .013*pores + .020*crease - .016*seam
        pigment = .72 + .11*pores + .23*rubbed + .14*weather + .22*stitch
        substance = .70 - .21*rubbed + .048*variation
    elif profile == "wood":
        grain = np.sin(tau*(27*u + .45*np.sin(tau*(3*v + u))))
        relief = .018*grain
        pigment = .85 + .22*grain + .07*variation
        substance = .78 + .08*variation
    else:
        grain = np.sin(tau*(43*u - 4.6*v)) * np.sin(tau*(7*v + 3*u))
        polish = .43 + .26*crease + .17*variation
        relief = .009*grain
        pigment = .78 + .20*crease + .09*grain
        substance = .7 - .28*polish
        metallic.fill(.82 if profile == "iron" else .65)
        if tag == "edge":
            pigment = .98 + .036*grain
            substance = .40 + .037*variation
            metallic.fill(.48)
        elif tag == "helmet":
            substance = .45 + .040*variation
            metallic.fill(.51)
    if tag == "team":
        pigment = .65 + .38*pigment
    rgba = np.ones((size, size, 4), dtype=np.float32)
    albedo, normal, orm = rgba.copy(), rgba.copy(), rgba.copy()
    albedo[..., :3] = np.clip((.81 + .24*pigment[..., None])*rgb if profile == "brass" else pigment[..., None]*rgb, 0, 1)
    dy, dx = np.gradient(relief)
    normals = np.stack((-dx*7.0, -dy*7.0, np.ones_like(dx)), axis=-1)
    normal[..., :3] = (normals / np.linalg.norm(normals, axis=-1, keepdims=True) + 1)/2
    if sheet_normal is not None:
        normal[..., :2] = .62*normal[..., :2] + .38*sheet_normal[..., :2]
    orm[..., 0] = np.clip(.91 - .08*crease - .08*seam, 0, 1)
    orm[..., 1] = substance.clip(.37, .97)
    orm[..., 2] = metallic
    return albedo, normal, orm


def procedural_uv(vertices, kind, tag):
    uv = []
    for x, y, z in vertices:
        if kind == "apron":
            u, v = x/.38 + .5, (z-.42)/.64
        elif kind == "skirt":
            u, v = atan2(x, -(y-.018))/tau + .5, (z-.40)/.70
        elif kind == "sleeve" and abs(x) > .21 and z > .85:
            u, v = y/.26 + .5, (z-.95)/.57
        elif abs(x) > .04 and tag in ("boot", "boot_edge", "sole", "smoke"):
            u, v = atan2(x - (.178 if x>0 else -.178), -(y-.045))/tau + .5, z/(.32 if tag != "smoke" else .98)
        else:
            u, v = x/.67 + .5, (z - .34)/1.04
        uv.append((u, v))
    if max(p[0] for p in uv) - min(p[0] for p in uv) > .72:
        uv = [(u+1 if u<.5 else u, v) for u,v in uv]
    return tuple((max(.003, min(.997,u)), max(.003, min(.997,v))) for u,v in uv)


def assign_atlas(obj, labels, charts, coordinates, cells, chart_vertices=None):
    data = obj.data
    uv = data.uv_layers.new(name=UV_SURFACE)
    for face, label in zip(data.polygons, labels, strict=True):
        chart = charts[face.index] if charts else None
        if chart is None:
            points = [chart_vertices[i] for i in face.vertices]
            chart = procedural_uv(points, coordinates, label)
        x, y, scale = cells[label]
        for loop, (u, v) in zip(face.loop_indices, chart, strict=True):
            uv.data[loop].uv = (x + u*scale, y + v*scale)
        face.use_smooth = True


def make_atlas(name, tags, *, team=False):
    tags = sorted(set(tags))
    column = int(np.ceil(np.sqrt(len(tags))))
    cell, margin = 192, 4
    n = column * cell
    sheets = [np.ones((n, n, 4), dtype=np.float32) for _ in range(3)]
    cells = {}
    for i, tag in enumerate(tags):
        left, bottom = i%column*cell, i//column*cell
        for sheet, texels in zip(sheets,maps(tag,cell-2*margin),strict=True):
            sheet[bottom:bottom+cell,left:left+cell] = np.pad(texels, ((margin,margin),(margin,margin),(0,0)), mode="edge")
        cells[tag] = ((left+margin+.5)/n, (bottom+margin+.5)/n, (cell-2*margin-1)/n)
    return atlas_surface(TEAM_MATERIAL if team else name+"_equipment", sheets, metal=not team), cells


def bake_joined(obj, material, filename):
    obj.data.materials.append(material)
    bake_scene_geometry(obj, filename)
    attach_geometry_ao(obj, filename)
