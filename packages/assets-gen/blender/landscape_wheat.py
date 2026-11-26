"""Paint an embedded wheat atlas and bend narrow crossed ribbon meshes along the furrows."""

from math import cos, sin, pi
from random import Random
from pathlib import Path
import tempfile

import bpy
import numpy as np

from common_utils import make_pbr_material
from gen_terrain import write_png


def paint_headrows():
    # Two independent clumps reduce obvious repetition. Transparent pixels carry
    # wheat gold so minification cannot bleed dark fringes into the golden field.
    size = 256
    rgba = np.zeros((size, size*2, 4), dtype=np.uint8)
    rgba[:, :, :3] = (191,149,66)
    def stroke(points, color):
        pts = np.asarray(points)
        lo = np.maximum(0, np.floor(pts.min(0)-1).astype(int))
        hi = np.minimum([size*2-1,size-1],np.ceil(pts.max(0)+1).astype(int))
        if (lo>hi).any():
            return
        y,x = np.mgrid[lo[1]:hi[1]+1,lo[0]:hi[0]+1]
        x, y = x+.5, y+.5
        edges=np.roll(pts,-1,axis=0)-pts
        winding=np.sign(np.sum(pts[:,0]*edges[:,1]-pts[:,1]*edges[:,0]))
        cover=np.ones(x.shape)
        for (px,py),(dx,dy) in zip(pts,edges):
            cover=np.minimum(cover,.5+winding*(dx*(y-py)-dy*(x-px))/max(.0001,np.hypot(dx,dy)))
        alpha=np.clip(cover,0,1)[...,None]
        patch=rgba[lo[1]:hi[1]+1,lo[0]:hi[0]+1]
        patch[:,:,:3]=patch[:,:,:3]*(1-alpha)+np.asarray(color)*alpha
        patch[:,:,3]=np.maximum(patch[:,:,3],np.rint(255*alpha[:,:,0]))
    def segment(ax,ay,bx,by,r,tip,color):
        dx,dy=bx-ax,by-ay
        mag=max(.0001,np.hypot(dx,dy))
        nx,ny=-dy/mag,dx/mag
        stroke([(ax-r*nx,ay-r*ny),(ax+r*nx,ay+r*ny),
                (bx+tip*nx,by+tip*ny),(bx-tip*nx,by-tip*ny)],color)

    for tile in range(2):
        rng=Random(1209+tile)
        offset=tile*size
        for stalk in range(64):
            base = offset + rng.uniform(4,220)
            crown = base+rng.uniform(9,25)
            top = rng.uniform(19,116)
            dark = rng.choice([(182,147,71),(192,153,70),(207,163,69)])
            spine = rng.choice([(234,188,86),(246,201,109),(219,164,70)])
            segment(base,255,crown-4,top+30,3.6,1.9,dark)
            segment(crown-4,top+32,crown+7,top-2,2,.8,spine)
            for side in (-1,1):
                y=rng.uniform(123,193)
                xx=base+(crown-base)*(255-y)/(255-top)
                dx=rng.uniform(12,24)*side
                stroke([(xx,y+25),(xx+dx*.6,y-3),(xx+dx,y-16),(xx+dx*.43,y+9)],
                       (179,148,63) if side==1 else (151,131,59))
            for i in range(5):
                t=i/5
                cx=crown-4+10*t
                cy=top+29-33*t
                for side in (-1,1):
                    skew=side*(8-2*t)
                    stroke([(cx,cy+4),(cx+skew*.9,cy+.7),(cx+skew,cy-5),(cx+skew*.32,cy-3.4)],
                           (242,207,118) if side==1 else spine)
                if i in (1,3,4):
                    segment(cx+5,cy-3,cx+10,cy-13,.65,.13,(232,198,111))
    return rgba


def wheat_material():
    # Save and pack an ordinary PNG so both Blender and Three.js receive the same alpha mask.
    with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent) as tmp:
        path=Path(tmp)/'painted_ripe_wheat.png'
        write_png(path,paint_headrows())
        image=bpy.data.images.load(str(path))
        image.pack()
    material=make_pbr_material('MAT_RIPE_WHEAT_AWNS',(1,1,1,1),roughness=.89)
    material.use_backface_culling=False
    nodes=material.node_tree.nodes
    link=material.node_tree.links.new
    bsdf=nodes.get('Principled BSDF')
    sampler=nodes.new('ShaderNodeTexImage')
    sampler.image=image
    sampler.extension='EXTEND'
    cutoff=nodes.new('ShaderNodeMath')
    cutoff.operation='GREATER_THAN'
    cutoff.inputs[1].default_value=.35
    link(sampler.outputs['Color'],bsdf.inputs['Base Color'])
    link(sampler.outputs['Alpha'],cutoff.inputs[0])
    link(cutoff.outputs[0],bsdf.inputs['Alpha'])
    return material


def add_wheat_ribbons():
    verts, faces, uvs = [], [], []
    rng=Random(614)
    for row in range(8):
        x=-1.14+row*.318
        for tuft in range(9):
            y=-1.11+tuft*.278+rng.uniform(-.037,.037)
            if y<-.51 and row>=5:
                continue
            gust=sin(y*3.2+row*.77)
            height=.299+.051*gust+rng.uniform(-.012,.012)
            scatter=rng.uniform(-.047,.047)
            for direction in (.68, 2.24):
                angle=direction+.28*sin(row+y)+rng.uniform(-.20,.20)
                span=.202+rng.uniform(-.015,.015)
                ax,ay=span*cos(angle),span*sin(angle)
                u0=(row+tuft+int(direction))%2*.5
                offset=len(verts)
                # The wider upper half leans with the same gust as the solid seed heads.
                for t,spread,lean in ((0,.61,0),(.54,.90,.024),(1,1,.111)):
                    for sign in (-1,1):
                        xx = max(-1.39,min(1.39,x+scatter+sign*ax*spread+lean))
                        verts.append((xx,y+sign*ay*spread+.043*t,.067+t*height))
                for level in range(2):
                    j=offset+2*level
                    faces.append((j,j+1,j+3,j+2))
                    v0,v1=(0,.54) if level==0 else (.54,1)
                    uvs.extend([(u0+.002,v0),(u0+.498,v0),(u0+.498,v1),(u0+.002,v1)])
    mesh=bpy.data.meshes.new('Bent wheat clumps')
    if max(z for _,_,z in verts) > .45:
        raise ValueError('The tips of the painted awns exceed the farm height allowance')
    mesh.from_pydata(verts,[],faces)
    layer=mesh.uv_layers.new(name='Harvest')
    for loop,uv in zip(layer.uv,uvs):
        loop.vector=uv
    mesh.materials.append(wheat_material())
    mesh.update()
    obj=bpy.data.objects.new('Amber ribbons and awns',mesh)
    bpy.context.collection.objects.link(obj)
    return len(faces)*2
