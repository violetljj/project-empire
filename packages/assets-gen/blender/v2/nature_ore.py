"""Blackwood resources. Read the dark broken reef and the pale stepped
quarry from any yaw. The ore is part of the host mesh, not an overlay.
"""
from math import cos, sin, tau
from random import Random

import numpy as np

from mesh import UV_SURFACE, material, mesh, plain
from foliage import image_texture
from material_library import channels


def country_rock(gold):
    # The former limestone scan contains ashlar mortar lines. Use only raw
    # rock scans here: crushed dark slate and sun-bleached fractured stone.
    stone = material("terrain_north_rock" if gold else "terrain_mediterranean_rock")
    for node in stone.node_tree.nodes:
        if node.type != "TEX_IMAGE":
            continue
        image = node.image
        image.scale(640, 640)
        if image.colorspace_settings.name == "sRGB":
            pixels = np.empty((640, 640, 4), np.float32)
            image.pixels.foreach_get(pixels.ravel())
            # Keep the stone distinct from warm soil even in late sunlight.
            pixels[:, :, :3] *= (.73, .76, .81) if gold else (.78, .85, .95)
            node.image = image_texture("Country rock" if gold else "Limestone faces", pixels)
    return stone


def mineral(bright):
    # The oxidised selvage and clean breaks share a continuous inclusion
    # pattern. A broad fracture follows the bed, smaller flaws cross it.
    rng = np.random.default_rng(932)
    a, b = np.meshgrid(*(np.fft.fftfreq(160)*160,)*2)

    def grain(scale, shear):
        profile = np.exp(-(a*a+(b+shear*a)**2)/scale**2)
        g = np.fft.ifft2(np.fft.fft2(rng.normal(size=a.shape))*profile).real
        return (g-g.mean())/g.std()

    chips = grain(46, -.66)
    veins = grain(7, 1.18)+.67*grain(19, -.57)+.43*chips
    light = np.clip(.98 + .093*chips + .075*veins, .48, 1.21)
    matrix = np.clip((veins+(1.18 if bright else .16))*3, 0, 1)[..., None]
    pigment = (1., .765, .26) if bright else (.79, .515, .161)
    pixels = np.ones((160, 160, 4), np.float32)
    pixels[..., :3] = light[..., None]*(np.array(pigment)*matrix + (1-matrix)*(.286, .261, .235))
    name = "Native gold in quartz" if bright else "Iron-stained selvage"
    surface = plain(name, pigment)
    tree = surface.node_tree
    inputs = tree.nodes["Principled BSDF"].inputs

    def source(label, rgba, colour):
        texture = tree.nodes.new("ShaderNodeTexImage")
        texture.image = image_texture(name+label, np.clip(rgba, 0, 1), color=colour)
        return texture.outputs["Color"]

    tree.links.new(source(" grain", pixels, True), inputs["Base Color"])
    # Clean broken faces, dull oxidised margins, nonmetallic inclusions.
    orm = np.ones_like(pixels)
    orm[..., 1] = .78-(.33 if bright else .15)*matrix[..., 0]-.046*chips
    orm[..., 2] = (.54 if bright else .24)*matrix[..., 0]
    _, rough, metal = channels(tree, source(" finish", orm, False))
    tree.links.new(rough, inputs["Roughness"])
    tree.links.new(metal, inputs["Metallic"])
    relief = .075*chips+.214*matrix[..., 0]
    normal = np.ones_like(pixels)
    for axis in range(2):
        normal[..., 1-axis] = .5+.5*(np.roll(relief, 1, axis)-np.roll(relief, -1, axis))
    unpack = tree.nodes.new("ShaderNodeNormalMap")
    tree.links.new(source(" fracture", normal, False), unpack.inputs["Color"])
    tree.links.new(unpack.outputs["Normal"], inputs["Normal"])
    return surface


