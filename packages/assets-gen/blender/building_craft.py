"""Small, closed solids batched into one flat-shaded, multi-material building mesh."""

import math
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import bpy
from common_utils import make_pbr_material, make_team_color_material


# Pigments in sRGB, converted to linear values for glTF baseColorFactor.
COLORS = {
    "soil": "86664d", "path": "bb9870", "grass": "88905c",
    "stone": "a69d8b", "lightstone": "c7bba0", "slate": "666c69",
    "wood": "75442e", "oak": "aa7547", "sap": "d3a773",
    "dark": "493830", "plaster": "f0d4a2", "linen": "edce8d",
    "straw": "cb954b", "wheat": "ebbc68", "rush": "a9713d",
    "tile": "aa5340", "red": "c26b4c", "ember": "dd8759",
    "iron": "596366", "metal": "a4aaa2", "brass": "e2b35f",
    "window": "f1b86c", "oxblood": "ab5144",
}


def palette(extra_colors=None):
    def linear(n):
        c = n / 255
        return c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4

    # Pigment changes share a draw call. Three.js imports COLOR_0 directly;
    # painted iron keeps its own PBR response and heraldry its replaceable slot.
    matte = make_pbr_material("MAT_PAINTED_MASONRY_AND_TIMBER", (1, 1, 1, 1), roughness=.87)
    metal = make_pbr_material("MAT_PAINTED_HARDWARE", (1, 1, 1, 1), roughness=.64, metallic=.42)
    for mat in (matte, metal):
        node = mat.node_tree.nodes.new("ShaderNodeVertexColor")
        node.layer_name = "Pigment"
        mat.node_tree.links.new(node.outputs["Color"],
                                mat.node_tree.nodes["Principled BSDF"].inputs["Base Color"])
    pigments = {}
    for name, value in (COLORS | (extra_colors or {})).items():
        rgb = tuple(linear(int(value[i:i + 2], 16)) for i in (0, 2, 4))
        pigments[name] = (metal if name in ("iron", "metal", "brass") else matte, (*rgb, 1))
    pigments["team"] = (make_team_color_material(), (1., 1., 1., 1.))
    return pigments


