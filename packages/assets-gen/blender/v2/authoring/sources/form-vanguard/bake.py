"""Attach to Form II's sampled surfaces in author order. Run inside Blender."""

import json
import os
import sys
from hashlib import sha256
from pathlib import Path

os.environ["OPENBLAS_NUM_THREADS"] = "1"
sys.dont_write_bytecode = True
here = Path(__file__).resolve().parent
sys.path[:0] = [str(here), str(here.parents[4] / "vat")]

import bpy
import numpy as np
from codec import (
    atlas_shape,
    decode_normals,
    encode_normals,
    encode_positions,
    read_png,
    save_atlas,
)
from pattern import Pattern
from workbench import V, X, unit


def fit(rest, target):
    """Rigid registration, never a reflection (including flat shield shapes)."""
    c = rest.mean(0)
    t = target.mean(1)
    u, _, vh = np.linalg.svd((rest - c).T @ (target - t[:, None, :]))
    u[:, :, 2] *= np.sign(np.linalg.det(u @ vh))[:, None]
    return c, t, u @ vh


def dart(basis, contact, attack):
    # Hold level through the overhead throw. The stock rider sweep would
    # drop the shaft between the reins before the 0.56 launch edge.
    d = unit(V(0.02, 0.927, -0.37))
    local = np.array([unit(np.cross(d, X)), d, unit(np.cross(unit(np.cross(d, X)), d))])
    angles = np.interp(
        np.linspace(0, 1, len(attack)),
        [0, 0.11, 0.24, 0.41, 0.55, 0.76, 0.85, 1],
        [0, 0.27, 0.88, 1.18, 1.35, 1.2, 0.83, 0],
    )
    directions = np.array([np.sin(angles * 2) * -0.11, np.cos(angles), np.sin(angles)]).T
    y = unit(directions)
    x = unit(np.cross(y, X))
    custom = local.T @ np.stack([x, y, np.cross(x, y)], axis=1)
    # Blend the frames, re-orthogonalizing the front and up axes.
    for j, f in enumerate(attack):
        t = min(1, j / 9, (len(attack) - 1 - j) / 7)
        q = t * t * (3 - 2 * t)
        r = basis[f] * (1 - q) + custom[j] * q
        y = unit(r[1])
        z = unit(np.cross(r[0], y))
        basis[f] = np.stack((np.cross(y, z), y, z))
    scale = np.ones(len(basis))
    scale[contact : attack[-8]] = 0
    scale[attack[-8:-5]] = [0.16, 0.64, 0.94]
    return scale


