"""Grand Master's proportions in the shared seat. Adjust only each station."""

import numpy as np

RISE = 0.078
CROWN = 0.127


def fit(scene):
    import bpy
    from mathutils import Matrix
    from mathutils import Vector as V

    rig = bpy.data.objects["M.Rig"]
    # Raising the third spine moves both complete hand chains with their
    # weighted gloves. Moving just the body mesh would stretch all fingers.
    spine = rig.pose.bones["spine_03"]
    spine.matrix = Matrix.Translation((0, 0, RISE)) @ spine.matrix
    bpy.context.view_layer.update()

    def move(ob, delta):
        mat = ob.matrix_world.copy()
        mat.translation += V(delta)
        ob.matrix_world = mat

    for ob in list(scene.objects):
        if ob.type != "MESH" or ob.hide_render:
            continue
        name = ob.name
        if name.startswith("Lance • Comet"):
            move(ob, (0, 0, RISE))
            continue
        if not name.startswith(("Barding", "Chest", "Bridle", "Armet", "Lance")):
            continue
        mesh = ob.data
        p = np.empty((len(mesh.vertices), 3), dtype="f")
        mesh.vertices.foreach_get("co", p.ravel())
        x, y, z = p.T
        if name.startswith("Barding"):
            # Cut to a short saddle cloth. Expose the knee and stifle and
            # draw the hip in, preserving the girth and wither stations.
            hem = np.clip((1.36 - z) / 0.72, 0.0, 1.0)
            z += hem * (0.145 + 0.078 * np.sin(4.8 * y + 0.52) ** 2)
            x *= 1 - 0.06 * hem
        elif name.startswith("Chest"):
            if "Vesper" in name:
                # The tail now passes just above the cantle, less like a stiff fan.
                z += RISE - 0.073 * np.clip((y - 0.39) / 0.78, 0, 1)
                x *= 1 - 0.114 * np.clip((y - 0.131) / 0.81, 0, 1)
            else:
                z += RISE * np.clip((z - 1.773) / 0.366, 0, 1)
                x *= 0.976
        elif name.startswith("Armet"):
            if "Matins" in name:
                z += RISE
            else:
                z[:] = 2.363 + CROWN + 0.819 * (z - 2.363)
                x *= 0.815
                y[:] = -0.021 + (y + 0.021) * 0.817
        elif name.startswith("Lance"):
            axis = np.array([0.037, 0.091, 1.0])
            axis /= np.linalg.norm(axis)
            pin = np.array([-0.5027, -0.3174, 2.0119]) + axis * 1.492
            p[:] = pin + 0.815 * (p - pin)
            z += RISE
        elif name.startswith("Bridle"):
            t = np.clip((y + 1.281) / 0.77, 0, 1)
            z += RISE * t * t * (3 - 2 * t)
        mesh.vertices.foreach_set("co", p.ravel())
        mesh.update()
    bpy.context.view_layer.update()
