"""A fruiting currant, painted from the original forage concept plate."""

from functools import lru_cache
from math import cos, pi, sin, tau
from pathlib import Path
import random

import imbuf
import numpy as np
from mathutils import Vector

from building_craft import Joinery, palette
from common_utils import export_glb, make_pbr_material, reset_scene
from wilds_paint import texture_image


@lru_cache(maxsize=1)
def painting():
    path = Path(__file__).resolve().parents[1] / "concepts" / "forage_quarry.png"
    image = imbuf.load(str(path))
    with image.with_buffer() as view:
        pixels = np.asarray(view)[::-1, :, :3].copy()
    image.free()
    return pixels


def sample(coords):
    source = painting()
    x, y = coords.transpose(2, 0, 1)
    # Reference points below are in the 1774 x 887 art-director's plate.
    x = np.clip(x * source.shape[1] / 1774, 0, source.shape[1]-2)
    y = np.clip(y * source.shape[0] / 887, 0, source.shape[0]-2)
    ix, iy = x.astype(int), y.astype(int)
    u, v = (x-ix)[...,None], (y-iy)[...,None]
    return (source[iy,ix]*(1-u)+source[iy,ix+1]*u)*(1-v) + (source[iy+1,ix]*(1-u)+source[iy+1,ix+1]*u)*v


SWATCHES = {
    "cleft": ((244,330),(557,369),(568,299),(272,211)),
    "crown": ((264,153),(590,286),(637,278),(362,131)),
    "lichen": ((270,154),(603,288),(649,277),(359,130)),
    "moss": ((439,523),(515,512),(528,496),(466,505)),
    "scree": ((326,722),(376,720),(379,683),(343,680)),
    "cane": ((1307,671),(1338,678),(1362,625),(1343,629)),
}
PIGMENTS = {"cleft":"e0e6ed","crown":"f6f3ec","lichen":"f8f5df","moss":"dfd79c",
            "scree":"e1dfde","cane":"ece2ca","sage":"e2dfbd","leaf":"c4d8aa",
            "shade":"a3bc85","fruit":"fff4fc","ruby":"fadae7","sprig":"ffffff",
            "fracture":"6a6768"}


def painted_panel(key, size):
    y,x = np.mgrid[:size,:size] / (size-1)
    u, v = x[...,None], y[...,None]
    if key=="fracture":
        return np.full((size,size,3),211.)
    if key in SWATCHES:
        a,b,c,d = map(np.array,SWATCHES[key])
        if key in ("lichen","crown","cleft"):
            # The full shelf has several small deposits, never one magnified crystal.
            u = (1-abs((u*3.8)%2-1))
            v = (1-abs((v*2.6)%2-1))
        color = sample((a*(1-u)+b*u)*(1-v) + (d*(1-u)+c*u)*v)
        if key in ("lichen","crown","cleft","scree"):
            color = color*.64+np.array([137,145,151])*.36
        return color
    if key in ("fruit","ruby"):
        # Polar UV on each individual drupe. The small dark calyx is at the free end.
        glint = np.exp(-((x-.32)/.071)**2-((y-.69)/.072)**2)
        bloom = np.exp(-((x-.29)/.19)**2-((y-.63)/.22)**2)
        underside = np.exp(-(y/.24)**2)
        col = np.array([142,31,46])+bloom[...,None]*[47,19,16]-underside[...,None]*[26,7,7]
        return col + glint[...,None]*[81,74,65]
    # Painted spear-shaped leaf sampled along its midrib. Emboss the paired veins
    # at a readable scale; each narrow leaf also has a sculpted, folded midsection.
    a,b = np.array([1397,149]), np.array([1324,87])
    half = np.array([6,-7])
    original = sample(a*(1-v)+b*v + (2*u-1)*half*np.sin(pi*v))
    center = np.exp(-((x-.5)/.028)**2)
    veins = np.exp(-(np.sin((y+abs(x-.5)*.48)*pi*7)/.17)**2)
    leaf = .39*original + .61*np.array([117,151,78])
    return leaf + center[...,None]*[54,42,18]+veins[...,None]*[17,13,6]


