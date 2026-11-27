"""Build the eight M15 fortresses in metres, with one painted PBR atlas per castle."""

from contextlib import contextmanager
from itertools import product
from math import atan2, cos, pi, sin, tau
from pathlib import Path
import sys

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common_utils import export_glb, make_pbr_material, make_team_color_material, reset_scene
from generator_cli import generator_args, selected_assets
from pbr_craft import SURFACES, bake_pigment, finish_pbr


def linear_color(hexcolor):
    def linear(channel):
        return channel / 12.92 if channel <= .04045 else ((channel + .055) / 1.055) ** 2.4
    value = hexcolor.lstrip('#')
    return tuple(linear(int(value[i:i+2], 16) / 255) for i in (0, 2, 4)) + (1.,)


def box_pattern(beveled):
    """A cut-stone block has six flat panels, twelve bevels and eight corner facets."""
    keys = [(corner, axis) for corner in product((-1, 1), repeat=3)
            for axis in (range(3) if beveled else (-1,))]
    sample = [Vector([sign * (1 if axis in (-1, i) else .85)
                      for i, sign in enumerate(corner)]) for corner, axis in keys]
    faces = []
    def panel(indices, normal):
        center = sum((sample[i] for i in indices), Vector()) / len(indices)
        u = normal.orthogonal().normalized()
        v = normal.cross(u)
        faces.append(sorted(indices, key=lambda i: atan2((sample[i]-center).dot(v),
                                                         (sample[i]-center).dot(u))))
    for axis, side in product(range(3), (-1, 1)):
        normal = Vector()
        normal[axis] = side
        panel([i for i, (c, a) in enumerate(keys) if c[axis] == side and a in (-1, axis)], normal)
    if beveled:
        for axis in range(3):
            other = [i for i in range(3) if i != axis]
            for s, t in product((-1, 1), repeat=2):
                normal = Vector()
                normal[other[0]], normal[other[1]] = s, t
                panel([i for i, (c, a) in enumerate(keys)
                       if a != axis and c[other[0]] == s and c[other[1]] == t], normal.normalized())
        for corner in product((-1, 1), repeat=3):
            panel([i for i, (c, _) in enumerate(keys) if c == corner], Vector(corner).normalized())
    return keys, faces


BLOCKS = (box_pattern(False), box_pattern(True))
SURFACE_ALIASES = {'brick': 'masonry', 'roof': 'shingle', 'metal': 'cast_iron',
                   'fabric': 'cloth', 'glass': 'glazed_tile', 'emissive': 'amber'}


