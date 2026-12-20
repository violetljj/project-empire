"""Smoky marble veining and cool limestone grain in the game's PBR channels."""

import numpy as np

from foliage import image_texture
from mesh import plain
from material_library import channels


class QuarryGrain:
    def __init__(self, seed):
        self.rng = np.random.default_rng(seed)
        self.n = 640
        axis = np.linspace(0., 1., self.n, endpoint=False, dtype=np.float32)
        self.x, self.y = np.meshgrid(axis, axis)

    def field(self, width, height):
        """Toroidal value noise. Warp bedding, then break up the fresh crystals."""
        table = self.rng.uniform(-1., 1., (height, width)).astype(np.float32)
        x, y = self.x*width, self.y*height
        i, j = x.astype(np.int32), y.astype(np.int32)
        u, v = x-i, y-j
        u, v = u*u*(3.-2.*u), v*v*(3.-2.*v)
        k, l = (i+1) % width, (j+1) % height
        low = table[j, i]*(1.-u)+table[j, k]*u
        high = table[l, i]*(1.-u)+table[l, k]*u
        return low*(1.-v)+high*v

    def marble(self, cloud, sand, grit):
        """Broad smoke-coloured mineral inclusions, cut back by finer calcite veins."""
        fold = self.field(7, 6)+.48*self.field(12, 13)+.29*self.field(29, 37)+.1*sand
        phase = 2*np.pi*self.y
        u = self.x+.073*fold+.022*cloud+.051*np.sin(phase+.3)
        tilt = .042*np.sin(2*phase+.3) + .012*grit
        # A ribbon that pinches off and diverges. The pale core peeks through
        # within the broadest seam, so the vein isn't just a painted stripe.
        band = np.abs(np.sin((u+.017*cloud-.021)*2*np.pi))
        core = np.abs(np.sin((u+.023*cloud-.034)*2*np.pi))
        lower = np.abs(np.sin((u+tilt+.023*fold+.049)*2*np.pi))
        lace = np.abs(np.sin((u+.018*sand+.15)*5*np.pi))
        width = np.maximum(.026, .102+.128*cloud+.064*self.field(6, 17))
        quartz = np.clip(np.exp(-(core/.043)**2)*(.36+.55*cloud), 0., .65)
        dark = np.exp(-(band/width)**1.4)*.97+.20*np.exp(-(band/.38)**2)
        fork = np.abs(np.sin((u+.192*np.cos(phase+.14)+.045*fold)*2*np.pi))
        dark += .44*np.exp(-(lower/.057)**1.4)+.51*np.exp(-(lace/.091)**2)
        dark += .62*np.exp(-(fork/.095)**1.3)+.11*np.exp(-(fork/.34)**2)
        dark = np.clip((dark-quartz)*(.97+.25*grit), 0., 1.)
        base = np.array((.886, .894, .874))*(.97+.065*cloud+.04*sand+.033*grit)[...,None]
        ink = np.array((.246,.333,.399))*(1.+.27*grit+.25*sand)[...,None]
        pigment = base*(1-dark[...,None])+ink*dark[...,None]
        # Fine honey-coloured dust caught in the old cleavage.
        stain = np.clip((cloud+.31*sand-.38)*1.64, 0., 1.)*np.exp(-((lower-.11)/.095)**2)
        pigment -= stain[...,None]*(-.08, .067, .13)
        relief = .036*grit+.07*sand+.052*fold-.17*dark
        return pigment, relief, .57+.10*grit+.18*dark+.09*cloud

    def limestone(self, cloud, sand, grit):
        """Sediment rings and short grey incisions across a chalky, cold break."""
        fold = .043*self.field(5, 5)+.013*self.field(17, 8)+.005*sand
        y = self.y+fold
        fine = np.abs(np.sin(39*np.pi*y+.37*sand))
        bed = np.abs(np.sin(6*np.pi*(y+.018*cloud+.008*sand)))
        skew = np.abs(np.sin(5*np.pi*(self.x+.28*y+.32*self.y+.072*cloud+.018*sand)))
        blocks = self.field(12, 23)+.48*self.field(44, 69)
        seams = .27*np.exp(-(fine/.26)**2)+.66*np.exp(-(bed/.17)**2)
        seams += .54*np.exp(-(skew/.089)**2)*np.clip(1.-cloud, 0., 1.)
        seams *= .76-.42*self.field(9, 21)
        fleck = np.clip((sand+.55*grit+.32*cloud-.47)*1.83, 0., 1.)
        tone = .93+.092*cloud+.083*blocks+.064*sand+.041*grit+.094*fleck-.35*seams
        pigment = tone[...,None]*(.615,.677,.728)
        pigment += np.maximum(0.,cloud+.16*sand)[...,None]*(.103,.051,.004)
        shale = np.clip(.732-.114*blocks-.09*cloud, .56,.912)
        pigment *= np.where(self.x[...,None]<.217, shale[...,None]*(.87,.96,1.), 1.)
        relief = .059*grit+.146*blocks+.099*sand+.094*fleck-.258*seams
        return pigment, relief, .84+.11*grit+.07*cloud

    def surface(self, rich):
        cloud = self.field(5, 4)+.56*self.field(18, 15)+.25*self.field(42, 47)
        sand = self.field(95, 120)+.46*self.field(283, 201)
        grit = self.field(self.n, self.n)
        rgb, relief, rough = (self.marble if rich else self.limestone)(cloud, sand, grit)
        title = "Imperial cipollino" if rich else "Littoral limestone"
        surface = plain(title, (1., 1., 1.))
        tree = surface.node_tree
        inputs = tree.nodes["Principled BSDF"].inputs

        def texture(label, pixels, colour=False):
            node = tree.nodes.new("ShaderNodeTexImage")
            node.image = image_texture(title+' '+label, np.clip(pixels, 0., 1.), color=colour)
            return node.outputs["Color"]

        ones = np.ones_like(rough)
        tree.links.new(texture("breaks", np.dstack((rgb, ones)), True), inputs["Base Color"])
        orm = texture("tooth", np.dstack((ones, rough, ones*0., ones)))
        _, g, b = channels(tree, orm)
        tree.links.new(g, inputs["Roughness"])
        tree.links.new(b, inputs["Metallic"])
        grade = [.78*(np.roll(relief, 1, i)-np.roll(relief, -1, i)) for i in (1, 0)]
        axes = np.dstack((*grade, ones))
        axes /= np.linalg.norm(axes, axis=-1, keepdims=True)
        normal = tree.nodes.new("ShaderNodeNormalMap")
        tree.links.new(texture("relief", np.dstack((axes*.5+.5, ones))), normal.inputs["Color"])
        tree.links.new(normal.outputs["Normal"], inputs["Normal"])
        return surface