class Joinery:
    """Collect geometry in world coordinates. Each convex solid is independently watertight."""

    def __init__(self):
        self.verts = []
        self.faces = []
        self.materials = []

    def solid(self, points, faces, mat):
        pts = [Vector(p) for p in points]
        center = sum(pts, Vector()) / len(pts)
        start = len(self.verts)
        self.verts.extend(pts)
        for i, face in enumerate(faces):
            a, b, c = (pts[idx] for idx in face[:3])
            if (b - a).cross(c - a).dot(a - center) < 0:
                face = face[::-1]
            self.faces.append(tuple(start + idx for idx in face))
            self.materials.append(mat[i] if isinstance(mat, list) else mat)

    def rings(self, loops, mat):
        """Cap two or more corresponding polygonal cross sections."""
        n = len(loops[0])
        faces = [tuple(range(n - 1, -1, -1))]
        for row in range(len(loops) - 1):
            s = row * n
            for i in range(n):
                j = (i + 1) % n
                faces.append((s + i, s + j, s + n + j, s + n + i))
        end = (len(loops) - 1) * n
        faces.append(tuple(range(end, end + n)))
        self.solid([p for loop in loops for p in loop], faces, mat)

    def box(self, x, y, z, w, d, h, mat):
        """Box centered on x/y, with base at z."""
        loop = [(x + w * a, y + d * b) for a, b in
                ((-.5, -.5), (.5, -.5), (.5, .5), (-.5, .5))]
        self.rings([[(px, py, level) for px, py in loop] for level in (z, z + h)], mat)

    def bevel_box(self, x, y, z, w, d, h, mat, bevel=.025):
        """Cut the four corners and slope the top and bottom edges of a dressed block."""
        cut = min(bevel, w * .22, d * .22, h * .32)
        loops = []
        for level, inset in ((z, cut), (z+cut, 0), (z+h-cut, 0), (z+h, cut)):
            a, b = w/2-inset, d/2-inset
            corner = max(cut - inset * .6, .0001)
            xy = [(-a+corner,-b),(a-corner,-b),(a,-b+corner),(a,b-corner),
                  (a-corner,b),(-a+corner,b),(-a,b-corner),(-a,-b+corner)]
            loops.append([(x+px,y+py,level) for px,py in xy])
        self.rings(loops, mat)

    def stick(self, a, b, width, mat, end_width=None, n=4, squash=1):
        """Beam fitted between its ends. A four-sided beam has a square profile of 'width'."""
        a, b = Vector(a), Vector(b)
        axis = (b - a).normalized()
        ref = Vector((0, 0, 1)) if abs(axis.z) < .95 else Vector((0, 1, 0))
        u = axis.cross(ref).normalized()
        v = axis.cross(u).normalized()
        end_width = width if end_width is None else end_width
        radius_factor = math.sqrt(.5) if n == 4 else .5
        circle = [(math.cos((i + .5) * math.tau / n), math.sin((i + .5) * math.tau / n))
                  for i in range(n)]
        self.rings([[origin + (u * cx + v * cy * squash) * (w * radius_factor)
                     for cx, cy in circle] for origin, w in ((a, width), (b, end_width))], mat)

    def pillar(self, x, y, z, r0, r1, height, mat, n=8, angle=math.pi / 8):
        self.rings([[(x + r * math.cos(angle + i * math.tau / n),
                      y + r * math.sin(angle + i * math.tau / n), level) for i in range(n)]
                    for r, level in ((r0, z), (r1, z + height))], mat)

    def front(self, points, y, thickness, mat):
        self.rings([[(x, depth, z) for x, z in points] for depth in (y, y + thickness)], mat)

    def horizontal(self, points, z, thickness, mat):
        self.rings([[(x, y, level) for x, y in points] for level in (z, z + thickness)], mat)

    def object(self, name, materials, ao=False):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(self.verts, [], self.faces)
        surface = [materials[key][0] for key in self.materials]
        slots = list(dict.fromkeys(surface))
        for mat in slots:
            mesh.materials.append(mat)
        mesh.polygons.foreach_set("material_index", [slots.index(mat) for mat in surface])
        colors = mesh.color_attributes.new(name="Pigment", type="BYTE_COLOR", domain="CORNER")
        mesh.update()
        if ao:
            values = self.occluded_colors(mesh, materials)
        else:
            values = [c for key, face in zip(self.materials, self.faces)
                      for _ in face for c in materials[key][1]]
        colors.data.foreach_set("color", values)
        obj = bpy.data.objects.new(name, mesh)
        bpy.context.collection.objects.link(obj)
        return obj

    def occluded_colors(self, mesh, materials):
        """Bake short-range, distance-weighted ambient occlusion into each painted corner."""
        tree = BVHTree.FromPolygons(self.verts, self.faces)
        z0 = min(v.z for v in self.verts)
        height = max(max(v.z for v in self.verts) - z0, .01)
        reach = min(.36, max(.08, height * .19))
        # Deterministic hemisphere samples, distributed over the solid angle.
        directions = []
        for i in range(8):
            nz = (i + .5) / 8
            r = math.sqrt(1 - nz * nz)
            directions.append((r*math.cos(i*2.39996), r*math.sin(i*2.39996), nz))
        output = []
        for poly, pigment in zip(mesh.polygons, self.materials):
            color = materials[pigment][1]
            normal = poly.normal
            tangent = normal.orthogonal().normalized()
            secondary = normal.cross(tangent)
            rays = [tangent*x + secondary*y + normal*z for x,y,z in directions]
            for index in poly.vertices:
                v = self.verts[index]
                if pigment == "team":
                    output.extend((1, 1, 1, 1))
                    continue
                # Move inside the face before casting, so shared corners don't hit their own shell.
                origin = v.lerp(poly.center, .035) + normal * .002
                shadow = 0.0
                for ray in rays:
                    distance = tree.ray_cast(origin, ray, reach)[3]
                    if distance is not None:
                        shadow += 1 - distance / reach
                value = (.86 + .14*(v.z-z0)/height + .065*max(0,normal.z)) * (1-.46*shadow/len(rays))
                output.extend((*[min(1.0, c*value) for c in color[:3]], color[3]))
        return output


def plot(g, tiles):
    """Low chamfered plot with a narrow grass verge and a worn entrance."""
    r = tiles / 2 - .085
    for radius, z, height, cut, mat in [(r, 0, .055, .11, "soil"), (r - .01, .055, .025, .12, "grass")]:
        p = [(x * radius, y * radius) for x, y in [(-1, -1), (1, -1), (1, 1), (-1, 1)]]
        corners = []
        for i, (x, y) in enumerate(p):
            for j in (i - 1, (i + 1) % 4):
                dx, dy = p[j][0] - x, p[j][1] - y
                den = math.hypot(dx, dy)
                corners.append((x + dx / den * cut, y + dy / den * cut))
        g.horizontal(corners, z, height, mat)
    g.horizontal([(-.74*r, -.97*r), (.74*r, -.97*r), (.90*r, -.60*r),
                  (.66*r, .78*r), (-.75*r, .77*r)], .079, .004, "path")