class Bed:
    def __init__(self, seed):
        self.rng = Random(seed)
        self.points, self.faces, self.strata = [], [], []

    def add(self, xyz):
        self.points.append(xyz)
        return len(self.points)-1

    def face(self, vertices, layer=0):
        self.faces.append(tuple(vertices))
        self.strata.append(layer)

    def bands(self, bottom, top):
        for i, a in enumerate(bottom):
            self.face((bottom[i-1], a, top[i], top[i-1]))

    def seam(self, start, field):
        """Cut a pinching lode into the fractured faces of one mass.

        Split each edge just once, including on the return faces. This gives
        a continuous stone / oxide / metal boundary with no floating decals.
        """
        cuts = {}
        bands = ((-1., 0), (-.69, 2), (.73, 1), (1., 2))
        # Keep the cut away from existing corners. Sliver triangles can
        # collapse when the exported positions are rounded to float32.
        for i, value in field.items():
            for d, _ in bands:
                if abs(value-d) < .06:
                    field[i] = d+(.06 if value > d else -.06)

        def crossing(i, j, d):
            key = (min(i, j), max(i, j), d)
            if key not in cuts:
                t = (d-field[i])/(field[j]-field[i])
                a, b = self.points[i], self.points[j]
                v = self.add(tuple(x+(y-x)*t for x, y in zip(a, b)))
                field[v] = d
                cuts[key] = v
            return cuts[key]

        def split(poly, d):
            lo, hi = [], []
            for p, j in enumerate(poly):
                i = poly[p-1]
                if (field[i] < d) != (field[j] < d):
                    cut = crossing(i, j, d)
                    lo.append(cut)
                    hi.append(cut)
                (lo if field[j] < d else hi).append(j)
            return lo, hi

        faces = self.faces[start:]
        del self.faces[start:], self.strata[start:]
        for poly in faces:
            for i in range(2, len(poly)):
                part = [poly[0], poly[i-1], poly[i]]
                for d, layer in bands:
                    if not part:
                        break
                    inside, part = split(part, d)
                    if inside:
                        self.face(inside, layer)
                if part:
                    self.face(part)

    def reef(self, at, size, bearing, crest, lean, width=0, offset=-.026):
        """Broad foot, sheared flank, undulating spine with one broken lip."""
        jitter = self.rng.uniform
        start = len(self.faces)
        rx, ry, height = size
        c, s = cos(bearing), sin(bearing)
        field = {}
        skew = jitter(-.35, .35)
        phase = jitter(-2., 2.)

        def vertex(x, y, h):
            u, v = rx*(x+lean*h), ry*(y-.13*h)
            a, b = at[0]+c*u-s*v, at[1]+s*u+c*v
            i = self.add((a, b, height*h))
            if width:
                fault = .21*sin(5*x+2*h+phase) + .15*sin(14*h+x+phase)
                span = width*(1+.59*cos(7*x+phase-6*h)+jitter(-.22, .22))
                field[i] = (y+skew*x-offset+fault+jitter(-.16, .16))/span
            return i

        stations = ((-.99, .48), (-.74, .90), (-.23, 1.), (.12, .87), (.53, .96), (1., .50))
        profile = []
        for side in (-1, 1):
            for i in (range(6) if side < 0 else reversed(range(6))):
                u, v = stations[i]
                profile.append((u+jitter(-.054, .054), side*v*jitter(.83, 1.13),
                                crest[i]*jitter(.79, .99)))
        last = None
        for radial, t in ((1.08, 0), (1.01, .34), (.87, .59), (.90, .67), (.78, .93), (.64, 1.)):
            row = []
            for u, v, h in profile:
                r = radial+jitter(-.043, .043)
                row.append(vertex(u*r, v*r, h*(t+jitter(-.024, .024)) if t else 0.))
            if last:
                self.bands(last, row)
            else:
                base = vertex(0., 0., 0.)
            last = row
        ridge = [vertex(.532*u, jitter(-.18, .15), h) for (u, _), h in zip(stations, crest)]
        for i, p in enumerate(ridge):
            if i:
                self.face((last[i-1], last[i], p, ridge[i-1]))
                self.face((ridge[i-1], p, last[-1-i], last[-i]))
        self.face((last[-1], last[0], ridge[0]))
        self.face((last[5], last[6], ridge[5]))
        if width:
            self.seam(start, field)
        # Close the sole using the actual subdivided boundary of the flank.
        # Running the four ore cuts under the rock wastes hundreds of faces.
        for poly in self.faces[start:]:
            for i, p in enumerate(poly):
                q = poly[i-1]
                if self.points[p][2] == self.points[q][2] == 0.:
                    self.face((p, q, base))

    def bench(self, at, size, height, bearing):
        """Fractured limestone bench. All ledges share a shallow bedding dip."""
        jitter = self.rng.uniform
        c, s = cos(bearing), sin(bearing)
        outline = ((-.91, -.54), (-.71, -.9), (.06, -1.), (.47, -.82), (.87, -.83), (1., -.22),
                   (.89, .55), (.53, .97), (-.21, .87), (-.63, 1.), (-.96, .42), (-1., -.12))
        corners = [(x*size[0]*jitter(.87, 1.07), y*size[1]*jitter(.87, 1.09),
                    jitter(-.032, .021)) for x, y in outline]
        last = None
        cut = jitter(.45, .7)
        for radial, t in ((1.13, 0), (1.11, cut-.12), (1.04, cut-.05), (.78, cut),
                          (.86, cut+.065), (.82, .89), (.69, 1.)):
            row = []
            for u, v, chip in corners:
                r = radial+jitter(-.042, .042)
                x = at[0]+(c*u-s*v)*r
                y = at[1]+(s*u+c*v)*r
                z = (height+.104*x-.083*y+chip+jitter(-.009, .009))*t
                row.append(self.add((x, y, z)))
            if last:
                self.bands(last, row)
            else:
                self.face(reversed(row))
            last = row
        center = self.add((*at, height+.104*at[0]-.083*at[1]+.012))
        for i, p in enumerate(last):
            self.face((last[i-1], p, center))

    def scree(self, count, radius, gold):
        jitter = self.rng.uniform
        for i in range(count):
            a = 2.39996*i
            r = jitter(.75, 1.)
            cx, cy = radius[0]*cos(a)*r, radius[1]*sin(a)*r
            size = jitter(.053, .143)*(1.84-r)
            height = size*(jitter(.57, 1.1) if gold else jitter(.32, .77))
            sides = self.rng.randint(4, 6)
            phase = jitter(0, tau)
            corners = []
            for j in range(sides):
                theta = tau*j/sides+phase+jitter(-.16, .16)
                corners.append((size*cos(theta)*jitter(.75, 1.24), size*sin(theta)*jitter(.49, .98)))
            bottom = [self.add((cx+u, cy+v, 0.)) for u, v in corners]
            # Pick one profile per chip even when a small spall can skip
            # the intermediate ring. The other stones keep the same seed.
            shoulder = [(cx+.84*u, cy+.82*v, height*jitter(.42, .74)) for u, v in corners]
            cap = [self.add((cx+.49*u+.21*size, cy+.51*v, height*jitter(.86, 1.11))) for u, v in corners]
            self.face(reversed(bottom))
            if size > .082:
                edge = [self.add(p) for p in shoulder]
                self.bands(bottom, edge)
                self.bands(edge, cap)
            else:
                self.bands(bottom, cap)
            self.face(cap, 2 if gold and i in (3, 11, 17) else 0)

    def finish(self, name, gold):
        obj = mesh(name, self.points, self.faces, country_rock(gold), auto_uv=False)
        if gold:
            obj.data.materials.append(mineral(True))
            obj.data.materials.append(mineral(False))
        # Box projection keeps the rock grain tied to the strata across facets.
        uv = obj.data.uv_layers.new(name=UV_SURFACE)
        scale = 1.91 if gold else 1.15
        for face, layer in zip(obj.data.polygons, self.strata, strict=True):
            face.material_index = layer
            n = face.normal
            for index in face.loop_indices:
                x, y, z = obj.data.vertices[obj.data.loops[index].vertex_index].co
                if abs(n.z) > .59:
                    a, b = x, y
                else:
                    a, b = (x if abs(n.y) > abs(n.x) else y), z
                uv.data[index].uv = (a*scale+.36, b*scale+.16)
        obj.data.update()


