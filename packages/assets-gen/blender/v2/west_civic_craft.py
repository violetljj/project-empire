"""Oak, limestone, lancets and swept slate roofs for the Aegis civic quarter."""
from math import cos, hypot, pi, sin, tau

import numpy as np

from foliage import image_texture
from mesh import beam, box, material, mesh, plain, profile_z
from task263_eco import arched_panel, archivolt, prism
from west_europe import SLATE, STONE, WALL, WOOD
from west_roofs import closed_cover

LIME = "stone_limestone"


def cleft_slate():
    """Keep the scan's fine flaking. Ease only its carbon-black seams at RTS mip sizes."""
    tiles = material(SLATE)
    node = tiles.node_tree.nodes.get("Principled BSDF").inputs["Base Color"].links[0].from_node
    width, height = node.image.size
    pixels = np.empty((height, width, 4), np.float32)
    node.image.pixels.foreach_get(pixels.ravel())
    pixels[..., :3] *= (.93, .93, .93)
    pixels[..., :3] += (.024, .024, .024)
    node.image = image_texture("Split neutral-grey civic slate", pixels)
    tiles.node_tree.nodes.get("Normal Map").inputs["Strength"].default_value = .55


def oak(a, b, width, *, surface=WOOD, bevel=0):
    return beam("Pegged joint", a, b, width, width, surface, bevel=bevel)


def glass():
    pane = plain("Honey-coloured horn lights", (.43, .196, .046), .39)
    shader = pane.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Emission Color"].default_value = (1, .36, .054, 1)
    shader.inputs["Emission Strength"].default_value = .18
    return pane


def bronze():
    return plain("Old yellow bronze", (.57, .28, .065), .42, .43)


def lights(x, y, bottom, height, radius, *, flank=False, count=2):
    """Twin round lights with a continuous sill and deep, individual chamfered openings."""
    dx, dy = (0, 1) if flank else (1, 0)
    spring = bottom + height - radius
    for i in range(count):
        offset = (i - (count - 1) / 2) * (radius * 2 + .069)
        px, py = x + dx * offset, y + dy * offset
        arched_panel("Glazing in the reveal", (px, py), (dx, dy), bottom, spring, radius, glass())
        archivolt((px+dy*.012, py-dx*.012), (dx, dy), spring, radius, .037, .074, LIME, stones=5)
        for side in (-1, 1):
            u = (radius+.017)*side
            oak((px+u*dx, py+u*dy, bottom), (px+u*dx, py+u*dy, spring), .043, surface=LIME)
        z = bottom + height*.46
        oak((px+dy*.022, py-dx*.022, bottom), (px+dy*.022, py-dx*.022, spring+radius), .018)
        oak((px-dx*radius+dy*.022, py-dy*radius-dx*.022,z),
            (px+dx*radius+dy*.022, py+dy*radius-dx*.022,z), .019)
    length = (2*radius+.069)*count+.092
    box("Deep stone drip sill", (x+dy*.021, y-dx*.021, bottom-.022),
        (.11, length, .060) if flank else (length, .11, .060), LIME, bevel=.007)


def slate_roof(x, y, eave, width, depth, rise, *, courses):
    """Continuous lapped courses, correct fall-line UVs and a segmented roll ridge."""
    half = width / 2
    for side in (-1, 1):
        rows, distance = [], []
        for j in range(courses+1):
            level = j/courses
            section = [(0, 0)] if j == 0 else [(level-.009, -.009), (level, .014)]
            for t, lip in section:
                sag = -.027*sin(pi*t)
                rows.append([(x + side * half*(1-t), y+u, eave+rise*t+sag+lip)
                             for u in (-depth/2, depth/2)])
                distance.append(t*hypot(half,rise))
        closed_cover("Lapped slate and drip edges", rows, .066, SLATE, (0, 1), distance)
        for end in (-1, 1):
            py = y+end*depth/2
            oak((x+side*half, py, eave-.022), (x, py, eave+rise-.02), .078, bevel=.007)
        ox = x + side*(half-.066)
        oak((ox,y-depth*.51,eave-.046), (ox,y+depth*.51,eave-.046), .077, bevel=.009)
    rolls = round(depth/.39)
    for j in range(rolls):
        box("Hand-laid ridge cap", (x,y+((j+.5)/rolls-.5)*depth,eave+rise+.025),
            (.135,depth/rolls+.002,.104), STONE, bevel=.013)


def gabled_hall(x, y, w, d, bottom, eave, rise, *, wall=WALL, courses=8):
    half, front = w/2, y-d/2
    crown = eave+rise
    prism("Lime and oak upper chamber",
          [(-half,bottom),(half,bottom),(half,eave),(0,crown),(-half,eave)],
          (x,y),(1,0),d,wall)
    overhang = .132
    slate_roof(x,y,eave-rise*overhang/half+.075,w+2*overhang,d+.23,rise*(1+overhang/half),
               courses=courses)
    for end in (-1, 1):
        sy = y+end*(d/2+.02)
        box("Cross-tie under gable", (x,sy,eave-.025), (w+.095,.084,.091), WOOD, bevel=.006)
        for side in (-1,1):
            oak((x+side*half,sy,eave), (x,sy,crown), .076, bevel=.005)
            oak((x+side*(half-.037),sy,bottom), (x+side*(half-.037),sy,eave), .084)
            oak((x+side*(half-.12),sy,eave), (x+.32*side*half,sy,bottom+.028), .068)
            oak((x+side*.31*half,sy,eave), (x+side*.31*half,sy,eave+rise*.655), .059)
        oak((x,sy,eave), (x,sy,crown-.03), .077)
    box("Jetty plate", (x,y,bottom+.008), (w+.112,d+.11,.108), WOOD, bevel=.011)
    return front


def spire(x, y, z, span, rise, *, octagonal=False):
    """A sweeping splayed eave and steep pavilion; seams follow the actual hips."""
    n = 8 if octagonal else 4
    radius = span*.5 / cos(pi/n)
    rings = [(1,0),(1,.073),(.79,.18),(.56,.40),(.083,1)]
    vertices = [(x+radius*r*cos((i+.5)*tau/n),y+radius*r*sin((i+.5)*tau/n),z+h*rise)
                for r,h in rings for i in range(n)]
    faces = [tuple(range(n))[::-1],tuple(range(len(vertices)-n,len(vertices)))]
    for row in range(len(rings)-1):
        for i in range(n):
            a, b = row*n+i, row*n+(i+1)%n
            faces.append((a,b,b+n,a+n))
            if row >= 1:
                oak(vertices[a],vertices[a+n],.028,surface=plain("Oxidised hip rolls",(.227,.167,.105),.54,.32))
    mesh("Bell lantern swept slate cap",vertices,faces,SLATE)
    tip = z+rise
    profile_z("Turned bronze finial", [(.047,tip-.035),(.061,tip+.014),(.035,tip+.074),
              (.050,tip+.095),(.008,tip+.244)], bronze(), center=(x,y), sides=10, cap=True)


def barrel(x,y,z,r):
    stave = [(r*f,z+r*h) for f,h in ((.83,0),(.96,.27),(1,1.18),(.94,1.95),(.84,2.28))]
    profile_z("Hooped oak cask",stave,"wood_planed",center=(x,y),sides=12,cap=True)
    for h in (.33,1.72):
        profile_z("Iron cooper's hoop",[(.988*r,z+r*h),(.989*r,z+r*(h+.17))],"metal_iron",
                  center=(x,y),sides=12)
