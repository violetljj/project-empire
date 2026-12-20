"""Curved, two-panel shoots. Four cutouts share one material and one draw call."""

from math import cos, pi, sin
from random import Random

from mathutils import Vector
import numpy as np

from foliage import Crown, image_texture
from mesh import UV_SURFACE, mesh, plain


def spray_map(species):
    # Linear pigments, from cool overlapping foliage to the youngest outer leaves.
    low, high, seed = {
        "berry": ((.009, .041, .019), (.093, .211, .038), 173),
        "shrub": ((.032, .056, .012), (.109, .169, .045), 139),
        "oak": ((.017, .035, .006), (.071, .137, .019), 281),
    }[species]
    rng = Random(seed)
    size = 224
    atlas = np.empty((2*size, 2*size, 4), np.float32)
    x, y = np.meshgrid(np.linspace(-.55, .55, size, dtype=np.float32),
                       np.linspace(-.02, 1.08, size, dtype=np.float32))
    low, high = np.array(low, np.float32), np.array(high, np.float32)

    def line(base, end, radius, pigment):
        dx, dy = end[0]-base[0], end[1]-base[1]
        t = np.clip(((x-base[0])*dx+(y-base[1])*dy)/(dx*dx+dy*dy), 0, 1)
        mask = (x-base[0]-t*dx)**2 + (y-base[1]-t*dy)**2 < radius**2
        image[mask] = (*pigment, 1)

    def leaf(origin, theta, length, width):
        dx, dy = x-origin[0], y-origin[1]
        u = (dx*cos(theta)+dy*sin(theta))/length
        t = np.clip(u, 0, 1)
        v = (-dx*sin(theta)+dy*cos(theta)) / width - .12*np.sin(t*pi)
        if species == "berry":
            # Three palmate lobes with smaller serrations along their edges.
            shape = (np.sin(pi*t)**2)**.31 * (1.33-.62*t)
            shape *= .85+.19*np.sin(t*6*pi-.92)+.058*np.sin(t*34*pi+v)
        elif species == "oak":
            shape = (np.sin(pi*t)**2)**.28 * (.72+.46*t)
            shape *= .86+.18*np.cos(8*pi*t+v*.54)
        else:
            shape = (np.sin(pi*t)**2)**.44 * (.996+.044*np.sin(t*29*pi))
        mask = (u > 0) & (u < 1) & (np.abs(v) < shape)
        # Fold along the pale midrib; arch the secondary veins toward the apex.
        secondary = t*5 - .95*np.abs(v)**1.27
        detail = .22*np.exp(-(v/.055)**2) + .10*np.exp(-(np.sin(secondary*pi)/.23)**2)
        fold = .97+.093*np.sign(v) + .08*t - .15*np.abs(v) + detail
        if species == "berry":
            rays = np.arctan2(np.abs(v)*width, .004+t*length)
            veins = np.exp(-((rays-.65)/.047)**2) + np.exp(-((rays-1.12)/.064)**2)
            fold += .29*veins + .11*np.exp(-np.abs(v)*18) - .08*(1-t)
        light = np.clip(.26 + .51*origin[1] + .29*t + rng.uniform(-.17,.07), 0, 1)
        pigment = (low + (high-low)*light[..., None]) * fold[..., None]
        image[mask,:3] = pigment[mask]*grade
        image[mask,3] = 1

    grades = (.48, .79, 1.08, 1.34) if species == "berry" else (.84, .98, 1.04, 1.16)
    for variant, grade in enumerate(grades):
        row, column = divmod(variant, 2)
        image = atlas[row*size:(row+1)*size, column*size:(column+1)*size]
        image[...,:3] = (low+high)*.48
        image[...,3] = 0
        bend = rng.uniform(-.073,.073)
        last = (0, 0)
        leaves = []
        count = 3 if species == "berry" else 4
        for i in range(count):
            t = i/(count-1)
            root = (bend*t*t+.021*sin(i*4), .14+.50*t)
            line(last, root, .013-.006*t, (.108,.072,.024))
            last = root
            for side in (-1,1):
                slope = .12+.59*t+rng.uniform(-.19,.18)
                angle = slope if side == 1 else pi-slope
                joint = (root[0]+cos(angle)*.085,root[1]+sin(angle)*.085)
                line(root, joint, .007, (.144,.108,.037))
                width = .097 if species == "shrub" else .178 if species == "berry" else .112
                if species == "oak":
                    # Paired, lobed leaves along a tiny side twig avoid a single coarse fan.
                    shoulder = (joint[0]+cos(angle)*.063,joint[1]+sin(angle)*.063)
                    leaves.append((shoulder,angle+side*.89,.215,.084))
                leaves.append((joint,angle,rng.uniform(.295,.378)*(1-.22*t),
                               width*rng.uniform(.88,1.1)*(1-.18*t)))
        leaves.append((last, pi*.5+rng.uniform(-.31,.31), .373, width*.86))
        for params in leaves:
            leaf(*params)
    rgb = atlas[...,:3]
    rgb[:] = np.where(rgb <= .0031308,12.92*rgb,1.055*rgb**(1/2.4)-.055)
    return image_texture(species+"_foliage_sprays", atlas)


