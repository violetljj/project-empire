"""Exposed gold reefs. Each wall is a solid through-section of slate,
brecciated quartz and metal, with a remnant of the lode on the return face.
"""

from math import cos, sin, tau
from random import Random

import numpy as np

from foliage import image_texture
from mesh import UV_SURFACE, mesh, plain
from material_library import channels
from nature_ore import country_rock


def inclusion(metal):
    """Flakes on a fresh gold break or the weathered quartz around it."""
    size = 256
    rng = np.random.default_rng(681)
    x, y = np.meshgrid(*(np.fft.fftfreq(size)*size,)*2)

    def field(scale, streak):
        spectrum = np.exp(-(x*x + (y+streak*x)**2)/scale**2)
        r = np.fft.ifft2(np.fft.fft2(rng.normal(size=x.shape))*spectrum).real
        return (r-r.mean())/r.std()

    grain, fleck = field(19, -.8), field(71, .49)
    sheets = field(6, .9)+.39*grain+.13*fleck
    crack = np.exp(-np.abs(sheets+.25)*16)
    oxide = np.clip(.96+.34*grain+.27*fleck+.24*sheets, .26, 1.)
    if metal:
        surface = plain("Native gold - broken faces", (1., .68, .12))
        base = (.996, .73, .196)
        value = .82 + .18*oxide + .062*grain + .054*fleck - .33*crack
        rough = .35 + .16*(1.-oxide) + .06*fleck
        sheen = .37+.28*oxide-.19*crack
    else:
        surface = plain("Milky quartz - weathered margins", (.65, .55, .37))
        base = (.83, .762, .59)
        value = .67 + .19*oxide + .12*sheets + .12*fleck - .32*crack
        rough = .62 + .13*grain + .07*fleck
        sheen = .14*oxide

    tree = surface.node_tree
    sockets = tree.nodes.get("Principled BSDF").inputs

    def texture(label, rgb, color=False):
        data = np.ones((size, size, 4), np.float32)
        data[..., :3] = np.clip(rgb, 0., 1.)
        node = tree.nodes.new("ShaderNodeTexImage")
        node.image = image_texture(surface.name + label, data, color=color)
        return node.outputs["Color"]

    # A rusty rind grades into milky quartz, rather than outlining the gold
    # with a band of white paint.
    face = np.clip(1.14 + 1.46*sheets + .73*fleck, 0., 1.)
    rind = (.53, .302, .088) if metal else (.59, .357, .171)
    cover = .82+.18*face if metal else .17+.83*face
    rgb = value[..., None]*(cover[...,None]*base + (1.-cover[...,None])*rind)
    tree.links.new(texture(" pigment", rgb, True), sockets["Base Color"])
    orm = np.stack((np.ones_like(rough), rough, sheen), -1)
    _, r, m = channels(tree, texture(" lustre", orm))
    tree.links.new(r, sockets["Roughness"])
    tree.links.new(m, sockets["Metallic"])
    relief = .072*grain+.048*fleck-.167*crack
    bump = np.ones((*grain.shape, 3))
    for axis in range(2):
        bump[..., 1-axis] = .5+.5*(np.roll(relief, 1, axis)-np.roll(relief, -1, axis))
    decode = tree.nodes.new("ShaderNodeNormalMap")
    tree.links.new(texture(" fissures", bump), decode.inputs["Color"])
    tree.links.new(decode.outputs["Normal"], sockets["Normal"])
    return surface


# Profiles of the shear wall in strike / elevation coordinates.
RIDGE = ((-1., 0.), (-.93, .31), (-.70, .48), (-.58, .75), (-.30, .93), (-.14, .90),
         (.07, 1.), (.25, .98), (.44, .74), (.42, .59), (.81, .44), (.98, .22), (1., 0.))
FANG = ((-1., 0.), (-.91, .27), (-.61, .52), (-.66, .7), (-.48, .93), (-.24, 1.),
        (-.13, .94), (.22, .71), (.29, .5), (.68, .29), (.91, .21), (1., 0.))
