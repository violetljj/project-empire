"""Paint sheets for the two mobile dioramas. Each exposed wheel has an authored face."""

from functools import lru_cache
from math import pi

import bpy
import numpy as np
from building_craft import Joinery
from common_utils import make_pbr_material, make_team_color_material


CELL, GUTTER = 128, 3
N = CELL - 2 * GUTTER
Y, X = (np.mgrid[0:N, 0:N].astype(float) + .5) / N
CELLS = ("oak", "darkwood", "honey", "wheel", "wrought", "gilt", "shingle", "oxhide",
         "endgrain", "rope", "ink", "trim", "ivory", "stone", "plum", "crest")
BASE = ("995f39", "693b2a", "bd8450", "9b653f", "555664", "c89345", "4e5272", "845235",
        "b87947", "c79656", "332c32", "93414b", "ecce92", "837c71", "514965", "477588")


def pigment(code):
    return np.array([int(code[i:i+2], 16) for i in (0, 2, 4)]) / 255


def splotch(rgb, mask, color):
    a = np.clip(mask, 0, 1)[..., None]
    return rgb * (1-a) + a * pigment(color)


def leaf(rgb, ox, oy, width, height, angle, color):
    dx,dy=X-ox,Y-oy
    x=(dx*np.cos(angle)+dy*np.sin(angle))/width
    y=(-dx*np.sin(angle)+dy*np.cos(angle))/height
    return splotch(rgb, np.clip((1-abs(x)-y**2)*14,0,1), color)


