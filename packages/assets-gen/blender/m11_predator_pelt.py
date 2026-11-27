"""Directional guard hairs follow a single cylindrical hide and mane UV chart."""

from math import tau

import bpy
import numpy as np

from pbr_craft import UV_NAME, noise, painted_material


def brush_pelt(obj,kind,hide_count,mane_start,mane_rows,mane_cols):
    size=384
    v,u=(np.indices((size,size))+.5)/size
    rng=np.random.default_rng(7519)
    flank=np.cos(tau*v)
    # Hair falls laterally from the saddle. The guard hairs overlie a darker, woolly
    # undercoat; broad colour, narrow tufts and fine individual strands have separate scales.
    warp=v+.048*np.sin(7*u+tau*v)*flank+.10*u*flank
    field=noise(u,warp,14,20,rng)
    bristle=noise(u,warp+.011*field,29,129,rng)
    ends=noise(u+.019*field,warp+.007*bristle,62,221,rng)
    body=noise(u,v,6,9,rng)
    h=.29*field+.32*bristle+.13*ends+.23*body
    if kind=='desert_lion':
        h*=.74
    glint=np.maximum(0,bristle-.09)*.21
    lum=np.clip(.84+.31*h+glint,.52,1)
    rgb=np.stack((lum,np.clip(lum-.023*body,0,1),np.clip(lum-.057*body,0,1)),axis=2)
    dy,dx=np.gradient(h)
    normal=np.stack((-dx*.92,-dy*.92,np.ones_like(h)),axis=2)
    normal/=np.linalg.norm(normal,axis=2,keepdims=True)
    orm=np.stack((np.clip(.96+.12*h,.71,1),np.clip(.88-.12*h,.65,.97),np.zeros_like(h)),axis=2)
    maps=[]
    for name,data in (('coat',rgb),('nap',normal*.5+.5),('orm',orm)):
        im=bpy.data.images.new(kind+' '+name,width=size,height=size,alpha=False,is_data=name!='coat')
        rgba=np.ones((size,size,4),dtype=np.float32)
        rgba[:,:,:3]=data
        im.pixels.foreach_set(rgba.ravel())
        im.pack()
        maps.append(im)
    data=obj.data
    material_index=len(data.materials)
    data.materials.append(painted_material(kind+' brushed hide',maps))
    chart={}
    for start,rows,cols in ((0,hide_count//20,20),(mane_start,mane_rows,mane_cols)):
        for i in range(rows):
            for j in range(cols):
                chart[start+i*cols+j]=(i/(rows-1),j/cols)
    uv=data.uv_layers[UV_NAME]
    for face in data.polygons:
        if all(i in chart for i in face.vertices):
            face.material_index=material_index
            points=[chart[i] for i in face.vertices]
            seam=max(v for _,v in points)-min(v for _,v in points)>.5
            for loop,(u,v) in zip(face.loop_indices,points):
                uv.data[loop].uv=(u,v+1 if seam and v<.5 else v)
