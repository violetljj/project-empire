"""Muted vegetation surfaces and scanned rock/gravel for the terrain props."""

from functools import lru_cache
from math import cos, pi, sin, tau
from pathlib import Path
from random import Random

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
    size = 256
    raw = scanned("terrain_dry_rock", "basecolor", size, size)
    rgb = raw.copy()
    u, v = uv_grid(size)
    light = raw[..., :3] @ np.asarray((.2126, .7152, .0722))
    grit = .40*light + .095*np.sin(41*u+25*v) + .058*np.cos(119*u-89*v) + .031*np.cos(229*u+167*v)
    fill = np.clip((grit-.057)/.20,.08,.96)[..., None]
    flecks = np.asarray(color)*(0.78 + .53*light[..., None] + .16*np.sin(61*u+31*v)[..., None])
    rgb[..., :3] = np.clip((1-fill)*raw[..., :3]*.85 + fill*flecks,0,1)
    surface = plain(name, (1, 1, 1), roughness, metal)
    surface.use_backface_culling = True
    normal = scanned("terrain_dry_rock", "normal", 256, 256)
    return maps(surface, image_texture(name + " flecked ore", rgb), image_texture(name + " vein relief", normal, color=False))


def exposed_ledge():
    name = "Natural rock and dry dust on the cliff crest"
    size = 256
    u, v = uv_grid(size)
    stone_pixels = .59 * scanned("terrain_cliff", "basecolor", size, size)
    stone_pixels += .41 * scanned("terrain_dry_rock", "basecolor", size, size)
    dust = scanned("terrain_dry_litter", "basecolor", size, size)
    crust = .053*np.cos(tau*(2*u+v)) + .033*np.sin(tau*(3*v-u)) + .027*np.cos(tau*(9*u+11*v))
    wear = np.clip(.23 + 4*crust + .42*(dust[..., 0]-stone_pixels[..., 0]), 0, .73)
    rgb = stone_pixels.copy()
    rock_tint = np.asarray((.94,.958,.928))
    rgb[..., :3] = rock_tint*rgb[..., :3]*(1-block(wear)) + dust[..., :3]*block(wear)
    normal = scanned("terrain_cliff", "normal", size, size).copy()
    # Every orientation of the tile shares the same texture signal on its edge.
    # The blend occupies less than a handspan in world space.
    d = np.minimum(np.minimum(u, 1-u), np.minimum(v, 1-v))
    edge = block(np.clip(d/.047, 0, 1))
    cross = np.where(np.minimum(u,1-u) < np.minimum(v,1-v), v, u)
    seam = block(.89 + .034*np.cos(tau*cross) + .025*np.cos(13*tau*cross))
    rgb[..., :3] = rgb[..., :3]*edge + np.array((.45,.423,.369))*seam*(1-edge)
    normal[..., :3] = normal[..., :3]*edge + np.array((.5,.5,1))*(1-edge)
    surface = plain(name, (1,1,1), .91)
    surface.use_backface_culling = True
    return maps(surface, image_texture(name + " base", rgb), image_texture(name + " relief", normal, color=False))


def shrub_spray(name, seed, colors):
    """Thin veins and elliptical leaves distributed along several irregular shoots."""
    size = 256
    x, y = uv_grid(size)
    rng = Random(seed)
    bright, shade = np.asarray(colors, dtype=np.float32)
    rgb = np.zeros((size, size, 4), np.float32)
    rgb[..., :3] = shade

    def stem(x0, y0, x1, y1, width):
        dx, dy = x1-x0, y1-y0
        t = np.clip(((x-x0)*dx+(y-y0)*dy)/(dx*dx+dy*dy), 0, 1)
        distance = (x-x0-t*dx)**2 + (y-y0-t*dy)**2
        rgb[distance < (width*(1-.52*t))**2] = (.215,.17,.097,1)

    def leaf(x0, y0, angle, length, width):
        across = (y-y0)*cos(angle) - (x-x0)*sin(angle)
        along = ((x-x0)*cos(angle)+(y-y0)*sin(angle))/length
        progress = np.clip(along,0,1)
        contour = np.sin(pi*progress)**.67 * (1.09-.31*progress)
        contour *= .986+.014*np.cos(progress*68)
        inside = (along > 0) & (along < 1) & (np.abs(across) < width*contour)
        vein = .17*np.exp(-abs(across)/.0031)
        seam = .065*np.cos(107*progress-23*abs(across)/width)*np.exp(-abs(across)/width)
        s = .75 + .17*progress + .085*np.sin(253*x+181*y) + vein + seam
        pigment = shade + rng.uniform(.43, 1.08)*(bright-shade)
        rgb[inside,:3] = np.clip(block(s[inside])*pigment, 0, 1)
        rgb[inside,3] = 1

    stem(.50,.00,.52,.83,.007)
    for side in (-1,1):
        for j in range(4):
            start_y=.19+.155*j
            start_x=.50+.02*j/4
            end_x=start_x+side*(.37-.052*j)
            end_y=start_y+.235-.014*j
            stem(start_x,start_y,end_x,end_y,.0048)
            for i in range(3):
                t=(i+.55)/3.25
                px,py=start_x+t*(end_x-start_x),start_y+t*(end_y-start_y)
                turn=1.3 if side<0 else .44
                theta=turn+(.86 if i%2 else -.51)+rng.uniform(-.19,.17)
                if side < 0:
                    theta+=.62
                length=min(rng.uniform(.125,.21)*(1-.07*j), .94-py)
                leaf(px,py,theta,length,rng.uniform(.033,.056)*(1-.07*j))
    for i in range(5):
        leaf(.50+.005*i,.40+.106*i,pi*.5+(-1)**i*.60,.16-.013*i,.047-.004*i)

    surface = maps(plain(name, (1,1,1), .84), image_texture(name + " cutout", rgb))
    tree = surface.node_tree
    image = next(node for node in tree.nodes if node.type == "TEX_IMAGE")
    cutoff = tree.nodes.new("ShaderNodeMath")
    cutoff.operation = "GREATER_THAN"
    cutoff.inputs[1].default_value = .5
    tree.links.new(image.outputs["Alpha"], cutoff.inputs[0])
    tree.links.new(cutoff.outputs[0], tree.nodes["Principled BSDF"].inputs["Alpha"])
    return surface


def uv_grid(size):
    return np.meshgrid(np.linspace(0,1,size,dtype=np.float32),np.linspace(0,1,size,dtype=np.float32))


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
