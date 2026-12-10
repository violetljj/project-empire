"""Aegis housing: a wattle croft, three freemen's cottages and a merchant's jetty."""
from math import pi

import bpy
import numpy as np
from mathutils import Matrix

from building_fittings import banner
from foliage import image_texture
from mesh import box, mesh, plain, profile_z
from task263_eco import prism
from west_civic_craft import LIME, barrel, cleft_slate, glass, oak, slate_roof
from west_europe import STONE, WALL, WOOD
from west_roofs import golden_straw, shingle_slope, thatched_gable


def thatch(x, y, z, w, d, rise):
    straw = golden_straw()
    tree = straw.node_tree
    shader = tree.nodes.get("Principled BSDF")
    # Keep the straw fibres and rolled ends; the old unshadowed straw read as a yellow block.
    for link in list(shader.inputs["Emission Color"].links):
        tree.links.remove(link)
    shader.inputs["Emission Strength"].default_value = 0
    scan = shader.inputs["Base Color"].links[0].from_node
    width, height = scan.image.size
    data = np.empty((height,width,4),np.float32)
    scan.image.pixels.foreach_get(data.ravel())
    data[..., :3] *= (.56,.57,.62)
    scan.image = image_texture("Autumn rye thatch",data)
    thatched_gable(x,y,z,w,d,rise)
    # Twisted hazel spars lash the vulnerable ridge bundles, not the whole slope.
    for side in (-1,1):
        u = x+side*w*.141
        h = z+.081+rise*.764
        oak((u,y-d*.486,h),(u,y+d*.486,h),.032)
        for i in range(5):
            py = y + (i-2)*d*.188
            for sign in (-1,1):
                oak((x+side*w*.190,py+sign*.084,z+.061+rise*.658),
                    (x+side*w*.087,py-sign*.073,z+.071+rise*.865),.022,surface="wood_planed")
    oak((x,y-d*.50,z+rise+.100),(x,y+d*.50,z+rise+.100),.069,surface="wood_planed")


def shingles(x,y,z,w,d,rise):
    for side in (-1,1):
        shingle_slope((x+side*w/2,y,z+.038),(x,y,z+.038+rise),d,courses=8)
    oak((x,y-d*.515,z+rise+.066),(x,y+d*.515,z+rise+.066),.102,bevel=.012)


def fenestration(x,y,z,*,side=0,shutter=False):
    dx,dy = (0,side) if side else (1,0)
    def at(offset,height,depth=.0):
        return x+dx*offset+dy*depth, y+dy*offset-dx*depth,z+height
    def board(name,offset,height,w,h,d,finish,depth=0):
        box(name,at(offset,height,depth),(d,w,h) if side else (w,d,h),finish,bevel=.003)
    board("Window recess",0,0,.301,.331,.036,WOOD)
    board("Oiled horn pane",0,.007,.227,.26,.022,glass(),.022)
    for u in (-.13,.13):
        oak(at(u,-.145,.036),at(u,.145,.036),.038)
    oak(at(0,-.139,.036),at(0,.14,.036),.024)
    oak(at(-.12,0,.04),at(.12,0,.04),.023)
    board("Projecting sill",0,-.163,.377,.049,.118,LIME)
    if shutter:
        for sign in (-1,1):
            u = sign*.218
            board("Open oak shutter",u,0,.13,.286,.044,"wood_planed",.013)
            for h in (-.085,.085):
                board("Shutter ledge",u,h,.129,.033,.027,WOOD,.036)


def porch(x,y,height):
    box("Planked oak door",(x,y,height/2+.114),(.342,.055,height),WOOD,bevel=.006)
    for end in (-1,1):
        u = x+end*.195
        oak((u,y-.022,.094),(u,y-.022,height+.13),.071,bevel=.006)
    for z in (.19,height+.014):
        box("Strap hinges",(x,y-.04,z),(.31,.023,.039),"metal_iron",bevel=0)
    oak((x-.266,y-.05,height+.14),(x+.266,y-.05,height+.14),.092,bevel=.006)
    box("Worn doorstep",(x,y-.061,.088),(.552,.258,.114),STONE)


def hearth(x,y,top):
    box("Hearth stack",(x,y,top-.368),(.225,.236,.739),STONE,bevel=.014)
    box("Drip edge",(x,y,top-.122),(.261,.262,.059),LIME,bevel=.006)
    box("Slab capping",(x,y,top),(.281,.288,.081),LIME,bevel=.009)
    box("Soot in flue",(x,y,top+.041),(.119,.118,.014),plain("Soot",(.042,.032,.021)),bevel=0)