class CastleKit:
    def __init__(self):
        self.palette = {}
        self.team = self.mat('Heraldry', '#ffffff', 'team')
        self.vertices, self.faces, self.coatings = [], [], []
        self.moving = None
        self.flags = []

    def mat(self, name, hexcolor, recipe):
        surface = SURFACE_ALIASES.get(recipe, recipe)
        if surface not in SURFACES and surface not in ('amber', 'team'):
            raise ValueError(f'Unknown PBR profile {recipe} for {name}')
        self.palette[name] = (linear_color(hexcolor), surface)
        return name

    def mesh(self, name, verts, faces, mat):
        start = len(self.vertices)
        self.vertices.extend(verts)
        for face in faces:
            self.faces.append(tuple(start + i for i in face))
            self.coatings.append(mat)

    def box(self, name, loc, size, mat, rot=0, bevel=0):
        half = [s * .5 for s in size]
        bevel = min(bevel, min(half) * .95)
        keys, faces = BLOCKS[bevel > 0]
        c, s = cos(rot), sin(rot)
        verts = []
        for signs, axis in keys:
            x, y, z = [sign * (h if axis in (-1, i) else h - bevel)
                       for i, (h, sign) in enumerate(zip(half, signs))]
            verts.append((loc[0] + x*c - y*s, loc[1] + x*s + y*c, loc[2] + z))
        self.mesh(name, verts, faces, mat)

    def rings(self, name, rings, mat, caps=True):
        n = len(rings[0])
        faces = [(i+j, i+(j+1)%n, i+n+(j+1)%n, i+n+j)
                 for i in range(0, n*(len(rings)-1), n) for j in range(n)]
        if caps:
            faces.extend([tuple(reversed(range(n))), tuple(range(n*(len(rings)-1), n*len(rings)))])
        self.mesh(name, [point for ring in rings for point in ring], faces, mat)

    def cyl(self, name, loc, radius, depth, mat, n=16, top=None, rot=0):
        x, y, z = loc
        top = radius if top is None else top
        circle = [(cos(rot + tau*i/n), sin(rot + tau*i/n)) for i in range(n)]
        lower = [(x + radius*c, y + radius*s, z - depth/2) for c, s in circle]
        if top == 0:
            self.mesh(name, lower + [(x, y, z + depth/2)],
                      [(i, (i+1)%n, n) for i in range(n)] + [tuple(reversed(range(n)))], mat)
        else:
            self.rings(name, [lower, [(x+top*c, y+top*s, z+depth/2) for c, s in circle]], mat)

    def ball(self, name, loc, scale, mat, n=16, lat=8):
        x, y, z = loc
        rx, ry, rz = scale
        rings = []
        for j in range(1, lat):
            angle = pi * (j/lat - .5)
            rings.append([(x + rx*cos(angle)*cos(tau*i/n), y + ry*cos(angle)*sin(tau*i/n),
                           z + rz*sin(angle)) for i in range(n)])
        self.rings(name, rings, mat, caps=False)
        for ring, dz, upper in [(rings[0], -rz, False), (rings[-1], rz, True)]:
            faces = [(i, (i+1)%n, n) if upper else ((i+1)%n, i, n) for i in range(n)]
            self.mesh(name, ring+[(x,y,z+dz)], faces, mat)

    def beam(self, name, a, b, r, mat, n=8):
        a, b = Vector(a), Vector(b)
        direction = (b-a).normalized()
        u = direction.orthogonal().normalized()
        v = direction.cross(u)
        circle = [r*(u*cos(tau*i/n) + v*sin(tau*i/n)) for i in range(n)]
        self.rings(name, [[p+offset for offset in circle] for p in (a, b)], mat)

    @contextmanager
    def turntable(self, pivot):
        start = len(self.vertices)
        yield
        self.moving = (Vector(pivot), range(start, len(self.vertices)))

    @contextmanager
    def wind(self, fixed, free):
        start = len(self.vertices)
        yield
        self.flags.append((Vector(fixed), Vector(free), range(start, len(self.vertices))))

    def publish(self, directory, asset_id):
        mesh = bpy.data.meshes.new(asset_id)
        mesh.from_pydata(self.vertices, [], self.faces)
        mesh.update()
        obj = bpy.data.objects.new(asset_id, mesh)
        bpy.context.collection.objects.link(obj)
        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)
        lower, upper = [Vector([f(v[i] for v in self.vertices) for i in range(3)]) for f in (min, max)]
        offset = Vector((-(lower.x+upper.x)/2, -(lower.y+upper.y)/2, -lower.z))
        mesh.transform(Matrix.Translation(offset))
        indices = {}
        for name, (color, _) in self.palette.items():
            indices[name] = len(mesh.materials)
            mesh.materials.append(make_pbr_material(name, color))
        mesh.polygons.foreach_set('material_index', [indices[key] for key in self.coatings])
        # Bake white cloth in the same hemisphere pass as the masonry so the
        # heraldry retains shadows in COLOR_0 even when the runtime replaces its dye.
        bake_pigment(mesh)
        mesh.materials[indices[self.team]] = make_team_color_material()
        finish_pbr(obj, [self.palette[key][1] for key in self.coatings], texture_size=1024)
        if self.flags or self.moving:
            rig_details(obj, self.flags, self.moving, offset)
        export_glb(str(directory / (asset_id + '.glb')), export_tangents=True,
                   export_vertex_color='ACTIVE', export_yup=True, export_animation_mode='ACTIONS')