class Study(Joinery):
    def __init__(self):
        super().__init__()
        self.corner_uv = {}

    def open_face(self, points, faces, key, uvs):
        offset = len(self.verts)
        self.verts.extend(Vector(p) for p in points)
        for f in faces:
            self.faces.append(tuple(offset+i for i in f))
            self.materials.append(key)
            self.corner_uv[len(self.faces)-1] = [uvs[i] for i in f]

    def finish(self, name, path):
        xyz = np.array(self.verts)
        lo,hi = xyz.min(axis=0),xyz.max(axis=0)
        offset = Vector(((lo[0]+hi[0])/2, (lo[1]+hi[1])/2, lo[2]))
        for vertex in self.verts:
            vertex -= offset
        materials = palette(PIGMENTS)
        if "sprig" in self.materials:
            cards = make_pbr_material("MAT_CURRANT_PAINTED_LEAF_SPRAYS",(1,1,1,1),.93)
            materials["sprig"] = (cards,(1,1,1,1))
        obj = self.object(name,materials,ao=True)
        keys = sorted(set(self.materials)-{"sprig"})
        n = 160
        panels = [np.clip(painted_panel(k,n),0,255).astype(np.uint8) for k in keys]
        atlas = texture_image(name+" · painted field notes",np.concatenate(panels,axis=1))
        mesh = obj.data
        mesh.materials[0].name = "MAT_" + name.upper() + "_PAINT"
        tree = mesh.materials[0].node_tree
        base = tree.nodes["Principled BSDF"].inputs["Base Color"]
        pigment = base.links[0].from_socket
        brush = tree.nodes.new("ShaderNodeTexImage")
        brush.image = atlas
        multiply = tree.nodes.new("ShaderNodeMixRGB")
        multiply.blend_type = 'MULTIPLY'
        multiply.inputs[0].default_value = 1
        tree.links.new(brush.outputs["Color"],multiply.inputs[1])
        tree.links.new(pigment,multiply.inputs[2])
        tree.links.new(multiply.outputs[0],base)
        uv = mesh.uv_layers.new(name="Field paint")
        for face in mesh.polygons:
            key = self.materials[face.index]
            if key == "sprig":
                for li,coord in zip(face.loop_indices,self.corner_uv[face.index]):
                    uv.data[li].uv=coord
                continue
            if key in ("fruit","ruby"):
                face.use_smooth=True
            k = keys.index(key)
            coords = self.corner_uv.get(face.index)
            if coords is None:
                # Project each cut stone along its dominant face. Cropping the
                # texture separately on every facet keeps the chipped edges sharp.
                norm = np.abs(face.normal)
                axes = [i for i in range(3) if i != np.argmax(norm)]
                pts = xyz[list(face.vertices)][:,axes]
                scatter = ((face.index*19)%23)/120
                coords = .055+scatter + .72*(pts-pts.min(axis=0))/np.maximum(np.ptp(pts,axis=0),.001)
            for li,(u,v) in zip(face.loop_indices,coords):
                uv.data[li].uv=((k+(2+u*(n-4))/n)/len(keys),(2+v*(n-4))/n)
        if "sprig" in self.materials:
            paint_spray(cards)
        count = sum(len(f)-2 for f in self.faces)
        if count>800 or max(hi[:2]-lo[:2])>1.2:
            raise ValueError(f"{name}: {count} tris, bounds {hi-lo}")
        export_glb(str(path),export_vertex_color='ACTIVE')
        print(f"[blender-gen] {name}: {count} tris")


def blade(g, root, angle, length, pitch, breadth, key, tilt):
    forward = Vector((cos(angle),sin(angle),pitch))
    cross = Vector((-sin(angle),cos(angle),tilt))
    mid = root+forward*(length*.48)
    tip = root+forward*length+Vector((0,0,-length*.29))
    points = [root,mid+cross*breadth,mid+Vector((0,0,breadth*.36)),mid-cross*breadth,tip]
    g.open_face(points,[(0,2,1),(1,2,4),(0,3,2),(2,3,4)],key,
                [(.5,0),(1,.47),(.5,.47),(0,.47),(.5,1)])


def currant(g, pos, r, phase, key):
    # Two staggered pentagonal rings share one small blossom and stem pole.
    n = 4 if key=="ruby" else 5
    loops = [[pos+Vector((r*rad*cos(phase+i*tau/n),r*rad*sin(phase+i*tau/n),r*h))
              for i in range(n)] for h,rad in ((-.41,.88),(.44,.92))]
    low,high = pos-Vector((0,0,r)),pos+Vector((0,0,r))
    ids = len(g.verts)
    g.verts.extend([low,*loops[0],*loops[1],high])
    for i in range(n):
        j = (i+1)%n
        u,v = i/n,(i+1)/n
        indices = [0,1+i,1+j,1+n+i,1+n+j,1+n*2]
        uv = [((u+v)/2,0),(u,.31),(v,.31),(u,.68),(v,.68),((u+v)/2,1)]
        for face in ((0,2,1),(1,2,4,3),(3,4,5)):
            g.faces.append(tuple(ids+indices[j] for j in face))
            g.materials.append(key)
            g.corner_uv[len(g.faces)-1] = [uv[j] for j in face]


