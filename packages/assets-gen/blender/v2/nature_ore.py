"""Cut and coat a deposit in its own 3-D frame before the normal GLB export.

The visible seams run over the rim and down the sides of every shard.
Bake all channels into one primitive; mineral content is a surface property,
not a spray of isolated geometry or a separate draw per metal.
"""

import bpy
import numpy as np

from mesh import UV_SURFACE, activate, mesh, plain
from foliage import image_texture
from material_library import channels


def dressed_mesh(name, blocks, carve):
    surface = plain(name, (1., 1., 1.))
    surface.use_backface_culling = True
    obj = mesh(name, blocks.points, blocks.faces, surface, smooth=True, auto_uv=False)
    activate(obj)
    if carve is not None:
        carve(obj.data)
    # Let the normal roll across weathered shoulders, but keep a crisp
    # edge at the recessed lips of the bedding.
    tri = obj.modifiers.new("Split bent courses along their short diagonals", "TRIANGULATE")
    tri.quad_method = 'SHORTEST_DIAGONAL'
    bpy.ops.object.modifier_apply(modifier=tri.name)
    data = obj.data
    data.set_sharp_from_angle(angle=.646)
    polish = obj.modifiers.new("Retain broad cleavage planes", "WEIGHTED_NORMAL")
    polish.mode = 'FACE_AREA_WITH_ANGLE'
    polish.keep_sharp = True
    polish.weight = 53
    bpy.ops.object.modifier_apply(modifier=polish.name)
    data = obj.data
    data.uv_layers.new(name=UV_SURFACE)
    try:
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.uv.smart_project(angle_limit=.974, island_margin=.0041, area_weight=.21)
    finally:
        bpy.ops.object.mode_set(mode='OBJECT')
    return obj


def edge_wear(data, co):
    """Barycentric edge widths in rock units. Hide the triangulation:
    the signed fold of the two incident faces vanishes on a flat shelf.
    """
    ids = np.array([face.vertices[:] for face in data.polygons])
    corners = co[ids]
    edges = np.array([loop.edge_index for loop in data.loops]).reshape(-1, 3)
    normals = np.array([face.normal[:] for face in data.polygons])
    adjacent = np.zeros((len(data.edges), 3))
    np.add.at(adjacent, edges, normals[:, None, :])
    other = adjacent[edges] - normals[:, None, :]
    sides = np.roll(corners, -1, axis=1) - corners
    rise = np.linalg.norm(np.cross(sides[:, 0], sides[:, 1]), axis=1)
    height = rise[:, None] / np.maximum(1e-8, np.linalg.norm(sides, axis=2))
    sign = np.sign(np.sum(sides*np.cross(normals[:, None, :], other), axis=2))
    crease = clamp(1.36*np.linalg.norm(normals[:, None, :] - other, axis=2) - .442)
    return height, sign*crease


def fragments(data, size):
    """UV-centre coverage in the rock frame, before the export's rigid pivot."""
    xy = data.uv_layers[UV_SURFACE].data
    co = np.array([tuple(v.co) for v in data.vertices], dtype=np.float32)
    heights, folds = edge_wear(data, co)
    abrasion = np.zeros((size, size), dtype=np.float32)
    samples = np.zeros((size, size, 3), dtype=np.float32)
    valid = np.zeros((size, size), dtype=bool)
    for face in data.polygons:
        uv = np.array([xy[i].uv[:] for i in face.loop_indices])*size - .5
        a, b, c = uv
        u, v = b-a, c-a
        det = u[0]*v[1]-v[0]*u[1]
        if abs(det) < 1e-9:
            continue
        x0, y0 = np.maximum(0, np.ceil(uv.min(axis=0)).astype(int))
        x1, y1 = np.minimum(size, 1+np.floor(uv.max(axis=0)).astype(int))
        if x0 >= x1 or y0 >= y1:
            continue
        x = np.arange(x0, x1)[None, :] - a[0]
        y = np.arange(y0, y1)[:, None] - a[1]
        s = (x*v[1]-y*v[0])/det
        t = (y*u[0]-x*u[1])/det
        j, i = np.nonzero((s >= 0.) & (t >= 0.) & (s+t <= 1.))
        if not len(i):
            continue
        p, q, r = co[face.vertices[:], :]
        f, g = s[j, i], t[j, i]
        samples[y0+j, x0+i] = p + f[:, None]*(q-p) + g[:, None]*(r-p)
        valid[y0+j, x0+i] = True
        if np.any(folds[face.index]):
            distances = np.column_stack((g, 1.-f-g, f))*heights[face.index]
            lip = clamp(1. - distances/.017) * folds[face.index]
            abrasion[y0+j, x0+i] = lip.max(axis=1) + lip.min(axis=1)
    return valid, samples[valid].T, np.clip(abrasion[valid], -1., 1.)