SHELF = ((-1., 0.), (-.99, .39), (-.71, .61), (-.71, .78), (-.43, .87), (.03, .86),
         (.25, .98), (.65, 1.), (.83, .85), (.8, .58), (1., .21), (1., 0.))


class Reef:
    def __init__(self, seed):
        self.rng = Random(seed)
        self.fault = Random(seed+121)
        self.breaks = Random(seed-213)
        self.points, self.faces, self.layers = [], [], []

    def point(self, p):
        self.points.append(p)
        return len(self.points)-1

    def face(self, corners, layer=0):
        self.faces.append(tuple(corners))
        self.layers.append(layer)

    def wall(self, at, size, yaw, profile, dip, grade, buried):
        """Split a wall along its full arch. Shoulders recede towards the
        centre fault; the lens swells into the gap, then pinches out."""
        jitter = self.rng.uniform
        c, s = cos(yaw), sin(yaw)
        length, width, height = size
        phase = jitter(-3., 3.)

        def world(x, y, z):
            u = (x + z*dip)*length
            v = (y + .17*z)*width
            return (at[0]+c*u-s*v, at[1]+s*u+c*v, height*z)

        sections = []
        for i, (u, h) in enumerate(profile):
            x = u+jitter(-.038, .038)
            z = h*jitter(.94, 1.04)
            offset = .19*sin(phase+i*1.47)+jitter(-.075, .075)
            opening = grade*(.83+.31*cos(phase+1.22*i)+jitter(-.21, .24))
            if i in buried or i+1 in buried:
                opening *= .54
            width_here = (1.-z*.24)*jitter(.93, 1.05)
            sections.append((x, z, offset, min(.54, opening), width_here))

        # A strip has a distinct recess across the dip of the lode.
        # Material 0 = slate, 1 = native gold, 2 = altered quartz.
        lip = {}
        previous = None
        for band, radius, layer in ((-5,.57,0), (-4,.81,0), (-3,.98,0), (-2,.96,0),
                                    (-1,.95,2), (0,1.,1), (1,.94,1), (2,.99,2),
                                    (3,1.,0), (4,.82,0), (5,.57,0)):
            row = []
            for i, (x, z, offset, opening, thick) in enumerate(sections):
                n = abs(band)
                t = (0., opening*.66, opening, .59, .89, 1.11)[n]
                if n == 1:
                    t *= jitter(.53, 1.38)
                elif n >= 3:
                    t *= jitter(.94, 1.09)
                v = (offset+(-t if band < 0 else t))*thick
                r = radius+jitter(-.052, .036)
                row.append(self.point(world(x*r, v, z*r)))
            lip[band] = row
            if previous:
                for i, index in enumerate(row):
                    # Oxidised gaps interrupt the lens. A few fresh angular
                    # fragments below remain exposed through the overburden.
                    exposed = i != 0 and i not in buried
                    self.face((previous[i-1], previous[i], index, row[i-1]), layer if exposed else 0)
            if abs(band) == 5:
                tip = self.point(world(.05, (1.2 if band > 0 else -1.2), .185))
                for i, index in enumerate(row):
                    self.face((row[i-1], index, tip))
            previous = row

        # Secondary enrichment is local, never a stripe of equal-sized beads.
        # Anchor every fragment in the wall, even at the broken shoulders.
        pick = self.fault
        for k in range(2, len(profile)-1, 3):
            i = pick.choice((k,k+1))
            if i >= len(profile)-1:
                i -= 1
            a = np.array(self.points[lip[0][i-1]])
            b = np.array(self.points[lip[0][i+1]])
            u = b-a
            u /= np.linalg.norm(u)
            v = np.array([-s, c, .06])
            w = np.cross(u,v)
            w /= np.linalg.norm(w)
            v = np.cross(w,u)
            weight = pick.uniform(.76, 1.35)
            face = pick.choice((-1, 1))
            extent = min(.18, .059 + width*grade*.70)*weight
            for j, edge in enumerate((face, 0, -face, face*2)):
                scale = extent*(.80, .68, .52, .36)[j]
                if j > 1 and pick.random() > .73:
                    continue
                o = np.array(self.points[lip[edge][i]])-w*(.12*scale)
                self.crust(o,u,v,w,scale,2 if j == 2 and pick.random() < .56 else 1)

        self.spurs(lip, len(profile), width)

    def spurs(self, lip, count, width):
        # A pocket cuts obliquely down either cheek. The ore is exposed
        # on one plane; a smaller continuation is still in quartz.
        for side in (-1, 1):
            k = self.breaks.randint(3, count-5)
            step = self.breaks.choice((-1,1))
            for band, i, weight, layer in ((2,k,.95,1),(3,k+step,1.22,1),(4,k+step,.62,2)):
                row = lip[side*band]
                center = np.array(self.points[row[i]])
                u = np.subtract(self.points[row[i+1]], self.points[row[i-1]])
                v = np.subtract(self.points[lip[band*side+1][i]], self.points[lip[band*side-1][i]])
                n = np.cross(u,v)
                n /= np.linalg.norm(n)
                u /= np.linalg.norm(u)
                v = np.cross(n,u)
                size = width*.28*weight
                self.crust(center-.17*size*n, u, v, n, size, layer, step*side)

    def crust(self, center, u, v, w, size, layer, bias_axis=0):
        # Short weathered plates nucleate in the cavities opened by the fault.
        jitter = self.breaks.uniform if bias_axis else self.fault.uniform
        tilt = bias_axis*.96 if bias_axis else jitter(-1.,1.)
        along = (u*cos(tilt)+v*sin(tilt))*(1.31 if bias_axis else 1.)
        across = (v*cos(tilt)-u*sin(tilt))*(.69 if bias_axis else 1.)
        n = 5
        profile = []
        for i in range(n):
            a = (i+jitter(-.14, .16))*tau/n
            profile.append((cos(a)*jitter(.73,1.28), sin(a)*jitter(.68,1.1), jitter(.62,1.16)))
        delta, bias = jitter(.44,.85), jitter(-.33,.31)
        last = None
        for z, rim in ((-.61,.70), (.14,1.), (.82,.67)):
            row = []
            for x, y, h in profile:
                p = along*(x*rim+bias*z) + across*(.81*y*rim) + w*(delta*z*h)
                x0, y0, z0 = center+size*p
                row.append(self.point((x0,y0,max(0.,z0))))
            if last:
                for i, p in enumerate(row):
                    self.face((last[i-1], last[i], p, row[i-1]), layer)
            else:
                self.face(reversed(row), 0)
            last = row
        self.face(last, layer)

    def shard(self, center, size, yaw):
        """A joint block, fractured along the dip of the parent lode."""
        jitter = self.rng.uniform
        c, s = cos(yaw), sin(yaw)
        n = 6 if size[0] > .145 else 5
        profile = []
        for i in range(n):
            a = (i + jitter(-.19, .16))*tau/n
            profile.append((cos(a)*jitter(.74, 1.15), sin(a)*jitter(.76, 1.19), jitter(.73, 1.09)))
        last = None
        for h, radius in ((0., .80), (.42, 1.), (.91, .69)):
            row = []
            for x, y, b in profile:
                r = radius*jitter(.91, 1.09)
                u, v, z = size[0]*(x*r+.14*h), size[1]*y*r, size[2]*h*b
                row.append(self.point((center[0]+u*c-v*s, center[1]+u*s+v*c,
                                       max(0., center[2]+z))))
            if last:
                for i, p in enumerate(row):
                    self.face((last[i-1], last[i], p, row[i-1]))
            else:
                self.face(reversed(row))
            last = row
        self.face(row)

    def apron(self):
        # Loose chips gather below the low shelves, not in a regular ring.
        jitter = self.rng.uniform
        for yaw, count in ((.46,3), (2.15,6), (3.44,4), (4.85,3), (5.61,5)):
            for i in range(count):
                a = yaw+jitter(-.31,.26)
                r = jitter(.8,.96)+.024*i
                w = jitter(.072,.117)*(1.-.13*i)
                self.shard((.92*cos(a)*r, .67*sin(a)*r, 0), (w, w*.77, w*1.09), a-.23)

    def finish(self):
        obj = mesh("Slate, quartz and gold", self.points, self.faces, country_rock(), auto_uv=False)
        obj.data.materials.append(inclusion(True))
        obj.data.materials.append(inclusion(False))
        uv = obj.data.uv_layers.new(name=UV_SURFACE)
        for face, layer in zip(obj.data.polygons, self.layers, strict=True):
            face.material_index = layer
            a, b, c = (abs(k) for k in face.normal)
            scale = 1.68 if layer else 1.12
            for k in face.loop_indices:
                x, y, z = obj.data.vertices[obj.data.loops[k].vertex_index].co
                u, v = (x,y) if c >= max(a,b) else ((x,z) if b >= a else (y,z))
                uv.data[k].uv = (u*scale+.04, v*scale+.15)
        obj.data.update()