def roof(g, x, y, z, w, d, rise, kind):
    """Layered gable with clay shingles or irregular sheaves, clipped at the eaves."""
    # Two thin roofs leave the gable truss and the underside of open sheds visible.
    for side in (-1, 1):
        g.front([(x,z+rise),(x+side*w/2,z),(x+side*w/2,z-.050),(x,z+rise-.050)],
                y-d/2,d,"rush" if kind=="thatch" else "tile")
    cos_r = (w / 2) / math.hypot(w / 2, rise)
    sin_r = math.sqrt(1 - cos_r ** 2)
    rows = max(3, round(rise / .17))
    cols = max(4, round(d / (.25 if kind == "tile" else .18)))
    for side in (-1, 1):
        for row in range(rows):
            # u=0 ridge, u=1 eave. Stagger joints with half-width edge tiles.
            u0, u1 = row / rows, (row + 1) / rows
            cuts = [0] + [(k + (.5 if row % 2 else 1)) / cols for k in range(cols)
                          if (k + (.5 if row % 2 else 1)) < cols] + [1]
            for col, (a, b) in enumerate(zip(cuts, cuts[1:])):
                y0, y1 = y + d * (a - .5), y + d * (b - .5)
                n = (row*17 + col*13 + (1 if side == 1 else 0)) % 11
                mat = (("tile", "red", "ember") if kind == "tile" else ("straw", "wheat", "rush"))
                shade = 0 if n < 6 else 1 if n < 10 else 2
                dip = (.011 + n*.0016) if kind == "thatch" else .012
                def pt(u, yy, thick):
                    return (x + side * (u * w/2 + sin_r * thick), yy, z + (1-u)*rise + cos_r * thick)
                lip = [(u0, y0 + .002, .007), (u0, y1 - .002, .007),
                       (u1, y1 - .003, .028), (u1 + dip, (y0 + y1)/2, .029),
                       (u1, y0 + .003, .028)]
                # Only exposed top and lip faces. Interior is already sealed by the roof body.
                pts = [pt(u, yy, h) for u, yy, h in lip]
                pts += [pt(u, yy, .001) for u, yy, _ in lip[2:]]
                faces = [(0, 1, 2, 3, 4), (2, 5, 6, 3), (3, 6, 7, 4),
                         (0, 4, 7), (1, 5, 2)]
                g.solid(pts, faces, mat[shade])
    g.stick((x, y - d/2-.015, z+rise+.015), (x, y+d/2+.015, z+rise+.015),
            .095, "oak" if kind == "thatch" else "red", n=6)
    for yy in (y - d / 2 - .014, y + d / 2 + .014):
        for side in (-1, 1):
            g.stick((x+side*w/2, yy, z-.018), (x, yy, z+rise-.018),
                    .054, "oak" if kind == "thatch" else "wood")


def ridge_cloth(g, x, y, eave, span, rise, width):
    """Heraldic wool fastened across the ridge, ending in two pointed lappets."""
    height=eave+rise
    for side in (-1,1):
        def point(u, v, lift=.0):
            return (x+side*u*span/2, y+v*width, height-u*rise+.085+lift)
        outline=[point(0,-.5),point(0,.5),point(.59,.5),point(.78,0),point(.59,-.5)]
        g.rings([outline,[(a,b,c-.013) for a,b,c in outline]],"team")
        for u in (.10,.53):
            trim=[point(u,-.5,.004),point(u,.5,.004),
                  point(u+.023,.5,.004),point(u+.023,-.5,.004)]
            g.rings([trim,[(a,b,c+.004) for a,b,c in trim]],"brass")


