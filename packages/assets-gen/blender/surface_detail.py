"""Local surface finishing for the three Western architectural pilot models."""

import bpy
import numpy as np

from pbr_craft import GUTTER, UV_NAME, noise


# finish_pbr assigns these original swatch cells in sorted profile order.
_ORIGINAL_CELLS = {
    'house_west_europe_feudal': ('armour', 'bronze', 'masonry', 'plaster', 'shingle', 'stone', 'wood'),
    'barracks_west_europe_feudal': ('armour', 'bronze', 'cloth', 'earth', 'masonry', 'rope',
                                     'shingle', 'steel', 'stone', 'thatch', 'wood'),
    'castle_west_europe_castle': ('cast_iron', 'gilt_bronze', 'masonry', 'shingle', 'stone', 'wood'),
}
_RELIEF_UV = 'Surface relief'
_TILE = 1024


def _class_tile(kind):
    """A periodic height field and its finish. All noise lattices wrap on both axes."""
    i = (np.arange(_TILE, dtype=np.float32) + .5) / _TILE
    x, y = np.meshgrid(i, i)
    rng = np.random.default_rng(9023)
    tau = 2 * np.pi

    def grain(u, v):
        return noise(x, y, u, v, rng).astype(np.float32)

    broad, fine = grain(8, 8), grain(88, 76)
    if kind == 'stone':
        # Offset courses have eased mortar lips and little tool marks on the face.
        wy = (y + .007 * broad + .0012 * fine) * 4
        wx = (x + .006 * broad) * 3 + .5 * np.floor(wy)
        gap = np.minimum(np.abs(wx - np.rint(wx)) / 3, np.abs(wy - np.rint(wy)) / 4)
        recess = np.exp(-np.square(gap / .010))
        tool = np.sin(tau * (29*x + 11*y + .36*broad)) * np.maximum(0, broad + .16)
        height = .26*broad + .094*fine + .033*tool - .68*recess
        rough = .75 + .17*recess + .055*fine
    elif kind == 'wood':
        phase = y*18 + .76*broad + .20*np.sin(tau*(2*x+y)) + .13*grain(4, 26)
        vessel = np.exp(-np.square(np.sin(np.pi*phase) / .23))
        fibres = grain(8, 115)
        height = .18*broad + .23*np.cos(tau*phase) - .32*vessel + .14*fibres
        rough = .60 + .17*vessel + .08*fibres + .075*broad
    elif kind == 'tile':
        # Roof shingles already have modeled lips. Give each a riven slate face.
        lamina = np.sin(tau*(5*x + 2*y + .34*broad))
        split = np.exp(-np.square(lamina/.16)) * np.maximum(0, .38+broad)
        height = .22*broad + .095*fine - .24*split + .065*grain(13, 42)
        rough = .68 + .15*split + .085*broad + .035*fine
    elif kind == 'thatch':
        stalk = np.cos(tau*(45*y + 3*x + .82*broad))
        tie = np.exp(-np.square(np.sin(np.pi*(4*x+.10*broad)) / .10))
        height = .25*stalk + .093*grain(8, 100) + .20*tie
        rough = .81 - .066*stalk + .055*tie
    else:
        skim = np.sin(tau*(6*x + 5*y + .58*broad))
        height = .16*broad + .078*fine + .040*skim
        rough = .85 + .055*broad + .045*fine

    dx = 4.1*(np.roll(height, 1, axis=1) - np.roll(height, -1, axis=1))
    dy = 4.1*(np.roll(height, 1, axis=0) - np.roll(height, -1, axis=0))
    inv = .5 / np.sqrt(1 + dx*dx + dy*dy)
    normal = np.stack((.5 + dx*inv, .5 + dy*inv, .5 + inv), axis=2)
    return normal, np.clip(rough, .36, .99)


