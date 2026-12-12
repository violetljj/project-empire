"""Seat the boulder scan on a real contact plane, with an apron of spalls.

This prop is placed both at ground level (dressing) and sunk 0.13 tiles
on crests. Preserve the same scan, UVs, draw call and logical envelope.
"""

from math import cos, sin, tau
from random import Random

import bmesh
import bpy

from mesh import activate, mesh


def _centre(data):
    lo = [min(v.co[i] for v in data.vertices) for i in range(3)]
    hi = [max(v.co[i] for v in data.vertices) for i in range(3)]
    for vertex in data.vertices:
        vertex.co.x -= .5*(lo[0]+hi[0])
        vertex.co.y -= .5*(lo[1]+hi[1])
        vertex.co.z -= lo[2]
    data.update()


def _seat(data):
    # The raw scan balances on a single corner. Follow its bedding plane
    # rather than sinking the entire silhouette into the ground.
    _centre(data)
    edit = bmesh.new()
    edit.from_mesh(data)
    for vert in edit.verts:
        x,y,z = vert.co
        vert.co.z = z+(.213*x-.107*y)*(1-.78*z)
    bmesh.ops.bisect_plane(edit, geom=list(edit.verts)+list(edit.edges)+list(edit.faces),
                           plane_co=(0,0,.202), plane_no=(0,0,1),
                           dist=.000001, clear_inner=True)
    rim = [e for e in edit.edges if e.is_boundary]
    caps = bmesh.ops.holes_fill(edit, edges=rim, sides=0)["faces"]
    if not caps or any(not e.is_manifold for e in edit.edges):
        raise ValueError("Broken boulder contact plane")
    uv = edit.loops.layers.uv.active
    for face in caps:
        face.smooth = False
        for loop in face.loops:
            p = loop.vert.co
            loop[uv].uv = (.5+p.x*.21,.5+p.y*.21)
    bmesh.ops.recalc_face_normals(edit, faces=list(edit.faces))
    bmesh.ops.triangulate(edit, faces=caps)
    # Imported UV islands split vertices on the old asset. Keep the UV seams
    # but do not turn each cut into a hard edge in the weathered silhouette.
    for edge in edit.edges:
        edge.smooth = True
    edit.to_mesh(data)
    edit.free()
    _centre(data)


def _simplify(obj, triangles):
    obj.data.calc_loop_triangles()
    activate(obj)
    modifier = obj.modifiers.new("Keep the scanning atlas", "DECIMATE")
    modifier.ratio = min(1,triangles/len(obj.data.loop_triangles))
    bpy.ops.object.modifier_apply(modifier=modifier.name)
    _centre(obj.data)
    # Compression may move an isolated cap vertex off the ground. Roll the
    # last few centimetres gently into the base rather than leaving a toe.
    for vertex in obj.data.vertices:
        z = vertex.co.z
        if z < .083:
            vertex.co.z = .083*(z/.083)**2
    obj.data.update()


def _arrange(data, x, y, angle, length, depth, height):
    size = [max(v.co[i] for v in data.vertices)-min(v.co[i] for v in data.vertices)
            for i in range(3)]
    a, b = cos(angle), sin(angle)
    for v in data.vertices:
        u = v.co.x * length / size[0]
        w = v.co.y * depth / size[1]
        z = v.co.z * height / size[2]
        # Variable shearing changes the break and catches light on the exposed lip.
        u += z*.13*b
        v.co = (x+a*u-b*w, y+b*u+a*w, z)
    data.update()
    if data.has_custom_normals:
        data.normals_split_custom_set([(0,0,0)]*len(data.loops))


# Centres and usable radii of continuous patches on the boulder_01 atlas.
# Each spall uses one island for its entire surface rather than projecting
# dozens of tiny UV seams off a collapsed copy of the scan.
PATCHES = ((.184,.466,.062),(.667,.517,.050),(.066,.611,.054),
           (.361,.381,.060),(.811,.418,.038),(.738,.826,.038))


def _spall(rock, index, stone):
    rng = Random(398+index*151)
    x,y,turn,w,d,h = stone
    sides = 8 if index<2 else 6 if index<5 else 5
    a,b,r = PATCHES[index%len(PATCHES)]
    angles = [tau*i/sides+rng.uniform(-.16,.16) for i in range(sides)]
    ridge = [(cos(t)*rng.uniform(.82,1.18),sin(t)*rng.uniform(.86,1.16))
             for t in angles]
    points, faces = [], []
    # A flat foot tucked into the substrate, torn edge, bevel and tilted cap.
    for j,(span,z) in enumerate(((.93,0),(1,.35),(.82,.84),(.69,1))):
        for i,(u,v) in enumerate(ridge):
            local_z = z*(1-.22*u+rng.uniform(-.073,.073))
            points.append((span*u+.20*z,span*v-.11*z,local_z))
            if j:
                m,n = (j-1)*sides+i,(j-1)*sides+(i+1)%sides
                faces.append((m,n,n+sides,m+sides))
    faces.extend((tuple(reversed(range(sides))),tuple(range(3*sides,4*sides))))
    obj = mesh("Fallen ribs of the outcrop",points,faces,rock.data.materials[0],
               auto_uv=False,smooth=True)
    layer = obj.data.uv_layers.new(name=rock.data.uv_layers.active.name)
    # Use a face projection on the steep sides too: a radial unwrap would
    # stretch a few texels across the whole exposed lip of the fracture.
    for face in obj.data.polygons:
        nx,ny,nz = map(abs, face.normal)
        face.use_smooth = nz < .77
        for index in face.loop_indices:
            px,py,pz = points[obj.data.loops[index].vertex_index]
            u = py if nx > max(ny,nz) else px
            v = py if nz >= max(nx,ny) else 1.27*pz-.75
            layer.data[index].uv = (a+r*.79*u,b+r*.79*v)
    _centre(obj.data)
    _arrange(obj.data,x,y,turn,w,d,h)


def seat_boulder(rock):
    data = rock.data
    for attr in list(data.color_attributes):
        data.color_attributes.remove(attr)
    _seat(data)
    # The largest two fragments brace the old overhang and remain visible
    # through the terrain renderer's deeper placement on a cliff shoulder.
    pieces = (
        (-.35,.061,.42,.427,.373,.287),(.303,-.242,-.69,.396,.282,.196),
        (-.29,-.312,-.32,.275,.195,.155),(.133,.344,1.32,.239,.255,.186),
        (.416,.041,2.18,.238,.174,.151),(-.49,-.156,3.17,.177,.121,.078),
        (-.375,-.396,-2.13,.128,.117,.052),(.18,-.416,2.42,.166,.126,.088),
        (.49,-.12,.27,.131,.118,.064),(-.228,.373,.61,.163,.135,.089),
    )
    for i, stone in enumerate(pieces):
        _spall(rock,i,stone)
    _simplify(rock,2160)
    _arrange(rock.data,.016,.021,0,1.038,.911,.84)
