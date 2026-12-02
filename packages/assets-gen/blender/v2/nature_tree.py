"""Scots pine silhouettes and sunlit foliage for the Blackwood slice."""

from math import cos, sin, tau
from random import Random

import bpy
from mathutils import Vector
import numpy as np

from foliage import Crown, image_texture
from mesh import mesh


def limb(label, centers, radii, bark, sides=8):
    points, faces = [], []
    centers = [Vector(center) for center in centers]
    for i, (point, radius) in enumerate(zip(centers, radii, strict=True)):
        direction = (centers[min(i+1,len(centers)-1)] - centers[max(i-1,0)]).normalized()
        across = direction.cross(Vector((0,1,0)))
        if across.length < .02:
            across = direction.cross(Vector((1,0,0)))
        across.normalize()
        up = direction.cross(across)
        points.extend(point + radius * (across*cos(tau*j/sides) + up*sin(tau*j/sides)) for j in range(sides))
        if i:
            start = (i-1)*sides
            for j in range(sides):
                k = (j+1) % sides
                faces.append((start+j,start+k,start+k+sides,start+j+sides))
    faces.extend((tuple(range(sides))[::-1],tuple(range(len(points)-sides,len(points)))))
    return mesh(label,points,faces,bark,smooth=True)


class TreeCrown(Crown):
    def spray(self, anchor, diameter, rng, count, *, bias, vertical):
        """Hang branch cards in separate fans, leaving light between the outer tips."""
        anchor = Vector(anchor)
        for index in range(count):
            angle = index * 2.399963 + rng.uniform(-.19,.19)
            axis = Vector((cos(angle),sin(angle),rng.uniform(-.61,.69)*vertical+bias)).normalized()
            distance = rng.uniform(.42,.69) * diameter
            root = anchor - axis * diameter * rng.uniform(.19,.32)
            root.z += diameter * rng.uniform(-.18,.20) * vertical
            self.blade(root, axis*distance, diameter*rng.uniform(.38,.57), rng.uniform(-.88,.88))

    def finish(self, species):
        super().finish(species)
        foliage = bpy.data.objects[f"{species.title()} branch spray billboards"].data
        normals = []
        normal_weight = .49 if species == "pine" else .73
        for vertex in foliage.vertices:
            vertical = Vector((vertex.co.x*.20, vertex.co.y*.20, .94)).normalized()
            if vertex.normal.dot(vertical)<0:
                vertical.negate()
            normals.append(vertex.normal.lerp(vertical,normal_weight).normalized())
        # Smooth the volume across overlapping cards without changing their alpha outline.
        foliage.normals_split_custom_set_from_vertices(normals)
        surface = bpy.data.materials[f"{species.title()} alpha-cut foliage"]
        shader = surface.node_tree.nodes.get("Principled BSDF")
        texture = shader.inputs["Base Color"].links[0].from_node
        width, height = texture.image.size
        pixels = np.empty((height,width,4),dtype=np.float32)
        texture.image.pixels.foreach_get(pixels.ravel())
        rgb = pixels[..., :3]
        leaf = pixels[...,3] > .52
        linear = np.where(rgb <= .04045, rgb / 12.92, ((rgb + .055) / 1.055)**2.4)
        luminance = np.array([.2126,.7152,.0722],dtype=np.float32)
        if species == "pine":
            # Treat the source as a needle pattern. Its old pigment was too dark to
            # serve as base colour under directional light and the ground shadow.
            progress = np.linspace(0,1,height,dtype=np.float32)[:,None,None]
            interiors = np.array([.058,.101,.031],dtype=np.float32)
            tips = np.array([.125,.197,.060],dtype=np.float32)
            tone = linear @ luminance
            variation = np.clip((tone/np.median(tone[leaf]))**.47,.72,1.24)
            lit = (interiors+(tips-interiors)*progress**1.17)*variation[...,None]
            twig = leaf & (rgb[...,0] > rgb[...,1])
            lit[twig] = linear[twig]*2.45
        else:
            warm = linear*np.array([1.15,1,.84],dtype=np.float32)
            gain = 1.5*((linear[leaf] @ luminance).mean()/(warm[leaf] @ luminance).mean())
            lit = np.clip(warm*gain,0,1)
        rgb[:] = np.where(lit <= .0031308,12.92*lit,1.055*lit**(1/2.4)-.055)
        # Texture filtering at an alpha-cut edge needs leaf colour on both sides.
        rgb[~leaf] = np.median(rgb[leaf], axis=0) * .92
        texture.image = image_texture(species+"_sunlit_branch_cutout",pixels)
        shader.inputs["Roughness"].default_value = .72 if species == "pine" else .79
        if species == "pine":
            # Low textured fill carries needle colour through shade in the exported material.
            surface.node_tree.links.new(texture.outputs["Color"],shader.inputs["Emission Color"])
            shader.inputs["Emission Strength"].default_value = .045


def roots(rng, spread, radius, bark):
    for i in range(6):
        angle = i*tau/6 + rng.uniform(-.31,.31)
        x, y = cos(angle)*spread*rng.uniform(.75,1.18), sin(angle)*spread
        limb("Grounded irregular flare",[(x*.12,y*.12,.18),(x*.56,y*.58,.067),(x,y,.018)],
             [radius*.61,radius*.39,.014],bark,sides=7)


