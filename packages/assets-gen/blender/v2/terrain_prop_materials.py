"""Muted vegetation surfaces and scanned rock/gravel for the terrain props."""

from functools import lru_cache
from math import tau
from pathlib import Path

import bpy
import numpy as np

from foliage import image_texture
from mesh import plain


SHARED = Path(__file__).resolve().parents[2] / "materials" / "shared"


def maps(surface, color, normal=None, *, alpha=False):
    tree = surface.node_tree
    bsdf = tree.nodes.get("Principled BSDF")
    color_node = tree.nodes.new("ShaderNodeTexImage")
    color_node.image = color
    color_node.extension = "EXTEND"
    tree.links.new(color_node.outputs["Color"], bsdf.inputs["Base Color"])
    if alpha:
        surface.surface_render_method = "BLENDED"
        tree.links.new(color_node.outputs["Alpha"], bsdf.inputs["Alpha"])
    if normal is not None:
        source = tree.nodes.new("ShaderNodeTexImage")
        source.image = normal
        source.extension = "EXTEND"
        unpack = tree.nodes.new("ShaderNodeNormalMap")
        tree.links.new(source.outputs["Color"], unpack.inputs["Color"])
        tree.links.new(unpack.outputs["Normal"], bsdf.inputs["Normal"])
    return surface


@lru_cache(maxsize=None)
def scanned(key, channel, width, height):
    file = SHARED / key / (channel + ".png")
    image = bpy.data.images.load(str(file), check_existing=False)
    if channel != "basecolor":
        image.colorspace_settings.name = "Non-Color"
    image.scale(width, height)
    result = np.empty((height, width, 4), dtype=np.float32)
    image.pixels.foreach_get(result.ravel())
    bpy.data.images.remove(image)
    return result


def stone(name, key, *, color=(1, 1, 1), roughness=.88, bands=False):
    rgb = scanned(key, "basecolor", 256, 256).copy()
    rgb[..., :3] *= color
    if bands:
        u,v = np.meshgrid(np.linspace(0, 1, 256), np.linspace(0, 1, 256))
        seam = v*7 + .28*np.sin(u*tau) + .13*np.sin(u*tau*3 + v*5)
        separation = np.exp(-((seam - np.rint(seam)) / .097)**2)
        rgb[..., :3] *= (1.02 + .10*np.sin(seam*tau) - .23*separation)[..., None]
        # Every module uses the same clamped texel at both horizontal ends.
        rgb[:, -1] = rgb[:, 0]
    normal = scanned(key, "normal", 256, 256).copy()
    if bands:
        normal[:, -1] = normal[:, 0]
    surface = plain(name, (1, 1, 1), roughness)
    surface.use_backface_culling = True
    return maps(surface, image_texture(name + " pigment", np.clip(rgb, 0, 1)),
                image_texture(name + " relief", normal, color=False))


def mineral(name, color, roughness, metal):
    raw = scanned("terrain_dry_rock", "basecolor", 256, 256)
    rgb = raw.copy()
    u, v = np.meshgrid(np.linspace(0, 1, 256), np.linspace(0, 1, 256))
    light = raw[..., :3] @ np.asarray((.2126,.7152,.0722))
    vein = .40*light + .095*np.sin(41*u+25*v) + .058*np.cos(119*u-89*v) + .031*np.cos(229*u+167*v)
    fill = np.clip((vein-.050)/.23,.07,.91)[..., None]
    flecks = np.asarray(color)*(0.68 + .47*light[..., None] + .10*np.sin(61*u+31*v)[..., None])
    rgb[..., :3] = np.clip((1-fill)*raw[..., :3]*.82 + fill*flecks,0,1)
    surface = plain(name, (1, 1, 1), roughness, metal)
    surface.use_backface_culling = True
    normal = scanned("terrain_dry_rock", "normal", 256, 256)
    return maps(surface, image_texture(name + " flecked ore", rgb), image_texture(name + " vein relief", normal, color=False))


def shore(name, variant):
    width, height = 384, 192
    x,y = np.meshgrid(np.linspace(-1, 1, width), np.linspace(-1, 1, height))
    rgb = scanned("terrain_gravel", "basecolor", width, height).copy()
    shore_axis = y + (.11+.04*variant)*np.sin(x*4 + variant) + .06*np.sin(x*9-y*4)
    distance = np.sqrt((x*.99)**2 + (shore_axis*1.13)**2) + .027*np.sin(18*x + 11*y)
    edge = np.clip((1.02 - distance) / .25, 0, 1) * np.clip((1 - abs(x))*24, 0, 1) * np.clip((1 - abs(y))*24, 0, 1)
    wet = np.clip((shore_axis + .55) / .60, 0, 1)
    rgb[..., :3] *= (.68 + .31*wet[..., None])*np.asarray((.96,.97,.94))
    rgb[..., 3] = edge*edge*(3-2*edge)
    normal = scanned("terrain_gravel", "normal", width, height)
    surface = plain(name, (1, 1, 1), .90)
    surface.use_backface_culling = True
    return maps(surface, image_texture(name + " feathered edge", rgb),
                image_texture(name + " relief", normal, color=False), alpha=True)


def fiber(name, low, high, *, two_sided=True):
    x,y = np.meshgrid(np.linspace(0, 1, 96), np.linspace(0, 1, 128))
    rng = np.random.default_rng(sum(map(ord, name)))
    band = .70*y + .30*y*y
    pigment = np.asarray(low) + block(band) * (np.asarray(high) - low)
    relief = .93 + .10*np.cos((x-.5)*tau) + .10*np.sin(55*x-3*y) + .08*np.sin(111*x+13*y)
    relief += rng.normal(0, .025, x.shape)
    data = np.dstack((np.clip(pigment*block(relief), 0, 1), np.ones_like(y)))
    surface = maps(plain(name, (1, 1, 1), .88), image_texture(name + " longitudinal fibers", data))
    surface.use_backface_culling = not two_sided
    return surface


def block(values):
    return values[..., None]
