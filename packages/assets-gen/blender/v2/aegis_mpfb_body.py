"""Sample evaluated MPFB 2.0.18 bodies from the isolated Blender user_default extension.
Only surface coordinates and skeletal landmarks leave this Blender process.

Source: makehumancommunity/mpfb2 @ 232321450cb8f1090efb30dd70465c6749dc94d6.
Put its src/mpfb under BLENDER_USER_EXTENSIONS/user_default/mpfb. Here the
extension root is tmp/saint/mpfb/profile/extensions, not the artist's profile.
Run before aegis_rider.py in a separate Blender process (-b --factory-startup
--offline-mode -t 4 --python-exit-code 1 -P FILE) with the same scratch root.
"""
from pathlib import Path
import sys

import addon_utils
import bpy
import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from aegis_patterns import STAGE
WORK = STAGE / 'mpfb'
PROFILES = {
    # Age, muscle, weight, proportions, height are MPFB sliders, not physical units.
    'reference': ((.5, .53, .50, .50, .50), {}),
    'reed': ((.38, .43, .26, .75, .71),
             {'chin/chin-width-decr': .45, 'torso/measure-waist-circ-decr': .30}),
    'oak': ((.61, .95, .88, .35, .49),
            {'chin/chin-width-incr': .65, 'neck/neck-scale-horiz-incr': .28,
             'torso/measure-shoulder-dist-incr': .42, 'nose/nose-volume-incr': .45}),
    'ash': ((.96, .27, .28, .38, .39),
            {'chin/chin-prominent-incr': .38, 'nose/nose-hump-incr': .48,
             'nose/nose-volume-incr': .6, 'torso/measure-shoulder-dist-decr': .25}),
}


def sample():
    WORK.mkdir(parents=True, exist_ok=True)
    addon_utils.enable('bl_ext.user_default.mpfb', default_set=True, persistent=False)
    from bl_ext.user_default.mpfb.services.humanservice import HumanService
    from bl_ext.user_default.mpfb.services.targetservice import TargetService
    from bl_ext.user_default.mpfb.services.locationservice import LocationService
    targets = Path(LocationService.get_mpfb_data('targets'))
    samples = {}
    for key, (sliders, edits) in PROFILES.items():
        info = TargetService.get_default_macro_info_dict()
        info.update(zip(('age','muscle','weight','proportions','height'), sliders, strict=True))
        info.update(gender=1., race=dict(caucasian=.86, african=.06, asian=.08))
        obj = HumanService.create_human(mask_helpers=False, macro_detail_dict=info)
        obj.name = key
        for path, weight in edits.items():
            file = targets / (path + '.target.gz')
            assert file.exists(), file
            TargetService.load_target(obj, str(file), weight=weight)
        bpy.context.view_layer.update()
        mesh = obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
        points = np.empty((len(mesh.vertices),3), dtype=np.float32)
        mesh.vertices.foreach_get("co", points.ravel())
        xyz = points[:,[0,2,1]] * [1.,1.,-1.]
        if not samples:
            groups = {g.index:g.name for g in obj.vertex_groups}
            for name in ('body','joint-head','joint-neck','joint-jaw','joint-l-eye',
                         'joint-pelvis','joint-l-shoulder','joint-l-elbow','joint-l-hand',
                         'joint-l-upper-leg','joint-l-knee','joint-l-ankle'):
                ids = np.array([v.index for v in obj.data.vertices if any(
                    groups[g.group]==name for g in v.groups)], dtype=int)
                assert len(ids), name
                samples[name] = ids
        xyz[:,1] -= xyz[samples['body'],1].min()
        samples[key] = xyz
        print('body:',key,len(xyz),xyz[samples['body']].max(0).round(4))
        print('joints:',[(n,xyz[v].mean(0).round(3).tolist()) for n,v in samples.items()
                         if n.startswith('joint-')])
    np.savez_compressed(WORK/'bodies.npz', **samples)


if __name__ == '__main__':
    sample()