def _class_images(asset_id, kinds):
    prefix = asset_id + ' Surface '
    normal = np.ones((2*_TILE, 2*_TILE, 4), dtype=np.float32)
    orm = np.ones_like(normal)
    orm[..., 2] = 0
    for index, kind in enumerate(kinds):
        y, x = divmod(index, 2)
        region = np.s_[y*_TILE:(y+1)*_TILE, x*_TILE:(x+1)*_TILE]
        normal[region][..., :3], orm[region][..., 1] = _class_tile(kind)
    images = []
    for label, pixels in [('Normal', normal), ('Roughness', orm)]:
        image = bpy.data.images.new(prefix + label, width=2*_TILE, height=2*_TILE,
                                    alpha=False, is_data=True)
        image.colorspace_settings.name = 'Non-Color'
        image.pixels.foreach_set(pixels.ravel())
        image.pack()
        images.append(image)
    return images


def attach_class_materials(obj, mat, asset_id):
    """Add a class UV and bind two WebP-ready maps on the original single PBR slot."""
    if not mat.name.startswith('PBR '):
        return
    mesh = obj.data
    cells = _ORIGINAL_CELLS[asset_id]
    cols = int(np.ceil(np.sqrt(len(cells))))
    cell = 1024 // cols
    kinds = ('stone', 'wood', 'tile', 'thatch' if 'thatch' in cells else 'plaster')
    uv = mesh.uv_layers[UV_NAME]
    source = np.empty(len(mesh.loops)*2, dtype=np.float32)
    uv.data.foreach_get('uv', source)
    source = source.reshape(-1, 2)
    target = np.zeros_like(source)
    slot = mesh.materials.find(mat.name)
    for p in mesh.polygons:
        if p.material_index != slot:
            continue
        span = slice(p.loop_start, p.loop_start + p.loop_total)
        pixels = source[span] * 1024
        col, row = np.clip(np.floor(pixels.mean(axis=0)/cell).astype(int), 0, cols-1)
        kind = cells[min(len(cells)-1, row*cols+col)]
        unit = np.clip((pixels - (col*cell, row*cell) - GUTTER - .5) / (cell-2*GUTTER-1), 0, 1)
        if kind in ('masonry', 'stone', 'earth'):
            idx = 0
            if kind != 'masonry':
                unit = (.09, .08) + unit * (.12, .09)  # single stone, clear of the mortar cuts
        elif kind in ('wood', 'rope'):
            idx = 1
        elif kind == 'shingle':
            idx = 2
        elif kind in ('thatch', 'plaster'):
            idx = 3
        else:
            idx = 2
            unit = (.10, .52) + unit * .035  # forged fittings and cloth need a quiet patch
        # A small inset protects cross-material gutters under minification. Local
        # coordinates retain the authored UV tangent directions on beveled faces.
        target[span] = ((idx % 2, idx // 2) + (5.5 + unit*(_TILE-11))/_TILE) * .5
    relief = mesh.uv_layers.new(name=_RELIEF_UV, do_init=False)
    relief.data.foreach_set('uv', target.ravel())
    nodes, link = mat.node_tree.nodes, mat.node_tree.links.new
    coord = nodes.new('ShaderNodeUVMap')
    coord.uv_map = relief.name
    normal, rough = _class_images(asset_id, kinds)
    def sampler(image):
        node = nodes.new('ShaderNodeTexImage')
        node.image = image
        link(coord.outputs['UV'], node.inputs['Vector'])
        return node.outputs['Color']
    tangent = nodes.new('ShaderNodeNormalMap')
    tangent.uv_map = relief.name
    link(sampler(normal), tangent.inputs['Color'])
    bsdf = nodes['Principled BSDF']
    link(tangent.outputs['Normal'], bsdf.inputs['Normal'])
    channels = nodes.new('ShaderNodeSeparateColor')
    link(sampler(rough), channels.inputs[0])
    link(channels.outputs['Green'], bsdf.inputs['Roughness'])
    metallic = bsdf.inputs['Metallic']
    for previous in list(metallic.links):
        mat.node_tree.links.remove(previous)
    # Author a scalar zero as well: WebP chroma rounding cannot introduce metal.
    metallic.default_value = 0.0


def _weather_inputs(obj, mat, signal):
    """Measure signed folds and actual overhangs before changing any paint."""
    import bmesh
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree

    mesh = obj.data
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.normal_update()
    tree = BVHTree.FromBMesh(bm)
    folds = {edge: edge.calc_face_angle_signed(0.) if edge.is_manifold else 0.
             for edge in bm.edges}
    values = np.zeros((len(mesh.loops), 4), dtype=np.float32)
    values[:, (0, 3)] = 1
    world = obj.matrix_world
    normal_world = world.to_3x3().inverted().transposed()
    up = (world.to_3x3().inverted() @ Vector((0., 0., 1.))).normalized()
    # This bake signal is linear data. Green measures shelter underneath a real overhang.
    for face in bm.faces:
        if mesh.materials[face.material_index] != mat:
            continue
        polygon = mesh.polygons[face.index]
        center = face.calc_center_median()
        normal = (normal_world @ face.normal).normalized()
        vertical = max(0., 1. - abs(normal.z) * 1.7)
        shelter = 0.
        if vertical > .1:
            _, _, _, distance = tree.ray_cast(center + .012 * face.normal, up, .62)
            if distance is not None:
                shelter = (1. - distance / .68) * vertical
        width = face.calc_area() / max(.001, max(e.calc_length() for e in face.edges))
        rim = min(1., .028 / max(.001, width))
        for corner, loop_index in zip(face.loops, polygon.loop_indices, strict=True):
            near = (folds[corner.edge], folds[corner.link_loop_prev.edge])
            convex = min(1., max(0., *near) / 1.25) * rim
            cavity = min(1., max(0., -min(near)) / 1.25) * rim
            values[loop_index, :3] = ((1. + .08 * convex - .19 * cavity) / 1.08,
                                      shelter, max(0., normal.y) * vertical)
    bm.free()
    signal.data.foreach_set('color', values.ravel())
    return values


def _weather_pigment(obj, mat, values):
    mesh = obj.data
    pigment = mesh.color_attributes['Pigment']
    colors = np.empty((len(mesh.loops), 4), dtype=np.float32)
    pigment.data.foreach_get('color', colors.ravel())
    world = obj.matrix_world
    heights = np.array([(world @ vert.co).z for vert in mesh.vertices], dtype=np.float32)
    corners = np.empty(len(mesh.loops), dtype=np.int32)
    mesh.loops.foreach_get('vertex_index', corners)
    indices = np.fromiter((i for face in mesh.polygons if mesh.materials[face.material_index] == mat
                           for i in face.loop_indices), dtype=np.int32)
    height = np.clip((heights[corners[indices]] - heights.min()) / .6, 0., 1.)
    mud = 1. - height * height * (3. - 2. * height)
    shelter, north = values[indices, 1], values[indices, 2]
    moss = shelter * (.28 + .72 * north) + .19 * north * mud
    # A small direct-light glint complements glTF AO, which only affects indirect light.
    rim = np.maximum(0., values[indices, 0] * 1.08 - 1.)
    tint = (1. + rim[:, None] * .85
            - mud[:, None] * np.array((.032, .075, .115))
            - moss[:, None] * np.array((.048, .006, .044)))
    colors[indices, :3] = np.clip(colors[indices, :3] * tint, 0., 1.)
    pigment.data.foreach_set('color', colors.ravel())


def _bake_weather_image(obj, image, uv_name, signal_name):
    """Cycles evaluates the AO against the complete structure on the non-overlapping UV."""
    scene = bpy.context.scene
    mesh = obj.data
    render_engine, samples = scene.render.engine, scene.cycles.samples
    old_slots = list(mesh.materials)
    bake_mat = bpy.data.materials.new('Temporary surface bake')
    bake_mat.use_nodes = True
    nt = bake_mat.node_tree
    nodes, link = nt.nodes, nt.links.new
    nodes.clear()

    def math_node(operation, first, second):
        node = nodes.new('ShaderNodeMath')
        node.operation = operation
        for value, socket in zip((first, second), node.inputs):
            if isinstance(value, (int, float)):
                socket.default_value = value
            else:
                link(value, socket)
        return node.outputs[0]

    signal = nodes.new('ShaderNodeVertexColor')
    signal.layer_name = signal_name
    channels = nodes.new('ShaderNodeSeparateColor')
    link(signal.outputs['Color'], channels.inputs[0])
    occ = nodes.new('ShaderNodeAmbientOcclusion')
    occ.samples = 16
    occ.inputs['Distance'].default_value = .25
    ao = math_node('ADD', .79, math_node('MULTIPLY', .21, occ.outputs['AO']))
    relief = math_node('MULTIPLY', ao, channels.outputs['Red'])
    # Streaks extend down world Z and appear only under measured eaves.
    grain = nodes.new('ShaderNodeVectorMath')
    grain.operation = 'MULTIPLY'
    grain.inputs[1].default_value = (38., 38., 1.5)
    link(nodes.new('ShaderNodeNewGeometry').outputs['Position'], grain.inputs[0])
    noise = nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = 1.
    noise.inputs['Detail'].default_value = 1.5
    link(grain.outputs['Vector'], noise.inputs['Vector'])
    streak = math_node('MAXIMUM', 0., math_node('SUBTRACT', noise.outputs['Fac'], .48))
    wet = math_node('MULTIPLY', math_node('MULTIPLY', streak, .20), channels.outputs['Green'])
    strength = math_node('MULTIPLY', relief, math_node('SUBTRACT', 1., wet))
    emission = nodes.new('ShaderNodeEmission')
    link(strength, emission.inputs['Color'])
    link(emission.outputs[0], nodes.new('ShaderNodeOutputMaterial').inputs['Surface'])
    target = nodes.new('ShaderNodeTexImage')
    target.image = image
    nodes.active = target
    try:
        for i in range(len(old_slots)):
            mesh.materials[i] = bake_mat
        scene.render.engine = 'CYCLES'
        scene.cycles.samples = 3
        bpy.ops.object.bake(type='EMIT', uv_layer=uv_name, margin=2, margin_type='EXTEND',
                            use_clear=True, use_selected_to_active=False)
        # Empty chart space must also be neutral when distant texture mips average it in.
        pixels = np.empty((image.size[1], image.size[0], 4), dtype=np.float32)
        image.pixels.foreach_get(pixels.ravel())
        pixels[pixels[:, :, 0] < .48, :3] = 1. / 1.08
        image.pixels.foreach_set(pixels.ravel())
        image.pack()
    finally:
        for i, material in enumerate(old_slots):
            mesh.materials[i] = material
        scene.cycles.samples = samples
        scene.render.engine = render_engine
        bpy.data.materials.remove(bake_mat)


def bake_occlusion_and_weather(obj, mat, asset_id):
    mesh = obj.data
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    craft_uv = mesh.uv_layers.active.name
    unwrap_name = mesh.uv_layers.new(name='Surface bake', do_init=False).name
    mesh.uv_layers.active = mesh.uv_layers[unwrap_name]
    bpy.ops.object.mode_set(mode='EDIT')
    try:
        bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.uv.smart_project(angle_limit=1.05, island_margin=.0012, margin_method='ADD',
                                 scale_to_bounds=True)
    finally:
        bpy.ops.object.mode_set(mode='OBJECT')
    signal = mesh.color_attributes.new(name='Bake input', type='FLOAT_COLOR', domain='CORNER')
    values = _weather_inputs(obj, mat, signal)
    image = bpy.data.images.new(asset_id + ' AO and worn edges', 1024, 1024, alpha=False, is_data=True)
    try:
        _bake_weather_image(obj, image, unwrap_name, signal.name)
        _weather_pigment(obj, mat, values)
    finally:
        mesh.color_attributes.remove(signal)
        mesh.color_attributes.active_color = mesh.color_attributes['Pigment']
        mesh.uv_layers.active = mesh.uv_layers[craft_uv]
        mesh.uv_layers[craft_uv].active_render = True
    nt = mat.node_tree
    uv = nt.nodes.new('ShaderNodeUVMap')
    uv.uv_map = unwrap_name
    tex = nt.nodes.new('ShaderNodeTexImage')
    tex.image = image
    nt.links.new(uv.outputs['UV'], tex.inputs['Vector'])
    channels = nt.nodes.new('ShaderNodeSeparateColor')
    nt.links.new(tex.outputs['Color'], channels.inputs[0])
    ao_group = next(n for n in nt.nodes if n.type == 'GROUP' and 'Occlusion' in n.inputs)
    nt.links.new(channels.outputs['Red'], ao_group.inputs['Occlusion'])


def _finish_edges(obj, material_index, width):
    """Round substantial exposed arrises without softening mortar courses or heraldry."""
    import bmesh

    mesh = obj.data
    bm = bmesh.new()
    bm.from_mesh(mesh)
    protected = {v.index for face in bm.faces if face.material_index != material_index for v in face.verts}
    candidates = []
    for edge in bm.edges:
        if not edge.is_manifold or any(v.index in protected for v in edge.verts):
            continue
        a, b = edge.link_faces
        if a.material_index != material_index or b.material_index != material_index:
            continue
        length = edge.calc_length()
        # Exclude hairline joinery, already rounded mouldings, coplanar seams and inside folds.
        if length < 4 * width or not 0.52 < edge.calc_face_angle_signed(0.) < 2.42:
            continue
        span = min(a.calc_area(), b.calc_area()) / length
        if span >= 1.6 * width:
            candidates.append((length * min(span, .30), edge.index))
    bm.free()
    if not candidates:
        return
    before = sum(p.loop_total - 2 for p in mesh.polygons)
    candidates.sort(reverse=True)
    take = min(len(candidates), max(1, before // 55))
    weights = mesh.attributes.new('bevel_weight_edge', 'FLOAT', 'EDGE')
    values = np.zeros(len(mesh.edges), dtype=np.float32)
    modifier = obj.modifiers.new('Worn arrises', 'BEVEL')
    modifier.limit_method = 'WEIGHT'
    modifier.width = width
    modifier.segments = 1
    modifier.loop_slide = False
    modifier.harden_normals = True
    bpy.context.view_layer.objects.active = obj
    # Check the actual tessellation while the source and the old UV/pigment data are intact.
    while take:
        values.fill(0.)
        values[[index for _, index in candidates[:take]]] = 1.
        weights.data.foreach_set('value', values)
        mesh.update()
        bpy.context.view_layer.update()
        evaluated = obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
        count = sum(face.loop_total - 2 for face in evaluated.polygons)
        if count <= before * 1.30:
            bpy.ops.object.modifier_apply(modifier=modifier.name)
            print(f'[surface-detail] {obj.name}: bevel {take} edges ({width:.3f} tiles), {before} -> {count} tris')
            break
        take //= 2
    else:
        obj.modifiers.remove(modifier)
    mesh = obj.data
    if attr := mesh.attributes.get('bevel_weight_edge'):
        mesh.attributes.remove(attr)
    if any(face.loop_total > 4 for face in mesh.polygons):
        bm = bmesh.new()
        bm.from_mesh(mesh)
        bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
        bm.to_mesh(mesh)
        bm.free()
        mesh.update()


def apply_surface_detail(objects, asset_id):
    """Run once on the painted, static body. Animated trim retains its original mesh and skin."""
    for obj in objects:
        if obj.find_armature():
            continue
        for index, mat in enumerate(obj.data.materials):
            if mat and mat.name.startswith('PBR ') and any(p.material_index == index for p in obj.data.polygons):
                _finish_edges(obj, index, .034 if asset_id == 'castle_west_europe_castle' else .025)
                bake_occlusion_and_weather(obj, mat, asset_id)
                attach_class_materials(obj, mat, asset_id)
                break
