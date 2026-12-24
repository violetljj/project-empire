"""Hearthford double barrel stone bridge. Blender 5.3, -b --factory-startup -t 3."""
import sys
from pathlib import Path
from math import pi,sin,cos
import random
import bpy
import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
sys.dont_write_bytecode=True
from aegis_bridge_stone import bake

from aegis_arch_surfaces import STAGE

WORK=STAGE/'bridge'
NAME="prop_stone_arch_bridge"
GLB=WORK/(NAME+".glb")
rng=random.Random(732)
verts=[]
tris=[]
uv=[]
colors=[]


def patch():
    x,y=128*rng.randrange(8)+10,544+80*rng.randrange(6)+9
    return [(x,y+62),(x+108,y+62),(x+108,y),(x,y)]


def face(points,normal,tex=None,tone=1.):
    p=np.asarray(points)
    n=np.cross(p[1]-p[0],p[2]-p[0])
    assert abs(n@normal)>1.e-10,(points,n,normal)
    ids=list(range(len(verts),len(verts)+len(points)))
    if tex is None:
        tex=patch()[:len(points)]
    for (x,y,z),(a,b) in zip(points,tex):
        verts.append((x,-z,y))
        uv.append((a/1024.,1.-b/1024.))
        wet=np.clip((.313-y)/.147,0.,1.)
        c=np.asarray(tone)*np.array([1.-.53*wet,1.-.44*wet,1.-.45*wet])
        colors.append((*np.clip(c,.05,1.),1.))
    if n@normal<0:
        ids.reverse()
    for j in range(1,len(ids)-1):
        tris.append((ids[0],ids[j],ids[j+1]))


def sidewall(loop,z,tone=1.):
    s=np.sign(z)
    face([(x,y,z) for x,y in loop],[0,0,s],
         [(512.+x*376*s,334.+(.52-y)*382.) for x,y in loop],tone)


def prism(cx,z,w,d,bottom,top,bevel,tone):
    # Ashlar with a chipped top arris. Sides can breathe a little out
    # of square; the beds remain level from post to post.
    def ring(h,inset):
        return np.array([(cx+i*(w*.5-inset),h,z+j*(d*.5-inset)) for i,j in
                        [(-1,-1),(1,-1),(1,1),(-1,1)]])
    a=ring(bottom,0.)
    b=ring(top-bevel,0.)
    c=ring(top,bevel*.73)
    c[:,1]+=[rng.uniform(-.0013,.0013) for _ in range(4)]
    c[:,0]+=[rng.uniform(-.002,.002) for _ in range(4)]
    for i,n in enumerate([(0,0,-1),(1,0,0),(0,0,1),(-1,0,0)]):
        j=(i+1)%4
        face([a[i],a[j],b[j],b[i]],n,tone=tone*.84)
        if bevel:
            # Leave a dusty, broken arris, not a bright ribbon around each block.
            face([b[i],b[j],c[j],c[i]],n,tone=tone*.91)
    face(c if bevel else b,[0,1,0],tone=tone)


def road():
    # Only the two landings touch the 0.35 tile overlap. The engine
    # walks the full seven-tile centre at exactly the same elevation.
    reach=1.33*7./7.7
    lip=.432-.20*.98/3.
    def paving(x0,h0,x1,h1):
        a,b=512.+x0*502./1.33,512.+x1*502./1.33
        face([(x0,h0,-.410),(x1,h1,-.410),(x1,h1,.410),(x0,h0,.410)],
             (0,1,0),[(a,10),(b,10),(b,318),(a,318)])
    paving(-reach,.432,reach,.432)
    for s in (-1,1):
        x=1.33*s
        paving(reach*s,.432,x,lip)
        face([(x,0,-.410),(x,0,.410),(x,lip,.410),(x,lip,-.410)],(s,0,0),tone=.66)
        for a,b in [(-1.33,-1.117),(-.105,.105),(1.117,1.33)]:
            ha=lip if abs(a)>1.32 else .432
            hb=lip if abs(b)>1.32 else .432
            sidewall([(a,0),(b,0),(b,hb),(a,ha)],s*.410)
            for edge in (a,b):
                if s==1 and abs(edge)<1.32:
                    face([(edge,0,-.41),(edge,0,.41),(edge,.137,.41),(edge,.137,-.41)],
                         [1 if edge==b else -1,0,0],tone=.43)