def rig_details(fort, flags, turret, offset):
    """Only moving trim is skinned. All pieces retain their baked, shared atlas."""
    positions = {}
    animated = []
    for i, (fixed, free, indices) in enumerate(flags):
        axis = free-fixed
        groups = []
        for j in range(3):
            name = f'Standard_{i+1}_{j}'
            positions[name] = fixed + axis*j/2 + offset
            groups.append(fort.vertex_groups.new(name=name))
        for vi in indices:
            distance = (fort.data.vertices[vi].co - offset - fixed).dot(axis) / axis.length_squared
            t = max(0., min(1., distance))*2
            j = min(1, int(t))
            blend = t-j
            groups[j].add([vi], 1.-blend, 'REPLACE')
            groups[j+1].add([vi], blend, 'REPLACE')
        animated.extend(indices)
    if turret:
        pivot, indices = turret
        positions['Brass traverse'] = pivot + offset
        fort.vertex_groups.new(name='Brass traverse').add(list(indices), 1., 'REPLACE')
        animated.extend(indices)
    selection = fort.vertex_groups.new(name='Animated trim')
    selection.add(animated, 1., 'REPLACE')
    fort.vertex_groups.active_index = selection.index
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='DESELECT')
    bpy.ops.object.vertex_group_select()
    bpy.ops.mesh.separate(type='SELECTED')
    bpy.ops.object.mode_set(mode='OBJECT')
    details = next(obj for obj in bpy.context.selected_objects if obj != fort)
    details.name = 'Animated heraldry and fittings'
    details.vertex_groups.remove(details.vertex_groups['Animated trim'])
    fort.vertex_groups.clear()
    armature = bpy.data.armatures.new('Fortress fittings')
    rig = bpy.data.objects.new('Fortress rig', armature)
    bpy.context.collection.objects.link(rig)
    bpy.ops.object.select_all(action='DESELECT')
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='EDIT')
    root = armature.edit_bones.new('Foundation')
    root.head, root.tail = (0,0,0), (0,.10,0)
    for name, position in positions.items():
        bone = armature.edit_bones.new(name)
        bone.head, bone.tail = position, position + Vector((0,.10,0))
        bone.parent = root
    bpy.ops.object.mode_set(mode='OBJECT')
    rig.parent = fort
    details.parent = rig
    details.modifiers.new('Weighted fabric and hardware', 'ARMATURE').object = rig
    for i in range(len(flags)):
        for j in (1, 2):
            bone = rig.pose.bones[f'Standard_{i+1}_{j}']
            for frame in range(1, 290, 12):
                phase = tau*(frame-1)/96 + i*1.6 - j*.6
                bone.location.y = .013*j*j * (sin(phase)+.21*sin(2*phase))
                bone.keyframe_insert(data_path='location', index=1, frame=frame)
    if turret:
        bone = rig.pose.bones['Brass traverse']
        bone.rotation_mode = 'XYZ'
        for frame, angle in [(1, 0), (73, .31), (217, -.31), (289, 0)]:
            bone.rotation_euler.z = angle
            bone.keyframe_insert(data_path='rotation_euler', index=2, frame=frame)
    rig.animation_data.action.name = 'idle'
    bpy.context.scene.frame_end = 289
    bpy.context.scene.frame_set(1)


def main():
    from m15_castle_parts_a import build_west, build_east, build_steppe, build_desert
    from m15_castle_parts_b import build_nordic, build_byzantine, build_meso, build_iron
    styles = [('west_europe', build_west), ('east_asia', build_east),
              ('steppe_nomad', build_steppe), ('desert_oasis', build_desert),
              ('nordic_viking', build_nordic), ('byzantine_med', build_byzantine),
              ('meso_sun', build_meso), ('ironforge_guild', build_iron)]
    directory, only = generator_args()
    directory.mkdir(parents=True, exist_ok=True)
    for asset_id, design in selected_assets([(f'castle_{key}_castle', fn) for key, fn in styles], only):
        reset_scene()
        kit = CastleKit()
        design(kit)
        kit.publish(directory, asset_id)


if __name__ == '__main__':
    main()
