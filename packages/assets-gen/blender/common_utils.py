"""
Shared Blender 5.3.0-safe procedural modeling & glTF 2.0 export utilities
for Project Empire (代号：帝国).

Follows docs/ASSET_PIPELINE.md strictly:
- 1.0 Blender meter = 1.0 logical map tile
- Grounded bottom-center pivot at (0, 0, 0)
- Exported glTF 2.0 Y-up (+Z forward)
- Team-colorable parts use exact material name MAT_TEAM_COLOR
- Zero deprecated Blender 3.x APIs (no use_auto_smooth, no legacy BSDF socket names)
"""

import atexit
import math
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import bpy
import bmesh
from mathutils import Matrix, Vector

TEAM_COLOR_MATERIAL_NAME = "MAT_TEAM_COLOR"
_pending_skin_exports = set()


@atexit.register
def _finish_skin_exports():
    """The headless recipes finish planting feet and hooves before the build reads their files."""
    if not _pending_skin_exports:
        return
    try:
        from compress_glb_draco import compress
        for path in sorted(_pending_skin_exports):
            if path.is_file():  # Some generators create and consume temporary motion donors.
                with TemporaryDirectory(dir=path.parent, prefix='.draco-') as stage:
                    result = Path(stage) / path.name
                    compress(path, result, repack_images=False)
                    result.replace(path)
    except Exception:
        # Python ignores exceptions in atexit callbacks. Make the batch builder discard its stage.
        import sys
        import traceback
        traceback.print_exc()
        sys.stderr.flush()
        os._exit(1)


def reset_scene() -> None:
    """Clear all objects, meshes, materials, and orphan data blocks cleanly."""
    bpy.ops.wm.read_factory_settings(use_empty=True)


def make_pbr_material(
    name: str,
    base_color: tuple[float, float, float, float],
    roughness: float = 0.78,
    metallic: float = 0.0,
    specular_ior: float = 0.35,
    emission_color: tuple[float, float, float, float] | None = None,
    emission_strength: float = 0.0,
) -> bpy.types.Material:
    """Create a Blender 5.x-compliant stylized Principled BSDF material."""
    if name in bpy.data.materials:
        return bpy.data.materials[name]

    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf is None:
        bsdf = nodes.new(type="ShaderNodeBsdfPrincipled")

    bsdf.inputs["Base Color"].default_value = base_color
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = specular_ior
    if emission_color is not None and emission_strength > 0.0:
        if "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = emission_color
        if "Emission Strength" in bsdf.inputs:
            bsdf.inputs["Emission Strength"].default_value = emission_strength
    return mat


def make_team_color_material() -> bpy.types.Material:
    """Standard team-color material slot dynamically swapped at runtime by Three.js."""
    return make_pbr_material(
        TEAM_COLOR_MATERIAL_NAME,
        base_color=(0.17, 0.42, 0.69, 1.0),
        roughness=0.62,
        metallic=0.05,
        specular_ior=0.4,
    )


def assign_material(obj: bpy.types.Object, mat: bpy.types.Material) -> None:
    if len(obj.data.materials) == 0:
        obj.data.materials.append(mat)
    else:
        obj.data.materials[0] = mat


def set_stylized_flat(obj: bpy.types.Object) -> None:
    """Stylized faceted flat shading compatible with Blender 5.x."""
    if obj.type != "MESH":
        return
    for poly in obj.data.polygons:
        poly.use_smooth = False


def add_box(
    name: str,
    size: tuple[float, float, float],
    location: tuple[float, float, float],
    mat: bpy.types.Material,
    rotation: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> bpy.types.Object:
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector(size), verts=bm.verts)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.location = location
    obj.rotation_euler = rotation
    assign_material(obj, mat)
    set_stylized_flat(obj)
    return obj