def vault(center):
    radius=.506
    def arc(theta,pad=0.):
        return center-(radius+pad)*cos(theta),.137+(.215+pad)*sin(theta)
    for i in range(15):
        theta=i*pi/15
        finish=theta+pi/15
        (a,h),(b,k)=arc(theta),arc(finish)
        face([(a,h,-.41),(b,k,-.41),(b,k,.41),(a,h,.41)],(0,-1,0),
             [(88,338),(88,486),(476,486),(476,338)],.42)
        for s in (-1,1):
            z=s*.410
            sidewall([(a,h),(b,k),(b,.432),(a,.432)],z,.83)
            # Wedge courses project just beyond the spandrel. The crown
            # key stands a touch larger and a little more golden.
            key=i==7
            pad=.066 if key else rng.uniform(.045,.054)
            outline=[arc(theta+.005),arc(finish-.005),arc(finish-.005,pad),arc(theta+.005,pad)]
            front=np.array([(x,y,z+s*(.029 if key else rng.uniform(.014,.019))) for x,y in outline])
            back=np.array([(x,y,z-s*.002) for x,y in outline])
            tone=np.array([1.,.87,.69]) if key else rng.uniform(.75,1.)
            face(front,[0,0,s],tone=tone)
            for j in range(4):
                l=(j+1)%4
                normal=np.cross(front[l]-front[j],[0,0,1])
                face([back[j],back[l],front[l],front[j]],normal,tone=tone*.68)


def parapet(s):
    z=s*.398
    posts=[-1.268,-.887,0.,.887,1.268]
    sidewall([(-1.33,.386),(1.33,.386),(1.33,.481),(-1.33,.481)],.434*s,.79)
    face([(-1.33,.358,s*.362),(1.33,.358,s*.362),(1.33,.481,s*.362),(-1.33,.481,s*.362)],
         (0,0,-s),[(10,446),(1014,446),(1014,398),(10,398)],.76)
    face([(-1.33,.481,s*.362),(1.33,.481,s*.362),(1.33,.481,s*.434),(-1.33,.481,s*.434)],
         (0,1,0),tone=.44)
    # Return the string course into the wall; the lower arris casts
    # a narrow shadow over the deeply set arch stones.
    face([(-1.33,.386,s*.404),(1.33,.386,s*.404),(1.33,.386,s*.434),(-1.33,.386,s*.434)],
         (0,-1,0),tone=.64)
    for sign in (-1,1):
        x=1.33*sign
        face([(x,.367,s*.36),(x,.367,s*.434),(x,.481,s*.434),(x,.481,s*.36)],
             (sign,0,0),tone=.74)
    for a,b in zip(posts,posts[1:]):
        n=round((b-a-.09)/.109)
        knots=np.linspace(a+.051,b-.051,n+1)
        knots[1:-1]+=[rng.uniform(-.024,.024) for _ in range(n-1)]
        for x0,x1 in zip(knots,knots[1:]):
            prism((x0+x1)*.5,z,x1-x0-.002,.081+rng.uniform(-.003,.003),.477,
                  .511+rng.uniform(-.003,.003),.0035,rng.uniform(.78,1.))
    for x in posts:
        center=x==0.
        w=.122 if center else .103
        base=.331 if center else (.386 if abs(x)<1. else 0.)
        sidewall([(x-w/2,base),(x+w/2,base),(x+w/2,.495),(x-w/2,.495)],s*.456,.81)
        for sign in (-1,1):
            px=x+sign*w*.5
            face([(px,base,s*.405),(px,base,s*.456),(px,.495,s*.456),(px,.495,s*.405)],
                 (sign,0,0),[(10,530),(33,530),(33,338),(10,338)],.65)
        prism(x,z,w+.002,.112,.423,.485,.003,.83)
        if abs(x)<1.:
            prism(x,s*.432,w+.01,.061,base-.004,base+.022,.003,.74)
        prism(x,z,w-.009,.106,.484,.525,.003,.79)
        prism(x,z,w+.012,.124,.524,.559 if center else .551,.007,.98)


def cutwater(s):
    # Split nose of the central pier, stepped stone courses at the waterline.
    for i in range(6):
        w=.103-.002*i
        front=.490-.0018*i
        a=i*.056
        b=a+.056
        for q in (-1,1):
            x=q*w
            face([(x,a,s*.402),(x,a,s*.447),(x,b,s*.447),(x,b,s*.402)],(q,0,0),tone=.65)
            face([(x,a,s*.447),(0,a,s*front),(0,b,s*front),(x,b,s*.447)],(q,0,s),
                 tone=rng.uniform(.65,.92))
    for q in (-1,1):
        face([(q*.094,.334,s*.447),(0,.334,s*.481),(0,.424,s*.413)],(q,1,s),tone=.73)


