"""Blackwood pollard, standard and windswept oak from shared branch skeletons.

A forest interior keeps the leader and every major bough. Its wider fans are
sampled from the edge model, not regrown from another random sequence.
"""

from math import cos, sin, tau
from random import Random

from mathutils import Vector

from artisan_nature_sprays import BentCrown
from heartwood import branch as bough, interpolate, leader as fluted_leader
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
    fluted_leader("oak", variant, interior, [Vector(p[:3]) for p in samples],
                  radius*.86, "wood_bark")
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
        base = interpolate(spine, spine[source].z + max(.0, .26-.042*branch))
        reach = (1.69,1.44,1.53)[variant]*(1-.35*t)*rng.uniform(.83,1.09)
        lift = rng.uniform(.60,.88)-.21*t + .13*(1-t)
        wind = (-.24-.19*t if variant==2 else .025)*Vector((1,0,0))
        knee = base + out*reach*.37 + side*rng.uniform(-.23,.19) + UP*lift*.48
        elbow = base + out*reach*.71 + UP*lift*.64 + side*rng.uniform(-.12,.22) + wind*.37
        tip = base + out*reach + UP*lift + side*rng.uniform(-.17,.18) + wind
        thickness = radius*(.53-.21*t)
        if interior:
            limb("Crown support", [base,elbow,tip], [thickness,thickness*.52,.012],
                 "wood_bark", sides=4)
        else:
            heel = base.lerp(knee, .29) - UP*thickness*.22
            collar = base.lerp(knee, .54) + UP*thickness*.31
            bough("Rising limb", [base,heel,collar,knee,elbow,tip],
                  [thickness*.78,thickness*1.27,thickness*.91,thickness*.76,thickness*.46,.011],
                  "wood_bark", sides=8)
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
