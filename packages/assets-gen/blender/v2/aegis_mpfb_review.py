"""Review the four fitted variants in the same frames at a common scale."""
from pathlib import Path
from tempfile import TemporaryDirectory
import sys
import bpy

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from aegis_folk import ID, STAGE
from aegis_mpfb import CAST, WORK
from artisan_people_review import LandVat, axes, inspect, render, studio


def review(before=None):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    w, h = 345, 450
    rows = [('idle', 0, (-.46, -1.7, .26)), ('walk', 4, (-1.36, -.6, .35)),
            ('gather', 27, (-1.4, -.65, .28))]
    with TemporaryDirectory(dir=WORK) as scratch:
        samples = []
        sources = [(ID, STAGE)] + [('v2_villager_'+spec[0], WORK/key/'desktop')
                                   for key, spec in CAST.items()]
        if before:
            sources = [(name, path) for name, current in sources[1:]
                       for path in (before/current.parent.name, current)]
            w,h = 260,405
            rows = [('idle',0,(-.13,-1.7,.065)),('walk',4,(-1.6,-.55,.19))]
        for name, source in sources:
            folder, meta, model, _, parts = studio.ship_meshes(name, source, Path(scratch))
            vat = LandVat(folder, meta, model)
            paints = next(iter(inspect.seat_palettes(parts).values()))
            samples.append((parts, paints, vat))
        for j, (clip, frame, direction) in enumerate(rows):
            view = axes(direction)
            poses = [vat.pose(clip, frame) for _, _, vat in samples]
            framing = studio.measured_frame(poses, view, w-6, h-6)
            for i, ((parts, paints, _), pose) in enumerate(zip(samples, poses, strict=True)):
                xy = ((i+.5)*w, (j+.5)*h)
                studio.add_pose(scene, parts, pose, paints, view, framing, xy, h*len(rows))
        render(scene, WORK/('paired.png' if before else 'cast.png'), len(samples)*w, h*len(rows))


if __name__ == '__main__':
    review(Path(sys.argv[sys.argv.index('--')+1]).resolve() if '--' in sys.argv else None)
