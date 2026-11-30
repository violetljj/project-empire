"""Expand embedded GPU textures once, preserving glTF row order and alpha."""

import hashlib
import io
import json
import struct
import sys
from pathlib import Path

from PIL import Image


def export_textures(site: Path, output: Path) -> None:
    output.mkdir(parents=True, exist_ok=True)
    scene = json.loads((site / "fixture.json").read_bytes())
    visited = set()
    for model in scene["models"]:
        buf = (site / model["url"].lstrip("/")).read_bytes()
        size = struct.unpack_from("<I", buf, 12)[0]
        doc = json.loads(buf[20:20 + size])
        for image in doc.get("images", []):
            view = doc["bufferViews"][image["bufferView"]]
            start = 28 + size + view.get("byteOffset", 0)
            data = buf[start:start + view["byteLength"]]
            digest = hashlib.sha256(data).hexdigest()
            if digest in visited:
                continue
            visited.add(digest)
            with Image.open(io.BytesIO(data)) as source:
                source.convert("RGBA").save(output / (digest + ".png"), compress_level=3)
    print(f"Expanded {len(visited)} distinct embedded textures.")


if __name__ == "__main__":
    export_textures(Path(sys.argv[1]), Path(sys.argv[2]))
