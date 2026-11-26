"""Painted costume swatches, ornamental metalwork and wrapped faces for the six foot miniatures."""

from math import atan2, tau
from functools import lru_cache
from pathlib import Path

import bpy
import imbuf
import numpy as np
from mathutils import Vector

from common_utils import make_pbr_material
from unit_mesh import Brush, UnitMesh


CELL, PAD = 92, 3
Y, X = (np.mgrid[:CELL, :CELL] + .5) / CELL
COLORS = {
    "ink": "26252b", "cream": "f1dfb0", "gold": "c58b3c", "silver": "9eabaf",
    "bronze": "ae7133", "jade": "1d9188", "obsidian": "373e49", "silk": "6a2941",
    "indigo": "354461", "ochre": "c78c43", "linen": "d9bc8a", "madder": "9d3940",
    "hide": "744b30", "skin": "c78960", "face": "c78960", "fur": "8c8371",
    "leopard": "ca9040", "quill": "378e86", "plume": "ad3c43", "hair": "513b2e",
    "lamellar": "444650", "iron": "6a7880", "wood": "8c5b33", "pitch": "1e2125",
    "leaf": "e2c68b", "roundel": "cd983c", "sun": "dba742", "beard": "a86434",
}
METALS = {"gold", "silver", "bronze", "obsidian", "iron", "lamellar", "sun"}

# Local sampled brushwork from our approved boards. Coordinates use a 1000 px
# plate width. Each quadrilateral runs bottom-left to top-left around the patch.
STUDIES = {
    "roundel": ("siege_monks",[(314,493),(372,479),(350,396),(295,409)],1,.82),
    "sun": ("unique_units",[(692,502),(734,499),(728,452),(687,455)],1,.96),
    "lamellar": ("unique_units",[(583,120),(623,118),(621,100),(589,101)],3,.74),
    "fur": ("unique_units",[(21,510),(39,502),(60,444),(43,451)],3,.82),
    "beard": ("unique_units",[(119,427),(139,423),(138,397),(122,402)],2,.65),
    "iron": ("unique_units",[(853,466),(882,457),(883,432),(859,427)],2,.53),
    "madder": ("unique_units",[(821,462),(835,461),(843,437),(828,429)],3,.48),
    "silk": ("siege_monks",[(873,223),(897,223),(885,163),(871,163)],3,.72),
    "indigo": ("siege_monks",[(791,237),(822,244),(836,193),(815,199)],3,.68),
    "ochre": ("siege_monks",[(232,512),(265,521),(273,474),(238,477)],3,.70),
    "linen": ("siege_monks",[(306,537),(334,530),(329,512),(314,517)],3,.45),
    "wood": ("siege_monks",[(587,190),(612,188),(597,120),(577,132)],2,.42),
}


@lru_cache(maxsize=2)
def study_plate(name):
    source=Path(__file__).resolve().parents[1]/"concepts"/(name+".png")
    buf=imbuf.load(str(source))
    with buf.with_buffer() as view:
        pixels=np.asarray(view)[::-1,:,:3].copy()
    buf.free()
    return pixels


def transfer_brushwork(canvas,tag):
    name,corners,repeat,strength=STUDIES[tag]
    source=study_plate(name)
    bl,br,tr,tl=np.asarray(corners)*source.shape[1]/1000
    u=X[...,None]
    if repeat>1:
        u=1-abs((u*repeat)%2-1)
    v=Y[...,None]
    pos=(1-v)*(bl*(1-u)+br*u)+v*(tl*(1-u)+tr*u)
    pos=np.clip(pos,[0,0],[source.shape[1]-2,source.shape[0]-2])
    ix,iy=np.floor(pos).astype(int).transpose(2,0,1)
    fx,fy=(pos[:,:,0]-ix)[...,None],(pos[:,:,1]-iy)[...,None]
    paint=((source[iy,ix]*(1-fx)+source[iy,ix+1]*fx)*(1-fy)
           +(source[iy+1,ix]*(1-fx)+source[iy+1,ix+1]*fx)*fy)/255
    if tag not in {"sun","roundel"}:
        # Lift the painted shadows so the model may still receive scene light.
        paint=np.clip(paint*.90+.10*canvas.mean(axis=(0,1)),0,1)
    return canvas*(1-strength)+paint*strength


def rgb(hex_code):
    return np.array([int(hex_code[i:i+2], 16) for i in (0, 2, 4)]) / 255


def tint(canvas, mask, color):
    weight = np.clip(mask, 0, 1)[..., None]
    canvas[:] = canvas * (1 - weight) + rgb(color) * weight


def ellipse(x, y, a, b):
    return np.clip((1 - ((X-x)/a)**2 - ((Y-y)/b)**2) * min(a, b)*CELL + .5, 0, 1)


def line(x1, y1, x2, y2, radius):
    dx, dy = x2-x1, y2-y1
    t = np.clip(((X-x1)*dx + (Y-y1)*dy) / max(dx*dx+dy*dy, 1e-10), 0, 1)
    return np.clip((radius - np.hypot(X-x1-dx*t, Y-y1-dy*t))*CELL+.5, 0, 1)


