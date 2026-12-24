"""Pose the full visible high mesh with the shipped FK, no motion retargeting.
Blender -b <master> -t 3 -P hussar_proof.py -- <proof folder>
"""

import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix
from mathutils import Vector as V

sys.dont_write_bytecode = True
here = Path(__file__).resolve().parent
sys.path[:0] = [str(here), str(here.parent / "form-oath"), str(here.parent / "form-guard")]
import hussar_motion
from hussar_stations import GRIP


def evaluate(sc):
    objs = []
    names = []
    p = []
    n = []
    graph = bpy.context.evaluated_depsgraph_get()
    for ob in list(sc.objects):
        if ob.type != "MESH" or ob.hide_render:
            continue
        ev = ob.evaluated_get(graph)
        data = bpy.data.meshes.new_from_object(ev)
        data.transform(ev.matrix_world)
        count = len(data.vertices)
        pts = np.empty((count, 3), "f")
        nn = np.empty_like(pts)
        data.vertices.foreach_get("co", pts.ravel())
        data.vertices.foreach_get("normal", nn.ravel())
        p.append(pts)
        n.append(nn)
        names.append(np.full(count, ob.name))
        objs.append((ob, data))
    for ob, data in objs:
        ob.parent = None
        ob.modifiers.clear()
        ob.matrix_world = Matrix.Identity(4)
        ob.data = data
    return objs, np.concatenate(p), np.concatenate(n), np.concatenate(names)


def render(out):
    sc = bpy.context.scene
    sc.cycles.device = "CPU"
    sc.cycles.samples = 2
    sc.cycles.max_bounces = 3
    sc.cycles.use_denoising = True
    sc.render.use_persistent_data = True
    sc.render.image_settings.color_mode = "RGB"
    sc.render.film_transparent = False
    sc.render.resolution_x = 920
    sc.render.resolution_y = 720
    objs, p, n, g = evaluate(sc)
    cam = sc.camera

    def proof(frame, angle, focus, scale, label):
        cam.location = V(focus) + V(angle)
        cam.rotation_euler = (-V(angle)).to_track_quat("-Z", "Y").to_euler()
        cam.data.ortho_scale = scale
        sc.render.filepath = str(out / f"Final{label}{frame}.png")
        bpy.ops.render.render(write_still=True)

    for frame in [29, 25, 13, 38]:
        xyz, _ = hussar_motion.pose(p, n, g, "Hussar", "attack", frame / 45)
        j = 0
        for _, data in objs:
            k = j + len(data.vertices)
            data.vertices.foreach_set("co", xyz[j:k].ravel())
            data.update()
            j = k
        bpy.context.view_layer.update()
        hand = xyz[np.argmin(np.sum((p - GRIP) ** 2, axis=1))]
        focus = {13: 2.52, 25: 2.06, 29: 1.69, 38: 1.86}[frame]
        proof(frame, (-4, 0, 0), (0.0, -0.793, focus), 3.27, "Side")
        proof(frame, (0, -4, 0.24), (0, -0.756, focus), 2.92, "Ahead")
        proof(frame, (-2.3, -4, 0.91), (0, -0.73, focus), 2.884, "Near")
        if frame in (25, 29):
            proof(frame, (-3.5, -1.0, 1.85), (0, -0.729, 1.772), 1.659, "Leather")
        if frame == 25:
            proof(frame, (4, 0.3, 1.3), (0, -0.577, 1.945), 1.695, "Rein")
            proof(frame, (-4, -0.57, 0.8), hand, 0.792, "Fist")


if __name__ == "__main__":
    render(Path(sys.argv[-1]).resolve())
