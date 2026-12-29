"""Pack a bind mesh for the native one-sided, tangent-space VAT material."""

import struct, json
import numpy as np


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-10)


def pack(data, p, n, faces):
    length = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20 : 20 + length])
    binary = bytearray(data[28 + length :])
    prim = doc["meshes"][0]["primitives"][0]
    a = prim["attributes"]

    def attr(i, t, k):
        acc = doc["accessors"][i]
        off = doc["bufferViews"][acc["bufferView"]]["byteOffset"]
        return np.frombuffer(binary, dtype=t, offset=off, count=acc["count"] * k).reshape(-1, k)

    if not np.allclose(p, attr(a["POSITION"], "<f4", 3), atol=1.0e-6):
        raise ValueError("source atlas does not match this bind mesh")
    color = attr(a["COLOR_0"], "B", 4)
    color[:, 0] = np.where(color[:, 0] > 127, 255, 0)
    color[:, 1:] = 255
    assert not np.ptp(color[faces, 0], axis=1).any()
    idx = attr(prim["indices"], "<u4", 1).reshape(-1, 3)
    idx[:] = faces
    h, j, k = p[faces].transpose(1, 0, 2)
    b, c = j - h, k - h
    flip = (np.cross(b, c) * n[faces].mean(axis=1)).sum(axis=1) < 0
    idx[flip] = faces[flip][:, [0, 2, 1]]
    uv = attr(a["TEXCOORD_0"], "<f4", 2)
    x, y, z = uv[faces].transpose(1, 0, 2)
    u, v = (y - x).T
    s, t = (z - x).T
    tangent = np.zeros_like(p)
    bitangent = np.zeros_like(p)
    sign = np.sign(u * t - v * s)
    for ids in faces.T:
        np.add.at(tangent, ids, unit(b * t[:, None] - c * v[:, None]) * sign[:, None])
        np.add.at(bitangent, ids, unit(c * u[:, None] - b * s[:, None]) * sign[:, None])
    tangent -= n * (n * tangent).sum(axis=1, keepdims=True)
    zero = np.linalg.norm(tangent, axis=1) < 1e-5
    tangent[zero] = np.cross(n[zero], np.eye(3)[np.abs(n[zero]).argmin(1)])
    tangent = unit(tangent)
    values = np.column_stack((tangent, np.where((np.cross(n, tangent) * bitangent).sum(axis=1) < 0, -1.0, 1.0))).astype(
        "<f4"
    )
    if "TANGENT" in a:
        attr(a["TANGENT"], "<f4", 4)[:] = values
    else:
        del color, idx, uv
        a["TANGENT"] = len(doc["accessors"])
        doc["accessors"].append(dict(bufferView=len(doc["bufferViews"]), componentType=5126, type="VEC4", count=len(p)))
        doc["bufferViews"].append(dict(buffer=0, byteOffset=len(binary), byteLength=values.nbytes))
        binary.extend(values.tobytes())
        doc["buffers"][0]["byteLength"] = len(binary)
    doc["materials"][0]["doubleSided"] = False
    doc["nodes"][0]["name"] = "FieldWorker"
    js = json.dumps(doc, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)
    return (
        struct.pack("<4s4I", b"glTF", 2, len(js) + len(binary) + 28, len(js), 0x4E4F534A)
        + js
        + struct.pack("<II", len(binary), 0x004E4942)
        + binary
    )
