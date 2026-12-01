"""Settle a sewn panel on the donor, then reduce its pattern for the game mesh."""

from dataclasses import dataclass
from time import perf_counter

import bmesh
import bpy

from mesh import UV_SURFACE, activate
from villagers.body import GAME_SCALE, shell


@dataclass
class DrapedPanel:
    high: bpy.types.Object | None
    game: bpy.types.Object
    surface: str
    facing: float
    hem_team: bool = False


def panel_mesh(name, rows, *, closed=False, sole=False, u_values=None, v_values=None):
    height, width = len(rows), len(rows[0])
    faces = []
    for row in range(height - 1):
        for column in range(width if closed else width - 1):
            a = row * width + column
            b = row * width + (column + 1) % width
            faces.append((a, a + width, b + width, b))
    if sole:
        # The last ring is shared with the boot upper. There is no seam in the geometry.
        faces.append(tuple(reversed(range((height - 1) * width, height * width))))
    obj = shell(name, [point for row in rows for point in row], faces)
    if u_values is None:
        u_values = [column / (width if closed else width - 1) for column in range(width)]
    if v_values is None:
        v_values = [1 - row / (height - 1) for row in range(height)]
    uv = obj.data.uv_layers.new(name=UV_SURFACE)
    for face in obj.data.polygons:
        indices = list(face.vertices)
        if sole and len(indices) == width:
            # Keep a thin sole UV inset so the bottom uses the same leather without zero-area UVs.
            points = [obj.data.vertices[index].co for index in indices]
            x0, x1 = min(p.x for p in points), max(p.x for p in points)
            y0, y1 = min(p.y for p in points), max(p.y for p in points)
            for loop, point in zip(face.loop_indices, points, strict=True):
                uv.data[loop].uv = (.17+.66*(point.x-x0)/(x1-x0), .01+.065*(point.y-y0)/(y1-y0))
            continue
        across = [u_values[index % width] for index in indices]
        seam = closed and max(across) - min(across) > .5
        for loop, index, u in zip(face.loop_indices, indices, across, strict=True):
            uv.data[loop].uv = (1 if seam and u == 0 else u, v_values[index // width])
        face.use_smooth = True
    return obj


def collider(obj):
    """Use the A-pose donor or a preceding settled garment as a collision surface."""
    mod = obj.modifiers.new("Workwear body clearance", "COLLISION")
    obj.collision.thickness_outer = .004
    obj.collision.thickness_inner = .003
    obj.collision.cloth_friction = 6
    return mod


def settle(obj, anchors, layered, *, mass, bending):
    """Pin the cut seam or suspension line, then let the loose cloth hang under gravity."""
    scene = bpy.context.scene
    scene.frame_set(1)
    fixed = obj.vertex_groups.new(name="Pinned seams")
    for index, amount in anchors.items():
        fixed.add([index], amount, "REPLACE")
    collisions = [(layer, collider(layer)) for layer in layered]
    cloth = obj.modifiers.new("Drape on A-pose", "CLOTH")
    cloth.settings.vertex_group_mass = fixed.name
    cloth.settings.pin_stiffness = 25
    cloth.settings.quality = 6
    cloth.settings.mass = mass
    cloth.settings.tension_stiffness = 36
    cloth.settings.compression_stiffness = 29
    cloth.settings.shear_stiffness = 17
    cloth.settings.bending_stiffness = bending
    cloth.settings.air_damping = 4
    contact = cloth.collision_settings
    contact.distance_min = .005
    contact.use_self_collision = True
    contact.self_distance_min = .0035
    contact.collision_quality = 4
    cloth.point_cache.frame_end = 60
    start = perf_counter()
    print(f"[blender-gen] Cloth {obj.name}: frames 1–60", flush=True)
    try:
        for frame in range(1, 61):
            scene.frame_set(frame)
            obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.vertices[0].co.length
        activate(obj)
        bpy.ops.object.modifier_apply(modifier=cloth.name)
    finally:
        for layer, collision in collisions:
            layer.modifiers.remove(collision)
    fixed = obj.vertex_groups.get("Pinned seams")
    if fixed is not None:
        obj.vertex_groups.remove(fixed)
    print(f"[blender-gen] Settled {obj.name} in {perf_counter() - start:.2f}s", flush=True)


def drape(name, rows, anchors, surface, *, mass, bending, closed=False, layered=(),
          facing=.006, hem_team=False, retain=(), along=2, across=2, sole=False):
    """Reduce the settled lattice while preserving necklines and cut hems."""
    high = panel_mesh(name, rows, closed=closed, sole=sole)
    height, width = len(rows), len(rows[0])
    settle(high, anchors, layered, mass=mass, bending=bending)
    keep_rows = sorted(set(range(0, height, along)) | {height - 1, *retain})
    keep_cols = list(range(0, width, across))
    if not closed and keep_cols[-1] != width - 1:
        keep_cols.append(width - 1)
    reduced = [[high.data.vertices[row * width + column].co.copy() for column in keep_cols]
               for row in keep_rows]
    game = panel_mesh(name + " game", reduced, closed=closed, sole=sole,
                      u_values=[column / (width if closed else width - 1) for column in keep_cols],
                      v_values=[1 - row / (height - 1) for row in keep_rows])
    subdivide = high.modifiers.new("Smooth the draped folds for baking", "SUBSURF")
    subdivide.levels = 1
    subdivide.boundary_smooth = "PRESERVE_CORNERS"
    activate(high)
    bpy.ops.object.modifier_apply(modifier=subdivide.name)
    return DrapedPanel(high, game, surface, facing, hem_team)


def turn_back(obj, thickness):
    """Expose the lining on the real cut edge without doubling hidden cloth surfaces."""
    if not thickness:
        return
    activate(obj)
    solid = obj.modifiers.new("Turned cloth edge", "SOLIDIFY")
    solid.thickness = thickness / GAME_SCALE
    solid.offset = -1
    solid.use_rim_only = True
    solid.use_even_offset = True
    solid.material_offset_rim = 1
    bpy.ops.object.modifier_apply(modifier=solid.name)

    edit = bmesh.new()
    edit.from_mesh(obj.data)
    crease = edit.edges.layers.float.new("bevel_weight_edge")
    for edge in edit.edges:
        tags = {face.material_index for face in edge.link_faces}
        if tags == {0, 1}:
            edge[crease] = 1
    edit.to_mesh(obj.data)
    edit.free()
    edge_finish = obj.modifiers.new("Rounded woven edge", "BEVEL")
    edge_finish.width = .0011 / GAME_SCALE
    edge_finish.segments = 1
    edge_finish.limit_method = "WEIGHT"
    edge_finish.material = 1
    bpy.ops.object.modifier_apply(modifier=edge_finish.name)
