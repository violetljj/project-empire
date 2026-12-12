"""Arched wood and redcurrant trusses for the Blackwood understorey."""

from math import cos, sin, tau
from random import Random

from mathutils import Vector

from artisan_nature_sprays import BentCrown
from mesh import mesh, plain, tube
from nature_tree import limb


def currant(position, radius, skin, calyx):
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
    mesh("Glossy currant", vertices, faces, skin, smooth=True)
    calyx_points = [bottom-Vector((0,0,.143*radius))]
    for i in range(4):
        a = tau*i/4
        calyx_points.append(bottom + radius*Vector((.29*cos(a),.29*sin(a),.138)))
    mesh("Dried blossom end", calyx_points,
         [(0,1+(i+1)%4,1+i) for i in range(4)], calyx)


def truss(tip, out, across, rng, pigments, count):
    twig, garnet, red = pigments
    # Fruit weighs down the unsupported tip: each pedicel meets the same arching cane.
    shoulder = tip + out*.097 + Vector((0,0,.102))
    joint = shoulder + out*.053 - Vector((0,0,.013))
    lower = joint + out*.036 - Vector((0,0,.122))
    tube("Crooked fruiting shoot", [tip, shoulder, joint, lower], .006, twig, sides=4)
    for i in range(count):
        sign = 1 if i%2 else -1
        start = joint.lerp(lower, i/max(count-1,1))
        center = start + across*(sign*.041) + out*(.023 if i<2 else -.007)
        center.z -= .03
        size = rng.uniform(.037,.044) * (1-.038*i)
        tube("Fruit pedicel", [start,center], .004, twig, sides=3)
        currant(center, size, garnet if rng.random()<.38 else red, twig)


def build_thicket(berry):
    rng = Random(87 if berry else 47)
    crown = BentCrown()
    if berry:
        pigments = (plain("Warm brown currant stem", (.115,.062,.022), .85),
                    plain("Ripe dark currant skin", (.254,.009,.011), .38),
                    plain("Sun-ripened currant skin", (.379,.017,.012), .39))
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
        if berry and i in (0,1,4,6,10,13):
            fruiting.append((tip,out,across))
    for i, (tip, out, across) in enumerate(fruiting):
        truss(tip, out, across, rng, pigments, 3 if i%3==2 else 4)
    crown.finish("berry" if berry else "shrub")
