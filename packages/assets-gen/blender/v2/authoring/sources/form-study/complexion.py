"""Warm, painted plane changes on the UV cage. Micrograin is shader-only."""

import bpy
import numpy as np


def paint(body, female):
    mesh = body.data
    v = np.array([p.co[:] for p in mesh.vertices])
    x, y, z = np.abs(v[:, 0]), v[:, 1], v[:, 2]
    base = (0.50, 0.254, 0.148) if female else (0.366, 0.173, 0.088)
    rgb = np.tile(base, (len(v), 1))

    def mix(w, c):
        a = np.clip(w, 0.0, 1.0)[:, None]
        rgb[:] = rgb * (1.0 - a) + np.array(c) * a

    def spot(x0, y0, z0, sx, sy, sz):
        return np.exp(-(((x - x0) / sx) ** 2 + ((y - y0) / sy) ** 2 + ((z - z0) / sz) ** 2))

    h = z.max()
    eye = (v[6785] + v[13370]) * 0.5
    lip = v[494]
    nose = v[297]
    face = spot(0, -0.14, eye[2], 0.11, 0.16, 0.24)
    mix(face * 0.11, (0.80, 0.418, 0.236))
    mix(spot(0.046, -0.12, eye[2] - 0.036, 0.035, 0.05, 0.027) * 0.40, (0.62, 0.187, 0.117))
    mix(spot(*nose, 0.026, 0.023, 0.018) * 0.42, (0.61, 0.185, 0.116))
    mix(spot(abs(eye[0]), eye[1], eye[2] + 0.004, 0.026, 0.023, 0.016) * 0.59, (0.15, 0.058, 0.033))
    mix(spot(abs(eye[0]), eye[1], eye[2] - 0.013, 0.026, 0.016, 0.009) * 0.28, (0.26, 0.11, 0.078))
    mix(spot(0.081, -0.014, eye[2] - 0.012, 0.019, 0.036, 0.047) * 0.50, (0.54, 0.166, 0.095))
    if not female:
        mix(spot(0.024, -0.130, lip[2] - 0.025, 0.052, 0.072, 0.041) * 0.63, (0.125, 0.073, 0.052))
        # Cool beard field and the shade cast below the cheek planes.
        mix(spot(0.050, -0.092, lip[2] - 0.008, 0.028, 0.056, 0.039) * 0.48, (0.10, 0.075, 0.058))
        mix(spot(0.008, -0.155, lip[2] + 0.011, 0.023, 0.018, 0.007) * 0.39, (0.107, 0.070, 0.050))
    mix(
        spot(0.047, -0.12, eye[2] - 0.052, 0.027, 0.046, 0.014) * (0.16 if female else 0.36),
        (0.154, 0.053, 0.031),
    )
    mix(spot(0.029, -0.128, eye[2] - 0.020, 0.031, 0.030, 0.009) * 0.26, (0.775, 0.368, 0.188))
    rim = spot(0, lip[1], lip[2], 0.027, 0.021, 0.010)
    mix(np.minimum(rim * 1.42, 1.0) * 0.88, (0.41, 0.079, 0.064) if female else (0.287, 0.088, 0.064))
    mix(spot(0, lip[1] + 0.004, lip[2] - 0.001, 0.023, 0.017, 0.002) * 0.72, (0.088, 0.023, 0.016))
    mix(spot(0, nose[1] + 0.009, nose[2] - 0.008, 0.014, 0.009, 0.004) * 0.66, (0.114, 0.032, 0.014))
    mix(spot(0.16, -0.053, h * 0.286, 0.095, 0.105, 0.064) * 0.29, (0.51, 0.145, 0.09))
    mix(spot(0.47, -0.29, h * 0.58, 0.135, 0.185, 0.119) * 0.25, (0.60, 0.21, 0.115))
    # A very light curvature glaze, strongest in concave creases.
    ids = np.array([e.vertices[:] for e in mesh.edges])
    a, b = ids.T
    avg = np.zeros_like(v)
    np.add.at(avg, a, v[b] - v[a])
    np.add.at(avg, b, v[a] - v[b])
    normal = np.array([p.normal[:] for p in mesh.vertices])
    d = np.einsum("ij,ij->i", normal, avg)
    rgb *= np.clip(1.0 - 12 * d, 0.56, 1.06)[:, None]
    col = mesh.color_attributes.new(name="Glaze", type="FLOAT_COLOR", domain="POINT")
    col.data.foreach_set("color", np.column_stack((rgb, np.ones(len(rgb)))).astype("f").ravel())
    mat = bpy.data.materials.new("Ochre | skin")
    mat.diffuse_color = (*base, 1)
    mat.use_nodes = True
    t = mat.node_tree
    bs = t.nodes.get("Principled BSDF")
    bs.inputs["Roughness"].default_value = 0.55
    bs.inputs["Specular IOR Level"].default_value = 0.29
    vertex = t.nodes.new("ShaderNodeVertexColor")
    vertex.layer_name = col.name
    vertex.location = (-500, 280)
    t.links.new(vertex.outputs["Color"], bs.inputs["Base Color"])
    noise = t.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 490
    noise.location = (-700, -120)
    bump = t.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.18
    bump.inputs["Distance"].default_value = 0.00032
    bump.location = (-390, -90)
    t.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    t.links.new(bump.outputs["Normal"], bs.inputs["Normal"])
    mesh.materials.append(mat)
