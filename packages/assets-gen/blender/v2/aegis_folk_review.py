"""Compare exported villagers on the same scale and the same clip time.

blender -b --factory-startup -t 4 --python-exit-code 1 -P .../aegis_folk_review.py
Optional: -- path/to/previous, containing the GLB and its vat/ directory.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import sys

import bpy

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from aegis_folk import ID, ROOT, STAGE, OUT
from artisan_people_review import LandVat, axes, inspect, render, studio


def review(previous):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    width, height = 330, 424
    # Front, elbow during the run, rear hem in a stride, load and recovery.
    views = [
        ("idle", 0, (-.57, -1.6, .38)),
        ("run", 4, (-1.1, -.5, .31)),
        ("walk", 6, (.64, 1.32, .5)),
        ("gather", 17, (-1.4, -.65, .28)),
        ("gather", 27, (-1.4, -.65, .28)),
    ]
    with TemporaryDirectory(dir=ROOT) as scratch:
        samples = []
        for source in (previous, STAGE):
            folder, meta, model, _, parts = studio.ship_meshes(ID, source, Path(scratch))
            vat = LandVat(folder, meta, model)
            paints = next(iter(inspect.seat_palettes(parts).values()))
            samples.append((parts, paints, vat))
        for col, (clip, frame, direction) in enumerate(views):
            view = axes(direction)
            poses = [vat.pose(clip, frame) for _, _, vat in samples]
            framing = studio.measured_frame(poses, view, width-6, height-6)
            for i, ((parts, paints, _), pose) in enumerate(zip(samples, poses, strict=True)):
                xy = ((col+.5)*width, (i+.5)*height)
                studio.add_pose(scene, parts, pose, paints, view, framing, xy, height*2)
        render(scene, ROOT/'comparison.png', len(views)*width, height*2)


if __name__ == '__main__':
    review(Path(sys.argv[sys.argv.index('--')+1]).resolve() if '--' in sys.argv else OUT)
