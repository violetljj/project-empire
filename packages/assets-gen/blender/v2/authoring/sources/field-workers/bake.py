"""Bake the body, pose-specific tools and a synchronized back socket as one unit."""

import sys, json, hashlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np
from mathutils import Matrix

sys.dont_write_bytecode = True
here = Path(__file__).resolve().parent
from layout import repo, stage, issued

sys.path[:0] = [str(repo / "packages/assets-gen/vat"), str(here)]
from codec import save_atlas, encode_normals, encode_positions, atlas_shape
import worker_motion, trousers, atlas

master = issued / "desktop"
base = "v2_villager_west_europe"
root = stage
fps = 30


def coord(p):
    return p[:, [0, 2, 1]] * np.array([1, 1, -1], "f")


def bake(sex):
    man = sex == "man"
    key = base + "_" + sex
    scale = 1.06 if man else 1.0
    out = master / "vat" / key
    out.mkdir(parents=True, exist_ok=True)
    source = root / "orchard/man.npz" if man else here / "linen.npz"
    glb = root / "orchard/linen.glb" if man else here.parents[1] / "desktop" / (key + ".glb")
    geo = np.load(source)
    p, n, obj = [geo[k] for k in ("p", "n", "obj")]
    groups = np.array(json.loads((here / "groups.json").read_text("utf8")))[obj]
    chest = np.isin(obj, [61, 70]) & (p[:, 2] > 1.11) & (p[:, 2] < 1.385)
    bind = coord(p[chest]) * 0.522 * scale
    center = bind.mean(0)
    anchor = np.array([0, 0.618 if man else 0.625, -0.071 if man else -0.058]) * scale
    assert len(bind) > 18
    frames = []
    normals = []
    clips = []
    poses = []
    for k, sec in worker_motion.seconds.items():
        count = round(sec * fps) + 1
        loop = k not in ("attack", "death")
        clips.append(dict(name=k, firstFrame=len(frames), frameCount=count, durationSeconds=sec, loopByDefault=loop))
        for t in np.linspace(0, 1, count):
            u, b = worker_motion.pose(p, n, groups, k, t)
            if man:
                trousers.fit(p, n, obj, u, b)
            v = coord(u) * (0.522 * scale)
            frames.append(v)
            normals.append(coord(b))
            # Least-squares rotation of the rib cage: loose sleeves, hair and skirt
            # must not rotate the load. Quaternions are written in glTF xyzw order.
            cur = v[chest]
            mean = cur.mean(0)
            l, _, r = np.linalg.svd((bind - center).T @ (cur - mean))
            rot = l @ r
            assert np.linalg.det(rot) > 0.99
            quat = Matrix(rot.T.tolist()).to_quaternion()
            shift = mean + (anchor - center) @ rot
            poses.append([round(float(x), 6) for x in [*shift, quat.x, quat.y, quat.z, quat.w]])
        if loop:
            assert np.max(abs(frames[-1] - frames[-count])) < 1e-5
            frames[-1] = frames[-count]
            normals[-1] = normals[-count]
            poses[-1] = poses[-count]
        print(key, k, count, flush=True)
    frames = np.asarray(frames, "f")
    normals = np.asarray(normals, "f")
    assert np.isfinite(frames).all() and np.isfinite(normals).all()
    low = frames.min(axis=(0, 1))
    high = frames.max(axis=(0, 1))
    width, lanes, h = atlas_shape(len(frames), len(p))
    for file, arr in [
        ("positions.png", encode_positions(frames, low, high - low)),
        ("normals.png", encode_normals(normals)),
    ]:
        temp = out / (file + ".tmp")
        save_atlas(temp, arr)
        temp.replace(out / file)
    d = json.loads((here.parents[1] / "desktop/vat" / base / "vat.json").read_text())
    data = atlas.pack(glb.read_bytes(), coord(p) * (0.522 * scale), coord(n), geo["f"])
    (master / (key + ".glb")).write_bytes(data)
    d.update(
        assetId=key,
        sourceSha256=hashlib.sha256(data).hexdigest(),
        blenderVersion="5.3.1",
        fps=fps,
        vertices=len(p),
        frames=len(frames),
        bounds=dict(min=low.tolist(), max=high.tolist()),
        clips=clips,
        textureBytes={k: (out / k).stat().st_size for k in ["positions.png", "normals.png"]},
        gpuBytesRgba16PlusRg16=width * h * 12,
    )
    d["atlas"].update(width=width, height=h, vertexLanes=lanes)
    d["primitives"][0].update(node=0, vertexCount=len(p))
    keep = [
        "formatVersion",
        "assetId",
        "blenderVersion",
        "sourceSha256",
        "fps",
        "vertices",
        "frames",
        "primitives",
        "positionSpace",
        "bounds",
        "encoding",
        "atlas",
        "textureBytes",
        "gpuBytesRgba16PlusRg16",
        "clips",
    ]
    d = {k: d[k] for k in keep}
    d["backSocket"] = dict(scale=scale, travel=1.70 * worker_motion.seconds["walk"] * scale, poses=poses)
    (out / "vat.json").write_text(json.dumps(d, separators=(",", ":")) + "\n")
    # Native procedural actions have no glTF skeleton. Keep the pre-quantization
    # source envelopes and exact per-frame texel identities out of runtime data.
    ref = master.parent / "sources/field-workers/reference"
    ref.mkdir(parents=True, exist_ok=True)
    digest = lambda b: hashlib.sha256(b).hexdigest()
    sample = encode_positions(frames, low, high - low)
    bounds = np.concatenate((frames.min(axis=1), frames.max(axis=1)), axis=1)
    reference = dict(
        assetId=key,
        glb=digest(data),
        clips=clips,
        positions=[digest(frame.astype("<u2").tobytes()) for frame in sample],
        normals=digest((out / "normals.png").read_bytes()),
        bounds=np.round(bounds.astype(float), 6).tolist(),
        metadata=digest((out / "vat.json").read_text().encode("utf8")),
    )
    (ref / (key + ".json")).write_text(json.dumps(reference, separators=(",", ":")) + "\n")
    print(len(p), len(frames), low, high, width, h, d["gpuBytesRgba16PlusRg16"])


for name in sys.argv[sys.argv.index("--") + 1 :]:
    assert name in ("man", "woman")
    bake(name)
