"""Preserve continuous skins when reducing imported, UV-split glTF bodies."""

import bmesh


def weld_skin(mesh):
    # The glTF importer keeps copies with different split normals even
    # with merge_vertices. A collapse on one bank tears a hole through
    # the hide. Join points before weighting, preserving UVs on face loops.
    skin = bmesh.new()
    try:
        skin.from_mesh(mesh)
        bmesh.ops.remove_doubles(skin, verts=list(skin.verts), dist=1e-6)
        closed = all(edge.is_manifold for edge in skin.edges)
        for edge in skin.edges:
            edge.smooth = edge.is_manifold
        if closed:
            bmesh.ops.recalc_face_normals(skin, faces=list(skin.faces))
        else:
            # Ox and camel tails have separate, thin switches. Don't fill
            # or turn those open strands into solid caps.
            skin.normal_update()
        skin.to_mesh(mesh)
    finally:
        skin.free()
    custom = mesh.attributes.get("custom_normal")
    if custom is not None:
        mesh.attributes.remove(custom)
    mesh.update()


def settle_skin(mesh):
    """Round the shoulders of collapsed edges; keep open fibres and soles."""
    skin = bmesh.new()
    try:
        skin.from_mesh(mesh)
        free = [v for v in skin.verts if v.is_manifold and v.co.z > .052]
        bmesh.ops.smooth_vert(skin, verts=free, factor=.16,
                              use_axis_x=True, use_axis_y=True, use_axis_z=True)
        skin.normal_update()
        # A collapse can leave a pinched, doubled-back triangle at the
        # base of a tail. Fair only those corners, not the whole animal.
        pinched = {v for edge in skin.edges if edge.is_manifold
                   and edge.link_faces[0].normal.dot(edge.link_faces[1].normal) < -.86
                   for v in edge.verts}
        if pinched:
            bmesh.ops.smooth_vert(skin, verts=[v for v in free if v in pinched], factor=.56,
                                  use_axis_x=True, use_axis_y=True, use_axis_z=True)
            skin.normal_update()
        # Ear hems and the underside of a deer's tail turn almost 180°.
        # Opposite normals must not cancel as those creases flex. Split
        # shading there, while keeping the actual edge and weights shared.
        for edge in skin.edges:
            if edge.is_manifold:
                a, b = edge.link_faces
                edge.smooth = a.normal.dot(b.normal) > -.62
        skin.to_mesh(mesh)
    finally:
        skin.free()
    mesh.update()