def face(canvas, kind):
    dark = "513320" if kind != "frost_berserker" else "78401f"
    for side in (-1, 1):
        u = .5+side*.085
        tint(canvas, ellipse(u,.50,.048,.057)*.56, "956145")
        tint(canvas, ellipse(u,.526,.034,.022), "482e24")
        tint(canvas, ellipse(u,.532,.026,.012), "dfc49b")
        tint(canvas, ellipse(u,.533,.011,.015), "352c28")
        tint(canvas, line(u-side*.032,.575,u+side*.035,.604,.013), dark)
        tint(canvas, line(u+side*.016,.40,u+side*.052,.438,.012)*.35, "f8c48b")
        if kind not in {"skirmisher", "jaguar_warrior"}:
            tint(canvas, line(.5+side*.004,.313,.5+side*.067,.272,.026), dark)
    tint(canvas, line(.465,.224,.538,.222,.009), "794738")
    tint(canvas, ellipse(.5,.355,.032,.018)*.6, "a76846")
    if kind == "monk":
        for side in (-1, 1):
            tint(canvas, line(.5+side*.115,.47,.5+side*.16,.488,.006)*.5, "6c4b36")


def swatch(tag, kind):
    tone = {"jaguar_warrior":"ac7049", "skirmisher":"b78052", "monk":"ce986d",
            "frost_berserker":"e0ab7a"}.get(kind, COLORS["skin"])
    base = rgb(tone if tag in {"skin", "face"} else COLORS[tag])
    rng = np.random.default_rng(14+sum(map(ord, tag)))
    grain = rng.normal(0,.010,(CELL,CELL))
    wash = .91+.10*Y + .025*np.sin(18*X+9*Y)*np.cos(14*Y-4*X)
    canvas = np.clip(base*(wash+grain)[...,None], 0, 1)
    if tag == "face":
        face(canvas, kind)
    elif tag in {"silk","indigo","ochre","linen","madder"}:
        # Flax weave and brocaded hems, offset from the fold valleys.
        canvas *= (.95+.062*np.sin(38*X+1.4*np.sin(4*Y))+.012*np.sin(190*X))[...,None]
        for v in (.075,.183):
            tint(canvas, (abs(Y-v)<.010), "e4b86b")
        cell = np.mod(X*10,1)
        braid = abs(abs(cell-.5)*.12-abs(Y-.13))
        tint(canvas, (braid < .009)*(Y>.072)*(Y<.185), "c99a56")
        if tag in {"silk","indigo"}:
            for u in (.13,.38,.63,.88):
                for v in (.39,.73):
                    tint(canvas, line(u,v-.05,u,v+.05,.008)*.65, "e2b563")
                    for side in (-1,1):
                        tint(canvas, line(u,v,u+side*.025,v+.027,.008)*.65,"e2b563")
    elif tag == "lamellar":
        row = np.floor(Y*5)
        u = np.mod(X*12+row*.5, 1)
        v = np.mod(Y*5, 1)
        tint(canvas, np.maximum((v<.08), (u<.065)), "24282e")
        tint(canvas, (v>.83)*(u>.1)*(u<.91), "797a73")
        tint(canvas, (((u-.25)/.11)**2+((v-.67)/.1)**2<1), "cf9d59")
    elif tag == "leopard":
        for row in range(5):
            for col in range(8):
                u, v = (col+rng.uniform(.22,.79))/8, (row+rng.uniform(.28,.74))/5
                mark = ellipse(u,v,.039,.042)
                tint(canvas, mark, "47362b")
                tint(canvas, ellipse(u+.007,v+.003,.016,.019)*mark*.9, "9c612d")
    elif tag in {"fur","hair","beard","wood","plume","quill"}:
        phase = X * (98 if tag == "wood" else 162) + 3*np.sin(Y*8 + X*8)
        if tag in {"quill","plume"}:
            phase = Y*78 - abs(X-.5)*48
            tint(canvas, (abs(X-.5)<.021)*.8, "efc77d")
        canvas *= (.98+.054*np.sin(phase)+.028*np.sin(phase*.5))[...,None]
        if tag in {"fur","hair","beard"}:
            for i in range(88):
                u,v = rng.uniform(-.04,1.04,2)
                shift = .015*np.sin(18*u) + rng.uniform(-.016,.016)
                length = rng.uniform(.025,.087)
                color = ("544f4d" if i%3 else "c4b798") if tag=="fur" else ("392d26" if i%3 else "b68a59")
                tint(canvas,line(u,v,u+shift,v-length,.0055)*.65,color)
    elif tag in {"gold","iron","bronze","silver","obsidian"}:
        canvas *= (.83+.20*Y+.10*np.sin(7*X+3*Y))[...,None]
        for _ in range(12):
            u,v = rng.random(2)
            tint(canvas,line(u,v,u+.07,v+.024,.004)*.40,"f9ddb2")
    elif tag == "leaf":
        for v in np.linspace(.20,.86,9):
            for u in (.13,.57):
                tint(canvas,line(u,v,u+rng.uniform(.22,.30),v,.009)*.8,"715031")
        tint(canvas,line(.5,.1,.5,.93,.014),"926f42")
    elif tag in {"roundel","sun"}:
        u,v = X-.5,Y-.5
        radius,angle = np.hypot(u,v),np.arctan2(v,u)
        tint(canvas,(abs(radius-.45)<.018)|(abs(radius-.36)<.010),"734625")
        petals = .17+.13*(.5+.5*np.cos((8 if tag=="roundel" else 12)*angle))**2
        tint(canvas,(radius<petals)*(radius>.115),"32465c" if tag=="roundel" else "905025")
        if tag == "sun":
            tint(canvas,(abs(radius-.21)<.025),"f2c45f")
            for s in (-1,1):
                tint(canvas,ellipse(.5+s*.085,.54,.047,.030),"59331f")
            tint(canvas,line(.435,.415,.565,.415,.021),"673922")
    if tag in STUDIES:
        canvas=transfer_brushwork(canvas,tag)
    return np.clip(canvas, 0, 1)