def add_cylinder(
    name: str,
    radius1: float,
    radius2: float,
    depth: float,
    segments: int,
    location: tuple[float, float, float],
    mat: bpy.types.Material,
    rotation: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> bpy.types.Object:
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=segments,
        radius1=radius1,
        radius2=radius2,
        depth=depth,
    )
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.location = location
    obj.rotation_euler = rotation
    assign_material(obj, mat)
    set_stylized_flat(obj)
    return obj


def add_icosphere(
    name: str,
    radius: float,
    subdivisions: int,
    location: tuple[float, float, float],
    mat: bpy.types.Material,
    scale: tuple[float, float, float] = (1.0, 1.0, 1.0),
) -> bpy.types.Object:
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=subdivisions, radius=radius)
    bmesh.ops.scale(bm, vec=Vector(scale), verts=bm.verts)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.location = location
    assign_material(obj, mat)
    set_stylized_flat(obj)
    return obj


def add_gable_roof(
    name: str,
    width_x: float,
    length_y: float,
    height_z: float,
    location: tuple[float, float, float],
    mat: bpy.types.Material,
    rotation_z: float = 0.0,
) -> bpy.types.Object:
    """Create a crisp medieval pitched gable roof prism (ridge runs along Y)."""
    hx = width_x * 0.5
    hy = length_y * 0.5
    verts = [
        (-hx, -hy, 0.0),
        (hx, -hy, 0.0),
        (0.0, -hy, height_z),
        (-hx, hy, 0.0),
        (hx, hy, 0.0),
        (0.0, hy, height_z),
    ]
    faces = [
        (0, 1, 2),       # front gable
        (5, 4, 3),       # back gable
        (0, 2, 5, 3),    # left slope
        (1, 4, 5, 2),    # right slope
        (0, 3, 4, 1),    # bottom
    ]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()

    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.location = location
    obj.rotation_euler = (0.0, 0.0, rotation_z)
    assign_material(obj, mat)
    set_stylized_flat(obj)
    return obj


def add_socket(name: str, location: tuple[float, float, float]) -> bpy.types.Object:
    empty = bpy.data.objects.new(name, None)
    empty.empty_display_type = "PLAIN_AXES"
    empty.empty_display_size = 0.25
    empty.location = location
    bpy.context.collection.objects.link(empty)
    return empty


def parent_rigid_parts_to_bones(source, rig):
    """Represent each single-joint solid as an ordinary mesh child of its moving joint.

    Three.js Object3D.clone(true) can then copy instances independently. A SkinnedMesh
    clone keeps references to the prototype's bones. Keep the original mesh coordinates
    and compensate the bone parent at rest so Blender and glTF agree on the bind pose.
    """
    group_for_vertex = []
    for vertex in source.data.vertices:
        groups = [g for g in vertex.groups if g.weight > 0]
        if len(groups) != 1 or abs(groups[0].weight - 1.0) > 1e-6:
            raise ValueError(f"{source.name}: vertex {vertex.index} requires a single rigid joint")
        group_for_vertex.append(source.vertex_groups[groups[0].group].name)
    for poly in source.data.polygons:
        if len({group_for_vertex[i] for i in poly.vertices}) != 1:
            raise ValueError(f"{source.name}: face {poly.index} spans multiple rigid joints")

    rest_mode = rig.data.pose_position
    rig.data.pose_position = 'REST'
    bpy.context.view_layer.update()
    rest_world = source.matrix_world.copy()
    for name in sorted(set(group_for_vertex)):
        if name not in rig.data.bones:
            raise ValueError(f"{source.name}: missing bone {name}")
        mesh = source.data.copy()
        bm = bmesh.new()
        bm.from_mesh(mesh)
        other = [v for v in bm.verts if group_for_vertex[v.index] != name]
        bmesh.ops.delete(bm, geom=other, context='VERTS')
        bm.to_mesh(mesh)
        bm.free()
        piece = bpy.data.objects.new(f"{source.name}_{name}", mesh)
        bpy.context.collection.objects.link(piece)
        piece.parent = rig
        piece.parent_type = 'BONE'
        piece.parent_bone = name
        bpy.context.view_layer.update()
        piece.matrix_world = rest_world
    rig.data.pose_position = rest_mode
    bpy.data.objects.remove(source, do_unlink=True)
    bpy.context.view_layer.update()


