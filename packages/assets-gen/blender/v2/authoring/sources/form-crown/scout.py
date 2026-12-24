"""Scout on the fitted Oath riding block, not a reduced heavy cavalry costume.

Run from the repository root. Use Blender -b -t 4 --factory-startup
--python-exit-code 1 -P for the Blender steps and the pinned Python environment
in ../form-oath/issue.ps1 for the other geometry steps.

1. scout_design.py writes the design SVG in F:/Atelier/Crown.
2. Blender scout.py -- <stage> saves the master and extracts its visible surfaces.
3. scout_stage.py <stage> cuts the cage, four ranks and PBR atlas.
4. Blender scout_issue.py -- <stage> writes the self-contained candidate under
   <stage>/issued, with desktop/, desktop/vat/ and sources/form-guard/reference/.
5. scout_contacts.py <stage> <report.json> checks the actual 16-bit takes.
6. Blender scout_clearance.py -- <stage> checks the entire cut against mount, glove and cuff.
7. Blender scout_proof.py -- <plate dir> 1440 12 28 -58 h-33 122 p-49 r-36 l44
   renders the saved master, including both hand contacts.
"""

import os
import sys
from math import cos, pi, sin
from pathlib import Path

import bpy
from mathutils import Vector as V

here = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(here)] + [str(here.parent / ("form-" + p)) for p in ("oath", "guard", "study")]
import destrier
import scout_rider
from forge import view
from mathutils import Matrix
from regalia import Forge, X, angles, cloth, dyes, insignia, paint, seq
from scout_stations import GRIP, HEAD, PALM, SOURCE_GRIP

DEST = Path(os.environ.get("EMPIRE_ATELIER", "F:/Atelier")) / "Crown"


def blanket():
    blue, ivory, braid, hide = cloth()
    _steel, _gold, dark, bright = dyes()
    for s in [-1, 1]:
        f = Forge()

        # The shallow chevron leaves the stifle and barrel visible.
        def panel(t, v, d=0, s=s):
            y = -0.27 + t * (0.98 + 0.155 * (1 - abs(2 * v - 1)) - 0.13 * v)
            a = v * (2.09 + 0.127 * sin(t * 5))
            p = destrier.barrel(y, a)
            p.x += (0.027 + d + 0.026 * v + 0.008 * sin(22 * t + 4 * v) * v) * sin(min(a, pi / 2))
            p.z += (0.049 + d) * cos(a) + v**3 * (0.025 * sin(11 * t) - 0.042)
            p.x *= s
            return p

        rows = [[panel(t, v) for t in seq(96)] for v in seq(48)]
        f.panel(rows, blue, False, s > 0)
        for t in [0, 1]:
            f.pipe([panel(t, v) for v in seq(48)], 0.008, braid)
        f.pipe(rows[-1], 0.008, braid)
        f.pipe([panel(t, 0.966, 0.003) for t in seq(96)], 0.003, braid)
        f.pipe([panel(0.976, v, 0.004) for v in seq(48)], 0.004, braid)
        f.finish("Barding • chevron saddlecloth", 0.005)
        f = Forge()

        def mark(x, z):
            v = 0.65 - z
            return panel(
                (0.528 + x + 0.27) / (0.98 + 0.155 * (1 - abs(2 * v - 1)) - 0.13 * v), v, 0.008
            )

        insignia(f, mark, 0.165, ivory)
        f.finish("Barding • ivory spurs")
    f = Forge()
    wool = paint("Ochre duffel", (0.37, 0.171, 0.055), 0.03, 0.77, 557)
    p = V((0, 0.51, 1.655))

    def roll(t, a, d=0):
        r = (
            0.113
            + d
            + 0.005 * sin(9 * a + t)
            + 0.003 * sin(3 * a - 2 * t)
            - 0.012 * sum(1 / (1 + ((t - k) / 0.077) ** 4) for k in [-0.56, 0.56])
        )
        return p + V((t * 0.344, 0.031 * t * t + r * cos(a), -0.082 * t * t + r * sin(a)))

    f.panel([[roll(t, a) for a in angles(54)] for t in seq(80, -1, 1)], wool)
    for s in [-1, 1]:
        end = roll(s, 0, -0.113)
        end.y = p.y + 0.031
        end.z = p.z - 0.082
        f.panel(
            [
                [end.lerp(roll(s, a), q) + X * (0.006 * s * (1 - q)) for a in angles(54)]
                for q in seq(14)
            ],
            wool,
            True,
            s > 0,
        )
        f.pipe([end.lerp(roll(s, q * 6 * pi), q) + X * (0.007 * s) for q in seq(96)], 0.005, hide)
        f.panel(
            [[roll(t * s, a, 0.004) for a in angles(54)] for t in seq(12, 0.51, 0.61)],
            dark,
            True,
            s < 0,
        )
        for t in [0.51, 0.61]:
            f.pipe([roll(s * t, a, 0.005) for a in angles(54)], 0.002, braid, True)
        for a in [0, 0.19]:
            f.pipe([roll(s * t, a, 0.008) for t in seq(8, 0.493, 0.627)], 0.0035, bright)
    f.finish("Saddle • bivouac roll")