def timber_hall(g, x, y, w, d, eave, rise, feudal):
    base = .083
    fy = y - d/2
    g.box(x,y,base,w,d,.23,"slate" if feudal else "wood")
    g.box(x,y,.23,w-.028,d-.028,eave-.23,"plaster" if feudal else "oak")
    # Plaster front gable crosses behind rafters.
    g.front([(x-w/2+.015,eave-.02),(x+w/2-.015,eave-.02),(x,eave+rise-.06)],
            fy+.013,d-.026,"plaster" if feudal else "sap")
    for level in (.255, eave-.07):
        g.box(x,y,level,w+.025,d+.025,.072,"wood")
    for px in (x-w/2+.034,x,x+w/2-.034):
        for py in (fy+.018,y+d/2-.018):
            g.box(px,py,.27,.065,.08,eave-.27,"wood")
    for side in (-1,1):
        xx = x+side*(w/2-.012)
        for yy in (y-.22*d,y+.25*d):
            g.box(xx, yy,.27,.066,.07,eave-.27,"wood")
        g.stick((xx,fy+.065,.32),(xx,y-.22*d-.045,eave-.11),.051,"wood")
        g.stick((xx,y+.25*d+.04,eave-.11),(xx,y+d/2-.06,.32),.051,"wood")
    g.stick((x,fy-.009,eave-.035),(x,fy-.009,eave+rise-.055),.062,"wood")
    for sign in (-1,1):
        g.stick((x+sign*w*.35,fy-.012,eave-.015),(x,fy-.012,eave+rise*.64),.046,"wood")
    roof(g,x,y,eave,w+.14,d+.14,rise,"tile" if feudal else "thatch")


def doorway(g,x,fy,z,w,h):
    # Rounded portal with exposed pale voussoirs, heavy door planks and iron latch.
    r = w / 2
    spring = z+h-r
    def arch(radius, bottom):
        return [(x-radius,bottom),(x+radius,bottom)] + [
            (x+radius*math.cos(i*math.pi/8),spring+radius*math.sin(i*math.pi/8)) for i in range(9)]
    g.front(arch(r+.043,z-.004),fy-.038,.04,"dark")
    g.front(arch(r,z),fy-.046,.022,"oak")
    for n in (-1,0,1):
        px = x+n*w*.205
        top = spring+math.sqrt(max(0,r*r-(px-x)**2))-.015
        g.box(px,fy-.051,z+.012,.009,.014,top-z-.012,"wood")
    for level in (.26,.57):
        g.box(x,fy-.057,z+h*level,w*.89,.022,.027,"iron")
    g.box(x,fy-.14,z-.045,w+.11,.27,.061,"lightstone")


def window(g, x,y,z,w,h):
    g.box(x,y,z,w,.047,h,"wood")
    g.box(x,y-.029,z+.026,w-.055,.025,h-.053,"window")
    g.box(x,y-.049,z+.025,.025,.021,h-.051,"wood")
    g.box(x,y-.036,z-.028,w+.068,.093,.037,"sap")


def pennant(g,x,y,z,h=.8,span=.32):
    g.stick((x,y,z),(x,y,z+h+.05),.034,"wood",n=6)
    g.pillar(x,y,z+h+.039,.036,.008,.067,"brass",6)
    # Fold cloth in two planes so the team pigment stays visible from either camera side.
    p=[(x+.012,y,z+h),(x+span*.53,y-.055,z+h-.018),(x+span,y+.008,z+h-.046),
       (x+span*.53,y-.055,z+h-span*.62),(x+.012,y,z+h-span*.77)]
    for ids in [(0,1,3,4),(1,2,3)]:
        front=[p[i] for i in ids]
        g.rings([front,[(xx, yy+.013, zz) for xx,yy,zz in front]],"team")


def shield(g,x,fy,z,w,h):
    points=[(x-w*.50,z+h),(x+w*.50,z+h),(x+w*.43,z+h*.40),
            (x,z),(x-w*.43,z+h*.40)]
    g.front(points,fy,.046,"brass")
    q=[(x+(a-x)*.84,z+h*.55+(b-z-h*.55)*.86) for a,b in points]
    g.front(q,fy-.012,.021,"team")
    g.front([(x,z+h*.72),(x+w*.11,z+h*.56),(x,z+h*.40),(x-w*.11,z+h*.56)],
            fy-.022,.012,"linen")


def barrel(g,x,y,z,r=.11,h=.27,mat="oak"):
    g.pillar(x,y,z,r*.84,r,h*.42,mat)
    g.pillar(x,y,z+h*.42,r,r*.87,h*.58,mat)
    for level in (.16,.74):
        g.pillar(x,y,z+h*level,r*.958,r*.967,h*.085,"iron")
    g.pillar(x,y,z+h-.004,r*.70,r*.70,.009,"sap")


def fence(g, a,b,count=4,height=.44):
    x0,y0=a
    x1,y1=b
    for i in range(count):
        t=i/(count-1)
        x=x0*(1-t)+x1*t
        y=y0*(1-t)+y1*t
        g.box(x,y,.081,.077,.077,height,"wood")
        g.pillar(x,y,.081+height,.055,.015,.055,"sap",4)
    for level in (.34,.76):
        z=.081+height*level
        g.stick((x0,y0,z),(x1,y1,z),.056,"oak")