def export_glb(filepath: str, *, rigid_parts: bool = False, **export_options) -> None:
    """Export prepared geometry without disturbing local pivots, skins or keyed transforms."""
    os.makedirs(os.path.dirname(os.path.abspath(filepath)), exist_ok=True)
    asset_id = Path(filepath).stem
    if asset_id in ('house_west_europe_feudal', 'barracks_west_europe_feudal', 'castle_west_europe_castle'):
        from surface_detail import apply_surface_detail
        apply_surface_detail([obj for obj in bpy.context.scene.objects if obj.type == 'MESH'], asset_id)
    if rigid_parts:
        for obj in list(bpy.context.scene.objects):
            if obj.type == 'MESH':
                rig = obj.find_armature()
                if rig is not None:
                    parent_rigid_parts_to_bones(obj, rig)
    settings = dict(export_format="GLB", export_yup=True, export_apply=True,
                    export_materials="EXPORT", export_normals=True,
                    export_image_format="WEBP", export_image_quality=85,
                    export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=6,
                    export_draco_position_quantization=14, export_draco_normal_quantization=10,
                    export_draco_texcoord_quantization=12, export_draco_color_quantization=10,
                    export_draco_generic_quantization=12)
    settings.update(export_options)
    path = Path(filepath).resolve()
    _pending_skin_exports.discard(path)
    # Grounding and animation editors consume raw POSITION/JOINTS after export. Defer packing
    # default skinned batch exports until those edits finish. Explicit codec options take effect immediately.
    deferred = (bpy.app.background and settings.get('export_skins', True)
                and not any(k.startswith('export_draco_') for k in export_options)
                and any(o.type == 'ARMATURE' for o in bpy.context.scene.objects))
    if deferred:
        settings['export_draco_mesh_compression_enable'] = False
    bpy.ops.export_scene.gltf(filepath=filepath, **settings)
    if deferred:
        _pending_skin_exports.add(path)
    print(f"[blender-gen] Exported: {filepath}")


def normalize_and_export_glb(
    filepath: str,
    center_xy: bool = True,
    ground_z_zero: bool = True,
) -> None:
    """
    Ground all mesh geometry so bottom-center rests at (0, 0, 0),
    apply transforms, and export glTF 2.0 (.glb) with Y-up convention.
    """
    os.makedirs(os.path.dirname(filepath), exist_ok=True)
    bpy.context.view_layer.update()

    mesh_objs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    if not mesh_objs:
        raise RuntimeError(f"No mesh objects in scene to export to {filepath}")

    min_x = min_y = min_z = float("inf")
    max_x = max_y = max_z = float("-inf")
    for obj in mesh_objs:
        for corner in obj.bound_box:
            wc = obj.matrix_world @ Vector(corner)
            min_x = min(min_x, wc.x)
            min_y = min(min_y, wc.y)
            min_z = min(min_z, wc.z)
            max_x = max(max_x, wc.x)
            max_y = max(max_y, wc.y)
            max_z = max(max_z, wc.z)

    shift_x = -(min_x + max_x) * 0.5 if center_xy else 0.0
    shift_y = -(min_y + max_y) * 0.5 if center_xy else 0.0
    shift_z = -min_z if ground_z_zero else 0.0

    for obj in bpy.context.scene.objects:
        if obj.parent is None:
            obj.location.x += shift_x
            obj.location.y += shift_y
            obj.location.z += shift_z

    bpy.context.view_layer.update()

    # Apply transforms cleanly via bmesh / matrix bake for meshes so glTF bounds are exact
    for obj in mesh_objs:
        mat_world = obj.matrix_world.copy()
        obj.data.transform(mat_world)
        obj.matrix_world = Matrix.Identity(4)

    export_glb(filepath)
