"""Inspect finished GLBs in Blender at 48 Hz, using skinned soles and authored grip landmarks.

blender -b -t 2 --python-exit-code 1 --python audit_unit_motion.py -- [--baseline HEAD] [--only ID,ID]
--baseline reports historical errors without applying the new contact tolerances.
"""
import argparse
import math
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bpy
import numpy as np
from mathutils import Vector
from gen_m9_organic_core import ARCHER_STRING_REST, BODY_SCALE, GRIPS
from gen_m9b_siege_and_units import SHOT_GRIP
from m9_hero_helpers import FOOT_GRIPS

ROOT = Path(__file__).resolve().parents[3]
UNITS = Path('packages/client/public/assets/models/units')
TARGETS = ('villager', 'spearman', 'archer', 'knight', 'hand_cannoneer', 'royal_longbowman',
           'repeater_crossbowman', 'cavalry_archer', 'nomad_horse_archer', 'steppe_mangudai',
           'monk', 'hussar_raider')


def contact_meshes(rig):
    """Use every weighted shin/hoof vertex. Also support the rigid bone-parented M9 assets."""
    mounted = 'Withers' in rig.data.bones
    supports = ({leg + side + '.lower' for leg in ('Front', 'Hind') for side in ('.L', '.R')}
                if mounted else {'Shin.R', 'Shin.L'})
    meshes = []
    for obj in bpy.context.scene.objects:
        if obj.type != 'MESH' or obj.parent != rig:
            continue
        if obj.parent_type == 'BONE':
            if obj.parent_bone not in supports:
                continue
            ids = slice(None)
        else:
            groups = {g.index for g in obj.vertex_groups if g.name in supports}
            if not groups:
                continue
            ids = np.array([v.index for v in obj.data.vertices if any(
                w.group in groups and w.weight > .5 for w in v.groups)], dtype=int)
            if not ids.size:
                continue
        meshes.append((obj, ids, np.empty((len(obj.data.vertices), 3), dtype=np.float32)))
    if not meshes:
        raise ValueError('No foot geometry found')
    return meshes


def lowest(meshes, depsgraph):
    floor = float('inf')
    for obj, indices, points in meshes:
        evaluated = obj.evaluated_get(depsgraph)
        evaluated.data.vertices.foreach_get('co', points.ravel())
        row = evaluated.matrix_world[2]
        floor = min(floor, float(np.min(points[indices] @ np.asarray(row[:3]) + row[3])))
    return floor


def landmarks(kind, rig):
    """Paired positions in bind-armature coordinates: hand, equip, rest location on each."""
    bones = rig.data.bones
    root = bones['Root'].head_local
    def pair(hand, prop, left, right=None):
        return (hand, prop, bones[hand].matrix_local.inverted() @ left,
                bones[prop].matrix_local.inverted() @ (right if right is not None else left))
    if kind == 'hand_cannoneer':
        return [pair('Fore.' + side, 'Weapon', root + BODY_SCALE * Vector(SHOT_GRIP[side])) for side in ('L','R')]
    if kind == 'repeater_crossbowman':
        # The primary hand carries the crossbow stock. Survey the support hand on that same stock.
        return [pair('Fore.L', 'Fore.R', root + Vector(FOOT_GRIPS[kind][1]))]
    if kind == 'archer':
        left = root + BODY_SCALE * Vector(GRIPS[kind]['L'])
        right = root + BODY_SCALE * Vector(GRIPS[kind]['R'])
        join = root + BODY_SCALE * Vector(ARCHER_STRING_REST)
        return [pair('Fore.L','BowGrip',left)] + [pair('Fore.R',tip,right,join)
                                                  for tip in ('LowerString','UpperString')]
    if kind == 'royal_longbowman':
        right = root + Vector((-.13,-.11,.49))
        return [pair('Fore.R','Nock',right,bones['Nock'].head_local)]
    if kind in ('cavalry_archer','nomad_horse_archer','steppe_mangudai'):
        if kind == 'cavalry_archer':
            seat = bones['Chest'].head_local - Vector((0,0,.035))
            right = seat + Vector((.035,-.103,.219))
        else:
            seat = bones['Chest'].head_local - Vector((0,.005,.025))
            right = seat + Vector((.033,-.094,.195))
        join = (bones['UpperString'].head_local + bones['LowerString'].head_local) / 2
        return [pair('Fore.R',tip,right,join) for tip in ('LowerString','UpperString')]
    return []


