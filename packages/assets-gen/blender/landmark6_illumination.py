"""Inlaid panels and miniature glazing cut from the approved architectural painting."""

from pathlib import Path

import bpy
from mathutils import Vector
import numpy as np

from common_utils import make_pbr_material


# Four corners in the painting's right-hand column, starting at top left.
# Only the flat pigment is sampled. Window splays, mullions, cornices, roofs,
# instruments, bookshelves and arcade openings have their own geometry.
SOURCE_X = 1312
MOTIFS = {
    "rose": ((131, 608), (229, 608), (229, 698), (131, 698)),
    "glazed": ((33, 227), (101, 227), (101, 309), (33, 309)),
    "codices": ((335, 327), (390, 327), (390, 365), (335, 365)),
    "portal": ((134, 712), (225, 712), (225, 830), (134, 830)),
    "lancet": ((282, 596), (324, 596), (324, 663), (282, 663)),
    "zodiac": ((311, 108), (371, 108), (371, 132), (311, 132)),
    "tile": ((236, 167), (270, 167), (268, 190), (232, 190)),
    "terracotta": ((202, 262), (283, 262), (281, 276), (195, 276)),
    "diaper": ((266, 478), (336, 480), (335, 490), (265, 489)),
}
CELLS = tuple(MOTIFS) + ("ashlar", "goldleaf", "paving")
SIZE = 4 * 128
PAD = 4


def painted_surface(key):
    """Paint consistent-scale slate, fine limestone courses and chased gilt by hand."""
    rng=np.random.default_rng({"tile":9933,"ashlar":4013,"goldleaf":5651,"paving":9321}[key])
    n=128-2*PAD
    yy,xx=np.indices((n,n))
    y,x=yy/n,xx/n
    noise=rng.normal(0,.75,x.shape)
    if key=="goldleaf":
        base=np.array([211.,158.,68.])
        # Chased borders and a small repeated quatrefoil in each beaten copper leaf.
        rim=np.minimum(x,1-x)
        rings=np.minimum(y%0.25,.25-y%0.25)
        d=np.sqrt(((x-.50)/1.03)**2+(((y+.06)%0.25-.125)*2.)**2)
        tones=3.2*np.sin(x*7.8+y*3.3)+noise
        tones+=-17*np.exp(-((rim-.064)/.012)**2)+11*np.exp(-((rim-.080)/.013)**2)
        tones-=9*np.exp(-((rings-.013)/.005)**2)+9*np.exp(-((d-.069)/.008)**2)
    else:
        slate=key=="tile"
        rows,cols=(2,5) if slate else (15,11) if key=="paving" else (9,8)
        row=(y*rows).astype(int)
        col=(x*cols+(row%2)*.5).astype(int)
        u=(x*cols+(row%2)*.5)%1
        v=(y*rows)%1
        # Keep slate's dark, rounded lower lips separate from limestone's pale mortar.
        joint=np.minimum(u,1-u)
        seam=.015 if slate else .035
        offsets=rng.uniform(-11,10,(rows+1,cols+1))
        base=np.array([91.,102.,118.]) if slate else np.array([201.,184.,150.]) if key=="paving" else np.array([204.,179.,143.])
        tones=offsets[row,col]+noise+2.4*np.sin(x*54+y*43)*np.cos(x*17-y*26)
        tones+=(-24 if slate else -17)*np.exp(-(joint/seam)**2)
        tones+=(-30 if slate else -20)*np.exp(-((v-.036)/(.027 if slate else .056))**2)
        tones+=(13 if slate else 8)*np.exp(-((v-.10)/.047)**2)
        tones+=2*np.sin(23*x+5*y)
    rgb=np.clip((base+tones[...,None])/255,0,1)
    # A byte-backed generated Blender image packs its pixel data directly as
    # sRGB PNG bytes, matching the sampled concept's byte-backed source image.
    return np.dstack((rgb,np.ones_like(x)))


