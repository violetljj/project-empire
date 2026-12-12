"""Blackwood: staggered limestone beds and a sheared, gold-bearing outcrop.

The lode cuts through the host mesh, folds over both exposed ends and pinches
out along strike. The smallest inclusions are facets, never loose gold balls.
"""

from math import cos, sin, tau
from random import Random

import numpy as np

from foliage import image_texture
from mesh import UV_SURFACE, material, mesh, plain


def lode_material(name, pigment, rough, metal):
    # Small, continuous changes in the metallic matrix. The pattern is periodic
    # across UV boundaries and the grains are broad enough to survive mipmapping.
    a, b = np.meshgrid(np.arange(192)*tau/192, np.arange(192)*tau/192)
    fold = a + .22*np.sin(4*b + 3*a) + .06*np.cos(7*b - 9*a)
    chips = np.cos(25*fold + 6*b) + .6*np.sin(46*b - 31*fold)
    vein = np.sin(6*fold + 12*b) + .54*np.cos(14*a - 6*b) + .24*chips
    light = np.clip(.83 + .13*chips + .16*vein, .49, 1.24)
    feldspar = np.clip((vein + 1.55)*5,0,1)[...,None]
    pixels = np.ones((192,192,4),np.float32)
    pixels[...,:3] = (light[...,None]*np.array(pigment)*feldspar
                       + (1-feldspar)*np.array((.285,.171,.058)))
    surface = plain(name, pigment, rough, metal)
    tree = surface.node_tree
    source = tree.nodes.new("ShaderNodeTexImage")
    source.image = image_texture(name + " mineral grain", np.clip(pixels,0,1))
    tree.links.new(source.outputs["Color"], tree.nodes["Principled BSDF"].inputs["Base Color"])
    return surface


