"""Fired pan-and-cover tile, swept hips, mortared ridge and paired ceramic chiwen."""
from math import pi
import struct
import zlib

import bpy
import numpy as np

from mesh import UV_SURFACE, mesh, plain, tube


def tile_surface(work):
    name = "Xuanyao / fired cap and pan clay"
    found = bpy.data.materials.get(name)
    if found:
        return found
    # A periodic heightfield: rounded caps and scooped channels with staggered overlapping lips.
    size = 256
    y,x = (np.indices((size,size),dtype=np.float32)+.5)/size
    u = (x*4)%1
    row = (y*4 + np.floor(x*4)*.5)%1
    cap = np.maximum(0,np.cos((u-.5)*2*pi))**1.25
    lip = np.exp(-((row-.075)/.059)**2)
    height = .13*cap-.042*np.cos((u-.05)*2*pi)+.033*lip
    grit=np.random.default_rng(271).normal(0,2.5,(size,size))
    gray=83+18*cap-13*lip+5*np.sin(8*pi*x+2*np.sin(2*pi*y))+5*row+grit
    color=np.stack((gray*.985,gray,gray*1.035),axis=-1)
    nx=-(np.roll(height,-1,1)-np.roll(height,1,1))*16
    ny=(np.roll(height,-1,0)-np.roll(height,1,0))*16
    n=np.stack((nx,ny,np.ones_like(nx)),axis=-1)
    normal=(n/np.linalg.norm(n,axis=-1,keepdims=True)*.5+.5)*255
    def png(label, values):
        data=np.ascontiguousarray(np.clip(values,0,255).astype('uint8'))
        def chunk(kind,body):
            return struct.pack('>I',len(body))+kind+body+struct.pack('>I',zlib.crc32(kind+body))
        file=work/('xuanyao_'+label+'.png')
        body=b''.join(b'\0'+v.tobytes() for v in data)
        file.write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>2I5B',size,size,8,2,0,0,0))
                         +chunk(b'IDAT',zlib.compress(body))+chunk(b'IEND',b''))
        return bpy.data.images.load(str(file))
    surface=plain(name,(.11,.12,.13),.89)
    tree=surface.node_tree
    shader=tree.nodes.get("Principled BSDF")
    for label,values,channel in (("weathered_tile",color,"Base Color"),("rolled_relief",normal,"Normal")):
        node=tree.nodes.new("ShaderNodeTexImage")
        node.image=png(label,values)
        uv=tree.nodes.new("ShaderNodeUVMap")
        uv.uv_map=UV_SURFACE
        tree.links.new(uv.outputs["UV"],node.inputs["Vector"])
        output=node.outputs["Color"]
        if channel=="Normal":
            node.image.colorspace_settings.name="Non-Color"
            relief=tree.nodes.new("ShaderNodeNormalMap")
            relief.inputs["Strength"].default_value=.80
            tree.links.new(output,relief.inputs["Color"])
            output=relief.outputs["Normal"]
        tree.links.new(output,shader.inputs[channel])
    return surface


def clay():
    return plain("Gunmetal grey glazed ridge clay",(.093,.102,.116),.68)


def finial(x,y,z,side,s):
    # Side profile of the biting ridge beast: heel, upturned swallow tail, curved open throat.
    outline=((- .64,.03),(.38,0),(.57,.19),(.64,.55),(.44,1.00),(.11,1.19),
             (.24,.83),(.14,.62),(-.08,.58),(-.35,.79),(-.51,.64),(-.25,.37),(-.63,.27))
    ring=[(x+side*a*s,y-s*.18,z+b*s) for a,b in outline]
    n=len(ring)
    faces=[tuple(range(n)),tuple(reversed(range(n,2*n)))]
    faces.extend((i,(i+1)%n,(i+1)%n+n,n+i) for i in range(n))
    mesh("Chiwen: raised swallow tail and open ridge jaws",ring+[(a,b+s*.36,c) for a,b,c in ring],faces,clay())