def gold_deposit():
    bed = Bed(8857)
    bed.reef((-.11, .19), (.61, .34, .91), -.25, (.62, .95, .986, 1., .78, .54), .12, .253)
    bed.reef((-.43, -.092), (.395, .24, .67), -.53, (.64, .84, .98, .84, .69, .45), -.08, .203)
    bed.reef((.404, .074), (.374, .339, .60), -.43, (.75, .88, .99, .94, .79, .42), .06, .271)
    bed.reef((.063, -.258), (.441, .231, .43), -.29, (.53, .66, .64, .93, 1., .91), -.08, .246)
    # A low return shelf exposes a much narrower vein on the reverse slope.
    bed.reef((-.013, .478), (.427, .214, .451), -.084, (.56, .61, .91, 1., .73, .49), -.16, .212, .27)
    bed.reef((-.434, -.348), (.231, .162, .20), -.43, (.71, .83, 1., .89, .72, .51), .21)
    bed.scree(36, (.92, .71), True)
    bed.finish("Broken slate reef and native gold", True)


def stone_deposit():
    bed = Bed(7753)
    bed.bench((-.158, .18), (.402, .229), .65, .341)
    bed.bench((.236, .236), (.237, .236), .452, -.21)
    bed.bench((-.293, -.09), (.267, .161), .448, .326)
    bed.bench((.146, -.096), (.316, .162), .32, .157)
    bed.bench((.43, .065), (.126, .251), .163, .245)
    bed.bench((-.071, -.311), (.357, .136), .234, .198)
    bed.bench((-.391, -.293), (.153, .119), .189, -.149)
    bed.scree(30, (.659, .566), False)
    bed.finish("Light limestone benches and fallen spalls", False)
