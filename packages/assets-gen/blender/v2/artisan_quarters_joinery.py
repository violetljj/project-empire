"""Architectural sections shared by the new period byres and muster halls."""
from math import sin, cos, pi, tau
import numpy as np

from artisan_civic import Kit


SIDES = (-1, 1)


class Yard(Kit):
    def streams(self, palette):
        streams, triangles = super().streams(palette)
        p = streams["POSITION"]
        # Low wall courses collect dust and contact shadow, unlit returns
        # under a lintel are darker than the top of the same piece of oak.
        values = streams["COLOR_1"][:, :3]
        z = p[:, 1]
        values *= (.69+.31*np.clip((z-.06)/.28, 0, 1))[:, None]
        values[streams["NORMAL"][:, 1] < -.3] *= .79
        return streams, triangles

    def post(self, x, y, foot, top, w=.075, mat="oak", shoe="stone"):
        self.box((x, y, (top+foot)*.5), (w, w, top-foot), mat)
        self.box((x, y, foot+w*.71), (w*1.39, w*1.39, w*1.48), shoe)
        self.box((x, y, top-w*.61), (w*1.31, w*1.32, w*.71), "cut")

    def rail(self, a, b, z, mat="oak", size=.06):
        self.beam((*a, z), (*b, z), size, size, mat)

    def hitch(self, x, y, w, z=.62, depth=.081):
        for s in SIDES:
            u = x+s*w*.44
            self.post(u, y, .052, z+.124, depth, "oak", "tar")
            self.beam((u, y, z-.173), (u-s*w*.172, y, z), .043, .048, "cut")
            self.box((u, y, z+.133), (.097, .106, .034), "stone")
            # A slack tether falls in a shallow U, not a straight diagonal.
            a = u-s*w*.16
            for j in range(4):
                def pt(i):
                    return a+.065*cos(i*pi/4), y-.035, z-.18*sin(i*pi/4)
                self.beam(pt(j), pt(j+1), .018, .017, "gold")
        self.rail((x-w*.56, y), (x+w*.56, y), z, "oak", .079)

    def trough(self, x, y, w, d=.285, bottom=.055, h=.231, stone=False):
        # Splayed open tank. Water sits below the projecting lip so a strip
        # of the four inside walls remains visible from the play camera.
        mat = "stone" if stone else "oak"
        for s in SIDES:
            u = x+s*w*.381
            self.box((u, y, bottom+h*.19), (w*.159, d*.968, h*.42), mat)
        for s in SIDES:
            self.box((x, y+s*d*.415, bottom+h*.629), (w, .056, .737*h), mat)
            self.box((x, y+s*d*.421, bottom+h), (w+.044, .068, .039), "chalk" if stone else "cut")
            self.box((x+s*(w*.5-.029), y, bottom+h*.63), (.064, d, h*.73), mat)
            self.box((x+s*(w*.5-.029), y, bottom+h), (.066, d+.041, .037), "chalk" if stone else "cut")
            if not stone:
                self.box((x+s*w*.38, y, bottom+h*.652), (.035, d+.031, h*.787), "tar")
        self.box((x, y, bottom+h*.691), (w-.084, d*.799, .062), "jade")
        self.box((x-.081*w, y-.014, bottom+h*.691+.033), (w*.367, .019, .007), "blue")

    def arch(self, x, y, bottom, spring, radius, stone, depth, colors=("chalk", "clay"), n=9):
        # Repeated, independent voussoirs, no opaque backing inside the opening.
        for s in SIDES:
            u = x+s*(radius+stone*.5)
            self.box((u, y, (bottom+spring)*.5), (stone, depth, spring-bottom), colors[0])
            self.box((u, y, spring), (stone*1.49, depth*1.21, stone*.691), colors[1])
            self.box((u, y, bottom+stone*.452), (stone*1.42, depth*1.2, stone), "stone")
        for j in range(n):
            z = depth*(1.24 if j == n//2 else 1)
            def point(i, r):
                return x+r*cos(i*pi/n), y-z*.5, spring+r*sin(i*pi/n)
            outer = radius+stone*(1.195 if j == n//2 else 1)
            self.extrude([point(j, radius), point(j, outer), point(j+1, outer), point(j+1, radius)],
                         (0, z, 0), colors[j % 2])

    def roof(self, x, y, width, depth, eave, rise, mat, *, hip=1., sweep=0., cross=False,
             trim="oak", ribs=0, steps=2, rafters=False, thickness=.061):
        """Structural deck with a real return and a pinched or straight ridge.
        Local x runs along the ridge; z is the actual level of the roof skin.
        """
        def p(u, v, h):
            return (x+v, y-u, h) if cross else (x+u, y+v, h)

        def tile(u, side, t, drop=0):
            h = eave+rise*(t-.14*t*(1-t))+sweep*(2*abs(u))**2*(1-t)-drop
            return p(u*width*(1-t*(1-hip)), side*depth*.5*(1-t), h)

        cuts = ( -.5, -.25, 0., .25, .5 ) if sweep else (-.5, .5)
        for s in SIDES:
            def plank(pts, material):
                a, b, c, d = pts if s < 0 else pts[::-1]
                # A swept tile field bends about both axes. Split on the
                # hip diagonal so each triangle owns a true tangent frame.
                if sweep:
                    self.panel([a, b, c], material)
                    self.panel([c, d, a], material)
                else:
                    self.panel([a, b, c, d], material)
            for a, b in zip(cuts, cuts[1:]):
                for j in range(steps):
                    t0, t1 = j/steps, (j+1)/steps
                    plank([tile(a, s, t0), tile(b, s, t0), tile(b, s, t1), tile(a, s, t1)], mat)
                    if j:
                        self.beam(tile(a, s, t0, -.004), tile(b, s, t0, -.004), .018, .018, trim)
                plank([tile(a, s, 0, thickness), tile(b, s, 0, thickness), tile(b, s, 0), tile(a, s, 0)], trim)
                plank([tile(a, s, 1, thickness), tile(b, s, 1, thickness),
                       tile(b, s, 0, thickness), tile(a, s, 0, thickness)], "tar")
            for r in SIDES:
                self.beam(tile(r*.5, s, 0), tile(r*.5, s, 1), .046, .058, trim, True)
            if hip < 1:
                a = tile(s*.5, -1, 0)
                b = tile(s*.5, 1, 0)
                c = tile(s*.5, 1, 1)
                self.panel([a, b, c] if s > 0 else [b, a, c], mat)
                self.beam(a, b, .054, .07, trim)
            if ribs:
                for j in range(1, ribs):
                    u = j/ribs-.5
                    for r in range(steps):
                        self.beam(tile(u, s, r/steps, -.006), tile(u, s, (r+1)/steps, -.006),
                                  .024, .023, trim)
            if rafters:
                edge = width*.428*s
                self.beam(p(edge, -depth*.47, eave-.065), p(edge, depth*.47, eave-.065), .065, .075, "oak")
                self.beam(p(edge, 0, eave-.063), p(edge, 0, eave+rise-.048), .055, .055, "cut")
                for r in SIDES:
                    self.beam(p(edge, depth*r*.39, eave-.063), p(edge, 0, eave+rise-.044), .043, .049, "oak")
        self.beam(p(-width*hip*.519, 0, eave+rise+.008), p(width*hip*.519, 0, eave+rise+.008),
                  .077, .08, trim, True)

    def crest(self, x, y, z, scale=1., mat="gold"):
        # Open-throat silhouette cut into a thick oak yard sign, not a decal.
        outline = ((-.245,-.213),(-.167,-.037),(-.127,.185),(-.074,.132),(-.01,.252),
                   (.051,.149),(.206,.046),(.245,-.047),(.155,-.105),(.061,-.065),
                   (.008,-.109),(.032,-.213))
        self.extrude([(x+a*scale, y-.024, z+h*scale) for a, h in outline], (0, .048, 0), mat)
        self.box((x+.051*scale, y-.028, z+.071*scale), (.029, .016, .026), "shade")
        self.box((x-.078*scale, y, z-.209*scale), (.387*scale, .105, .052), "oak")

    def reeded(self, x, y, z, radius, height):
        def around(i, r, h):
            return x+r*cos(tau*i/10), y+r*sin(tau*i/10), z+h*height
        for i in range(10):
            for r0, h0, r1, h1, mat in ((.861, .0, 1., .431, "reed"), (1., .431, .82, .753, "reed"),
                                       (.82, .753, .072, 1., "gold"), (1.011, .38, 1.01, .486, "oak")):
                self.panel([around(i, r0*radius, h0), around(i+1, r0*radius, h0),
                            around(i+1, r1*radius, h1), around(i, r1*radius, h1)], mat)

    def gable_end(self, x, y, w, z, h):
        self.beam((x-w/2, y, z), (x+w/2, y, z), .063, .081, "tar")
        self.beam((x, y, z), (x, y, z+h-.015), .057, .057, "oak")
        for s in SIDES:
            self.beam((x+s*w*.438, y, z), (x, y, z+h-.019), .046, .063, "cut")
            self.beam((x+s*w*.201, y, z), (x, y, z+h*.662), .037, .038, "oak")