def cover(name,work,x,y,w,d,z,rise,*,hip=.55,up=.13,detail=1,crown=None):
    """Four continuous tile fields. hip=1 gives a gabled domestic hall; hip near zero a tower cap."""
    surface=tile_surface(work)
    edge=clay()
    ridge=w*hip
    thick=min(.06,d*.048)
    def point(face,u,t):
        # u is signed across a face. On a hip, its tapered ends travel to the ridge corner.
        width=w+(ridge-w)*t
        ox,oy=((width*u,face*d*.5*(1-t)) if abs(face)==1
               else (face*.25*width,d*u*(1-t)))
        elev=z+rise*(.20*t+.80*t**1.55)+up*(2*abs(u))**3*(1-t)**1.45
        return (x+ox,y+oy,elev)
    for face in (-1,1,-2,2):
        if abs(face)==2 and hip>=.999:
            continue
        steps=(8 if abs(face)==1 else 6) if detail>0 else 4
        rows=(0,.27,.56,.79,1)
        vertices=[point(face,j/steps-.5,t) for t in rows for j in range(steps+1)]
        stride=steps+1
        faces=[]
        # A hip end closes to one vertex; avoid coincident zero-area triangles at the crown.
        for k in range(len(rows)-1):
            for j in range(steps):
                a=k*stride+j
                faces.append((a,a+1,a+stride+1) if abs(face)==2 and k==len(rows)-2
                             else (a,a+1,a+stride+1,a+stride))
        # The underside fascia has a real edge, with only a shallow overhang over the timber.
        for j in range(stride):
            a,b,c=vertices[j]
            vertices.append((a,b,c-thick))
        start=len(rows)*stride
        faces.extend((j+1,j,start+j,start+j+1) for j in range(steps))
        if (face==-1 or face==2):
            faces=[f[::-1] for f in faces]
        obj=mesh(name+" / cap and pan tiles",vertices,faces,surface,auto_uv=False)
        uv=obj.data.uv_layers.new(name=UV_SURFACE)
        for loop in obj.data.loops:
            v=obj.data.vertices[loop.vertex_index].co
            transverse=v.x-x if abs(face)==1 else v.y-y
            descent=(v.y-y)*face if abs(face)==1 else (v.x-x)*face*.5
            uv.data[loop.index].uv=(transverse/.66,(descent-.5*(v.z-z))/.91)
        count=(max(3,min(15,round((w if abs(face)==1 else d)/.26))) if detail>0
               else (5 if detail==0 and abs(face)==1 else 1))
        for j in range(1,count):
            u=j/count-.5
            # Narrow hip planes receive three short rolls rather than a bundle at the finial.
            ts=(0,.32,.67,.96) if abs(face)==1 else (0,.3,.63)
            pts=[point(face,u,t) for t in ts]
            tube("Raised half-round weather cap",[(a,b,c+.014) for a,b,c in pts],
                 min(.035,max(.019,d*.016)),edge,sides=5)
        if abs(face)==1 and hip<.995:
            for u in (-.5,.5):
                tube("Swept diagonal hip keeper",[point(face,u,t) for t in (0,.25,.58,1)],min(.046,d*.027),edge,sides=6)
    top=z+rise
    radius=min(.083,max(.037,d*.031))
    lip=max(.025,min(.12,ridge*.07))
    tube("Mortared main ridge",[(x-ridge*.5-lip,y,top+radius*.76),
         (x-ridge*.5+.018,y,top+radius*.53),(x+ridge*.5-.018,y,top+radius*.53),
         (x+ridge*.5+lip,y,top+radius*.76)],radius,edge,sides=8)
    ornament=crown if crown is not None else min(.235,max(.095,.089*d))
    for side in (-1,1):
        finial(x+side*(ridge*.5+lip*.45),y,top+radius*.62,side,ornament)
    return top
