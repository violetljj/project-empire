"""Mount the authored Steppe bow skin on the existing left palm."""

from pathlib import Path

import bpy
from mathutils import Matrix

from mesh import UV_SURFACE


FITTED_BOW = Path(__file__).resolve().parents[1] / "authoring/sources/steppe-composite-bow/fitted.glb"


def fitted_bow(palm):
    before = set(bpy.context.scene.objects)
    bpy.ops.import_scene.gltf(filepath=str(FITTED_BOW))
    bow, = (obj for obj in bpy.context.scene.objects if obj not in before and obj.type == "MESH")
    # Bind-space zero is the grip center, with the nocks matching archery_kit.
    bow.data.transform(Matrix.Translation(palm) @ bow.matrix_world)
    bow.matrix_world = Matrix.Identity(4)
    bow.data.uv_layers[0].name = UV_SURFACE
    bow.vertex_groups.new(name="Hand.L").add(list(range(len(bow.data.vertices))), 1, "REPLACE")
    return bow