def sample(p, m):
    seq, norm = p.sequence(read_png, decode_normals)
    attack = next(c for c in p.meta["clips"] if c["name"] == "attack")
    cycle = attack["firstFrame"] + np.arange(attack["frameCount"])
    contact = cycle[round(0.56 * (len(cycle) - 1))]
    if p.i == 1:
        time = np.interp(cycle, [cycle[0], contact, cycle[-1]], [cycle[0], 142, cycle[-1]])
        a = time.astype(int)
        b = np.minimum(a + 1, cycle[-1])
        t = (time - a)[:, None, None]
        seq[cycle] = seq[a] + (seq[b] - seq[a]) * t
        norm[cycle] = unit(norm[a] + (norm[b] - norm[a]) * t)
    if p.i == 2:
        # Orient by the sprung tips rather than the wrist. This also works
        # on death, when the bow lies flat across the ground.
        yy = p.p[5923:6988, 1]
        top = 5923 + np.argmax(yy)
        foot = 5923 + np.argmin(yy)
        axis = unit(seq[:, top] - seq[:, foot])[:, None, :]
        centre = seq[:, 4674:5535].mean(1, keepdims=True)
        bow = seq[:, 5923:7100]
        bow -= 0.192 * ((bow - centre) * axis).sum(axis=2, keepdims=True) * axis
    keep, rest, n = m["keep"], m["rest"], m["normals"]
    out = np.empty((len(seq), len(rest), 3), "f")
    normals = np.empty_like(out)
    out[:, : len(keep)] = seq[:, keep]
    normals[:, : len(keep)] = norm[:, keep]
    for k in m.files:
        if not k.startswith("pin_"):
            continue
        name = k[4:]
        ref = m[k]
        where = slice(*m["range_" + name])
        original = p.p[ref]
        samples = seq[:, ref]
        c, t, rot = fit(original, samples)
        scale = np.ones(len(seq))
        if name == "dart":
            palm = V(-252, 1036, 154)
            t += (palm - c) @ rot
            c = palm
            scale = dart(rot, contact, cycle)
        if name == "blade" and p.i == 5:
            # The shield pattern carried a sabre. Raise the haft in guard,
            # level the point during the thrust, then rest it as the arm falls.
            palm = V(-151, 422, 65)
            t += (palm - c) @ rot
            c = palm
            pitch = np.full(len(seq), -0.66)
            pitch[cycle] = np.interp(
                np.linspace(0, 1, len(cycle)),
                [0, 0.24, 0.41, 0.56, 0.69, 0.84, 1],
                [-0.66, -0.88, -0.29, 0.66, 0.46, -0.21, -0.66],
            )
            pitch[cycle[-1] + 1 :] *= np.maximum(0, 1 - np.arange(len(seq) - cycle[-1] - 1) / 19)
            cp, sp = np.cos(pitch), np.sin(pitch)
            tilt = np.tile(np.eye(3), (len(seq), 1, 1))
            tilt[:, 1, 1] = cp
            tilt[:, 2, 2] = cp
            tilt[:, 1, 2] = sp
            tilt[:, 2, 1] = -sp
            rot = rot @ tilt
        if name == "axe":
            # The skirmisher stores the transfer to the projectile as
            # coincident vertices at the wrist, then draws from the back.
            radii = np.linalg.norm(samples - t[:, None], axis=-1).mean(1)
            base = np.linalg.norm(original - c, axis=-1).mean()
            scale = np.clip(radii / base, 0, 1)
            hidden = scale[cycle] < 0.03
            assert np.any(hidden) and abs(cycle[hidden][0] - contact) <= 2
        points = (rest[where] - c) @ rot
        pos = t[:, None] + scale[:, None, None] * points
        # Fold low-hanging kit against the floor on impact; keep the
        # attachment stationary instead of lifting the fallen character.
        below = pos[:, :, 1] < 0
        pos[:, :, 1][below] = np.tanh(pos[:, :, 1][below] / 8) * 8
        out[:, where] = pos
        normals[:, where] = n[where] @ rot
        if name in ("dart", "axe"):
            spans = np.linalg.norm(np.ptp(pos[cycle], axis=1), axis=1)
            print("launch:", name, contact, "hidden keys:", cycle[spans < 8], flush=True)
    for clip in p.meta["clips"]:
        if clip["loopByDefault"] or clip["name"] == "recoil":
            first = clip["firstFrame"]
            last = first + clip["frameCount"] - 1
            if not clip["loopByDefault"]:
                first = 0
            assert np.max(np.abs(out[last] - out[first])) < 0.5
            out[last] = out[first]
            normals[last] = normals[first]
    assert np.isfinite(out).all()
    assert np.ptp(np.linalg.norm(normals, axis=2)) < 0.01
    return out * 0.001, normals


def digest(raw):
    return sha256(raw).hexdigest()


def write(path, record):
    raw = (json.dumps(record, indent=2) + "\n").encode()
    path.write_bytes(raw)
    return digest(raw)


def issue(stage, i):
    p = Pattern(i)
    root = stage / "issued"
    vat = root / "desktop" / "vat" / p.name
    vat.mkdir(parents=True, exist_ok=True)
    ref = root / "sources" / "form-guard" / "reference"
    ref.mkdir(parents=True, exist_ok=True)
    with np.load(stage / (p.name + ".npz")) as m:
        assert str(m["id"]) == p.name
        pos, normals = sample(p, m)
    lo, hi = pos.min((0, 1)), pos.max((0, 1))
    frames, vertices = pos.shape[:2]
    packed = encode_positions(pos, lo, hi - lo)
    samples = [digest(np.ascontiguousarray(f, "<u2").tobytes()) for f in packed]
    width, lanes, height = atlas_shape(frames, vertices)
    save_atlas(vat / "positions.png", packed)
    save_atlas(vat / "normals.png", encode_normals(normals))
    source = digest((root / "desktop" / (p.name + ".glb")).read_bytes())
    meta = p.meta
    meta.update(
        assetId=p.name,
        sourceSha256=source,
        vertices=vertices,
        blenderVersion=bpy.app.version_string,
        bounds={"min": lo.tolist(), "max": hi.tolist()},
        textureBytes={k: (vat / k).stat().st_size for k in ("positions.png", "normals.png")},
        gpuBytesRgba16PlusRg16=width * height * 12,
    )
    meta["atlas"].update(width=width, height=height, vertexLanes=lanes)
    meta["primitives"][0].update(vertexCount=vertices)
    proof = {
        "asset": p.name,
        "source": source,
        "metadata": write(vat / "vat.json", meta),
        "normals": digest((vat / "normals.png").read_bytes()),
        "samples": samples,
        "extents": np.round(np.concatenate((pos.min(1), pos.max(1)), axis=1).astype(float), 6).tolist(),
    }
    write(ref / (p.name + ".json"), proof)
    print(p.name, frames, vertices, lo, hi, flush=True)


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1 :]
    for index in map(int, args[1:] or range(8)):
        issue(Path(args[0]), index)