def fill_edges(image, valid, count):
    """Extend real mineral colours into the mip gutters, never black."""
    seen = valid.copy()
    for _ in range(count):
        more = seen.copy()
        for axis in (0, 1):
            for d in (-1, 1):
                add = np.roll(seen, d, axis) & ~more
                j, i = np.nonzero(add)
                image[add] = image[(j - (axis == 0)*d) % len(seen), (i - (axis == 1)*d) % len(seen)]
                more |= add
        seen = more


def install_material(surface, pixels, size, valid, abrasion):
    rgb, roughness, metallic, relief = pixels
    # Freshly chipped ridges expose lighter stone; dirt collects beneath
    # the lip. Leave the metallic response to the vein itself.
    wear = abrasion * (1. - metallic) * np.clip(.94 - .68*relief, .58, 1.3)
    rgb *= (1. + .26*wear)[:, None]
    roughness = roughness - .062*wear
    relief += .119*wear
    # Extend packed channels before filtering the relief. Preserve the weld
    # across UV cuts, while not taking derivatives across empty black texels.
    atlas = np.empty((size, size, 6), dtype=np.float32)
    atlas[:] = (.4, .4, .38, .8, 0., 0.)
    atlas[valid] = np.column_stack((rgb, roughness, metallic, relief))
    fill_edges(atlas, valid, 2)
    h = atlas[:, :, 5]
    slopes = np.stack([np.roll(h, 1, axis) - np.roll(h, -1, axis) for axis in (1, 0)], -1)
    axes = np.dstack((np.clip(1.294*slopes, -.83, .83), np.ones_like(h)))
    axes /= np.linalg.norm(axes, axis=-1, keepdims=True)
    maps = np.dstack((atlas[:, :, :5], .5*axes + .5))
    fill_edges(maps, valid, 7)
    tree = surface.node_tree
    inputs = tree.nodes.get("Principled BSDF").inputs

    def sample(label, values, color=False):
        node = tree.nodes.new("ShaderNodeTexImage")
        rgba = np.ones((size, size, 4), np.float32)
        rgba[:, :, :3] = np.clip(values, 0., 1.)
        node.image = image_texture(surface.name + label, rgba, color=color)
        return node.outputs["Color"]

    tree.links.new(sample(" strata", maps[:, :, :3], True), inputs["Base Color"])
    orm = np.dstack((np.ones_like(h), maps[:, :, 3:5]))
    _, g, b = channels(tree, sample(" polish", orm))
    tree.links.new(g, inputs["Roughness"])
    tree.links.new(b, inputs["Metallic"])
    bump = tree.nodes.new("ShaderNodeNormalMap")
    tree.links.new(sample(" cleavage", maps[:, :, 5:]), bump.inputs["Color"])
    tree.links.new(bump.outputs["Normal"], inputs["Normal"])


def outcrop(name, blocks, field, size, carve=None):
    obj = dressed_mesh(name, blocks, carve)
    valid, points, abrasion = fragments(obj.data, size)
    install_material(obj.data.materials[0], field(*points), size, valid, abrasion)
    return obj


def mix(a, b, t):
    t = np.clip(t, 0., 1.)[:, None]
    return (1.-t)*a + t*b


def clamp(v):
    return np.clip(v, 0., 1.)


class Strata:
    """Coordinate-space grading shared by carbonate beds and vein hosts."""

    def __init__(self, x, y, z, seed):
        self.grid = np.random.default_rng(seed).uniform(-1., 1., (256, 256)).astype(np.float32)
        self.s = .886*x + .425*y + .123*z
        self.v = .743*y - .417*x - .664*z
        self.h = .176*x - .209*y + .973*z
        self.cloud = self.field(4, 5) + .43*self.field(9, 8)
        self.grain = self.field(26, 18) + .48*self.field(51, 57)
        self.dust = self.field(137, 112)
        self.freckle = self.field(218, 246)
        self.warp = self.h + .043*self.field(3, 6) + .014*self.field(12, 19) + .006*self.grain

    def noise(self, x, y):
        i, j = np.floor(x).astype('i'), np.floor(y).astype('i')
        f, g = x-i, y-j
        f, g = f*f*(3.-2.*f), g*g*(3.-2.*g)
        i, j = i & 255, j & 255
        k, l = (i+1) & 255, (j+1) & 255
        low = self.grid[j, i]*(1.-f)+self.grid[j, k]*f
        high = self.grid[l, i]*(1.-f)+self.grid[l, k]*f
        return low*(1.-g)+high*g

    def field(self, width, height):
        return .74*self.noise(self.s*width, self.v*height) + .63*self.noise(self.v*width+73, self.h*height-19)

    def seam(self, coordinate, spacing, width):
        distance = abs(np.sin(coordinate*np.pi/spacing))*spacing/np.pi
        return np.exp(-np.square(distance/width))