def oak(variant):
    rng = Random(953 + 187*variant)
    root = (.258,.238,.275)[variant]
    spread = (1.63,1.68,1.58)[variant]
    drift = (.10,.37,-.24)[variant]
    bark = "wood_bark"
    roots(rng,.54,root,bark)
    limb("Short buttressed oak trunk",[(0,0,0),(.035,-.01,.27),(drift*.51,.045,.66),
         (drift,.08,1.25),(drift*1.29,0,1.94),(drift*1.69,-.09,2.20)],
         [root*1.28,root,.82*root,.59*root,.29*root,.023],bark,sides=12)
    crown = TreeCrown()
    tips = []
    for i in range(8):
        angle = i*2.399963 + rng.uniform(-.27,.28)
        x,y = cos(angle),sin(angle)
        t = i/8
        length = spread*(1-.21*t)*rng.uniform(.80,1.17)
        base = .60 + .80*t + rng.uniform(-.08,.10)
        spread_z = .64 + rng.uniform(-.19,.14) - .11*t
        origin = Vector((drift*.70,0,base))
        elbow = Vector((x*length*.60+drift*.74,y*length*.56,base+spread_z*.55))
        tip = Vector((x*length+drift*.80,y*length,base+spread_z))
        tips.append((angle%tau,tip))
        limb("Spreading oak bough",[origin,elbow,tip],
             [root*(.63-.26*t),root*(.33-.13*t),.019],bark,sides=8)
        crown.spray(tip,rng.uniform(1.10,1.46),rng,19,bias=.03,vertical=.60)
        crown.spray(elbow.lerp(tip,.38),rng.uniform(.88,1.14),rng,14,bias=.15,vertical=.62)
        crown.spray(elbow.lerp(origin,.27)+Vector((0,0,.17)),.99,rng,12,bias=.12,vertical=.78)
        for side in (-1,1):
            bend = Vector((cos(angle+side*.92)*.44,sin(angle+side*.92)*.43,rng.uniform(-.12,.28)))
            twig = elbow.lerp(tip,.67)
            end = twig + bend
            middle = twig+Vector((bend.x*.56,bend.y*.48,bend.z*.28+.043))
            limb("Oak secondary fork",[twig,middle,end],[.035,.020,.007],bark,sides=5)
            crown.spray(end,rng.uniform(.63,.88),rng,9,bias=-.03,vertical=.69)
    crown.spray((drift*1.33,.01,2.15+.035*variant),1.35,rng,24,bias=.15,vertical=.74)
    crown.spray((drift*.85,-.32,1.65),1.14,rng,19,bias=.11,vertical=.77)
    crown.spray((drift*.61,.21,1.99),1.14,rng,18,bias=.19,vertical=.66)
    radial = [point for _,point in sorted(tips,key=lambda branch:branch[0])]
    for a,b in zip(radial,radial[1:]+radial[:1],strict=True):
        if (a-b).length>.75:
            near = a.lerp(b,.53)
            center = Vector((near.x*.91,near.y*.91,near.z+.19))
            crown.spray(center,.97,rng,12,bias=.06,vertical=.68)
    crown.finish("oak")


def pine(variant):
    height = (3.45,3.92,3.71)[variant]
    rng = Random(441 + 467*variant)
    bark = "wood_bark"
    sway = (-.14,.06,.22)[variant]
    roots(rng,.29,.108,bark)
    limb("Straight Scots pine leader",[(0,0,0),(.01,-.016,.42),(.027,.038,height*.51),
          (sway*.61,.04,height*.79),(sway,.03,height)], [.166,.118,.081,.048,.012],bark,sides=11)
    crown = TreeCrown()
    for floor, elevation in enumerate((.27,.38,.49,.60,.70,.80,.90)):
        fraction = floor/7
        n = 6 if floor < 3 else 5 if floor < 5 else 4
        for j in range(n):
            angle = tau*j/n + floor*.42 + rng.uniform(-.20,.20)
            length = ((1.35,1.17,1.29)[variant]*(1-fraction)**.91+.075)*rng.uniform(.80,1.16)
            x,y = cos(angle),sin(angle)
            base = height*elevation + rng.uniform(-.087,.085)
            root = Vector((sway*fraction,.021,base))
            elbow = Vector((x*length*.46,y*length*.47,base-.13*(1-.50*fraction)))
            tip = Vector((x*length+sway*fraction,y*length,base+.033+.16*fraction))
            limb("Staggered pine whorl",[root,elbow,tip], [.048*(1-fraction)+.010,.025*(1-fraction)+.007,.006],bark,sides=6)
            for k in range(4):
                s = .31+k*.18
                spot = elbow.lerp(tip,s*.88) if k else root.lerp(elbow,.71)
                for side in (-1,1):
                    fork = angle + side*(1.12-.58*s)
                    path = Vector((cos(fork),sin(fork),rng.uniform(-.22,.30)))*(length*.36+.14)
                    crown.blade(spot,path,length*.40+.15,rng.uniform(-.58,.64))
            crown.spray(tip,.39+length*.23,rng,4,bias=.02,vertical=.70)
        if floor<6:
            crown.spray((sway*fraction,.021,height*elevation+.075),.78-.29*fraction,rng,17,
                        bias=.20,vertical=.75)
    crown.spray((sway,.03,height-.10),.61,rng,19,bias=.19,vertical=1.07)
    crown.finish("pine")
