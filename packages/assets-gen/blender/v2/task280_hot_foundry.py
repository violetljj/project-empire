"""Shared brick furnace and chimney; only the hearth changes when production stops."""
import bmesh
import bpy
from mathutils import Vector
from random import Random

from mesh import box, mesh, plain
from task274_state_buildings import foundry
from task280_guild_groundwork import dress_ground, yard_surface
from task280_guild_masonry import dress_masonry
from task280_iron_materials import guild_surface


def stack_mouth(wall, cap, soot, iron):
    """Build a tall, narrow draught stack on the old brick flue, with an open bore."""
    x, y = -.399, .29
    top = max(v.co.z for v in cap.data.vertices)
    width = max(v.co.x for v in cap.data.vertices) - x
    depth = max(v.co.y for v in cap.data.vertices) - y
    bpy.data.objects.remove(cap, do_unlink=True)
    edit = bmesh.new()
    edit.from_mesh(wall.data)
    bmesh.ops.delete(edit, geom=[f for f in edit.faces if f.normal.z > .9], context="FACES_ONLY")
    edit.to_mesh(wall.data)
    edit.free()

    corners = ((-1,-1), (1,-1), (1,1), (-1,1))
    # Keep the tapering furnace body intact. Two tie courses and a wider
    # folded rim bind a new rectangular stack; the interior is soot, not fire.
    rings = ((1.,top-.052),(1.,top+.011),(.79,top+.051),(.755,top+.34),
             (.80,top+.34),(.80,top+.376),(.75,top+.376),(.68,top+.64),
             (.77,top+.655),(.77,top+.715),(.74,top+.725),(.54,top+.725),
             (.51,top+.688),(.50,top+.46))
    vertices = [(x+sx*width*r, y+sy*depth*r, z) for r,z in rings for sx,sy in corners]
    faces = [(4*j+i,4*j+(i+1)%4,4*j+4+(i+1)%4,4*j+4+i)
             for j in range(len(rings)-1) for i in range(4)]
    last=4*(len(rings)-1)
    faces.append(tuple(range(last,last+4)))
    lip = mesh("Tall firebrick flue with cinched iron courses and black bore",
               vertices, faces, wall.data.materials[0])
    lip.data.materials.append(iron)
    lip.data.materials.append(soot)
    for face in lip.data.polygons:
        course=face.index//4
        face.material_index = 2 if course>=10 else int(course in {0,1,3,4,5,7,8,9})


def ember(name, rgb, strength=3.):
    coal = plain(name, (.014,.002,.001), .98)
    shader = coal.node_tree.nodes["Principled BSDF"]
    shader.inputs["Emission Color"].default_value = (*rgb, 1.)
    shader.inputs["Emission Strength"].default_value = strength
    return coal


def split_cell(polygon, midpoint, normal):
    """Clip a convex coal fragment to a bisector between neighbouring lumps."""
    cell = []
    for a,b in zip(polygon, polygon[1:]+polygon[:1]):
        da,db = (a-midpoint).dot(normal),(b-midpoint).dot(normal)
        if da <= 0:
            cell.append(a)
        if (da < 0 < db) or (db < 0 < da):
            cell.append(a.lerp(b,da/(da-db)))
    return cell