def rebuild():
    bpy.ops.wm.open_mainfile(filepath=str(DEST.parent / "Oath" / "Knight.blend"))
    bpy.context.preferences.filepaths.save_version = 0
    sc = bpy.context.scene
    sc.name = "Aegis • Scout"
    b = bpy.data.objects["M.Body"]
    group = b.vertex_groups[b.modifiers["Tailoring · lining"].vertex_group]
    group.remove([v.index for v in b.data.vertices if v.co.z > 1.47 and abs(v.co.x) < 0.14])
    b.data.materials[-1] = dyes()[2]
    for name in ("Iris", "Brow", "Chestnut | cap"):
        obj = bpy.data.objects[name]
        obj.hide_render = False
        obj.hide_set(False)
    bpy.context.view_layer.update()
    graph = bpy.context.evaluated_depsgraph_get()
    # Keep the parented sources as a hidden fitting layer. Recut in world
    # space so grip, iris and brow all use the original evaluated surface.
    for o in list(sc.objects):
        if (
            o.type != "MESH"
            or o.hide_render
            or o.name.startswith(("Destrier", "Saddle", "Breast", "Bridle", "Stirrups", "Lower"))
        ):
            continue
        name = o.name
        if name.startswith(("Chest", "Brow", "Iris", "M.Body")):
            data = bpy.data.meshes.new_from_object(o.evaluated_get(graph))
            data.transform(o.matrix_world)
            o.name = "Pattern " + name
            for v in data.vertices:
                p = v.co
                if name.startswith("Chest | "):
                    k = (p.z - 1.795) / 0.358
                    p.y -= 0.047 * k
                    p.z += 0.055 * k
                elif name == "M.Body" and p.x < -0.34 and p.z < 2.155:
                    v.co = V(GRIP) + Matrix(PALM.tolist()) @ (p - V(SOURCE_GRIP))
                elif p.z > 2.155:
                    v.co = V(HEAD) + (p - V((0, 0, 2.26))) * 0.922
            if name.startswith(("Brow", "Iris", "Chestnut")):
                name = "Armet • " + name
            sc.collection.objects.link(bpy.data.objects.new(name, data))
        o.hide_render = True
        o.hide_set(True)
    scout_rider.hat()
    scout_rider.neckwear()
    scout_rider.suit()
    scout_rider.hanger()
    blanket()
    view(sc, (0, -0.1, 1.45), -68, 6, 3.33, 1540, 1540)
    sc.render.image_settings.color_mode = "RGBA"
    sc.cycles.samples = 32
    sc["pattern"] = (
        "Crown / Scout. Road kit fitted over the Oath saddle. Active meshes are posed atelier surfaces; do not export the hidden fitting layer."
    )
    bpy.ops.wm.save_as_mainfile(filepath=str(DEST / "Scout.blend"), compress=True)


if __name__ == "__main__":
    rebuild()
    if "--" in sys.argv:
        from extract import extract

        extract(DEST, Path(sys.argv[-1]), "Scout")
