"""Blackwood currants, with red fruit carried on the outer leafy shoots."""

from math import cos, sin, tau
from random import Random

from mathutils import Vector
from mathutils.bvhtree import BVHTree
import numpy as np

from foliage import Crown, image_texture
from mesh import plain, profile_z, tube
from nature_tree import limb


def dress_foliage(canopy):
    mesh = canopy.data
    normals = []
    for vertex in mesh.vertices:
        up = Vector((vertex.co.x * .45, vertex.co.y * .45, 1)).normalized()
        if up.dot(vertex.normal) < 0:
            up.negate()
        normals.append(vertex.normal.lerp(up, .66).normalized())
    mesh.normals_split_custom_set_from_vertices(normals)

    tree = mesh.materials[0].node_tree
    shader = tree.nodes.get("Principled BSDF")
    scan = shader.inputs["Base Color"].links[0].from_node
    width, height = scan.image.size
    pixels = np.empty((height, width, 4), np.float32)
    scan.image.pixels.foreach_get(pixels.ravel())
    rgb = pixels[..., :3]
    opaque = pixels[..., 3] > .52
    twigs = opaque & (rgb[..., 0] > rgb[..., 1])
    tone = rgb @ np.array([.213, .715, .072], np.float32)
    blade = np.clip((tone - .080) / .174, 0, 1)
    shaded = np.array([.081, .144, .023], np.float32)
    tip = np.array([.174, .263, .060], np.float32)
    foliage = shaded + blade[..., None] * (tip - shaded)
    foliage[twigs] = (.122, .090, .037)
    # Colour under the transparent perimeter keeps the alpha edge from picking up black.
    foliage[~opaque] = np.median(foliage[opaque], axis=0)
    rgb[:] = 1.055 * foliage**(1 / 2.4) - .055
    scan.image = image_texture("currant_warm_green_leaves", pixels)
    shader.inputs["Roughness"].default_value = .76
    tree.links.new(scan.outputs["Color"], shader.inputs["Emission Color"])
    shader.inputs["Emission Strength"].default_value = .066


def crown_currants(tip, yaw, sizes, pigments, canopy):
    """Raise the fruiting shoots into daylight near the top of the crown."""
    stem, dark_red, ripe_red = pigments
    out = Vector((cos(yaw), sin(yaw), 0))
    across = Vector((-out.y, out.x, 0))
    base = tip * .69
    points = [out * (.234 + .043*i) + across * (.018 if i % 2 == 0 else -.018) for i in range(len(sizes))]
    heights = []
    for point in points:
        hit, _, _, _ = canopy.ray_cast(Vector((point.x,point.y,1.25)), Vector((0,0,-1)))
        heights.append(hit.z if hit is not None else tip.z)
    centers = []
    for i, (point, radius) in enumerate(zip(points, sizes, strict=True)):
        point.z = max(heights[i], max(heights)-.042) + radius*.28 + .009
        centers.append(point)
    stalk = [base, Vector((centers[0].x,centers[0].y,centers[0].z-.042))]
    stalk.extend(point - Vector((0,0,.014)) - across * .012 for point in centers)
    tube("Curved currant raceme on a top shoot", stalk, .006, stem, sides=5)
    for i, (center, radius) in enumerate(zip(centers, sizes, strict=True)):
        hanger = stalk[i+2]
        tube("Slender fruit pedicel", [hanger, center + Vector((0, 0, .021))], .0042, stem, sides=4)
        x, y, z = center
        profile_z("Ripe red currant", [(radius*.29,z-radius),(radius*.82,z-radius*.63),
                  (radius,z-radius*.08),(radius*.84,z+radius*.55),(radius*.31,z+radius*.78)],
                  dark_red if i % 2 == 0 else ripe_red, center=(x,y), sides=7, cap=True)


def build_berry_bush():
    rng = Random(87)
    crown = Crown()
    twig = plain("Warm brown currant stem", (.145,.086,.027), .88)
    ripe = plain("Ripe dark currant skin", (.215,.012,.011), .54)
    red = plain("Sun-ripened currant skin", (.273,.018,.012), .55)
    fruit_boughs = {1:(.031,.028,.026), 7:(.030,.032,.026), 11:(.029,.026)}
    fruiting = []
    for i in range(14):
        angle = i * 2.399963
        radius = rng.uniform(.20,.53)
        height = rng.uniform(.32,.68)
        if i in fruit_boughs:
            radius = (.48,.51,.47)[i % 3]
            height = (.62,.68,.61)[i % 3]
        tip = Vector((cos(angle)*radius, sin(angle)*radius, height))
        limb("Splayed currant bough", [(0,0,.003),(tip.x*.39,tip.y*.39,height*.42),tip],
             [.024,.013,.0045], "wood_bark", sides=5)
        if i in fruit_boughs:
            inner = tip - Vector((cos(angle)*.068, sin(angle)*.068, .008))
            crown.cluster(inner,.48,rng,11,drop=.54)
            fruiting.append((tip, angle, fruit_boughs[i]))
        else:
            crown.cluster(tip,.53,rng,11,drop=.54)
    for i in range(3):
        angle = i * tau / 3 - .32
        crown.cluster((cos(angle)*.19, sin(angle)*.20, .64 + .035*i),.50,rng,12,drop=.46)
    canopy = BVHTree.FromPolygons(crown.points, crown.faces)
    for tip, angle, sizes in fruiting:
        crown_currants(tip, angle, sizes, (twig, ripe, red), canopy)
    dress_foliage(crown.finish("berry"))