def sample(path, kind, strict):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.render.fps = 24
    bpy.ops.import_scene.gltf(filepath=str(path), bone_heuristic='BLENDER')
    rig = next(o for o in bpy.context.scene.objects if o.type == 'ARMATURE')
    ad = rig.animation_data
    clips = {t.name:(t.strips[0].action,t.strips[0].action_slot) for t in ad.nla_tracks}
    for track in ad.nla_tracks:
        track.mute = True
    feet = contact_meshes(rig)
    grips = landmarks(kind,rig)
    scene, bones = bpy.context.scene, rig.pose.bones
    graph = bpy.context.evaluated_depsgraph_get()
    failures = []
    samples = 0
    def check(ok, reason):
        if not ok:
            failures.append(f'{kind}/{name}: {reason}')
    for name in ('idle','walk','attack','gather','build'):
        if name not in clips:
            continue
        action, slot = clips[name]
        ad.action, ad.action_slot = action, slot
        first,last = action.frame_range
        times = np.linspace(first, last, int(np.ceil((last-first)*2)) + 1)
        samples += len(times)
        floor, distances = [], []
        matrices, last_rots, peak = None, None, 0.
        for t in times:
            scene.frame_set(math.floor(t), subframe=t % 1)
            floor.append(lowest(feet,graph))
            distances.append([(bones[a].matrix @ x - bones[b].matrix @ y).length for a,b,x,y in grips])
            basis = np.asarray([np.asarray(b.matrix) for b in bones])
            if not np.isfinite(basis).all():
                raise ValueError(f'{kind}/{name}: non-finite bone matrix at {t}')
            if matrices is None:
                matrices = basis
            rot = [b.matrix_basis.to_quaternion().normalized() for b in bones]
            if last_rots:
                peak = max(peak, max(math.degrees(2*math.acos(min(1.,abs(a.dot(b)))))
                                     for a,b in zip(rot,last_rots)))
            last_rots = rot
        ds = np.array(distances)*1000
        hand = ''
        if grips:
            # Bow off-hand is free before nocking and after release: record full trajectory separately.
            for i,(a,b,_,_) in enumerate(grips):
                gap = ds[:,i]
                if b in ('Nock','UpperString','LowerString'):
                    hand += f' {a}/{b}={np.min(gap):.2f}..{np.max(gap):.2f}mm'
                    if name == 'attack':
                        hand += f' contact_samples<3mm={np.sum(gap<3)}'
                        # The draw lasts longer than one sample. Release frees the shooting hand.
                        check(np.any((gap[:-1]<3) & (gap[1:]<3)), f'no sustained nock contact ({b})')
                    else:
                        check(np.max(gap) <= .5, f'guard position loses {b} contact')
                else:
                    hand += f' {a}/{b}_max={np.max(gap):.2f}mm'
                    check(np.max(gap) <= .5, f'{a} lost contact with {b}')
        seam = np.max(np.abs(basis - matrices)) if name in ('walk','idle') else None
        floor_mm = 1000*np.array(floor)
        keyed = floor_mm[np.isclose(times,np.rint(times))]
        check(np.isfinite(floor_mm).all() and np.isfinite(ds).all(), 'non-finite contact sample')
        check(floor_mm.min() >= -.2, 'foot below ground by more than 0.2 mm')
        if 'Withers' not in bones or name != 'walk':
            check(floor_mm.max() <= .2, 'no supporting sole within 0.2 mm of ground')
        if seam is not None:
            check(seam < .0001, 'open loop')
        check(peak < 90, 'joint rotates at least 90 degrees within half a frame')
        print(f'POSE {kind} {name} samples={len(times)} ground_mm={floor_mm.min():.3f}..'
              f'{floor_mm.max():.3f} min_at={times[floor_mm.argmin()]:.2f} max_at={times[floor_mm.argmax()]:.2f} '
              f'24Hz_ground_mm={keyed.min():.3f}..{keyed.max():.3f} max_local_step_deg={peak:.1f}'
              + (f' loop_matrix_gap={seam:.6f}' if seam is not None else '') + hand,flush=True)
    return samples, failures if strict else []


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline', metavar='GIT_REF')
    parser.add_argument('--only', default=','.join(TARGETS))
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
    failures = []
    total_samples = 0
    kinds = args.only.split(',')
    with TemporaryDirectory(prefix='empire-motion-audit-') as tmp:
        for kind in kinds:
            if kind not in TARGETS:
                parser.error('unsupported QA case '+kind)
            relative = UNITS / (kind+'.glb')
            path = ROOT / relative
            if args.baseline:
                path = Path(tmp) / relative.name
                path.write_bytes(subprocess.check_output(['git','show',f'{args.baseline}:{relative.as_posix()}'],cwd=ROOT))
            count, issues = sample(path,kind,strict=not args.baseline)
            total_samples += count
            failures.extend(issues)
    if failures:
        raise ValueError('\n'.join(failures))
    print(f'POSE {"BASELINE" if args.baseline else "PASS"} {len(kinds)} assets, '
          f'{total_samples} poses at 48 Hz', flush=True)


if __name__ == '__main__':
    main()
