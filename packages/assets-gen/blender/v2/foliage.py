"""Blackwood leaf cards, with individual branch silhouettes and alpha-masked leaves."""

from math import cos, pi, sin, tau
from random import Random

import bpy
from mathutils import Vector
import numpy as np

from mesh import UV_SURFACE, material, mesh, plain


def image_texture(name, pixels, *, color=True):
    height,width,channels = pixels.shape
    picture = bpy.data.images.new(name,width,height,alpha=channels==4)
    picture.colorspace_settings.name = "sRGB" if color else "Non-Color"
    picture.pixels.foreach_set(pixels.astype(np.float32).ravel())
    picture.pack()
    return picture


def leaf_surface(species):
    size=336
    x,y=np.meshgrid(np.linspace(-1,1,size,dtype=np.float32),np.linspace(-1,1,size,dtype=np.float32))
    image=np.empty((size,size,4),np.float32)
    image[:,:,:3] = (.052,.095,.023)
    image[:,:,3] = 0
    pine=species=="pine"
    palette={"oak":(.137,.232,.061),"pine":(.070,.137,.066),"birch":(.173,.282,.082),
             "shrub":(.135,.20,.056),"berry":(.102,.167,.056)}
    color=palette[species]
    rng=Random({"oak":307,"pine":523,"birch":671,"shrub":107,"berry":961}[species])

    def blade(bx,by,angle,length,width,pigment):
        u=(x-bx)*cos(angle)+(y-by)*sin(angle)
        v=(y-by)*cos(angle)-(x-bx)*sin(angle)
        tip=(u>=0)&(u<=length)
        progress=np.clip(u/length,0,1)
        contour=np.sin(pi*progress)**.69
        if species=="oak":
            contour *= .88+.12*np.cos(6*pi*progress)
        elif not pine:
            contour *= .96+.04*np.cos(23*pi*progress)
        mask=tip&(np.abs(v)<width*contour)
        veins=.10*np.exp(-np.abs(v)/(.006 if pine else .010))
        relief=(.93+.10*np.sin(18*u+21*v)+.08*np.sin(73*x+51*y)+veins)*pigment
        for channel,rgb in enumerate(color):
            image[:,:,channel][mask]=rgb*relief[mask]
        image[:,:,3][mask]=1

    twigs = 5 if pine else 4
    for i in range(twigs):
        for sign in (-1,1):
            root_y=-.72+i*.33
            rise=.79-.12*i
            for j in range(14 if pine else 5):
                t=(j+.15)/(14 if pine else 5)
                px=sign*(t*.71*(1-i*.078)+rng.uniform(-.025,.025))
                py=root_y+t*.29+rng.uniform(-.034,.034)
                base_angle=(.27 if pine else .71) + ((-1)**j)*.50
                direction=base_angle if sign==1 else pi-base_angle
                blade(px,py,direction,rise*rng.uniform(.36,.59),
                      rng.uniform(.010,.019) if pine else rng.uniform(.073,.132),rng.uniform(.69,1.37))
    for i in range(5):
        blade(.01,-.59+i*.29,1.39,.40,.019 if pine else .106,1.0)
    stem=(np.abs(x+.025*np.sin(3*y))<.015)&(y>-.8)&(y<.56)
    image[stem]=(.123,.103,.054,1)
    leaf=plain(f"{species.title()} alpha-cut foliage",(1,1,1),.83)
    tree=leaf.node_tree
    source=tree.nodes.new("ShaderNodeTexImage")
    source.image=image_texture(species+"_branch_cutout",image)
    source.extension="CLIP"
    shader=tree.nodes.get("Principled BSDF")
    tree.links.new(source.outputs["Color"],shader.inputs["Base Color"])
    cutoff=tree.nodes.new("ShaderNodeMath")
    cutoff.operation="GREATER_THAN"
    cutoff.inputs[1].default_value=.52
    tree.links.new(source.outputs["Alpha"],cutoff.inputs[0])
    tree.links.new(cutoff.outputs[0],shader.inputs["Alpha"])
    return leaf