def spray_material(species):
    surface = plain(f"{species.title()} alpha-cut foliage", (1,1,1), .78)
    tree = surface.node_tree
    texture = tree.nodes.new("ShaderNodeTexImage")
    texture.image = spray_map(species)
    texture.extension = "CLIP"
    shader = tree.nodes.get("Principled BSDF")
    tree.links.new(texture.outputs["Color"], shader.inputs["Base Color"])
    cutoff = tree.nodes.new("ShaderNodeMath")
    cutoff.operation = "GREATER_THAN"
    cutoff.inputs[1].default_value = .52
    tree.links.new(texture.outputs["Alpha"], cutoff.inputs[0])
    tree.links.new(cutoff.outputs[0], shader.inputs["Alpha"])
    if species == "berry":
        tree.links.new(texture.outputs["Color"], shader.inputs["Emission Color"])
        shader.inputs["Emission Strength"].default_value = .055
    return surface


class BentCrown(Crown):
    def blade(self, root, path, width, rake, variant=None):
        root, path = Vector(root), Vector(path)
        unit = path.normalized()
        edge = unit.cross(Vector((0,0,1)))
        if edge.length < .02:
            edge = Vector((1,0,0))
        edge.normalize()
        index = len(self.points)
        if variant is None:
            variant = (index//6*7 + index//18) % 4
        row, col = divmod(variant, 2)
        for axial, span in ((0,.69),(.52,1),(1,.78)):
            angle = rake * (1.17-.43*axial)
            axis = edge*cos(angle) + unit.cross(edge)*sin(angle)
            mid = root + path*axial
            mid.z += .117*path.length*sin(axial*pi)
            self.points.extend((mid-axis*span*width*.5,mid+axis*span*width*.5))
            self.uv.extend(((col*.5,(row+axial)*.5),((col+1)*.5,(row+axial)*.5)))
        self.faces.extend(((index,index+1,index+3,index+2),(index+2,index+3,index+5,index+4)))

    def finish(self, species):
        obj = mesh(f"{species.title()} arched leaf sprays", self.points, self.faces,
                   spray_material(species), smooth=True, auto_uv=False)
        uv = obj.data.uv_layers.new(name=UV_SURFACE)
        for loop in obj.data.loops:
            uv.data[loop.index].uv = self.uv[loop.vertex_index]
        normals = []
        strength = .22 if species == "oak" else .62
        for vertex in obj.data.vertices:
            up = Vector((vertex.co.x*strength,vertex.co.y*strength,1)).normalized()
            if up.dot(vertex.normal) < 0:
                up.negate()
            normals.append(vertex.normal.lerp(up, .70).normalized())
        obj.data.normals_split_custom_set_from_vertices(normals)
        return obj
