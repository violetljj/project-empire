"""Arched wood and redcurrant trusses for the Blackwood understorey."""

from math import cos, sin, tau
from random import Random

from mathutils import Vector
import numpy as np

from artisan_nature_sprays import BentCrown
from foliage import image_texture
from mesh import UV_SURFACE, mesh, plain, tube
from nature_tree import limb


def ripening():
    """From dark garnet to a warm, still ripening pink. One draw for the lot."""
    pigments = np.array([[.50, .045, .102], [.63, .086, .088],
                         [.72, .123, .094], [.78, .229, .111]], np.float32)
    u, v = np.meshgrid(np.arange(128)/128, np.arange(512)/128)
    t = v % 1.
    mottling = np.random.default_rng(772).normal(size=u.shape)
    fine = np.sin(t*24. + u*tau*5.) + np.sin(v*37. - u*tau*7.)
    bloom = .82 + .24*np.sin(t*tau*.5) + .062*mottling + .038*fine
    bloom -= .31*np.exp(-((t-.85)/.09)**2)
    fruit = pigments[v.astype(int)]*bloom[..., None]
    fruit[mottling > 2.12] += (.10,.085,.037)
    surface = plain("Redcurrant bloom", (1,1,1), .51)
    graph = surface.node_tree
    colour = graph.nodes.new("ShaderNodeTexImage")
    colour.image = image_texture("Redcurrant skin", np.dstack((np.clip(fruit, 0, 1), np.ones_like(t))))
    graph.links.new(colour.outputs["Color"], graph.nodes["Principled BSDF"].inputs["Base Color"])
    return surface


def currant(position, radius, skin, calyx, dye):
    # Rounded skin with a flattened distal end. The last ring carries the dried calyx.
    rings = ((.77,.63), (0,1), (-.74,.68))
    vertices = [position + Vector((0,0,radius))]
    faces = []
    for level, (height, width) in enumerate(rings):
        for i in range(6):
            a = tau*i/6
            vertices.append(position + radius*Vector((width*cos(a),width*sin(a),height)))
            k = level*6+1
            p, q = k+i, k+(i+1)%6
            if level == 0:
                faces.append((0,p,q))
            else:
                faces.append((p-6,p,q,q-6))
    bottom = position - Vector((0,0,.96*radius))
    for i in range(6):
        faces.append((13+i,len(vertices),13+(i+1)%6))
    vertices.append(bottom)
    data = mesh("Waxed currant", vertices, faces, skin, smooth=True, auto_uv=False).data
    uv = data.uv_layers.new(name=UV_SURFACE)
    for poly in data.polygons:
        # The two poles share the U midpoint of their triangle, not its seam.
        spokes = [(i-1)%6 for i in poly.vertices if 0 < i < 19]
        seam = 5 in spokes and 0 in spokes
        for loop in poly.loop_indices:
            index = data.loops[loop].vertex_index
            u = (index-1)%6
            if index in (0,19):
                u = 5.5 if seam else min(spokes)+.5
            elif u == 0 and seam:
                u = 6
            z = (vertices[index].z-position.z)/radius
            uv.data[loop].uv = (u/6, (dye+.5+.446*z)*.25)
    calyx_points = [bottom-Vector((0,0,.143*radius))]
    for i in range(4):
        a = tau*i/4
        calyx_points.append(bottom + radius*Vector((.29*cos(a),.29*sin(a),.138)))
    mesh("Dried blossom end", calyx_points,
         [(0,1+(i+1)%4,1+i) for i in range(4)], calyx)


def truss(tip, out, across, rng, pigments, crown, count):
    twig, skin = pigments
    up = Vector((0,0,1))
    # Carry the fruit on the outside of the bush, not beyond its silhouette.
    # A fresh pair of sprays rises from the knuckle over the drooping raceme.
    drift = rng.uniform(-.079, .079)
    shoulder = tip + out*.074 + up*rng.uniform(.082,.141)
    joint = shoulder + out*.073 + across*drift*.55 + up*.014
    lower = joint + out*rng.uniform(.025,.078) + across*drift - up*(.037*(count-1))
    limb("Crooked fruiting shoot", [tip, shoulder, joint, lower],
         [.013, .010, .008, .004], twig, sides=5)
    for side in (-1, 1):
        path = across*(side*rng.uniform(.109,.158)) + out*.055 + up*rng.uniform(.036,.097)
        crown.blade(shoulder, path, .171, .32*side, variant=3)
    # Stagger the fruit around the axis; the berries at the tip ripen last.
    phase = rng.uniform(-.8,.8)
    for i in range(count):
        t = i/(count-1)
        start = joint.lerp(lower, t)
        angle = phase + i*2.41 + rng.uniform(-.13,.13)
        radial = (across*cos(angle) + out*sin(angle))*(.054-.019*t)
        center = start + radial - up*(.038+.025*t)
        size = rng.uniform(.038,.047)*(1-.26*t)
        tube("Fruit pedicel", [start,center], .0055, twig, sides=3)
        dye = min(3, int(1.84*t+2.02*rng.random()))
        currant(center, size, skin, twig, dye)


def build_thicket(berry):
    rng = Random(87 if berry else 47)
    crown = BentCrown()
    if berry:
        pigments = (plain("Warm brown currant stem", (.151,.084,.018), .78), ripening())
    up = Vector((0,0,1))
    # Three tiers: young vertical shoots, bent outer canes and lower lateral sprays.
    fruiting = []
    for i in range(15):
        angle = i*2.399963+rng.uniform(-.18,.18)
        out = Vector((cos(angle),sin(angle),0))
        across = up.cross(out)
        tier = i%3
        r = (.18,.41,.47)[tier] + rng.uniform(-.052,.068)
        h = (.742,.56,.33)[tier] + .067*sin(angle*1.9+.92) + rng.uniform(-.063,.053)
        root = out*rng.uniform(.021,.087) + up*.012
        base = root + out*(r*.22) + up*(h*.52) + across*rng.uniform(-.045,.045)
        fork = out*(r*.69) + up*(h*.90) + across*rng.uniform(-.061,.061)
        tip = out*r + up*h
        limb("Bowed coppice cane", [root,base,fork,tip],
             [.025,.018,.011,.004], "wood_bark", sides=5 if berry else 4)
        for j in range(11 if berry else 9):
            branch = fork.lerp(tip, j/10) if j>=2 else base.lerp(fork,.57)
            yaw = j*2.399963 + rng.uniform(-.42,.42)
            path = (out*(cos(yaw)+.32) + across*sin(yaw) +
                    up*rng.uniform(-.87,1.10)).normalized()
            length = rng.uniform(.188,.335) * (1 if berry else 1.11)
            crown.blade(branch, path*length, length*rng.uniform(.68,.94), rng.uniform(-1.23,1.23))
        if berry and i in (0,1,4,6,8,10,13):
            fruiting.append((tip,out,across))
        if berry and tier == 2:
            # The old wood shades a second, ankle-high fan of larger leaves.
            for side in (-1, 1):
                crown.blade(base, out*.26 + across*(.19*side) - up*.034,
                            .28, .42*side, variant=0)
    for i, (tip, out, across) in enumerate(fruiting):
        truss(tip, out, across, rng, pigments, crown, (5, 7, 6, 5, 5, 7, 6)[i])
    crown.finish("berry" if berry else "shrub")
