"""Cap the packed material maps without changing UVs, vertex order, skin or clips."""

from pathlib import Path
import struct
from tempfile import TemporaryDirectory

import imbuf

from single_mesh import Glb, combine
from task269_sources import BOUNDED_ATLAS_IDS
from task269_queue import BATCH_OF


MAX_SIDE = 2048


def resize_png(payload, size, scratch):
    path = scratch / "material.png"
    path.write_bytes(payload)
    buffer = imbuf.load(str(path))
    try:
        # Same mip-sized low-pass steps as the character atlas packer. Keep the
        # original channel layout: in particular, ORM alpha is specular strength.
        width, height = buffer.size
        while width // 2 >= size[0] and height // 2 >= size[1]:
            width, height = width // 2, height // 2
            buffer.resize((width, height), method="BILINEAR")
        if (width, height) != size:
            buffer.resize(size, method="BILINEAR")
        imbuf.write(buffer, filepath=str(path))
    finally:
        buffer.free()
    return path.read_bytes()


def limit_material_atlases(path):
    glb = Glb(path)
    changed = {}
    sizes = {}
    with TemporaryDirectory(dir=path.parent, prefix=".material-mips-") as tmp:
        stage = Path(tmp)
        for image in glb.document["images"]:
            index = image["bufferView"]
            data = glb.view(index)
            if image["mimeType"] != "image/png":
                raise ValueError(f"{path.name}: expected a packed PNG material map")
            width, height = struct.unpack_from(">II", data, 16)
            longest = max(width, height)
            size = (width, height)
            if longest > MAX_SIDE:
                size = tuple(max(1, round(side * MAX_SIDE / longest)) for side in size)
                changed[index] = resize_png(data, size, stage)
            sizes[image["name"]] = size
        if changed:
            # Keep every index stable. In particular do not re-import/export or
            # repack UVs on the approved knight for a texture-only update.
            glb.document["accessors"] = glb.source_accessors
            for index, view in enumerate(glb.source_views):
                properties = {k: v for k, v in view.items() if k not in ("buffer", "byteOffset", "byteLength")}
                glb.append(changed.get(index, glb.view(index)), **properties)
            pending = stage / path.name
            glb.write(pending)
            pending.replace(path)
    return sizes


def combine_army_atlases(identity, source, destination):
    report = combine(source, destination)
    if identity in BOUNDED_ATLAS_IDS or identity in BATCH_OF:
        sizes = limit_material_atlases(destination)
        report["atlas"] = sizes["VAT atlas base"]
        report["aoAtlas"] = sizes.get("VAT atlas ao")
    return report
