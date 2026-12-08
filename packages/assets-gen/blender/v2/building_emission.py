"""Keep constant source emission on its own region of the packed building's UV0."""
import imbuf
import numpy as np


def pack_constant_emission(glb, scratch, tiles, size):
    glowing = []
    for tile in tiles:
        mat = tile.material
        factor = np.asarray(mat.get("emissiveFactor", (0, 0, 0)))
        if not np.any(factor) or "emissiveTexture" in mat:
            continue
        strength = mat.get("extensions", {}).get("KHR_materials_emissive_strength", {}).get("emissiveStrength", 1.)
        if strength:
            glowing.append((tile, factor * strength))
    if not glowing:
        return
    doc = glb.document
    material, = doc["materials"]
    if "emissiveTexture" in material:
        raise ValueError("Cannot combine the UV2 textured-emission layout and a UV0 constant-emission atlas")
    # Broadcast common hue and HDR gain through the material. Only the per-tile
    # differences occupy the sRGB mask, black elsewhere including baked AO.
    maximum = np.max([rgb for _, rgb in glowing], axis=0)
    gain = max(1., float(max(maximum)))
    width, height = size
    pixels = np.zeros((height, width, 4), dtype=np.uint8)
    pixels[:, :, 3] = 255
    for tile, rgb in glowing:
        linear = np.divide(rgb, maximum, out=np.zeros(3), where=maximum > 0)
        srgb = np.where(linear <= .0031308, 12.92*linear, 1.055*linear**(1/2.4)-.055)
        x, y = tile.origin
        w, h = tile.size
        pixels[y:y+h, x:x+w, :3] = np.rint(255*srgb).astype(np.uint8)
    path = scratch / "building-emission.png"
    buf = imbuf.new(size, planes=24)
    try:
        with buf.with_buffer(write=True) as view:
            np.asarray(view)[:] = pixels[::-1]
        imbuf.write(buf, filepath=str(path))
    finally:
        buf.free()
    index, image = len(doc["textures"]), len(doc["images"])
    doc["images"].append({"name": "Building emission mask", "mimeType": "image/png",
                          "bufferView": glb.append(path.read_bytes())})
    doc["textures"].append({"source": image, "sampler": 0})
    material.update(emissiveTexture={"index": index}, emissiveFactor=(maximum / gain).tolist())
    if gain > 1:
        material.setdefault("extensions", {})["KHR_materials_emissive_strength"] = {"emissiveStrength": gain}