def atlas_uv(motif,u,v):
    cell=CELLS.index(motif)
    return ((cell%4*128+PAD+.5+(127-2*PAD)*u)/SIZE,
            (cell//4*128+PAD+.5+(127-2*PAD)*v)/SIZE)


def illuminate_palette(pigments):
    source_path = Path(__file__).resolve().parents[1] / "concepts" / "new_civs.png"
    source = bpy.data.images.load(str(source_path))
    width, height = source.size
    pixels = np.empty(width * height * 4, dtype=np.float32)
    source.pixels.foreach_get(pixels)
    pixels = pixels.reshape(height, width, 4)[::-1]
    canvas = np.ones((SIZE, SIZE, 4), dtype=np.float32)
    grid = np.linspace(0, 1, 128 - PAD * 2)
    v, u = np.meshgrid(grid, grid, indexing="ij")
    for i, (key, corners) in enumerate(MOTIFS.items()):
        if key=="tile":
            continue
        a, b, c, d = np.asarray(corners)
        xy = ((1-u) * (1-v))[..., None] * a + (u*(1-v))[..., None] * b
        xy += (u*v)[..., None] * c + ((1-u)*v)[..., None] * d
        xy[..., 0] = (SOURCE_X + xy[..., 0]) * width / 1774
        xy[..., 1] *= height / 887
        x, y = xy[..., 0], xy[..., 1]
        ix, iy = x.astype(int), y.astype(int)
        fx, fy = (x-ix)[..., None], (y-iy)[..., None]
        swatch = (pixels[iy, ix]*(1-fx) + pixels[iy, ix+1]*fx) * (1-fy)
        swatch += (pixels[iy+1, ix]*(1-fx) + pixels[iy+1, ix+1]*fx) * fy
        if key=="terracotta":
            # Mirror the small swatch on alternating repetitions to erase a hard
            # bookmatch at the oblique seams of the painting.
            size = swatch.shape[0]
            ri, ci = np.indices((size, size))
            fold = lambda j: np.abs(np.mod(j, 2*(size-1))-(size-1))
            swatch = swatch[fold(2*ri), fold(2*ci)]
        xx, yy = i % 4 * 128, i // 4 * 128
        canvas[yy:yy+128, xx:xx+128] = np.pad(swatch[::-1], ((PAD,PAD),(PAD,PAD),(0,0)), mode="edge")
    for key in ("ashlar","goldleaf","tile","paving"):
        i=CELLS.index(key)
        xx, yy = i % 4 * 128, i // 4 * 128
        canvas[yy:yy+128,xx:xx+128]=np.pad(painted_surface(key),((PAD,PAD),(PAD,PAD),(0,0)),mode="edge")
    img = bpy.data.images.new("Illuminator's vellum and cathedral glass", width=SIZE, height=SIZE, alpha=False)
    img.pixels.foreach_set(canvas.ravel())
    img.pack()
    bpy.data.images.remove(source)

    mat = make_pbr_material("MAT_ILLUMINATED_INLAYS", (1,1,1,1), roughness=.78)
    tree = mat.node_tree
    tex = tree.nodes.new("ShaderNodeTexImage")
    tex.image = img
    uv = tree.nodes.new("ShaderNodeUVMap")
    uv.uv_map = "Illuminated panels"
    tree.links.new(uv.outputs["UV"], tex.inputs["Vector"])
    pigment = tree.nodes.new("ShaderNodeVertexColor")
    pigment.layer_name = "Pigment"
    mix = tree.nodes.new("ShaderNodeMixRGB")
    mix.blend_type = "MULTIPLY"
    mix.inputs[0].default_value = 1
    tree.links.new(tex.outputs["Color"], mix.inputs[1])
    tree.links.new(pigment.outputs["Color"], mix.inputs[2])
    tree.links.new(mix.outputs["Color"], tree.nodes["Principled BSDF"].inputs["Base Color"])
    for key in CELLS:
        pigments["paint_" + key] = (mat, (1,1,1,1))
    foil=mat.copy()
    foil.name="MAT_CHASED_GOLD_LEAF"
    foil.node_tree.nodes["Principled BSDF"].inputs["Metallic"].default_value=.46
    foil.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value=.49
    pigments["paint_goldleaf"] = (foil,(1,1,1,1))


def veneer(g):
    """Fit tile joints to the building's scale, even across differently sized walls."""
    for index,(face,pigment) in enumerate(zip(g.faces,g.materials)):
        p=[g.verts[i] for i in face]
        if pigment in ("gold","honey_gold","pale_gold") and len(face)==4:
            uv=[(u,(v.z-2.385)/.811) for u,v in zip((0.,1.,1.,0.),p)]
            motif="goldleaf"
        elif pigment=="paving" and len(p)>=4 and max(v.z for v in p)-min(v.z for v in p)<.001:
            u=np.array([v.x for v in p]); v=np.array([pt.y for pt in p])
            uv=list(zip((u-u.min())/max(.01,np.ptp(u)),(v-v.min())/max(.01,np.ptp(v))))
            motif="paving"
        elif pigment=="ashlar" and len(p)==4:
            n=(p[1]-p[0]).cross(p[2]-p[0]).normalized()
            if abs(n.z)>.25:
                continue
            hor=Vector((-n.y,n.x,0)).normalized()
            a=np.array([v.dot(hor) for v in p]); b=np.array([v.z for v in p])
            if min(np.ptp(a),np.ptp(b))<.24:
                continue
            u=(a-a.min())/max(2.14,np.ptp(a)*1.04)
            v=(b-b.min())/max(1.34,np.ptp(b)*1.04)
            uv=list(zip(u,v))
            motif="ashlar"
        else:
            continue
        g.materials[index]="paint_"+motif
        for vi,(u,v) in zip(face,uv):
            g.face_inlays[(tuple(face),vi)]=atlas_uv(motif,u,v)


def mural(g, points, normal, motif, uvs=None):
    """Draw a polygon, storing UVs against vertex ids so culling cannot reorder them."""
    points = [Vector(p) for p in points]
    normal = Vector(normal)
    if uvs is None:
        uvs = [(0,0), (1,0), (1,1), (0,1)]
    if (points[1]-points[0]).cross(points[2]-points[0]).dot(normal) < 0:
        points.reverse()
        uvs = uvs[::-1]
    indices = tuple(range(len(g.verts), len(g.verts)+len(points)))
    g.verts.extend(points)
    g.faces.append(indices)
    g.materials.append("paint_" + motif)
    for i, (u,v) in zip(indices, uvs, strict=True):
        g.inlays[i] = atlas_uv(motif,u,v)


def apply_illuminations(obj, g):
    layer = obj.data.uv_layers.new(name="Illuminated panels")
    for poly, tag in zip(obj.data.polygons, g.materials, strict=True):
        if tag.startswith("paint_"):
            for li, vi in zip(poly.loop_indices, poly.vertices):
                key=(tuple(poly.vertices),vi)
                layer.data[li].uv = g.face_inlays[key] if key in g.face_inlays else g.inlays[vi]