def build():
    road()
    for s in (-1,1):
        vault(.611*s)
        parapet(s)
        cutwater(s)
    if len(tris)>4500:
        print(f"[art-review] bridge: {len(tris)} triangles vs 4500 reference")
    print("Bridge",len(verts),len(tris),flush=True)
    mesh=bpy.data.meshes.new(NAME)
    mesh.from_pydata(verts,[],tris)
    assert not mesh.validate()
    mesh.update()
    mesh.uv_layers.new(name="UVMap")
    for loop in mesh.loops:
        mesh.uv_layers.active.data[loop.index].uv=uv[loop.vertex_index]
    color=mesh.color_attributes.new(name="Color",domain="POINT",type="BYTE_COLOR")
    for i,c in enumerate(colors):
        color.data[i].color=c
    mesh.color_attributes.active_color=color
    obj=bpy.data.objects.new(NAME,mesh)
    bpy.context.collection.objects.link(obj)
    obj["bridgeDeckLength"]=2.66
    obj["bridgeDeckWidth"]=.724
    obj["bridgeDeckBase"]=.432
    obj["bridgeDeckRise"]=0.
    mat=bpy.data.materials.new("PBR "+NAME)
    mat.use_backface_culling=True
    tree=mat.node_tree
    shader=tree.nodes["Principled BSDF"]
    def texture(k):
        node=tree.nodes.new("ShaderNodeTexImage")
        node.image=bpy.data.images.load(str(WORK/(k+".png")))
        node.image.name=NAME+" "+k
        if k!="Albedo":
            node.image.colorspace_settings.name="Non-Color"
        return node.outputs[0]
    tree.links.new(texture("Albedo"),shader.inputs["Base Color"])
    normal=tree.nodes.new("ShaderNodeNormalMap")
    tree.links.new(texture("Normal"),normal.inputs["Color"])
    tree.links.new(normal.outputs[0],shader.inputs["Normal"])
    split=tree.nodes.new("ShaderNodeSeparateColor")
    tree.links.new(texture("ORM"),split.inputs[0])
    tree.links.new(split.outputs[1],shader.inputs["Roughness"])
    tree.links.new(split.outputs[2],shader.inputs["Metallic"])
    shader.inputs["Specular IOR Level"].default_value=.33
    mesh.materials.append(mat)
    bpy.ops.export_scene.gltf(filepath=str(GLB),export_format="GLB",export_yup=True,export_extras=True,
            export_tangents=True,export_vertex_color="ACTIVE",export_image_format="AUTO")
    pack_orm()


def pack_orm():
    # Store the three original RGB pages verbatim; otherwise Blender's
    # metallic/roughness combiner drops the authored red occlusion channel.
    import json
    import struct
    src=GLB.read_bytes()
    length=struct.unpack_from("<I",src,12)[0]
    doc=json.loads(src[20:20+length])
    data=src[length+28:]
    views=doc["bufferViews"]
    maps={i["bufferView"]:i["name"] for i in doc["images"]}
    binary=bytearray()
    for i,v in enumerate(views):
        start=v.get("byteOffset",0)
        chunk=data[start:start+v["byteLength"]]
        if i in maps:
            chunk=(WORK/(maps[i]+".png")).read_bytes()
        v.update(byteOffset=len(binary),byteLength=len(chunk))
        binary.extend(chunk)
        binary.extend(bytes(-len(binary)%4))
    material,=doc["materials"]
    material["occlusionTexture"]=dict(material["pbrMetallicRoughness"]["metallicRoughnessTexture"])
    doc["buffers"][0]["byteLength"]=len(binary)
    header=json.dumps(doc,separators=(",",":")).encode()
    header+=b" "*(-len(header)%4)
    GLB.write_bytes(struct.pack("<4sIII4s",b"glTF",2,28+len(header)+len(binary),len(header),b"JSON")
                    +header+struct.pack("<I4s",len(binary),b"BIN\0")+binary)


if __name__=="__main__":
    WORK.mkdir(exist_ok=True,parents=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bake(WORK)
    build()