def paint_spray(material):
    # The source has a complete spray on bare paper. Key that paper at native
    # resolution and crop around the stem, keeping serrations and berry glints.
    y,x=np.mgrid[:192,:280]
    u,v=x/279,y/191
    rgb=sample(np.dstack([1308+278*u,229-175*v]))
    r,g,b=rgb.transpose(2,0,1)
    mask=np.clip((214-r)/22,0,1)*np.clip((179-g)/20+.45,0,1)
    fade=np.minimum.reduce([x,279-x,y,191-y])
    mask*=np.clip(fade/8,0,1)
    # Steer green-gold paint into the cool middle value between lit and occluded blades.
    foliage=(g>b*1.10)&(g>r*.73)
    rgb[foliage]*=np.array([.87,1.04,.91])
    image=texture_image("Currant · toothed sprays",np.dstack([np.clip(rgb,0,255),mask*255]).astype(np.uint8))
    tree=material.node_tree
    bsdf=tree.nodes["Principled BSDF"]
    tex=tree.nodes.new("ShaderNodeTexImage")
    tex.image=image
    tex.extension='EXTEND'
    tree.links.new(tex.outputs["Color"],bsdf.inputs["Base Color"])
    clip=tree.nodes.new("ShaderNodeMath")
    clip.operation='GREATER_THAN'
    clip.inputs[1].default_value=.46
    tree.links.new(tex.outputs["Alpha"],clip.inputs[0])
    tree.links.new(clip.outputs[0],bsdf.inputs["Alpha"])


def spray(g, anchor, yaw, width, height):
    transverse=Vector((-sin(yaw),cos(yaw),0))
    forward=Vector((cos(yaw),sin(yaw),0))
    spine=anchor+forward*height*.48+Vector((0,0,height*.52))
    top=anchor+forward*height*1.03+Vector((0,0,height*.72))
    rows=[p+transverse*(side*width) for p in (anchor,spine,top) for side in (-.5,.5)]
    g.open_face(rows,[(0,1,3,2),(2,3,5,4)],"sprig",[(u,v) for v in (0,.5,1) for u in (0,1)])


def branch(g, path, radii, sides):
    # Rings share their vertices across each elbow. Only the flared trunk feet
    # are visible at ground level; leaves and smaller branches cap the cut tips.
    rows = []
    for center,r in zip(path,radii):
        rows.append([center+Vector((r*cos(i*tau/sides),r*sin(i*tau/sides),0)) for i in range(sides)])
    for lo,hi in zip(rows,rows[1:]):
        for i in range(sides):
            j = (i+1)%sides
            g.open_face([lo[i],lo[j],hi[j],hi[i]],[(0,1,2,3)],"cane",[(0,0),(1,0),(1,1),(0,1)])


def build_berry_bush(out_path):
    reset_scene()
    g, rng = Study(), random.Random(326)
    for i,(angle,reach,height) in enumerate([(-2.73,.34,.31),(-1.67,.27,.42),(-.50,.31,.36),
                                             (.51,.32,.48),(1.64,.26,.57),(2.64,.27,.43)]):
        axis = Vector((cos(angle),sin(angle),0))
        side = Vector((-sin(angle),cos(angle),0))
        root = axis*.024
        knee = axis*(reach*.49)+side*rng.uniform(-.036,.036)+Vector((0,0,height*.42))
        hub = axis*reach+Vector((0,0,height))
        branch(g,[root,knee,hub],[.029,.021,.009],4)
        for j in range(3):
            origin = knee.lerp(hub,.24+j*.36)
            yaw = angle+(-1 if j%2==0 else 1)*(.70+j*.17)
            tip = origin+Vector((cos(yaw)*.082,sin(yaw)*.082,.055))
            branch(g,[origin,tip],[.008,.003],3)
            for k,fan in enumerate((-.73,.71,.06)):
                if j==0 and k==2:
                    continue
                blade(g,tip,yaw+fan,rng.uniform(.11,.18),rng.uniform(-.46,.73),
                      rng.uniform(.023,.033),("leaf","shade","sage")[(i+j+k)%3],rng.uniform(-.67,.67))
        # The fork carries a pendant cluster under the foliage instead of resting on its surface.
        for j in range(3):
            p = hub+axis*(.052+.028*cos(j*2.20))+side*(sin(j*2.20)*.050)
            p.z -= .046+j*.025
            if j!=2 or i%2:
                currant(g,p,.044 if j==0 else .040,angle+.3*j,"fruit" if j%2 else "ruby")
        for j in (-1,1):
            blade(g,hub,angle+j*.59,.143,.37+j*.23,.034,"sage",j*.43)
        for j,(along,h) in enumerate(((.30,.196),(.63,.235))):
            spray(g,knee.lerp(hub,along)-Vector((0,0,.052)),angle+(-.76 if j else .91),.33,h*1.20)
    # Short inner spurs fill the hollow beneath the six older spreading canes.
    for i in range(2):
        az = -1.0+i*2.51
        crown = Vector((.052*cos(az),.052*sin(az),.40+i*.055))
        branch(g,[Vector((0,0,0)),crown],[.022,.009],3)
        for j in range(3):
            spray(g,crown*.58+Vector((0,0,j*.039)),az+j*1.73,.35,.23)
    g.finish("berry_bush",out_path)