def ember_bed(throat):
    # Live orange heat shows between a bank of duller, angular clinkers.
    # The open rim is warm orange-red (sRGB 1,.42,.10), while the centre
    # sees red-hot fuel through the freshly fractured surfaces of the bed.
    throat.data.materials[0] = ember("Live orange-red fissures in hot coke", (1.,.1473,.0100),3.5)
    colors = ((.93,.018,.001),(.59,.009,.0006),(.25,.003,.0004),(.024,.001,.0002))
    surfaces = [ember("Cooling coke facet %d" % i,rgb) for i,rgb in enumerate(colors)]
    front = min(v.co.y for v in throat.data.vertices)
    border = [Vector((v.co.x,v.co.z)) for v in throat.data.vertices if abs(v.co.y-front)<1e-5]
    centre = sum(border,Vector((0,0)))/len(border)
    inner = [centre.lerp(p,.86) for p in border]
    bed = ember("Deep carmine fuel between clinker shoulders",(1.,.069,.0045),3.5)
    mesh("Red-hot bed behind the open fractures",
         [(p.x,front-.0005,p.y) for p in inner],[tuple(range(len(inner)))],bed)
    rng = Random(280)
    seeds = [Vector((-.399+(col-2)*.094+rng.uniform(-.023,.023),
                     .097+row*.067+rng.uniform(-.016,.016)))
             for row in range(6) for col in range(5)]
    vertices, faces, shades = [], [], []
    for seed in seeds:
        cell = border
        for other in seeds:
            if other != seed and cell:
                cell = split_cell(cell,(seed+other)*.5,other-seed)
        if len(cell)<3:
            continue
        size = len(cell)
        centre = sum(cell,Vector((0,0)))/size
        # Bank the darker coke near the throat walls and leave an open path
        # for the flame in the middle. Keep the angular faces on each lump.
        flanks = min(1.,abs(centre.x+.399)/.16)
        spread = rng.uniform(.49,.65)+.22*flanks
        start = len(vertices)
        for p in cell:
            p = centre.lerp(p,spread*rng.uniform(.93,1.))
            vertices.append((p.x,front-.001,p.y))
        peak = centre.lerp(cell[0],rng.uniform(.12,.42))
        for p in cell:
            p = peak.lerp(centre.lerp(p,spread),rng.uniform(.52,.83))
            vertices.append((p.x,front-rng.uniform(.009,.017),p.y))
        vertices.append((peak.x,front-rng.uniform(.019,.028),peak.y))
        shade = rng.choices((0,1,2),weights=(4,5,2))[0]
        crust = min(3,shade+rng.choice((0,1,1,2)))
        for i in range(size):
            nxt = (i+1)%size
            faces.append((start+i,start+nxt,start+size+nxt,start+size+i))
            shades.append(shade)
            faces.append((start+size+i,start+size+nxt,start+2*size))
            shades.append(crust)
    pile = mesh("Fractured glowing coke with cooled angular faces",vertices,faces,surfaces[0])
    for surface in surfaces[1:]:
        pile.data.materials.append(surface)
    for face,shade in zip(pile.data.polygons,shades,strict=True):
        face.material_index=shade


def build(footprint, work):
    finish(footprint, work, cold=False)


def build_cold(footprint, work):
    finish(footprint, work, cold=True)


def finish(footprint, work, *, cold):
    foundry(footprint, work, cold=cold)
    pieces = list(bpy.context.scene.objects)
    brick, kiln, iron, soot = [guild_surface(kind,work)
                               for kind in ("brick","kiln","iron","soot")]
    courses = sorted((o for o in pieces if o.name.startswith("Battered furnace brickwork")),
                     key=lambda o: min(v.co.z for v in o.data.vertices))
    ties = sorted((o for o in pieces if o.name.startswith("Drip course and smoke throat tie")),
                  key=lambda o: min(v.co.z for v in o.data.vertices))
    for index, course in enumerate(courses):
        course.data.materials[0] = kiln if index == 0 or index == 4 else brick
    for index, tie in enumerate(ties[:-1]):
        tie.data.materials[0] = iron
        # Retain the existing band and its outline; small lap plates close the hoop.
        front = min(v.co.y for v in tie.data.vertices)
        z = max(v.co.z for v in tie.data.vertices) - .0255
        box("Lapped joint in iron furnace hoop", (-.399+.049*(-1)**index,front-.002,z),
            (.078,.011,.036), iron, bevel=.003)
    next(o for o in pieces if o.name.startswith("Slag floor")).data.materials[0] = yard_surface("bellows_foundry")
    dress_ground("bellows_foundry",pieces,work,floor=.065)
    dress_masonry(pieces,work)
    if not cold:
        ember_bed(next(o for o in pieces if o.name.startswith("Incandescent throat")))
    stack_mouth(courses[-1], ties[-1], soot, iron)
