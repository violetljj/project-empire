"""Read each supplied Form II character in the author's packed order."""

import hashlib
import json
import struct
from pathlib import Path

import numpy as np
from roster import kits

here = Path(__file__).resolve().parent
root = here.parents[1]
inventory = root / "desktop"
source = (
    "halberdier",
    "scout_cavalry",
    "archer",
    "shield_swordsman",
    "skirmisher",
    "shield_swordsman",
    "militia",
    "field_pioneer",
)


def assets(i):
    job, style, *_ = kits[i]
    return "v2_" + source[i] + "_" + style, "v2_" + job + "_" + style


class Pattern:
    def __init__(self, i):
        self.i = i
        self.base, self.name = assets(i)
        self.vat = inventory / "vat" / self.base
        self.meta = json.loads((self.vat / "vat.json").read_bytes())
        self.raw = (inventory / (self.base + ".glb")).read_bytes()
        if hashlib.sha256(self.raw).hexdigest() != self.meta["sourceSha256"]:
            raise ValueError("Base fitted garment and poses differ: " + self.base)
        end = struct.unpack_from("<I", self.raw, 12)[0] + 20
        self.bin = memoryview(self.raw)[end + 8 :]
        self.obj = json.loads(self.raw[20:end])
        # Hand-fitted pin ranges assume the same vertex order and timing.
        order = (32429, 40734, 25288, 25005, 40052, 25353, 27568, 32135)
        if self.meta["vertices"] != order[i] or self.meta["fps"] != 30:
            raise ValueError("Refit pins to the new Form II pattern: " + self.base)
        prim = [m["primitives"][0] for m in self.obj["meshes"]]
        self.streams = {k: self.read(v) for k, v in prim[0]["attributes"].items()}
        self.lods = [self.read(pr["indices"]).reshape(-1, 3) for pr in prim]
        self.p = self.streams["POSITION"].astype(float) * 1000
        self.links = self.streams.get("TEXCOORD_1", np.zeros((len(self.p), 2)))[:, 0].astype(int)
        self.index = np.arange(len(self.p))

    def view(self, i):
        v = self.obj["bufferViews"][i]
        a = v.get("byteOffset", 0)
        return self.bin[a : a + v["byteLength"]]

    def read(self, i):
        ac = self.obj["accessors"][i]
        dt = {5121: "u1", 5123: "<u2", 5125: "<u4", 5126: "<f4"}[ac["componentType"]]
        width = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[ac["type"]]
        raw = self.view(ac["bufferView"])
        return np.frombuffer(raw, dt, ac["count"] * width, ac.get("byteOffset", 0)).reshape(-1, width)

    def sequence(self, read, decode):
        mode = self.meta

        def frames(key):
            img = read(self.vat / (key + ".png"))
            b = img.reshape(mode["atlas"]["vertexLanes"], mode["frames"], -1, img.shape[-1])
            return b.transpose(1, 0, 2, 3).reshape(mode["frames"], -1, b.shape[-1])[:, : len(self.p)]

        low, hi = [np.array(mode["bounds"][k], dtype="f") for k in ["min", "max"]]
        return (low + frames("positions") * ((hi - low) / 65535)) * 1000, decode(frames("normals"))