@lru_cache(maxsize=1)
def sheet():
    rng = np.random.default_rng(6954)
    atlas = np.ones((CELL * 4, CELL * 4, 4), dtype=np.float32)
    for i, name in enumerate(CELLS):
        rgb = np.broadcast_to(pigment(BASE[i]), (N, N, 3)).copy()
        fine = rng.normal(0, .009, (N, N))
        broad = .025*np.sin(9*X+6*Y)*np.sin(7*Y+1.4)
        if name in ("oak", "darkwood", "honey", "wheel", "shingle"):
            u, v = (Y, X) if name == "wheel" else (X, Y)
            warp = v + .017*np.sin(9*u+6*v)+.013*np.sin(19*u+10*v)
            knot = np.exp(-((u-.58)/.16)**2-((v-.56)/.12)**2)
            warp += np.sign(v-.56)*.059*knot
            vein = .5+.5*np.sin(2*pi*warp*13 + .3*np.sin(62*warp))
            rgb += (.068*np.sin(warp*29)-.14*vein**9 + .017*np.sin(240*warp))[...,None]
            for j in range(28):
                a,b = rng.random(2)
                dash = np.exp(-((u-a)/rng.uniform(.012,.078))**2-((v-b-.012*(u-a))/.0037)**2)
                rgb += dash[..., None] * rng.choice([-.13,.12])
            if name == "wheel":
                radius = np.hypot(X-.5, Y-.5)
                rgb -= (.27*np.exp(-(np.sin(X*pi*5+.2)/.09)**2))[...,None]
                rgb = splotch(rgb, np.clip((radius-.415)*240,0,1), "52575a")
                rgb += (.17*np.exp(-((radius-.421)/.006)**2)+.12*np.exp(-((radius-.479)/.006)**2))[..., None]
                for angle in np.arange(10)*2*pi/10:
                    px, py = .5+.452*np.cos(angle), .5+.452*np.sin(angle)
                    d = np.hypot(X-px, Y-py)
                    rgb = splotch(rgb, np.clip((.016-d)*180,0,1), "373438")
                    rgb = splotch(rgb, np.clip((.010-np.hypot(X-px+.003,Y-py-.005))*260,0,1), "dfb775")
        elif name == "trim":
            rgb=np.broadcast_to(pigment("a9713b"),(N,N,3)).copy()
            for sign in (-1,1):
                curve=.5+sign*.20*np.cos(4*pi*X)
                rgb=splotch(rgb,np.exp(-((Y-curve+.016)/.035)**2),"654329")
                rgb=splotch(rgb,np.exp(-((Y-curve)/.020)**2),"f2c574")
            line=np.minimum(abs(Y-.10),abs(Y-.90))
            rgb=splotch(rgb,np.exp(-(line/.022)**2),"e9bb6c")
            for u in (.125,.375,.625,.875):
                rgb=leaf(rgb,u,.50,.031,.104,0,"e4b36a")
        elif name=="crest":
            rgb=np.broadcast_to(pigment("484061"),(N,N,3)).copy()
            edge=np.minimum(np.minimum(X,1-X),np.minimum(Y,1-Y))
            # The border follows the shield's kite outline, including its pointed foot.
            edge=np.minimum(edge, .50-abs(X-.5)+.58*(Y-.43))
            rgb=splotch(rgb,np.clip((.079-edge)*75,0,1),"c6934c")
            rgb=leaf(rgb,.5,.57,.075,.29,0,"e9b657")
            rgb=leaf(rgb,.36,.51,.069,.18,.73,"efc276")
            rgb=leaf(rgb,.64,.51,.069,.18,-.73,"efc276")
            rgb=leaf(rgb,.5,.36,.17,.035,0,"f7d087")
        elif name == "endgrain":
            d = np.hypot((X-.53)*.94,Y-.47) + .01*np.sin(14*X+6*Y)
            rgb -= (.18*np.exp(-((np.mod(d,.080)-.008)/.006)**2))[...,None]
        elif name in ("wrought", "gilt"):
            rgb += (.034*np.sin(Y*23+X*7)+.055*Y)[...,None]
            for _ in range(48):
                a,b=rng.random(2)
                mark=np.exp(-((X-a)/.014)**2-((Y-b-.47*(X-a))/.004)**2)
                rgb += mark[...,None]*rng.choice([-.15,.17])
        elif name == "rope":
            braid = np.sin(88*X+13*np.sin(pi*Y))
            rgb += (.075*braid-.105*(braid<-.78))[...,None]
        elif name in ("plum", "oxhide"):
            rgb += (.019*np.sin(123*X)*np.cos(144*Y)+.031*np.cos(7*X))[...,None]
        rgb += (fine+broad)[...,None]
        a,b = (i%4)*CELL, (i//4)*CELL
        atlas[b:b+CELL,a:a+CELL,:3] = np.pad(np.clip(rgb,0,1),((GUTTER,GUTTER),(GUTTER,GUTTER),(0,0)),mode="edge")
    return atlas


def palette():
    image = bpy.data.images.new("Coachmaker's paint and hammered leaf", width=512, height=512, alpha=False)
    image.pixels.foreach_set(sheet().ravel())
    image.pack()
    matte = make_pbr_material("MAT_COACHMAKER_PAINT", (1,1,1,1), .84)
    metal = make_pbr_material("MAT_EMBOSSED_IRON_AND_GILT", (1,1,1,1), .48, .53)
    for mat in (matte, metal):
        tree = mat.node_tree
        tex = tree.nodes.new("ShaderNodeTexImage")
        tex.image = image
        color = tree.nodes.new("ShaderNodeVertexColor")
        color.layer_name = "Patina"
        mix = tree.nodes.new("ShaderNodeMixRGB")
        mix.blend_type = "MULTIPLY"
        mix.inputs[0].default_value = 1
        tree.links.new(tex.outputs["Color"], mix.inputs[1])
        tree.links.new(color.outputs["Color"], mix.inputs[2])
        tree.links.new(mix.outputs["Color"], tree.nodes["Principled BSDF"].inputs["Base Color"])
    return {key:metal if key in ("wrought","gilt") else matte for key in CELLS} | {"team":make_team_color_material()}


def finish_surface(model, tags):
    mesh = model.data
    uv = mesh.uv_layers.new(name="Coachmaker paint")
    joinery = Joinery()
    joinery.verts = [v.co.copy() for v in mesh.vertices]
    joinery.faces = [list(p.vertices) for p in mesh.polygons]
    joinery.materials = tags
    neutral = {name:(None,(1,1,1,1)) for name in set(tags)}
    colors = mesh.color_attributes.new(name="Patina", type="BYTE_COLOR", domain="CORNER")
    colors.data.foreach_set("color", joinery.occluded_colors(mesh,neutral))
    for face, tag in zip(mesh.polygons,tags):
        if tag=="team":
            continue
        points=[mesh.vertices[i].co for i in face.vertices]
        if tag=="crest":
            projection=np.array([(p.x,p.z) for p in points])
            tile=(projection-projection.min(0))/np.ptp(projection,axis=0)*.99+.005
        elif tag=="wheel" and abs(face.normal.x)>.94:
            projection=np.array([(p.y,p.z) for p in points])
            origin=(projection.max(0)+projection.min(0))/2
            tile=(projection-origin)/np.ptp(projection,axis=0)*.965+.5
        else:
            edges=[b-a for a,b in zip(points,points[1:]+points[:1])]
            axis=max(edges,key=lambda a:a.length_squared).normalized()
            if axis[max(range(3),key=lambda j:abs(axis[j]))]<0:
                axis.negate()
            cross=face.normal.cross(axis).normalized()
            projection=np.array([(p.dot(axis),p.dot(cross)) for p in points])
            low=projection.min(0)
            span=np.ptp(projection,axis=0)
            size=span*1.01+.00001 if tag=="trim" else np.maximum(span*1.04,(.43,.105))
            used=span/size
            shift=np.mod([face.center.z*3.71+face.center.x*.6,face.center.y*2.88],1)
            tile=(projection-low)/size+shift*(1-used)
        idx=CELLS.index(tag)
        coords=(np.array([(idx%4)*CELL,(idx//4)*CELL])+GUTTER+.5+tile*(N-1))/512
        for loop, pair in zip(face.loop_indices,coords):
            uv.data[loop].uv=pair