class Bed:
    def __init__(self, rng, limestone):
        self.rng = rng
        self.points, self.faces, self.strata = [], [], []
        self.stone = material("stone_limestone" if limestone else "terrain_cliff")

    def face(self, vertices, layer=0):
        self.faces.append(vertices)
        self.strata.append(layer)

    def bands(self, lower, upper, exposed=False, open_ends=False):
        for i in range(len(lower)):
            if open_ends and i in (len(lower)//2 - 1, len(lower) - 1):
                continue
            j = (i + 1) % len(lower)
            a, b, c, d = lower[i], lower[j], upper[j], upper[i]
            if exposed and self.rng.random() < .18:
                self.face((a, b, c), 2)
                self.face((a, c, d))
            else:
                self.face((a, b, c, d))

    def outcrop(self, center, half_size, bearing, slope, lean, vein=0):
        """Strike-aligned, chipped blocks. Both flanks share the same tilted bedding planes."""
        jitter = self.rng.uniform
        cx, cy = center
        rx, ry, height = half_size
        c, s = cos(bearing), sin(bearing)

        def point(x, y, z):
            u = rx * (x + lean * z)
            v = ry * (y - .12 * z)
            self.points.append((cx + c*u - s*v, cy + s*u + c*v, height * z))
            return len(self.points)-1

        # Vary the outer contour independently of the lode's kinks and breadth.
        profile = [(-1., .53), (-.73, .87), (-.23, 1.), (.16, .98), (.68, .86), (1., .49)]
        outline = []
        for sign in (-1, 1):
            for x, width in (profile if sign == -1 else reversed(profile)):
                u, v = x + jitter(-.08, .08), sign * width * jitter(.78, 1.10)
                outline.append((u, v, 1 + slope * u + .09 * v + jitter(-.08, .08)))
        # Lower ledge, chipped fissure, upper ledge and narrow bevel at the summit.
        rings = []
        for r, t in ((.96, 0), (1.08, .22), (1., .49), (.94, .54), (.98, .59),
                     (.87, .89), (.76, 1.)):
            ring = []
            for x, y, z in outline:
                flare = r + jitter(-.033, .033)
                ring.append(point(x * flare, y * flare, z * (t + jitter(-.014, .014) if t else 0)))
            if not rings:
                self.face(tuple(reversed(ring)))
            else:
                self.bands(rings[-1], ring, exposed=bool(vein) and t == .54,
                           open_ends=bool(vein) and len(rings) >= 4)
            rings.append(ring)

        top = rings[-1]
        if not vein:
            for i in range(5):
                self.face((top[i], top[i+1], top[-2-i], top[-1-i]))
            return

        # Replace the two terminal walls by split faces, leaving a continuous
        # manifold between the end grain and the opening across the top.
        split = [(-.09, .07), (.17, .21), (-.12, .065), (-.16, .17), (.15, .15), (.02, .06)]
        crown = []
        bend = self.rng.choice((-1, 1))
        for i, (center_y, width) in enumerate(split):
            x, _, h0 = outline[i]
            x1, _, h1 = outline[-1-i]
            u = (x + x1) * .38
            z = (h0 + h1) * .5 + jitter(-.022, .067)
            center_y = center_y*bend + jitter(-.1,.11)
            lower = center_y - width * vein * jitter(.6,1.25)
            upper = center_y + width * vein * jitter(.7,1.24)
            crown.append((top[i], point(u, lower, z), point(u, center_y, z + jitter(.008, .036)),
                          point(u, upper, z + jitter(-.016, .016)), top[-1-i]))
        for i, (left, right) in enumerate(zip(crown, crown[1:])):
            for edge in range(4):
                a,b,d,e = left[edge], right[edge], left[edge+1], right[edge+1]
                if edge in (1, 2):
                    self.face((a,b,e), 1 if (i + edge) % 4 else 0)
                    self.face((a,e,d), 1 if (i + edge) % 3 else 2)
                else:
                    if (i,edge) in ((1,0),(3,3)):
                        # A thin splinter branches out into the adjacent stone.
                        def blend(p,q,t):
                            return tuple(x + (y-x)*t for x,y in zip(p,q))
                        if edge == 3:
                            a,b,d,e = d,e,a,b
                        near = blend(self.points[d],self.points[e],.34)
                        far = blend(self.points[a],self.points[b],.67)
                        tip = len(self.points)
                        self.points.append(blend(near,far,.71))
                        self.face((a,b,tip))
                        self.face((b,e,tip))
                        self.face((e,d,tip), 2)
                        self.face((d,a,tip))
                    else:
                        self.face((a,b,e,d))

        for i, sign in ((0, -1), (5, 1)):
            last = crown[i]
            for k in (5, 4, 3):
                ring = rings[k]
                if k == 3:
                    self.face((ring[i], ring[-1-i], *reversed(last)))
                    continue
                a,b = self.points[ring[i]], self.points[ring[-1-i]]
                center = jitter(.36, .62)
                width = (.19 if k == 5 else .056) * vein
                row = [ring[i]]
                for t in (center-width, center, center+width):
                    self.points.append(tuple(lo + (hi-lo)*t for lo, hi in zip(a,b)))
                    row.append(len(self.points)-1)
                row.append(ring[-1-i])
                for edge in range(4):
                    color = (1 if (k+edge+sign)%3 else 2) if edge in (1,2) else 0
                    self.face((row[edge], row[edge+1], last[edge+1], last[edge]), color)
                last = row

    def chip(self, center, radius, height, glitter=False):
        """Three irregular fracture planes, set into the ground at the base."""
        cx, cy = center
        jitter = self.rng.uniform
        n = self.rng.randint(4, 6)
        turn = jitter(0, tau)
        corners = []
        for i in range(n):
            a = tau*i/n + turn + jitter(-.18, .18)
            corners.append((cos(a)*radius*jitter(.7, 1.3), sin(a)*radius*jitter(.45, .95)))
        ring = None
        for r,z in ((1,0),(.90,.62),(.54,1)):
            row = []
            for u,v in corners:
                row.append(len(self.points))
                self.points.append((cx+u*r+z*radius*.21,cy+v*r,z*height*jitter(.84,1.12)))
            if ring is not None:
                self.bands(ring, row)
            else:
                self.face(tuple(reversed(row)))
            ring = row
        self.face(tuple(ring), 2 if glitter else 0)

    def finish(self, name, gold):
        obj = mesh(name, self.points, self.faces, self.stone, auto_uv=False)
        if gold:
            obj.data.materials.append(lode_material("Native gold lode faces", (1,.625,.127), .35, .56))
            obj.data.materials.append(lode_material("Tarnished gold lode in contact rock", (.61,.327,.049), .58, .33))
        # Keep seams out of flat bed faces and let erosion follow the grain.
        uv = obj.data.uv_layers.new(name=UV_SURFACE)
        for face, layer in zip(obj.data.polygons, self.strata, strict=True):
            face.material_index = layer
            n = face.normal
            for index in face.loop_indices:
                x,y,z = obj.data.vertices[obj.data.loops[index].vertex_index].co
                if abs(n.z) > .59:
                    a,b = x,y
                else:
                    a,b = (x if abs(n.y) > abs(n.x) else y),z
                uv.data[index].uv = (a*.82 + .36, b*.82 + .16)
        obj.data.update()


def gold_deposit():
    bed = Bed(Random(8857), False)
    bed.outcrop((-.14,.19), (.62,.285,.856), -.28, -.115, .09, 1.05)
    bed.outcrop((-.45,-.065), (.315,.245,.69), -.52, .16, -.09, .77)
    bed.outcrop((.414,.088), (.342,.281,.59), -.51, -.24, .07, .94)
    bed.outcrop((.021,-.247), (.438,.266,.414), -.24, -.16, .08, 1.24)
    bed.outcrop((.188,.436), (.365,.182,.328), -.07, -.25, .12)
    bed.outcrop((-.52,-.33), (.213,.14,.23), -.54, .2, .28)
    for i in range(29):
        theta = i * 2.39996
        length = bed.rng.uniform(.72,1)
        a, b = cos(theta)*.817*length, sin(theta)*.628*length
        size = bed.rng.uniform(.045, .15)*(1.92-length)
        bed.chip((a,b),size,size*bed.rng.uniform(.56,1.53),i in (5,13,18))
    bed.finish("Sheared reef • crooked gold lodes", True)


def stone_deposit():
    bed = Bed(Random(7753), True)
    bed.outcrop((-.228,.171), (.321,.198,.61), .56, .16, -.028)
    bed.outcrop((.134,.192), (.253,.196,.55), .69, -.22, -.15)
    bed.outcrop((-.340,-.123), (.207,.172,.299), .26, .18, -.06)
    bed.outcrop((.008,-.109), (.324,.179,.382), .53, .11, .045)
    bed.outcrop((.353,-.014), (.194,.152,.31), .44, -.14, .17)
    bed.outcrop((-.106,-.313), (.206,.125,.18), .71, .18, -.125)
    for i in range(24):
        angle = i * 2.39996
        scale = bed.rng.uniform(.74, 1.0)
        size = bed.rng.uniform(.038,.118)*(1.9-scale)
        bed.chip((.59*scale*cos(angle),.528*scale*sin(angle)),size,size*bed.rng.uniform(.63,1.48))
    bed.finish("Stratified pale limestone with loose spalls", False)