def gold_deposit(rich=False):
    """An oblique ridge with a low return; the rich deposit is a fork with
    opposing dips and an exposed central pocket, not a scaled-up ridge.
    The last argument on each wall names the buried intervals of its profile.
    """
    reef = Reef(641 if rich else 621)
    if rich:
        reef.wall((-.31, .25), (.414, .315, 1.01), .51, FANG, -.52, .52, (2, 8))
        reef.wall((.35, .095), (.439, .35, .88), .68, SHELF, .39, .57, (4, 10, 11))
        reef.wall((-.26, -.27), (.43, .257, .47), -.68, RIDGE, -.16, .56, (1, 2, 9))
        reef.wall((.21, -.31), (.42, .3, .72), 1.03, FANG, -.41, .62, (3, 10))
        reef.wall((.03, .39), (.34, .24, .42), -.48, SHELF, .03, .49, (1, 6, 7))
    else:
        reef.wall((-.13, .17), (.65, .38, .98), -.47, RIDGE, .09, .43, (1, 4, 8, 9))
        reef.wall((.31, -.22), (.37, .26, .56), .33, SHELF, .45, .43, (2, 3, 6, 11))
        reef.wall((-.29, -.24), (.42, .29, .44), -.48, FANG, .07, .33, (1, 3, 7, 8))
        reef.wall((.30, .31), (.45, .20, .41), -.82, SHELF, .29, .36, (2, 5, 6, 9))
    reef.shard((-.57,-.15,0), (.24,.16,.29), -.71)
    reef.shard((.63,.06,0), (.19,.17,.26), -.33)
    reef.shard((-.08,-.42,0), (.28,.21,.19), -.23)
    if rich:
        reef.shard((-.67, .33,0), (.21,.24,.43), -.37)
        reef.shard((.49,-.43,0), (.28,.16,.26), -.25)
        reef.shard((.48, .44,0), (.24,.20,.33), .94)
        reef.shard((-.47,-.35,0), (.19,.18,.28), .92)
        reef.shard((-.57,-.27,0), (.29,.12,.34), .46)
    else:
        reef.shard((-.38,.42,0), (.35,.14,.44), -.34)
        reef.shard((-.43,.41,0), (.23,.19,.61), -.38)
        reef.shard((-.22,.44,0), (.31,.11,.34), -.23)
        reef.shard((-.11,.51,0), (.23,.15,.22), -.43)
        reef.shard((-.49,.54,0), (.17,.16,.16), .06)
        reef.shard((.47,-.43,0), (.27,.17,.26), -.47)
        reef.shard((-.69,.17,0), (.21,.23,.29), -.77)
    reef.apron()
    reef.finish()
