"""Guild hot furnace finish over the registered waterwheel/bellows pilot."""
import bmesh
import bpy
from mathutils import Vector
from random import Random

from mesh import box, mesh, plain
from task274_state_buildings import foundry_hot
from task280_iron_materials import guild_surface


def stack_mouth(wall, cap, soot, iron):
    """Open the existing top course; its original outer coping sets the height."""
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
    # Outer iron lip, blackened rim, then the deep inside of the shaft.
    rings = ((1.,top-.052), (1.,top-.007), (.97,top), (.78,top-.003),
             (.66,top-.010), (.63,top-.151))
    vertices = [(x+sx*width*r, y+sy*depth*r, z) for r,z in rings for sx,sy in corners]
    faces = [(4*j+i,4*j+(i+1)%4,4*j+4+(i+1)%4,4*j+4+i)
             for j in range(len(rings)-1) for i in range(4)]
    faces.append((20,21,22,23))
    lip = mesh("Sooted return inside open flue and forged outer lip", vertices, faces, iron)
    lip.data.materials.append(soot)
    for face in lip.data.polygons:
        face.material_index = int(face.index >= 12)


def ember(name, rgb):
    coal = plain(name, (.014,.002,.001), .98)
    shader = coal.node_tree.nodes["Principled BSDF"]
    shader.inputs["Emission Color"].default_value = (*rgb, 1.)
    shader.inputs["Emission Strength"].default_value = 3.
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
    # The live core's sRGB (1,.42,.10) is linear (1,.1473,.0100).
    throat.data.materials[0] = ember("Live orange-red fissures in hot coke", (1.,.1473,.0100))
    colors = ((.48,.012,.001),(.32,.006,.0006),(.16,.003,.0004),(.024,.001,.0002))
    surfaces = [ember("Cooling coke facet %d" % i,rgb) for i,rgb in enumerate(colors)]
    front = min(v.co.y for v in throat.data.vertices)
    border = [Vector((v.co.x,v.co.z)) for v in throat.data.vertices if abs(v.co.y-front)<1e-5]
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
        spread = rng.uniform(.91,.99)
        start = len(vertices)
        for p in cell:
            p = centre.lerp(p,spread*rng.uniform(.93,1.))
            vertices.append((p.x,front-.001,p.y))
        peak = centre.lerp(cell[0],rng.uniform(.12,.42))
        for p in cell:
            p = peak.lerp(p,rng.uniform(.51,.85))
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
    foundry_hot(footprint, work)
    pieces = list(bpy.context.scene.objects)
    brick, kiln, iron, slag, soot = [guild_surface(kind,work)
                                     for kind in ("brick","kiln","iron","ground","soot")]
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
    next(o for o in pieces if o.name.startswith("Slag floor")).data.materials[0] = slag
    ember_bed(next(o for o in pieces if o.name.startswith("Incandescent throat")))
    stack_mouth(courses[-1], ties[-1], soot, iron)
