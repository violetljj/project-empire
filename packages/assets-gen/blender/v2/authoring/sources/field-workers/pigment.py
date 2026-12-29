import json, numpy as np, struct, io
from PIL import Image
from numpy import sin
import portrait
from scipy.ndimage import gaussian_filter
from layout import stage as root

variant = "orchard"
src = root / variant / "man.npz"
d = np.load(src)
p, n, f, obj, m = [d[k] for k in ["p", "n", "f", "obj", "m"]]
rng = np.random.default_rng(352)
size = 2048
atlas = np.zeros((size, size, 3), dtype="B")
orm = np.empty_like(atlas)
orm[:] = [255, 196, 0]
UV = np.zeros((len(p), 2), dtype="f")
color = np.zeros((len(p), 4), dtype="B")
color[:, 3] = 255


def sat(x):
    return np.clip(x, 0, 1)


def g(x, k):
    return np.exp(-((x / k) ** 2))


dyes = dict(
    skin="bd7e61",
    ash="b77232",
    iron="69798a",
    hair="3a2119",
    beard="56392d",
    sienna="775542",
    walnut="634334",
    straw="d39537",
    braid="ad6424",
    indigo="b4adac",
    gold="ffca5d",
    linen="e0cfb2",
    cuff="f3e5ca",
    olive="565021",
    leather="6d4127",
    apron="6e412a",
    pocket="75462e",
    welt="613621",
    brass="d99f45",
    breeches="423224",
    boot="4c2c1b",
    sole="37251e",
)
for k, (mat, hexval) in enumerate(dyes.items()):
    xx, yy = (1024 + 256 * (k % 4), 256 * (k // 4)) if k < 16 else (256 * ((k - 16) % 8), 1024)
    mask = m == mat
    if not mask.any():
        continue
    X, Y, Z = p[mask].T * 1000
    a = np.stack([X + 0.58 * Y, -Z + 0.14 * Y], -1)
    tint = rng.normal(size=(256, 256))
    y, x = np.mgrid[:256, :256]

    def noise(k):
        n = gaussian_filter(tint, k)
        return n / (n.std() + 1e-5)

    if mat == "straw":
        a = np.stack([np.arctan2(X, -Y) * 60, (np.hypot(X, Y) - (Z + 0.13 * Y - 0.018 * X))], -1)
        h = y + 1.5 * np.sin(x * 0.56 - y * 0.13)
        pattern = 0.115 * noise((0.86, 9)) + 0.061 * tint + 0.078 * np.sin(h * 0.84) + 0.051 * np.sin(2 * x - 0.72 * y)
    elif mat in ("beard", "walnut", "hair", "sienna"):
        pattern = 0.19 * noise((7, 0.48)) + 0.079 * tint
    elif mat in ("linen", "indigo", "olive", "cuff", "breeches"):
        pattern = 0.059 * tint + 0.05 * (noise((7, 0.5)) + noise((0.6, 9))) + 0.04 * noise(5)
    elif mat == "skin":
        pattern = 0.036 * tint + 0.033 * noise(7)
    else:
        pattern = 0.061 * tint + 0.049 * noise(1.7) + 0.031 * noise(7)
    UV[mask] = (7 + (a - a.min(0)) / (np.ptp(a, axis=0) + 1e-8) * 242 + [xx, yy]) / size
    if mat == "indigo":
        color[mask, 0] = 255

    if mat in ("brass", "iron"):
        orm[yy : yy + 256, xx : xx + 256, 1:] = [134, 185]
    if mat in ("leather", "boot", "welt"):
        orm[yy : yy + 256, xx : xx + 256, 1] = 165
    # Curvilinear apron, bib and inset pocket islands. Dark prick marks,
    # pale waxed thread and a shadow line follow all curved seams.
    if mat in ("apron", "pocket"):
        if mat == "pocket":
            sel = (obj == 36) & mask
            UV[(obj != 36) & mask, 1] = (UV[(obj != 36) & mask, 1] - yy / size) * 0.38 + (yy + 155) / size
            columns = 11
            islands = [(sel, 10, 10, 235, 138)]
        else:
            columns = 17
            islands = [(mask & (obj == 36), 10, 10, 235, 142), (mask & (obj == 80), 10, 165, 235, 82)]
        for sel, x0, y0, w, h in islands:
            rows = sel.sum() // columns
            tx = np.tile(np.linspace(x0, x0 + w, columns), rows)
            ty = np.repeat(np.linspace(y0 + h, y0, rows), columns)
            UV[sel] = np.stack([tx + xx, ty + yy], axis=-1) / size
            along = np.maximum(abs(x - x0 - w * 0.5) - w * 0.5, abs(y - y0 - h * 0.5) - h * 0.5)
            pattern -= 0.23 * g(along + 8, 1.24) + 0.11 * g(along, 2)
            pattern += 0.36 * g(along + 7, 1.1) * sat(0.38 + 1.6 * np.cos((x + y) * 0.812))
            pattern -= 0.18 * g(along, 14)
            inside = (x >= x0) & (x <= x0 + w) & (y >= y0) & (y <= y0 + h)
            j = (x - x0) / w
            i = (y - y0) / h
            # Broad cast shadow under the belt, compressed hide, rolled lip.
            pattern += inside * (
                -0.14 * g(i, 0.16) + 0.08 * g(i - 0.5, 0.38) - 0.105 * g(i - 1, 0.045) + 0.07 * sin(8 * j + 2 * i)
            )
            if mat == "apron" and y0 < 100:
                seam = np.maximum(abs(j - 0.5) - 0.22, abs(i - 0.53) - 0.181)
                pattern -= inside * 0.34 * g(seam, 0.048)
            if mat == "apron" and y0 > 100:
                pattern -= inside * (
                    0.21 * g(i - 0.75 + 0.11 * sin(4 * j + 0.1), 0.087)
                    - 0.13 * g(i - 0.64 + 0.11 * sin(4 * j + 0.1), 0.073)
                )
            if mat == "pocket":
                pattern -= inside * (0.24 * g(i, 0.093) - 0.084 * g(i - 0.17, 0.051))
    base = np.array(list(bytes.fromhex(hexval)))
    atlas[yy : yy + 256, xx : xx + 256] = np.clip(base * (1 + pattern[..., None]), 0, 255)
portrait.paint(p, m, UV, atlas, orm)
assert np.min(UV) > 0

# Tangent of edge in original tool axes, brighten leading bevel
blade = obj == 372
delta = p[blade] - np.array([-160, -65, 348]) * 0.00185
up = np.array([0.272, 0.513, -0.814])
vec = np.cross(np.cross(up, [0.645, 0.615, 0.54]), up)
vec[2] *= -1
vec /= np.linalg.norm(vec)
edge = np.clip((delta @ vec / 0.00185 / 1.46 + 13) / 65, 0, 1)
UV[blade] = np.column_stack((692 + edge * 285, np.full(len(edge), 898))) / size
q = np.clip((np.arange(350) - 231) / 18, 0, 1)
atlas[804:994, 660:1010] = np.array([72, 85, 99]) + q[:, None] * [152, 149, 139]
orm[804:994, 660:1010] = [255, 142, 91]

assert np.min(UV) > 0
# A small lookup gives each vertex a separately baked ambient visibility.
ao = np.load(src.with_suffix(".ao.npy")) if src.with_suffix(".ao.npy").exists() else np.ones(len(p))
aoimg = np.tile(np.arange(256, dtype="B"), (16, 1))
ao = np.clip(ao, 0, 1) ** 1.42
uv1 = np.column_stack((np.clip(ao, 0.1, 0.99), np.full(len(p), 0.5)))


def coord(x):
    return (x[:, [0, 2, 1]] * [1, 1, -1]).astype("<f4")


doc = dict(
    asset={"version": "2.0", "generator": "Orchard / Atelier"},
    buffers=[],
    bufferViews=[],
    accessors=[],
    images=[],
    textures=[],
    samplers=[dict(magFilter=9729, minFilter=9987, wrapS=33071, wrapT=33071)],
)
data = bytearray()


def view(b):
    while len(data) % 4:
        data.append(0)
    doc["bufferViews"].append(dict(buffer=0, byteOffset=len(data), byteLength=len(b)))
    data.extend(b)
    return len(doc["bufferViews"]) - 1


def acc(arr, ct, kind, **kw):
    doc["accessors"].append(dict(bufferView=view(arr.tobytes()), componentType=ct, type=kind, count=len(arr), **kw))
    return len(doc["accessors"]) - 1


P = coord(p) * np.float32(0.55332)
attrs = dict(
    POSITION=acc(P, 5126, "VEC3", min=P.min(0).tolist(), max=P.max(0).tolist()),
    NORMAL=acc(coord(n), 5126, "VEC3"),
    TEXCOORD_0=acc(UV, 5126, "VEC2"),
    TEXCOORD_1=acc(uv1.astype("f"), 5126, "VEC2"),
    COLOR_0=acc(color, 5121, "VEC4", normalized=True),
)
indices = acc(f.astype("<u4").flatten(), 5125, "SCALAR")
for i, a in enumerate((atlas, orm, aoimg)):
    buf = io.BytesIO()
    Image.fromarray(a).save(buf, format="PNG", compress_level=2)
    doc["images"].append(dict(bufferView=view(buf.getvalue()), mimeType="image/png"))
    doc["textures"].append(dict(source=i, sampler=0))
mat = dict(
    name="MAT_VAT_ATLAS",
    doubleSided=True,
    pbrMetallicRoughness=dict(baseColorTexture=dict(index=0), metallicRoughnessTexture=dict(index=1)),
    occlusionTexture=dict(index=2, texCoord=1),
)
doc.update(
    scene=0,
    scenes=[dict(nodes=[0])],
    nodes=[dict(name="Orchard_Miller", mesh=0)],
    meshes=[
        dict(
            name="Orchard",
            primitives=[
                dict(
                    attributes=attrs,
                    indices=indices,
                    material=0,
                    mode=4,
                    extras=dict(
                        empireTeamColorAttribute="COLOR_0.r", empireFrontVertices=len(p), empireFrontTriangles=len(f)
                    ),
                )
            ],
        )
    ],
    materials=[mat],
    buffers=[dict(byteLength=len(data))],
)
js = json.dumps(doc, separators=(",", ":")).encode()
js += b" " * (-len(js) % 4)
data += bytes(-len(data) % 4)
blob = (
    struct.pack("<4s4I", b"glTF", 2, len(js) + len(data) + 28, len(js), 0x4E4F534A)
    + js
    + struct.pack("<II", len(data), 0x004E4942)
    + data
)
(root / variant / "linen.glb").write_bytes(blob)
print(len(p), len(f), len(blob), color[:, 0].sum() / 255, ao.min(), ao.mean())