def birch_bark():
    rng=Random(3609)
    size=386
    x,y=np.meshgrid(np.arange(size),np.arange(size))
    bands=.61+.029*np.sin(1.51*y+np.sin(x*.07))+.053*np.cos(.285*y-.27*np.cos(x*.041))
    bands += .022*np.sin(.51*x+.69*y)
    for i in range(72):
        cx,cy=rng.randrange(size),rng.randrange(size)
        length,thickness=rng.uniform(3,32),rng.uniform(.59,3.4)
        dx=(x-cx+size/2)%size-size/2
        dy=(y-cy+size/2)%size-size/2
        bands-=rng.uniform(.21,.54)*np.exp(-(dx/length)**4-((dy+dx*.05)/thickness)**2)
    levels=np.clip(bands,.065,.87)
    pixels=np.stack((levels,levels*.964,levels*.89,np.ones_like(levels)),axis=-1)
    bark=material("wood_bark").copy()
    bark.name="Silver birch bark with horizontal lenticels"
    tree=bark.node_tree
    # Bevy only honours one UV transform per material. The generic bark
    # normal/roughness come from a 1.7 m mapping, the lenticels from UV0.
    # Use UV0 consistently instead of exporting ignored auxiliary transforms.
    for node in tree.nodes:
        if node.type == "TEX_IMAGE":
            for link in list(node.inputs["Vector"].links):
                tree.links.remove(link)
    base=tree.nodes.new("ShaderNodeTexImage")
    base.image=image_texture("silver_birch_bark",pixels)
    tree.links.new(base.outputs["Color"],tree.nodes.get("Principled BSDF").inputs["Base Color"])
    return bark


class Crown:
    def __init__(self, *, interior=False):
        self.interior=interior
        self.blades=0
        self.points=[]
        self.faces=[]
        self.uv=[]

    def blade(self, root, path, width, rake):
        """Two hinged card panels avoid the flat square outline from grazing views."""
        if self.interior:
            # Sample the same sprays after consuming their random draws. This
            # keeps the fork, droop and placements stable at a clearing edge.
            self.blades += 1
            if self.blades % 3 != 1:
                return
            width *= 1.42
        root,path=Vector(root),Vector(path)
        unit=path.normalized()
        edge=unit.cross(Vector((0,0,1)))
        if edge.length < .02:
            edge=Vector((1,0,0))
        edge.normalize()
        edge=edge*cos(rake)+unit.cross(edge)*sin(rake)
        index=len(self.points)
        for axial in ((0,1) if self.interior else (0,.52,1)):
            middle=root+path*axial
            span=width*(.76 if axial==1 else 1)*.5
            self.points.extend((middle-edge*span,middle+edge*span))
            self.uv.extend(((0,axial),(1,axial)))
        self.faces.append((index,index+1,index+3,index+2))
        if not self.interior:
            self.faces.append((index+2,index+3,index+5,index+4))

    def cluster(self, tip, diameter, rng, count=13, *, drop=.2):
        tip=Vector(tip)
        for i in range(count):
            a=i*tau/count+rng.uniform(-.44,.44)
            direction=Vector((cos(a),sin(a),rng.uniform(-drop,1.0))).normalized()
            length=diameter*rng.uniform(.43,.72)
            base=tip-direction*diameter*rng.uniform(.15,.36)
            base.z+=diameter*rng.uniform(-.23,.24)
            self.blade(base,direction*length,diameter*rng.uniform(.41,.66),rng.uniform(-1.3,1.3))

    def finish(self, species):
        obj=mesh(f"{species.title()} branch spray billboards",self.points,self.faces,leaf_surface(species),
                 smooth=True,auto_uv=False)
        uv=obj.data.uv_layers.new(name=UV_SURFACE)
        for loop in obj.data.loops:
            uv.data[loop.index].uv=self.uv[loop.vertex_index]
        return obj
