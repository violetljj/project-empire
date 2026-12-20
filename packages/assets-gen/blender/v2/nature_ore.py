"""Host rock for the native deposits. The quarry has its own bedding and veins."""
import numpy as np

from foliage import image_texture
from mesh import material


def country_rock():
    # The old limestone scan contains ashlar mortar lines. Use raw slate.
    stone = material("terrain_north_rock")
    for node in stone.node_tree.nodes:
        if node.type != "TEX_IMAGE":
            continue
        image = node.image
        image.scale(640, 640)
        if image.colorspace_settings.name == "sRGB":
            pixels = np.empty((640, 640, 4), np.float32)
            image.pixels.foreach_get(pixels.ravel())
            # Keep the stone distinct from warm soil even in late sunlight.
            pixels[:, :, :3] *= (.73, .76, .81)
            node.image = image_texture("Country rock", pixels)
    return stone
