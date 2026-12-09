"""Ground stamps, exposed gold seams and tile-aligned cliff geology."""

from math import cos, hypot, pi, sin, sqrt, tau
from random import Random

from mesh import UV_SURFACE
from terrain_prop_materials import exposed_ledge, mineral, shore, stone
from terrain_prop_mesh import part


def chip(name, rng, center, size, material, *, corners=6, smooth=False):
    cx, cy = center
    rx, ry, h = size
    angle = rng.uniform(0, tau)
    points = []
    for ring, (span, height) in enumerate(((.90,0), (1.0,.39), (.66,1))):
        for i in range(corners):
            phase = angle + tau*i/corners
            ridge = rng.uniform(.81,1.15)
            points.append((cx+cos(phase)*rx*span*ridge+.09*ring*rx,
                           cy+sin(phase)*ry*span*ridge,
                           h*height*(1 if not ring else rng.uniform(.84,1.13))))
    faces = [tuple(range(corners-1,-1,-1)),tuple(range(2*corners,3*corners))]
    for r in range(2):
        for i in range(corners):
            a, b = r*corners + i, r*corners + (i+1)%corners
            faces.append((a,b,b+corners,a+corners))
    return part(name, points, faces, material, smooth=smooth)


def pebble_shore(variant):
    rng = Random(36151 + 257*variant)
    sand = shore("Damp alluvial gravel", variant)
    waterworn = stone("Waterworn slate pebbles", "stone_river", color=(.93,.97,1.01), roughness=.77)
    bleached = stone("Pale quartzite pebbles", "stone_limestone", color=(1.03,1.01,.94), roughness=.82)
    part("Two-tile feathered riverbank", ((-1,-.50,.003),(1,-.50,.003),(1,.50,.003),(-1,.50,.003)),
         ((0,1,2,3),), sand, uv=((0,0),(1,0),(1,1),(0,1)))
    count = (17,16,18)[variant]
    for i in range(count):
        phase = i*2.39996 + variant*.96
        radius = .70*sqrt((i+.15)/count)
        x = radius*cos(phase)*(.96 if variant != 1 else 1.12)+rng.uniform(-.053,.053)
        y = radius*sin(phase)*(.47 if variant != 2 else .32) + (0.10 if variant else -.065)*sin(4*x+.80*variant)
        width = rng.uniform(.036,.079)*(1.16 if i%6 == 0 else 1.)
        chip("Rounded cobble on the silt", rng, (x,y), (width,width*rng.uniform(.70,.94),width*rng.uniform(.34,.61)),
             bleached if (i+variant)%4 == 0 else waterworn, corners=5, smooth=True)


def lode_body(rng, center, dimensions, variant, surfaces):
    sx,sy,h = dimensions
    u,v = center
    sides, levels = 14, 9
    turn = (0,.40,-.24)[variant]
    points = []
    for level, span in enumerate((.74,.99,1,.94,.91,.90,.80,.60,.36)):
        for j in range(sides):
            a = tau*j/sides
            fracture = .14*sin(a*3+.9*variant) + .082*cos(5*a-.83)
            lode = .49 + .145*sin(a+variant*.9) + .066*sin(3*a-variant*.4)
            width = .013 + .042*(.5+.5*cos(a*2 + .4*variant))**1.65
            fork = min(.800, lode + width + .026 + .10*(.5+.5*cos(a*2+.33*variant))**2)
            z = (0, .125, min(.24,lode-width-.032), lode-width, lode,
                 lode+width*.70, fork, .86, .99)[level]
            if level in (1,2,6,7,8):
                z += rng.uniform(-.058,.056)
            r = span*(1+fracture + rng.uniform(-.055,.055))
            x = sx*(cos(a)*r + (.11+.08*variant)*z)
            y = sy*(sin(a)*r - .12*z)
            points.append((u+x*cos(turn)-y*sin(turn), v+x*sin(turn)+y*cos(turn), h*z))
    faces, materials = [], []
    seam = ((8,9,11,12,13), (0,1,9,10,12,13), (7,8,9,11,12,0))[variant]
    for row in range(levels-1):
        for i in range(sides):
            a, b = row*sides+i, row*sides+(i+1)%sides
            faces.extend(((a,b,b+sides),(a,b+sides,a+sides)))
            if row in (3,4) and i in seam:
                materials.extend((1,2) if (i+row)%3 else (2,1))
            elif row == 5 and i in (seam[-2],seam[-1]):
                materials.extend((0,2))
            else:
                materials.extend((0,0))
    faces.extend((tuple(range(sides-1,-1,-1)),tuple(range((levels-1)*sides,levels*sides))))
    materials += [0,0]
    rock = part("Fractured bedrock with continuous mineral band", points, faces, surfaces[0])
    for surface in surfaces[1:]:
        rock.data.materials.append(surface)
    for face, index in zip(rock.data.polygons, materials, strict=True):
        face.material_index = index


