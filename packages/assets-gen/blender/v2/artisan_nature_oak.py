"""Blackwood pollard, standard and windswept oak from shared branch skeletons.

A forest interior keeps the leader and every major bough. Its wider fans are
sampled from the edge model, not regrown from another random sequence.
"""

from math import cos, sin, tau
from random import Random

from mathutils import Vector

from artisan_nature_sprays import BentCrown
from mesh import UV_SURFACE, mesh
from nature_tree import limb


UP = Vector((0,0,1))


def oak_key(variant):
    return ("oak_tree", "oak_tree_v2", "oak_tree_v3")[variant]


def leader(variant, interior):
    lean = (.12,.39,-.31)[variant]
    radius = (.251,.212,.194)[variant]
    # The foot spirals into fluted buttresses. A dogleg carries the high fork.
    samples = [(0, 0, 0, 1.47), (.04,-.026,.19,1.12),
               (.074,-.031,.43,.95), (.49*lean,.063,.72,.81),
               (.96*lean,.09,1.08,.69), (.73*lean,-.024,1.42,.51),
               (1.20*lean,-.065,1.76,.33), (1.14*lean,.025,2.20,.078)]
    levels = [0,2,4,5,7] if interior else range(len(samples))
    width = 8 if interior else 16
    points, faces = [], []
    for j, level in enumerate(levels):
        x,y,z,size = samples[level]
        for i in range(width):
            angle = tau*i/width + z*.28
            flute = .16*sin(angle*6-z*2.3) + .09*sin(angle*3)
            r = radius*size*(1+flute/(1+z*1.6))
            points.append((x+r*cos(angle), y+r*sin(angle)*.89, z))
            if j:
                p = (j-1)*width
                a,b = p+i,p+(i+1)%width
                faces.append((a,b,b+width,a+width))
    faces.extend((tuple(range(width))[::-1],tuple(range(len(points)-width,len(points)))))
    trunk = mesh("Fluted oak leader", points, faces, "wood_bark", smooth=True, auto_uv=False)
    # Keep the bark grooves continuous as the trunk twists, with one hidden seam.
    uv = trunk.data.uv_layers.new(name=UV_SURFACE)
    for face in trunk.data.polygons:
        seam = {0,width-1}.issubset(i%width for i in face.vertices)
        for loop in face.loop_indices:
            index = trunk.data.loops[loop].vertex_index
            side = index%width
            if seam and side == 0:
                side = width
            x,y,z = points[index]
            uv.data[loop].uv = (x,y) if len(face.vertices)>4 else (side/width*1.45,z)
    if not interior:
        for i in range(6):
            angle = tau*i/6 + .22
            direction = Vector((cos(angle),sin(angle),0))
            reach = .49+.083*sin(angle*5.2)
            mid = direction*reach*.61 + UP*.088
            limb("Spreading buttress", [direction*.10+UP*.39,mid,direction*reach+UP*.014],
                 [radius*.55,.092,.013], "wood_bark", sides=6)
    return [Vector(p[:3]) for p in samples], radius


def oak(variant, interior=False):
    rng = Random(919+311*variant)
    spine, radius = leader(variant, interior)
    crown = BentCrown()

    def fan(anchor, breadth, count, kept, rise):
        # Consume a full spray at both detail levels. That keeps the forks, twig
        # endpoints and outer drape in lockstep at the instant a stand opens.
        phase = rng.uniform(0,tau)
        for i in range(count):
            a = phase+i*2.399963+rng.uniform(-.22,.22)
            direction = Vector((cos(a),sin(a),rng.uniform(-.76,.86)+rise)).normalized()
            offset = Vector((sin(a)*.092,cos(a)*.089,rng.uniform(-.11,.15)))
            root = anchor + breadth*(offset - direction*rng.uniform(.15,.31))
            size = breadth*rng.uniform(.43,.73)
            width = breadth*rng.uniform(.36,.57)
            bend = rng.uniform(-1.24,1.24)
            if not interior or i < kept:
                if interior:
                    root -= direction*size*.086
                    size *= 1.18
                    width *= 1.37
                grade = max(0, min(3, int(root.z*.86 + direction.z + .61*sin(i*5))))
                crown.blade(root, direction*size, width, bend, variant=grade)

    for branch in range(8):
        t = branch/8
        angle = branch*2.399963 + variant*.46 + rng.uniform(-.21,.21)
        out = Vector((cos(angle),sin(angle),0))
        side = UP.cross(out)
        # Low broad crowns, a higher fork, and a wind-pruned side for the three silhouettes.
        source = (2,3,3,4,4,5,5,6)[branch]
        base = spine[source]
        reach = (1.69,1.44,1.53)[variant]*(1-.35*t)*rng.uniform(.83,1.09)
        lift = rng.uniform(.60,.88)-.21*t
        wind = (-.24-.19*t if variant==2 else .025)*Vector((1,0,0))
        knee = base + out*reach*.37 + side*rng.uniform(-.23,.19) + UP*lift*.48
        elbow = base + out*reach*.71 + UP*lift*.64 + side*rng.uniform(-.12,.22) + wind*.37
        tip = base + out*reach + UP*lift + side*rng.uniform(-.17,.18) + wind
        thickness = radius*(.53-.21*t)
        if interior:
            limb("Crown support", [base,elbow,tip], [thickness,thickness*.52,.012],
                 "wood_bark", sides=4)
        else:
            limb("Rising limb", [base,knee,elbow,tip],
                 [thickness,thickness*.76,thickness*.46,.011], "wood_bark", sides=7)
        fan(tip, rng.uniform(1.04,1.28), 21, 7, .11)
        fan(knee.lerp(elbow,.46)+UP*.12,1.19,14,5,.30)
        for sign in (-1,1):
            foot = elbow.lerp(tip,.46 if sign>0 else .16)
            end = foot + out*.15 + side*sign*rng.uniform(.38,.53) + UP*rng.uniform(-.23,.25)
            if not interior:
                mid = foot.lerp(end,.51) + out*.067
                limb("Oak branchlet", [foot,mid,end], [.043,.022,.006], "wood_bark", sides=4)
            fan(end,rng.uniform(.71,.96),10,3,-.19)
    fan(spine[-1],1.36,27,8,.18)
    fan(spine[-2]+Vector((-.31,.14,.08)),1.24,21,6,.23)
    fan(spine[-2]+Vector((.29,-.28,-.04)),1.27,21,6,.14)
    crown.finish("oak")