def woodpile(x, y):
    endgrain = plain("Split log ends",(.44,.22,.074))
    for tier in range(3):
        for j in range(3-tier):
            ox, z = x + (j-1+tier*.5)*.098, .091+tier*.088
            obj = profile_z("Firewood",[(.054,0),(.053,.458)],"wood_bark",sides=7,cap=True)
            cap = profile_z("Split ends",[(.042,-.004),(.043,.002)],endgrain,sides=7,cap=True)
            turn = Matrix.Translation((ox,y,z)) @ Matrix.Rotation(-pi/2,4,"X")
            for log in (obj,cap):
                log.data.transform(turn)


def cottage(footprint, review, kind):
    # Slightly cut-back plot corners, leaving the wall and the yard to meet the street.
    w,d,eave,rise,cover,x,y,angle = {
        "tier1": (1.13,1.16,.828,.453,"thatch",-.086,.088,0),
        "main":  (1.31,1.42,1.13,.698,"thatch",-.091,.094,0),
        "v2":    (1.20,1.31,1.21,.70,"wood",-.109,.08,pi/2),
        "v3":    (1.36,1.25,1.19,.79,"slate",-.107,.076,0),
        "tier3": (1.43,1.42,1.90,.821,"wood",-.061,.071,0),
    }[kind]
    basic, rich = kind=="tier1", kind=="tier3"
    # Do not rotate the lot itself: all variations touch the same grid envelope.
    a,b = (side/2 for side in footprint)
    outline = [(-a,-.46),(-.782,-.812),(-.46,-b),(.23,-.918),(.72,-.717),
               (a,-.415),(.91,.512),(.617,.779),(.26,b),(-.867,.846),(-.968,.419)]
    n = len(outline)
    mesh("Trampled yard", [(u*f,v*f,h) for f,h in ((1,0),(.955,.036)) for u,v in outline],
         [tuple(range(n))[::-1],tuple(range(n,n*2))]+[(i,(i+1)%n,n+(i+1)%n,n+i) for i in range(n)],
         "earth_rammed")
    before = set(bpy.context.scene.objects)
    floor = .953 if rich else .213
    front, right = y-d/2,x+w/2
    box("Coursed rubble ground storey",(x,y,(floor+.024)/2),(w-(.095 if rich else -.041),
        d-(.086 if rich else -.039),floor+.041),STONE,bevel=.018)
    prism("Lime and wattle cottage",[(-w/2,floor),(w/2,floor),(w/2,eave),
          (0,eave+rise),(-w/2,eave)],(x,y),(1,0),d,WALL)
    for h in (floor,eave-.029):
        box("Oak belt",(x,y,h),(w+.068,d+.068,.092),WOOD,bevel=.008)
    for side in (-1,1):
        px,py = x+side*w/2, y+side*d/2
        for end in (-1,1):
            ox = x+end*w/2
            oak((ox,py,floor),(ox,py,eave),.079)
            oak((ox,py,eave),(x,py,eave+rise),.074,bevel=.005)
            if not basic:
                oak((px,y+end*d*.459,floor+.012),(px,y+end*d*.251,eave-.023),.066)
        oak((x,py,eave),(x,py,eave+rise),.064)
    span = w+.218
    if cover == "thatch":
        thatch(x,y,eave-.027,span,d+.23,rise)
    else:
        extra = rise*.218/w
        if cover == "slate":
            cleft_slate()
            slate_roof(x,y,eave-extra+.067,span,d+.22,rise+extra,courses=7)
        else:
            shingles(x,y,eave-extra+.022,span,d+.22,rise+extra)
    entry = x-.207
    porch(entry,front+(.03 if rich else -.024),.512 if basic else .632)
    fenestration(x+.276,front-.016,floor+(.33 if basic else .428))
    face = -1 if angle else 1
    fenestration(x+face*(w/2+.016),y-.023,floor+(.322 if basic else .418),
                 side=face,shutter=not basic)
    if rich:
        fenestration(x-.294,front-.016,floor+.428)
        fenestration(right-.03,y+.021,.473,side=1)
        for j in range(6):
            box("Jetty bracket",(x+(j-2.5)*.24,front+.012,.871),(.081,.195,.13),WOOD,bevel=.003)
    if not basic:
        hearth(x+(.332 if kind!="v2" else -.366),y+.321,eave+rise+.173)
        woodpile(right+.175,y-.408)
    if kind != "v2":
        barrel(-.766,front-.089,.036,.101 if basic else .116)
    pole = eave+rise*.52
    oak((x,front,pole+.024),(x,front-.144,pole+.024),.041)
    banner("west_europe",review,(x,front-.13,pole),.251 if basic else .294,.255 if basic else .321)
    if angle:
        rotation = Matrix.Rotation(angle,4,"Z")
        for obj in set(bpy.context.scene.objects)-before:
            obj.data.transform(rotation)


def tier1(footprint,review):
    cottage(footprint,review,"tier1")


def main(footprint,review):
    cottage(footprint,review,"main")


def v2(footprint,review):
    cottage(footprint,review,"v2")


def v3(footprint,review):
    cottage(footprint,review,"v3")


def tier3(footprint,review):
    cottage(footprint,review,"tier3")