def gold_vein_outcrop(variant):
    rng = Random(40429 + 721*variant)
    host = stone("Iron stained highland bedrock", "terrain_dry_rock", color=(1.01,.97,.89))
    quartz = stone("Weathered bright fracture", "stone_limestone", color=(.87,.83,.70), roughness=.81)
    clean = mineral("Fine native gold in the fracture", (.76,.52,.175), .45, .46)
    rind = mineral("Dull oxidized mineral edge", (.62,.50,.27), .65, .29)
    dimensions = ((.69,.48,.67),(.52,.46,.93),(.61,.56,.78))[variant]
    center = ((-.07,0),(.02,-.032),(-.10,.09))[variant]
    lode_body(rng, center, dimensions, variant, (host,clean,rind))
    for i in range(5 + 2*variant):
        a = i*2.39996 + .65*variant
        x, y = .69*cos(a), .51*sin(a)
        scale = rng.uniform(.115,.222)
        chip("Small broken bedrock at the base", rng, (x,y), (scale,scale*.69,scale*rng.uniform(.48,1.)),
             quartz if i%3 == 1 else host)


# Shared seam section. Depth is the signed lateral offset in the direction of
# the tile's local +Y with +X as its travel direction.
SECTION = (
    (-.462,0),(-.453,.075),(-.427,.141),(-.384,.204),(-.364,.277),(-.387,.328),
    (-.382,.408),(-.329,.479),(-.298,.561),(-.335,.628),(-.312,.682),(-.258,.744),
    (-.284,.829),(-.249,.938),(-.214,1.046),(-.140,1.095),(-.045,1.123),
    (.120,1.111),(.285,1.067),(.413,1.021),(.453,.968),(.456,.527),(.456,0),
)


def cliff_plan(kind, distance, depth):
    if kind == "outer_corner":
        if distance == 0:
            return -.5, depth
        if distance == 1:
            return -depth, .5
        angle = (distance-1)*pi/2
        radius = .5 - depth
        return -.5+radius*cos(angle), .5+radius*sin(angle)
    return distance-.5, depth


def layered_cliff(kind):
    if kind in ("straight_v2","straight_v3"):
        from task285_map_cliffs import straight_variant
        return straight_variant(kind)
    rng = Random({"straight": 8957, "outer_corner": 9263, "end": 9857}[kind])
    shadow = stone("Fine streaks in layered slate", "terrain_dry_rock", color=(.96,.93,.85), bands=True)
    shelf = exposed_ledge()
    bed = stone("Low dusty foot of the cliff", "terrain_dry_rock", color=(.94,.88,.78), bands=True)
    length = [0.]
    for (a,b),(x,y) in zip(SECTION, SECTION[1:]):
        length.append(length[-1]+hypot(x-a,y-b))
    span = length[-1] + hypot(SECTION[-1][0]-SECTION[0][0],SECTION[-1][1]-SECTION[0][1])
    outline, uv = [], []
    segments = 16 if kind == "outer_corner" else 14
    for step in range(segments+1):
        t = step/segments
        envelope = sin(pi*t)**2
        taper = (max(0,(t-.16)/.84)**1.60) if kind == "end" else 0
        for layer, (depth, height) in enumerate(SECTION):
            jitter = .016*sin(t*19 + layer*.33) + .010*sin(t*44-layer*.91)
            cross = depth*(1-.37*taper)+envelope*jitter if layer < 21 else depth*(1-.37*taper)
            peak = height*(1-.84*taper)*(1 + .052*envelope*sin(20*t+layer*.36))
            if 0 < height < 1 and step not in (0,segments):
                peak += envelope*rng.uniform(-.013,.013)*min(1,2*height)
            x,y = cliff_plan(kind,t,cross)
            outline.append((x,y,peak))
            uv.append((t,.01+.97*length[layer]/span))
    sides = len(SECTION)
    faces, materials = [], []
    for step in range(segments):
        for i in range(sides):
            a,b = step*sides+i, step*sides+(i+1)%sides
            faces.extend(((a,b,b+sides),(a,b+sides,a+sides)))
            materials.extend(((2 if i < 3 else 1 if 13 < i < 21 else 0),)*2)
    faces.extend((tuple(range(sides-1,-1,-1)),tuple(range(segments*sides,(segments+1)*sides))))
    materials.extend((0,0))
    cliff = part("Continuous stratified rock shell", outline, faces, shadow, uv=uv)
    cliff.data.materials.append(shelf)
    cliff.data.materials.append(bed)
    for face, material_id in zip(cliff.data.polygons, materials, strict=True):
        face.material_index = material_id
    # The caps close the model for standalone use. They sit inside the adjoining
    # volume when two modules are placed flush. Their UVs cover the section itself.
    surface = cliff.data.uv_layers[UV_SURFACE]
    for face in cliff.data.polygons:
        if face.material_index == 1:
            for loop in face.loop_indices:
                x,y,_ = outline[cliff.data.loops[loop].vertex_index]
                surface.data[loop].uv = (x+.5,y+.5)
            continue
        if face.index < len(faces)-2 and face.index//2 % sides != sides-1:
            continue
        for loop in face.loop_indices:
            vertex = cliff.data.loops[loop].vertex_index
            row = vertex % sides
            depth, height = SECTION[row]
            across = .033 + .93*(depth+.462)/.918
            surface.data[loop].uv = ((vertex//sides)/segments, across) if face.index < len(faces)-2 else (
                across, .01+.97*height/1.123)