class GarmentBrush(Brush):
    def solid(self, vertices, faces, material):
        if material == "team":
            slot = "team"
        else:
            slot = "metal" if material in METALS else "gouache"
        first_vertex = len(self.mesh.vertices)
        first_face = len(self.mesh.faces)
        super().solid(vertices, faces, slot)
        xyz = np.asarray(vertices, dtype=float)
        low, high = xyz.min(axis=0), xyz.max(axis=0)
        span = np.maximum(high-low, 1e-7)
        mid = (high+low)/2
        for face in self.mesh.faces[first_face:]:
            p = xyz[[index-first_vertex for index in face]]
            uv = (p[:,[0,2]]-low[[0,2]])/span[[0,2]]
            if material == "leaf":
                uv = (p[:,:2]-low[:2])/span[:2]
            elif material not in {"roundel","sun","quill","plume"}:
                if np.ptp(p[:,2]) < .00001:
                    uv = (p[:,:2]-low[:2])/span[:2]
                else:
                    u = np.array([.5+atan2((x-mid[0])/span[0],-(y-mid[1])/span[1])/tau for x,y,_ in p])
                    if u.max()-u.min()>.5:
                        u = np.where(u<.5,u+1,u)
                        u = np.clip(u,0,1)
                    uv[:,0] = u
            self.mesh.islands.append((material,uv))


class PaintedInfantry(UnitMesh):
    def __init__(self, name):
        super().__init__(name)
        self.islands = []
        for key, rough, metal in [("gouache",.78,.03),("metal",.53,.38)]:
            self.palette[key] = make_pbr_material("MAT_"+name.upper()+"_"+key.upper(), (1,1,1,1), rough, metal)

    def brush(self, bone, height=0):
        return GarmentBrush(self, bone, Vector((0,0,height)))

    def assemble(self):
        arm = super().assemble()
        obj = next(iter(arm.children))
        tags = sorted({tag for tag,_ in self.islands} - {"team"})
        columns = 4
        rows = (len(tags)+columns-1)//columns
        pitch = CELL+2*PAD
        pixels = np.ones((rows*pitch, columns*pitch, 4),dtype=np.float32)
        for i,tag in enumerate(tags):
            x,y = (i%columns)*pitch, (i//columns)*pitch
            pixels[y:y+pitch,x:x+pitch,:3] = np.pad(swatch(tag,self.name),((PAD,PAD),(PAD,PAD),(0,0)),mode="edge")
        image = bpy.data.images.new(self.name+" painted costume",width=columns*pitch,height=rows*pitch,alpha=False)
        image.pixels.foreach_set(pixels.ravel())
        image.pack()
        uv = obj.data.uv_layers.new(name="Brocade and brushwork")
        for face,(tag,coords) in zip(obj.data.polygons,self.islands,strict=True):
            # Spherical highlights soften flesh, velvet and fur. Trim, buckles,
            # pressed metal and faceted blades keep hard chisel edges.
            face.use_smooth = tag in {"skin","face","fur","leopard","hair","beard","quill",
                                      "silk","indigo","ochre","linen","madder","hide","team"}
            if tag == "team":
                continue
            i = tags.index(tag)
            origin = np.array([(i%columns)*pitch+PAD+.5,(i//columns)*pitch+PAD+.5])
            coords=(origin+coords*(CELL-1))/np.array([columns*pitch,rows*pitch])
            for loop,xy in zip(face.loop_indices,coords):
                uv.data[loop].uv = xy
        for slot in ("gouache","metal"):
            tree=self.palette[slot].node_tree
            tex=tree.nodes.new("ShaderNodeTexImage")
            tex.image=image
            tree.links.new(tex.outputs["Color"],tree.nodes["Principled BSDF"].inputs["Base Color"])
        return arm
